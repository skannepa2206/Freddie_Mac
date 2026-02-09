# Databricks notebook source
# DBTITLE 1,Install tabulate for pandas to_markdown
# Install tabulate for pandas to_markdown
%pip install tabulate

# COMMAND ----------

# Databricks notebook source
from pyspark.sql import functions as F
import re

# COMMAND ----------

# CONFIG
ORIG_TABLE = "workspace.freddiemac_data.historical_data_2023_2025"
TIME_TABLE = "workspace.freddiemac_data_time.historical_data_time_2023_2025"

DASHBOARD_DB = "workspace.freddiemac_dashboard"
DASHBOARD_TABLE = f"{DASHBOARD_DB}.dashboard_agg"
DASHBOARD_YEAR_TABLE = f"{DASHBOARD_DB}.dashboard_yearly"
DASHBOARD_STATE_TABLE = f"{DASHBOARD_DB}.dashboard_state"
DASHBOARD_SAMPLE_TABLE = f"{DASHBOARD_DB}.dashboard_sample"

KEY_COL = "loan_sequence_number"

# COMMAND ----------

# HELPERS
def normalize_cols(df):
    cols = []
    seen = {}
    for c in df.columns:
        nc = re.sub(r"[^a-z0-9]+", "_", c.lower()).strip("_")
        if nc in seen:
            seen[nc] += 1
            nc = f"{nc}_{seen[nc]}"
        else:
            seen[nc] = 0
        cols.append(nc)
    return df.toDF(*cols)


def pick_state_col(cols):
    if "property_state" in cols:
        return "property_state"
    for c in cols:
        if c.endswith("_state"):
            return c
    for c in cols:
        if "state" in c:
            return c
    return None


def present(cols, df):
    return [c for c in cols if c in df.columns]

# COMMAND ----------

# LOAD
orig_raw = spark.table(ORIG_TABLE)
time_raw = spark.table(TIME_TABLE)

orig_df = normalize_cols(orig_raw)
time_df = normalize_cols(time_raw)

state_col = pick_state_col(orig_df.columns)
print("State column:", state_col)

# COMMAND ----------

# BASIC PROFILE
row_count = time_df.count()
loan_count = time_df.select(KEY_COL).distinct().count()
print("Row count:", row_count)
print("Unique loans:", loan_count)
print("Columns:", len(time_df.columns))
display(time_df.limit(5))

# COMMAND ----------

# TYPE CLEANUP
if "monthly_reporting_period" in time_df.columns:
    time_df = time_df.withColumn(
        "monthly_reporting_period",
        F.to_date(F.col("monthly_reporting_period").cast("string"), "yyyyMM")
    )
    time_df = time_df.withColumn("reporting_year", F.year("monthly_reporting_period"))
    time_df = time_df.withColumn("reporting_month", F.month("monthly_reporting_period"))

if "current_loan_delinquency_status" in time_df.columns:
    time_df = time_df.withColumn(
        "delinq_status_int",
        F.when(
            F.col("current_loan_delinquency_status").rlike("^[0-9]+$"),
            F.col("current_loan_delinquency_status").cast("int"),
        )
    )

# COMMAND ----------

# FLAGS
if "delinq_status_int" in time_df.columns:
    time_df = time_df.withColumn(
        "is_delinquent_1p",
        F.when(F.col("delinq_status_int") >= 1, 1).otherwise(0)
    )
    time_df = time_df.withColumn(
        "is_delinquent_3p",
        F.when(F.col("delinq_status_int") >= 3, 1).otherwise(0)
    )

if "zero_balance_code" in time_df.columns:
    time_df = time_df.withColumn(
        "is_zero_balance",
        F.when(
            (F.col("zero_balance_code").isNotNull()) & (F.trim(F.col("zero_balance_code")) != ""),
            1
        ).otherwise(0)
    )

# COMMAND ----------

# JOIN ORIGINATION
orig_keep = [c for c in [KEY_COL, state_col] if c]
base_df = time_df.join(orig_df.select(orig_keep), KEY_COL, "left")

# COMMAND ----------

# MISSINGNESS
null_counts = base_df.agg(
    *[F.sum(F.col(c).isNull().cast("int")).alias(c) for c in base_df.columns]
)
display(null_counts)

# COMMAND ----------

# DESCRIPTIVE STATS
eda_numeric = present(
    [
        "current_actual_upb",
        "loan_age",
        "current_interest_rate",
        "estimated_loan_to_value_eltv",
        "remaining_months_to_legal_maturity",
    ],
    base_df
)
if eda_numeric:
    display(base_df.select(eda_numeric).describe())

if "delinq_status_int" in base_df.columns:
    display(base_df.groupBy("delinq_status_int").count().orderBy("delinq_status_int"))

if "zero_balance_code" in base_df.columns:
    display(
        base_df.groupBy("zero_balance_code")
        .count()
        .orderBy(F.desc("count"))
        .limit(15)
    )

# COMMAND ----------

# YEARLY STATS
yearly = base_df.groupBy("reporting_year").agg(
    F.count("*").alias("loan_records"),
    F.avg("current_actual_upb").alias("avg_upb"),
    F.avg("loan_age").alias("avg_loan_age"),
    F.avg("current_interest_rate").alias("avg_rate"),
    F.avg("is_delinquent_1p").alias("delinq_rate_1p"),
    F.avg("is_delinquent_3p").alias("delinq_rate_3p"),
    F.avg("is_zero_balance").alias("zero_balance_rate"),
)
display(yearly.orderBy("reporting_year"))

# COMMAND ----------

# STATE STATS
if state_col:
    state_summary = base_df.groupBy(state_col).agg(
        F.count("*").alias("loan_records"),
        F.avg("current_actual_upb").alias("avg_upb"),
        F.avg("current_interest_rate").alias("avg_rate"),
        F.avg("is_delinquent_3p").alias("delinq_rate_3p"),
        F.avg("is_zero_balance").alias("zero_balance_rate"),
    )
    display(state_summary.orderBy(F.desc("delinq_rate_3p")).limit(15))
else:
    state_summary = None

# COMMAND ----------

# DASHBOARD AGGREGATION
group_cols = ["monthly_reporting_period"]
if state_col:
    group_cols.append(state_col)

agg = base_df.groupBy(*group_cols).agg(
    F.count("*").alias("loan_records"),
    F.avg("current_actual_upb").alias("avg_upb"),
    F.avg("loan_age").alias("avg_loan_age"),
    F.avg("current_interest_rate").alias("avg_rate"),
    F.avg("is_delinquent_1p").alias("delinq_rate_1p"),
    F.avg("is_delinquent_3p").alias("delinq_rate_3p"),
    F.avg("is_zero_balance").alias("zero_balance_rate"),
)

spark.sql(f"CREATE DATABASE IF NOT EXISTS {DASHBOARD_DB}")
agg.write.mode("overwrite").format("delta").saveAsTable(DASHBOARD_TABLE)
yearly.write.mode("overwrite").format("delta").saveAsTable(DASHBOARD_YEAR_TABLE)
if state_summary is not None:
    state_summary.write.mode("overwrite").format("delta").saveAsTable(DASHBOARD_STATE_TABLE)

# COMMAND ----------

# SAMPLE TABLE FOR SCATTERPLOTS
sample_cols = present(
    [
        "monthly_reporting_period",
        "current_actual_upb",
        "loan_age",
        "current_interest_rate",
        "delinq_status_int",
        state_col,
    ],
    base_df
)

sample_df = base_df.select(sample_cols).sample(fraction=0.002, seed=42)
sample_df.write.mode("overwrite").format("delta").saveAsTable(DASHBOARD_SAMPLE_TABLE)

print("Saved:", DASHBOARD_TABLE, DASHBOARD_YEAR_TABLE, DASHBOARD_STATE_TABLE, DASHBOARD_SAMPLE_TABLE)

# COMMAND ----------

# AUTO-GENERATED REPORT
yearly_pd = yearly.orderBy("reporting_year").toPandas()

top_states_text = ""
if state_summary is not None:
    top_states = state_summary.orderBy(F.desc("delinq_rate_3p")).limit(5).toPandas()
    top_states_text = "\n".join(
        [f"- {r[state_col]}: {r['delinq_rate_3p']:.2%}" for _, r in top_states.iterrows()]
    )

report = f"""
# Freddie Mac Loan Performance Analysis (2023-2025)

## Dataset Overview
- Total monthly records: {row_count:,}
- Unique loans: {loan_count:,}
- Time range: {base_df.agg(F.min('monthly_reporting_period')).first()[0]} to {base_df.agg(F.max('monthly_reporting_period')).first()[0]}

## Yearly Trends
{yearly_pd.to_markdown(index=False)}

## Key Findings
- Delinquency rate (3+ months) varies by year and state.
- Zero balance events indicate prepayment or payoff behavior.
- UPB and interest rate trends provide macro-level insights.

## Highest Delinquency States
{top_states_text if top_states_text else "State data not available."}

## Prescriptive Suggestions
- Prioritize monitoring in states with elevated 3+ delinquency.
- Track year-over-year shifts to anticipate risk upticks.
- Use UPB and rate trends to segment loan monitoring strategy.
"""

try:
    dbutils.fs.put("dbfs:/FileStore/freddie_mac/report.md", report, True)
    print("Report saved to dbfs:/FileStore/freddie_mac/report.md")
except Exception:
    print(report)