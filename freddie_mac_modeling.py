# Databricks notebook source
from pyspark.sql import functions as F, Window
import pandas as pd
import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.metrics import roc_auc_score, average_precision_score
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier

# COMMAND ----------
# CONFIG
ORIG_TABLE = "workspace.freddiemac_data.historical_data_2023_2025"
TIME_TABLE = "workspace.freddiemac_data_time.historical_data_time_2023_2025"

OUTPUT_DB = "workspace.freddiemac_dashboard"
MODEL_METRICS_TABLE = f"{OUTPUT_DB}.model_metrics"
PREDICTIONS_BY_MODEL_TABLE = f"{OUTPUT_DB}.loan_predictions_by_model"
PREDICTIONS_LATEST_TABLE = f"{OUTPUT_DB}.loan_predictions_latest"

KEY_COL = "loan_sequence_number"
DATE_COL = "monthly_reporting_period"
STATE_COL = "property_state"

TRAIN_END = "2024-12-01"
TEST_START = "2025-01-01"
TOP_PCT = 0.05  # top 5% flagged per model for consensus
SAMPLE_FRACTION = 1.0  # start with caps only; scale up after stability
MAX_TRAIN_ROWS = 300000
MAX_TEST_ROWS = 150000
MAX_LATEST_ROWS = 150000

TARGETS = [
    ("Serious Delinquency (3+ months within 12 months)", "delinq_status_int >= 3", 12),
    ("Early Delinquency (1+ months within 6 months)", "delinq_status_int >= 1", 6),
    ("Payoff / Prepayment (within 12 months)", "is_zero_balance = 1", 12),
]

# COMMAND ----------
# HELPERS
def normalize_cols(df):
    cols = []
    seen = {}
    for c in df.columns:
        nc = (
            c.lower()
            .replace(" ", "_")
            .replace("-", "_")
            .replace("/", "_")
        )
        nc = "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in nc)
        nc = nc.strip("_")
        if nc in seen:
            seen[nc] += 1
            nc = f"{nc}_{seen[nc]}"
        else:
            seen[nc] = 0
        cols.append(nc)
    return df.toDF(*cols)


def make_label(df, label_col, condition_expr, horizon):
    w_future = Window.partitionBy(KEY_COL).orderBy(DATE_COL).rowsBetween(1, horizon)
    return df.withColumn(
        label_col,
        F.max(F.when(F.expr(condition_expr), 1).otherwise(0)).over(w_future)
    )


def compute_sample_weights(y):
    pos = int((y == 1).sum())
    neg = int((y == 0).sum())
    weight = float(neg) / float(pos) if pos > 0 else 1.0
    return np.where(y == 1, weight, 1.0)


def safe_roc_auc(y_true, y_score):
    if len(np.unique(y_true)) < 2:
        return 0.0
    return float(roc_auc_score(y_true, y_score))


def safe_pr_auc(y_true, y_score):
    if len(np.unique(y_true)) < 2:
        return 0.0
    return float(average_precision_score(y_true, y_score))


def precision_recall_at_k(y_true, y_score, top_pct):
    if len(y_score) == 0:
        return 0.0, 0.0, 1.0
    threshold = float(np.quantile(y_score, 1 - top_pct))
    pred_top = y_score >= threshold
    tp = int(((y_true == 1) & pred_top).sum())
    fp = int(((y_true == 0) & pred_top).sum())
    fn = int(((y_true == 1) & (~pred_top)).sum())
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    return precision, recall, threshold

# COMMAND ----------
# LOAD DATA
orig_raw = spark.table(ORIG_TABLE)
time_raw = spark.table(TIME_TABLE)

orig_df = normalize_cols(orig_raw)
time_df = normalize_cols(time_raw)

# Ensure date and delinquency columns
if DATE_COL in time_df.columns:
    time_df = time_df.withColumn(DATE_COL, F.to_date(F.col(DATE_COL).cast("string"), "yyyyMM"))

if "current_loan_delinquency_status" in time_df.columns:
    time_df = time_df.withColumn(
        "delinq_status_int",
        F.when(F.col("current_loan_delinquency_status").rlike("^[0-9]+$"),
               F.col("current_loan_delinquency_status").cast("int"))
    )

# Zero balance flag
if "zero_balance_code" in time_df.columns:
    time_df = time_df.withColumn(
        "is_zero_balance",
        F.when((F.col("zero_balance_code").isNotNull()) & (F.trim(F.col("zero_balance_code")) != ""), 1).otherwise(0)
    )

# Join property state
if STATE_COL in orig_df.columns:
    time_df = time_df.join(orig_df.select(KEY_COL, STATE_COL), KEY_COL, "left")
else:
    time_df = time_df.withColumn(STATE_COL, F.lit("Unknown"))

# COMMAND ----------
# FEATURE ENGINEERING
w = Window.partitionBy(KEY_COL).orderBy(DATE_COL)

# Lags
for k in [1, 2, 3]:
    time_df = time_df.withColumn(f"lag{k}_delinq", F.lag("delinq_status_int", k).over(w))
    time_df = time_df.withColumn(f"lag{k}_upb", F.lag("current_actual_upb", k).over(w))
    time_df = time_df.withColumn(f"lag{k}_rate", F.lag("current_interest_rate", k).over(w))

# Changes
time_df = time_df.withColumn("upb_change_1", F.col("current_actual_upb") - F.col("lag1_upb"))
time_df = time_df.withColumn("rate_change_1", F.col("current_interest_rate") - F.col("lag1_rate"))

# Recent delinquency flag
time_df = time_df.withColumn(
    "any_delinq_last3",
    F.greatest(
        F.when(F.col("lag1_delinq") >= 1, 1).otherwise(0),
        F.when(F.col("lag2_delinq") >= 1, 1).otherwise(0),
        F.when(F.col("lag3_delinq") >= 1, 1).otherwise(0),
    )
)

# Fill missing lag values with 0
lag_cols = [c for c in time_df.columns if c.startswith("lag") or c in ["upb_change_1", "rate_change_1", "any_delinq_last3"]]
time_df = time_df.fillna(0, subset=lag_cols)

time_df = time_df.filter(F.col(DATE_COL).isNotNull())

# COMMAND ----------
# TARGET LABELS
for i, (t_name, condition_expr, horizon) in enumerate(TARGETS, start=1):
    label_col = f"label_{i}"
    time_df = make_label(time_df, label_col, condition_expr, horizon)

# COMMAND ----------
# BASE FEATURES
numeric_cols = [
    "current_actual_upb",
    "loan_age",
    "remaining_months_to_legal_maturity",
    "current_interest_rate",
    "estimated_loan_to_value_eltv",
    "interest_bearing_upb",
    "current_non_interest_bearing_upb",
    "delinq_status_int",
    "lag1_delinq",
    "lag2_delinq",
    "lag3_delinq",
    "upb_change_1",
    "rate_change_1",
    "any_delinq_last3",
]

# Replace extreme ELTV placeholder
if "estimated_loan_to_value_eltv" in time_df.columns:
    time_df = time_df.withColumn(
        "estimated_loan_to_value_eltv",
        F.when(F.col("estimated_loan_to_value_eltv") >= 999, None).otherwise(F.col("estimated_loan_to_value_eltv"))
    )

# Keep only needed columns
keep_cols = [KEY_COL, DATE_COL, STATE_COL] + numeric_cols + [f"label_{i}" for i in range(1, len(TARGETS) + 1)]
base_df = time_df.select(*[c for c in keep_cols if c in time_df.columns])

numeric_cols = [c for c in numeric_cols if c in base_df.columns]
feature_cols = numeric_cols + [STATE_COL]

# COMMAND ----------
# MODEL TRAINING (scikit-learn on sampled data)
metrics_rows = []
pred_rows_pd = []

for i, (target_name, _, _) in enumerate(TARGETS, start=1):
    label_col = f"label_{i}"
    df = base_df.filter(F.col(label_col).isNotNull())

    train_df = df.filter(F.col(DATE_COL) <= F.lit(TRAIN_END))
    test_df = df.filter(F.col(DATE_COL) >= F.lit(TEST_START))

    if SAMPLE_FRACTION < 1.0:
        train_df = train_df.sample(fraction=SAMPLE_FRACTION, seed=42)
        test_df = test_df.sample(fraction=SAMPLE_FRACTION, seed=42)
    if MAX_TRAIN_ROWS:
        train_df = train_df.limit(MAX_TRAIN_ROWS)
    if MAX_TEST_ROWS:
        test_df = test_df.limit(MAX_TEST_ROWS)

    # Latest month per loan for scoring
    latest_df = (
        df.withColumn("rn", F.row_number().over(Window.partitionBy(KEY_COL).orderBy(F.col(DATE_COL).desc())))
        .filter(F.col("rn") == 1)
        .drop("rn")
    )
    if SAMPLE_FRACTION < 1.0:
        latest_df = latest_df.sample(fraction=SAMPLE_FRACTION, seed=42)
    if MAX_LATEST_ROWS:
        latest_df = latest_df.limit(MAX_LATEST_ROWS)

    # Convert to pandas for sklearn
    train_pd = train_df.select(*(feature_cols + [label_col])).toPandas()
    test_pd = test_df.select(*(feature_cols + [label_col])).toPandas()
    latest_pd = latest_df.select(*([KEY_COL, DATE_COL, STATE_COL] + numeric_cols)).toPandas()

    if train_pd.empty or test_pd.empty or latest_pd.empty:
        print(f"Skipping {target_name} due to empty sample.")
        continue

    # Clean types
    for c in numeric_cols:
        train_pd[c] = pd.to_numeric(train_pd[c], errors="coerce")
        test_pd[c] = pd.to_numeric(test_pd[c], errors="coerce")
        latest_pd[c] = pd.to_numeric(latest_pd[c], errors="coerce")
    train_pd[STATE_COL] = train_pd[STATE_COL].fillna("Unknown")
    test_pd[STATE_COL] = test_pd[STATE_COL].fillna("Unknown")
    latest_pd[STATE_COL] = latest_pd[STATE_COL].fillna("Unknown")

    X_train = train_pd[feature_cols]
    y_train = train_pd[label_col].astype(int).values
    X_test = test_pd[feature_cols]
    y_test = test_pd[label_col].astype(int).values

    sample_weight = compute_sample_weights(y_train)

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", SimpleImputer(strategy="median"), numeric_cols),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse=False), [STATE_COL]),
        ],
        remainder="drop",
    )

    models = {
        "Logistic Regression": LogisticRegression(max_iter=200),
        "Random Forest": RandomForestClassifier(n_estimators=200, max_depth=12, n_jobs=-1),
        "Gradient Boosted Trees": GradientBoostingClassifier(n_estimators=200, learning_rate=0.05, max_depth=3),
    }

    for model_name, model in models.items():
        pipe = Pipeline(steps=[("prep", preprocessor), ("model", model)])
        pipe.fit(X_train, y_train, model__sample_weight=sample_weight)

        y_score = pipe.predict_proba(X_test)[:, 1]
        auprc = safe_pr_auc(y_test, y_score)
        auroc = safe_roc_auc(y_test, y_score)
        precision_k, recall_k, _ = precision_recall_at_k(y_test, y_score, TOP_PCT)

        metrics_rows.append((
            target_name,
            model_name,
            float(auprc),
            float(auroc),
            float(precision_k),
            float(recall_k),
            float(TOP_PCT),
        ))

        # Score latest loans for consensus
        X_latest = latest_pd[feature_cols]
        score_latest = pipe.predict_proba(X_latest)[:, 1]
        thresh = float(np.quantile(score_latest, 1 - TOP_PCT)) if len(score_latest) else 1.0
        flags = (score_latest >= thresh).astype(int)

        pred_latest_pd = pd.DataFrame({
            KEY_COL: latest_pd[KEY_COL].astype(str),
            DATE_COL: pd.to_datetime(latest_pd[DATE_COL]).dt.date,
            STATE_COL: latest_pd[STATE_COL],
            "target_name": target_name,
            "model_name": model_name,
            "score": score_latest.astype(float),
            "flag": flags.astype(int),
        })
        pred_rows_pd.append(pred_latest_pd)

# COMMAND ----------
# SAVE METRICS
metrics_pd = pd.DataFrame(
    metrics_rows,
    columns=["target_name", "model_name", "pr_auc", "roc_auc", "precision_at_k", "recall_at_k", "top_pct"],
)

spark.sql(f"CREATE DATABASE IF NOT EXISTS {OUTPUT_DB}")
if not metrics_pd.empty:
    spark.createDataFrame(metrics_pd).write.mode("overwrite").format("delta").saveAsTable(MODEL_METRICS_TABLE)

# COMMAND ----------
# CONSENSUS PREDICTIONS
if pred_rows_pd:
    pred_all_pd = pd.concat(pred_rows_pd, ignore_index=True)
else:
    pred_all_pd = pd.DataFrame(columns=[KEY_COL, DATE_COL, STATE_COL, "target_name", "model_name", "score", "flag"])

if not pred_all_pd.empty:
    spark.createDataFrame(pred_all_pd).write.mode("overwrite").format("delta").saveAsTable(PREDICTIONS_BY_MODEL_TABLE)

    consensus_pd = (
        pred_all_pd.groupby([KEY_COL, DATE_COL, STATE_COL, "target_name"], as_index=False)
        .agg(avg_score=("score", "mean"), consensus_count=("flag", "sum"))
    )
    consensus_pd["consensus_flag"] = consensus_pd["consensus_count"] >= 2
    spark.createDataFrame(consensus_pd).write.mode("overwrite").format("delta").saveAsTable(PREDICTIONS_LATEST_TABLE)

    print("Saved:", MODEL_METRICS_TABLE, PREDICTIONS_BY_MODEL_TABLE, PREDICTIONS_LATEST_TABLE)
else:
    print("No predictions generated. Check sampling, filters, or target labels.")
