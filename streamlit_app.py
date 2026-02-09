import os
import warnings
import pandas as pd
import streamlit as st
import plotly.express as px
from databricks import sql

warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy")

st.set_page_config(
    page_title="Credit Risk & Performance Dashboard",
    page_icon="FM",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -------------------------
# Styling (match app.py palette and layout)
# -------------------------
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=Manrope:wght@300;400;600;700&family=Material+Symbols+Outlined&display=swap');

:root {
  --bg: #070b0f;
  --panel: #10161f;
  --panel-2: #151d29;
  --stroke: rgba(255,255,255,0.08);
  --text: #f1f7ff;
  --muted: #93a4c7;
  /* Softer, accessible accents */
  --accent-1: #5aa7a1;
  --accent-2: #5b8fb9;
  --accent-3: #7aa3d5;
  --accent-4: #6db7b3;
}

html, body, [class*="css"], [class*="st-"] {
  font-family: 'Manrope', sans-serif;
  font-size: 12.2px;
  line-height: 1.3;
}

/* Ensure material icons render as icons (not text) */
.material-symbols-outlined,
.material-icons,
.material-icons-outlined {
  font-family: 'Material Symbols Outlined' !important;
  font-variation-settings: 'FILL' 0, 'wght' 500, 'GRAD' 0, 'opsz' 20;
}

/* Hide top toolbar space */
header {
  visibility: hidden;
  height: 0;
}
[data-testid="stToolbar"] {
  display: none;
}

/* Hide sidebar collapse controls entirely */
[data-testid="stSidebarCollapseButton"],
[data-testid="stSidebarCollapsedControl"],
button[title="Show sidebar"],
button[title="Hide sidebar"] {
  display: none !important;
}

h1, h2, h3, h4 {
  font-family: 'Space Grotesk', sans-serif;
  color: var(--text);
  letter-spacing: 0.3px;
}

h1 { font-size: 30px; }
h2 { font-size: 22px; }
h3 { font-size: 16px; }
h4 { font-size: 14px; }

[data-testid="stSidebar"] label,
[data-testid="stSidebar"] summary,
[data-testid="stSidebar"] .stSelectbox,
[data-testid="stSidebar"] .stMultiSelect,
[data-testid="stSidebar"] .stDateInput,
[data-testid="stSidebar"] .stSlider {
  font-size: 11px;
}

[data-testid="stSidebar"] .stMultiSelect div[data-baseweb="select"] {
  max-height: 180px;
  overflow: auto;
}

.section-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.section-body {
  margin-top: 6px;
  color: var(--muted);
  font-size: 12px;
}

.section-note {
  margin-top: 4px;
  color: var(--muted);
  font-size: 11px;
}

.chart-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin: 4px 0 6px;
  font-size: 12px;
  color: var(--text);
}

/* Reduce empty bar height above content */
[data-testid="stToolbar"] {
  min-height: 28px;
  height: 28px;
}

/* Slightly soften chart cards spacing below headers */
.section + .section {
  margin-top: 14px;
}

.help-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: rgba(255,255,255,0.06);
  border: 1px solid var(--stroke);
  color: var(--muted);
  font-size: 12px;
  cursor: help;
  position: relative;
}

.help-icon::after {
  content: attr(data-tooltip);
  position: absolute;
  left: 50%;
  bottom: 130%;
  transform: translateX(-50%);
  background: #0f1524;
  color: #e5efff;
  padding: 8px 10px;
  border: 1px solid var(--stroke);
  border-radius: 8px;
  font-size: 12px;
  width: 240px;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.2s ease;
  white-space: normal;
  z-index: 9999;
}

.help-icon:hover::after {
  opacity: 1;
}

/* Hide per-column menu to avoid garbled icons */
[data-testid="stDataFrame"] [data-testid="stColumnActionButton"],
[data-testid="stDataFrame"] button[aria-label="Column actions"],
[data-testid="stDataFrame"] button[title="Column actions"],
[data-testid="stDataFrame"] button[title="Open column menu"],
[data-testid="stDataFrame"] [role="columnheader"] button {
  display: none !important;
}

.sidebar-section-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-weight: 600;
  color: var(--text);
  margin: 10px 0 6px;
  font-size: 11px;
}

.stApp {
  background:
    radial-gradient(900px 600px at 80% -10%, rgba(91, 143, 185, 0.18), transparent 60%),
    radial-gradient(800px 520px at 10% 5%, rgba(122, 163, 213, 0.16), transparent 60%),
    radial-gradient(700px 500px at 90% 70%, rgba(109, 183, 179, 0.14), transparent 60%),
    #070b0f;
  color: var(--text);
}

[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #111524 0%, #0f1322 100%);
  border-right: 1px solid var(--stroke);
}

/* Avoid font icons rendering as text in the sidebar controls */

.sidebar-card {
  background: rgba(255,255,255,0.04);
  border: 1px solid var(--stroke);
  border-radius: 12px;
  padding: 10px 12px;
  margin-bottom: 10px;
}

.hero {
  background: linear-gradient(135deg, rgba(91,143,185,0.22), rgba(122,163,213,0.22));
  border: 1px solid var(--stroke);
  border-radius: 22px;
  padding: 20px 24px;
  text-align: center;
  box-shadow: 0 12px 40px rgba(10, 12, 25, 0.5);
}

.kpi-row {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 14px;
  margin-top: 10px;
  margin-bottom: 8px;
}

.kpi-row-3 {
  grid-template-columns: repeat(3, 1fr);
}

.kpi-card {
  background: linear-gradient(180deg, rgba(18, 25, 45, 0.9), rgba(12, 16, 32, 0.95));
  border: 1px solid rgba(255,255,255,0.10);
  border-radius: 16px;
  padding: 14px 16px;
  min-height: 92px;
  box-shadow: 0 10px 28px rgba(8, 12, 24, 0.55);
  position: relative;
}

.kpi-card.kpi-compact {
  min-height: 72px;
  padding: 12px 14px;
}

.kpi-card[data-tooltip]:hover::after {
  content: attr(data-tooltip);
  position: absolute;
  left: 12px;
  right: 12px;
  bottom: calc(100% + 8px);
  background: #0f1524;
  color: #e5efff;
  padding: 8px 10px;
  border: 1px solid var(--stroke);
  border-radius: 8px;
  font-size: 11px;
  line-height: 1.35;
  z-index: 9999;
  box-shadow: 0 8px 24px rgba(0,0,0,0.35);
}

.kpi-title {
  color: #a6b3cf;
  font-size: 11px;
  letter-spacing: 1px;
  text-transform: uppercase;
}

.kpi-value {
  font-size: 23px;
  font-weight: 700;
  color: var(--text);
  margin-top: 4px;
}

.kpi-sub {
  color: var(--muted);
  font-size: 11px;
  margin-top: 4px;
}

.ribbon {
  margin-top: 14px;
  padding: 10px 14px;
  border-radius: 14px;
  color: #fff;
  font-weight: 600;
  text-align: center;
  background: linear-gradient(90deg, var(--accent-1), var(--accent-2));
  border: 1px solid var(--stroke);
}

.section {
  margin-top: 14px;
  margin-bottom: 10px;
  background: rgba(17, 21, 36, 0.65);
  border: 1px solid var(--stroke);
  border-radius: 14px;
  padding: 10px 14px;
}

.section h3 {
  font-size: 15px;
}

.badge {
  display: inline-block;
  background: rgba(52, 211, 153, 0.20);
  color: #dbffee;
  padding: 6px 10px;
  border-radius: 999px;
  border: 1px solid rgba(52, 211, 153, 0.35);
  font-size: 12px;
}

.small-muted { color: var(--muted); font-size: 12px; }

@media (max-width: 1100px) {
  .kpi-row { grid-template-columns: repeat(2, 1fr); }
}

@media (max-width: 700px) {
  .kpi-row { grid-template-columns: 1fr; }
}
</style>
""",
    unsafe_allow_html=True,
)

ACCENT_1 = "#2dd4bf"
ACCENT_2 = "#22d3ee"
ACCENT_3 = "#60a5fa"
ACCENT_4 = "#34d399"
TEXT = "#f1f7ff"
MUTED = "#93a4c7"
GRID = "rgba(255,255,255,0.08)"

DASHBOARD_TABLE = os.getenv("DASHBOARD_TABLE", "workspace.freddiemac_dashboard.dashboard_agg")
YEAR_TABLE = os.getenv("YEAR_TABLE", "workspace.freddiemac_dashboard.dashboard_yearly")
STATE_TABLE = os.getenv("STATE_TABLE", "workspace.freddiemac_dashboard.dashboard_state")
MODEL_METRICS_TABLE = os.getenv("MODEL_METRICS_TABLE", "workspace.freddiemac_dashboard.model_metrics")
PREDICTIONS_TABLE = os.getenv("PREDICTIONS_TABLE", "workspace.freddiemac_dashboard.loan_predictions_latest")
PREDICTIONS_BY_MODEL_TABLE = os.getenv(
    "PREDICTIONS_BY_MODEL_TABLE",
    "workspace.freddiemac_dashboard.loan_predictions_by_model",
)


def get_cfg():
    if "databricks" in st.secrets:
        return st.secrets["databricks"]
    return {
        "host": os.environ.get("DATABRICKS_HOST"),
        "http_path": os.environ.get("DATABRICKS_HTTP_PATH"),
        "token": os.environ.get("DATABRICKS_TOKEN"),
    }


@st.cache_data(show_spinner=False)
def load_tables():
    cfg = get_cfg()
    if not cfg["host"] or not cfg["http_path"] or not cfg["token"]:
        raise ValueError("Missing Databricks connection settings.")

    with sql.connect(
        server_hostname=cfg["host"],
        http_path=cfg["http_path"],
        access_token=cfg["token"],
    ) as conn:
        agg = pd.read_sql(f"SELECT * FROM {DASHBOARD_TABLE}", conn)
        yearly = pd.read_sql(f"SELECT * FROM {YEAR_TABLE}", conn)
        try:
            state = pd.read_sql(f"SELECT * FROM {STATE_TABLE}", conn)
        except Exception:
            state = None
        try:
            metrics = pd.read_sql(f"SELECT * FROM {MODEL_METRICS_TABLE}", conn)
        except Exception:
            metrics = None
    return agg, yearly, state, metrics


@st.cache_data(show_spinner=False)
def run_query(query: str) -> pd.DataFrame:
    cfg = get_cfg()
    with sql.connect(
        server_hostname=cfg["host"],
        http_path=cfg["http_path"],
        access_token=cfg["token"],
    ) as conn:
        return pd.read_sql(query, conn)


def style_plotly(fig):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=TEXT, family="Manrope"),
        title_font=dict(family="Space Grotesk", size=16, color=TEXT),
        margin=dict(l=10, r=10, t=40, b=10),
        showlegend=False,
        title_text="",
    )
    fig.update_xaxes(showgrid=False, zeroline=False, color=MUTED)
    fig.update_yaxes(showgrid=True, gridcolor=GRID, zeroline=False, color=MUTED)
    fig.update_traces(name="", showlegend=False)
    return fig


def section_header(title: str, help_text: str):
    st.markdown(
        f"""
<div class="section">
  <div class="section-title">
    <span>{title}</span>
    <span class="help-icon" data-tooltip="{help_text}">?</span>
  </div>
</div>
""",
        unsafe_allow_html=True,
    )


def chart_header(col, title: str, help_text: str):
    col.markdown(
        f"""
<div class="chart-title">
  <span>{title}</span>
  <span class="help-icon" data-tooltip="{help_text}">?</span>
</div>
""",
        unsafe_allow_html=True,
    )


def section_header_with_note(title: str, help_text: str, note: str):
    st.markdown(
        f"""
<div class="section">
  <div class="section-title">
    <span>{title}</span>
    <span class="help-icon" data-tooltip="{help_text}">?</span>
  </div>
  <div class="section-note">{note}</div>
</div>
""",
        unsafe_allow_html=True,
    )


def info_block(title: str, help_text: str, body_html: str):
    st.markdown(
        f"""
<div class="section">
  <div class="section-title">
    <span>{title}</span>
    <span class="help-icon" data-tooltip="{help_text}">?</span>
  </div>
  <div class="section-body">{body_html}</div>
</div>
""",
        unsafe_allow_html=True,
    )


def sidebar_section(title: str, help_text: str):
    st.markdown(
        f"""
<div class="sidebar-section-title">
  <span>{title}</span>
  <span class="help-icon" data-tooltip="{help_text}">?</span>
</div>
""",
        unsafe_allow_html=True,
    )


agg, yearly, state, metrics = load_tables()
agg["monthly_reporting_period"] = pd.to_datetime(agg["monthly_reporting_period"])

state_col = None
for c in ["property_state", "state", "borrower_state", "property_state_code"]:
    if c in agg.columns:
        state_col = c
        break

# Sidebar controls
with st.sidebar:
    st.markdown("<div class='sidebar-card'><h3>Dashboard Controls</h3></div>", unsafe_allow_html=True)

    min_date = agg["monthly_reporting_period"].min()
    max_date = agg["monthly_reporting_period"].max()

    sidebar_section("Filters", "Date range and states for charts.")
    picked = st.date_input(
        "Period",
        [min_date, max_date],
        help="Select the date range for all charts and KPIs.",
    )
    if not isinstance(picked, (list, tuple)) or len(picked) != 2:
        picked = [min_date, max_date]

    metric_options = {
        "Serious Delinquency Rate (3+ months)": "delinq_rate_3p",
        "Any Delinquency Rate (1+ months)": "delinq_rate_1p",
        "Payoff / Prepayment Rate": "zero_balance_rate",
    }
    metric_label = "Serious Delinquency Rate (3+ months)"
    metric = metric_options[metric_label]

    state_sel = []
    if state_col:
        states = sorted([s for s in agg[state_col].dropna().unique()])
        show_states = st.checkbox("Filter by states", value=False)
        if show_states:
            state_sel = st.multiselect(
                "States",
                states,
                default=states,
                help="Select one or more states to focus on.",
            )
        else:
            state_sel = states

    target_label = None
    model_choice = "Consensus (2+ models)"
    consensus_only = True
    top_n = 200
    sidebar_section("Target & Model", "Choose the prediction target and model(s).")
    if metrics is not None and not metrics.empty:
        target_options = sorted(metrics["target_name"].unique().tolist())
        target_label = st.selectbox("Target", target_options, index=0)
        filtered_metrics = metrics[metrics["target_name"] == target_label]
        model_names = sorted(filtered_metrics["model_name"].unique().tolist())
        model_mode = st.radio("Mode", ["Consensus", "By model"], horizontal=True)
        if model_mode == "By model":
            model_choice = st.multiselect("Models", model_names, default=model_names)
        else:
            model_choice = "Consensus (2+ models)"
        consensus_only = st.checkbox("High-confidence only", value=True)
        st.markdown("Max rows")
        top_n = st.slider("Max rows", 50, 1000, 200, 50, label_visibility="collapsed")
    else:
        st.caption("Run the modeling notebook to enable predictions.")

    # Coverage section removed per UX feedback

    # Sync trend metric to selected target (dashboard is target-first)
    target_metric_map = {
        "Serious Delinquency (3+ months within 12 months)": ("Serious Delinquency Rate (3+ months)", "delinq_rate_3p"),
        "Early Delinquency (1+ months within 6 months)": ("Any Delinquency Rate (1+ months)", "delinq_rate_1p"),
        "Payoff / Prepayment (within 12 months)": ("Payoff / Prepayment Rate", "zero_balance_rate"),
    }
    if target_label in target_metric_map:
        metric_label, metric = target_metric_map[target_label]

# Filter data
mask = (agg["monthly_reporting_period"] >= pd.to_datetime(picked[0])) & (
    agg["monthly_reporting_period"] <= pd.to_datetime(picked[1])
)
if state_col and state_sel:
    mask = mask & agg[state_col].isin(state_sel)

fdf = agg.loc[mask].copy()

# Metrics

def wavg(series, weights):
    return (series * weights).sum() / weights.sum() if weights.sum() else 0


total_records = fdf["loan_records"].sum()
avg_upb = wavg(fdf["avg_upb"], fdf["loan_records"])
avg_rate = wavg(fdf["avg_rate"], fdf["loan_records"])
metric_rate = wavg(fdf[metric], fdf["loan_records"])

# Hero
st.markdown(
    """
<div class="hero">
  <h1>Credit Risk & Performance Dashboard</h1>
  <p class="small-muted">Interactive dashboard for delinquency and payoff trends (2023-2025)</p>
</div>
""",
    unsafe_allow_html=True,
)

st.markdown(
    """
<details class="section">
  <summary class="section-title">
    <span>How to Use This Dashboard</span>
    <span class="help-icon" data-tooltip="Quick guide to navigate the dashboard and interpret predictions.">?</span>
  </summary>
  <div class="section-body">
    1. Use the controls on the left to choose a time range, target, and states.<br/>
    2. KPI cards and charts update based on your selections.<br/>
    3. In the Predictions section, review model scores and high-confidence cases.<br/>
    4. Uploads (optional) let you preview new data for future scoring.
  </div>
</details>
""",
    unsafe_allow_html=True,
)

st.markdown(
    f"""
<div class="kpi-row">
  <div class="kpi-card" data-tooltip="Loan-month records included in your filters. Example: 1 loan over 12 months = 12 records.">
    <div class="kpi-title">Loan Records</div>
    <div class="kpi-value">{total_records:,.0f}</div>
    <div class="kpi-sub">Monthly observations</div>
  </div>
  <div class="kpi-card" data-tooltip="Average unpaid principal balance (UPB), weighted by loan size. Larger loans count more. Example: $310,641 means typical remaining balance.">
    <div class="kpi-title">Avg UPB</div>
    <div class="kpi-value">${avg_upb:,.0f}</div>
    <div class="kpi-sub">Weighted by volume</div>
  </div>
  <div class="kpi-card" data-tooltip="Average interest rate, weighted by loan size. Higher means borrowers are paying more interest.">
    <div class="kpi-title">Avg Interest Rate</div>
    <div class="kpi-value">{avg_rate:.2f}%</div>
    <div class="kpi-sub">Weighted by volume</div>
  </div>
  <div class="kpi-card" data-tooltip="Target rate for the selected prediction. Higher means more loans hit the target. Example: 1.12% means ~1.12 out of 100 loans.">
    <div class="kpi-title">Target Rate</div>
    <div class="kpi-value">{metric_rate:.2%}</div>
    <div class="kpi-sub">{metric_label}</div>
  </div>
</div>
""",
    unsafe_allow_html=True,
)

st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

# Predictions and model comparison (priority section)
if metrics is not None and not metrics.empty:
    section_header(
        "Model Comparison",
        "Higher is better for PR-AUC, ROC-AUC, Precision@Top5%, and Recall@Top5%. Overall Score is the average of those four.",
    )
    metrics_view = metrics.copy()
    metrics_view = metrics_view[metrics_view["target_name"] == target_label] if target_label else metrics_view
    if not metrics_view.empty:
        metrics_view["pr_auc"] = pd.to_numeric(metrics_view["pr_auc"], errors="coerce")
        metrics_view["roc_auc"] = pd.to_numeric(metrics_view["roc_auc"], errors="coerce")
        metrics_view["precision_at_k"] = pd.to_numeric(metrics_view["precision_at_k"], errors="coerce")
        metrics_view["recall_at_k"] = pd.to_numeric(metrics_view["recall_at_k"], errors="coerce")
        metrics_view["overall_score"] = metrics_view[
            ["pr_auc", "roc_auc", "precision_at_k", "recall_at_k"]
        ].mean(axis=1, skipna=True)

        metrics_view = metrics_view.rename(
            columns={
                "target_name": "Target",
                "model_name": "Model",
                "pr_auc": "PR-AUC",
                "roc_auc": "ROC-AUC",
                "precision_at_k": "Precision@Top5%",
                "recall_at_k": "Recall@Top5%",
                "overall_score": "Overall Score",
            }
        )
        metrics_view = metrics_view.drop(columns=["Top %"], errors="ignore")

        best_idx = metrics_view["Overall Score"].idxmax()

        def highlight_best(row):
            if row.name == best_idx:
                return ["background-color: rgba(90, 167, 161, 0.22)"] * len(row)
            return [""] * len(row)

        metrics_column_config = {
            "Target": st.column_config.TextColumn(
                "Target",
                help="Prediction target used for the model (what we are trying to predict).",
            ),
            "Model": st.column_config.TextColumn(
                "Model",
                help="Algorithm used to generate predictions.",
            ),
            "PR-AUC": st.column_config.NumberColumn(
                "PR-AUC",
                help="Area under the Precision-Recall curve. Higher is better for imbalanced targets.",
                format="%.4f",
            ),
            "ROC-AUC": st.column_config.NumberColumn(
                "ROC-AUC",
                help="Area under the ROC curve. Higher is better overall separation.",
                format="%.4f",
            ),
            "Precision@Top5%": st.column_config.NumberColumn(
                "Precision@Top5%",
                help="Among the top 5% highest-risk predictions, the fraction that are truly positive. Higher is better.",
                format="%.4f",
            ),
            "Recall@Top5%": st.column_config.NumberColumn(
                "Recall@Top5%",
                help="Of all positives, the fraction captured in the top 5% highest-risk predictions. Higher is better.",
                format="%.4f",
            ),
            "Overall Score": st.column_config.NumberColumn(
                "Overall Score",
                help="Average of PR-AUC, ROC-AUC, Precision@Top5%, and Recall@Top5%. Higher is better.",
                format="%.4f",
            ),
        }

        styled = (
            metrics_view.style.apply(highlight_best, axis=1)
            .format(
                {
                    "PR-AUC": "{:.4f}",
                    "ROC-AUC": "{:.4f}",
                    "Precision@Top5%": "{:.4f}",
                    "Recall@Top5%": "{:.4f}",
                    "Overall Score": "{:.4f}",
                }
            )
        )
        st.dataframe(styled, width="stretch", hide_index=True, column_config=metrics_column_config)

        st.caption("Best model highlighted by Overall Score (average of PR-AUC, ROC-AUC, Precision@Top5%, Recall@Top5%).")
    else:
        st.dataframe(metrics_view, width="stretch", hide_index=True)

    if target_label:
        safe_target = target_label.replace("'", "''")
        use_consensus = isinstance(model_choice, str) and model_choice == "Consensus (2+ models)"
        pred_table = PREDICTIONS_TABLE if use_consensus else PREDICTIONS_BY_MODEL_TABLE
        score_col = "avg_score" if use_consensus else "score"
        high_conf_expr = "consensus_flag" if use_consensus else "flag = 1"
        pred_state_col = "property_state"

        where_parts = [f"target_name = '{safe_target}'"]
        if not use_consensus:
            model_list = model_choice if isinstance(model_choice, list) else [model_choice]
            safe_models = [m.replace("'", "''") for m in model_list]
            if safe_models:
                models_sql = ",".join([f"'{m}'" for m in safe_models])
                where_parts.append(f"model_name IN ({models_sql})")
        if state_col and state_sel:
            states_sql = ",".join([f"'{s}'" for s in state_sel])
            where_parts.append(f"{pred_state_col} IN ({states_sql})")
        where_parts.append(
            f"monthly_reporting_period BETWEEN '{picked[0]}' AND '{picked[1]}'"
        )
        if consensus_only:
            where_parts.append(high_conf_expr)

        where_clause = " AND ".join(where_parts)

        stats_query = f"""
            SELECT
                COUNT(*) AS total_predictions,
                SUM(CASE WHEN {high_conf_expr} THEN 1 ELSE 0 END) AS high_confidence,
                AVG({score_col}) AS avg_score
            FROM {pred_table}
            WHERE {where_clause}
        """
        try:
            stats_df = run_query(stats_query)
        except Exception:
            stats_df = pd.DataFrame()

        section_header(
            "Predictions",
            "Shows risk scores for the selected target and model. High-confidence means the score is in the top percentile.",
        )
        if not stats_df.empty:
            total_pred = int(stats_df.loc[0, "total_predictions"])
            high_conf = int(stats_df.loc[0, "high_confidence"] or 0)
            avg_score_pred = float(stats_df.loc[0, "avg_score"] or 0)

            st.markdown(
                f"""
<div class="kpi-row kpi-row-3">
  <div class="kpi-card kpi-compact" data-tooltip="Number of scored loans shown after your filters.">
    <div class="kpi-title">Predictions Returned</div>
    <div class="kpi-value">{total_pred:,}</div>
  </div>
  <div class="kpi-card kpi-compact" data-tooltip="Top-risk cases based on the chosen threshold or model agreement. Higher = more flagged.">
    <div class="kpi-title">High-Confidence Cases</div>
    <div class="kpi-value">{high_conf:,}</div>
  </div>
  <div class="kpi-card kpi-compact" data-tooltip="Average predicted risk score (0-1). Example: 0.71 = 71% risk on average. Higher = riskier.">
    <div class="kpi-title">Avg Risk Score</div>
    <div class="kpi-value">{avg_score_pred:.2%}</div>
  </div>
</div>
""",
                unsafe_allow_html=True,
            )
        else:
            st.info("Predictions will appear after the modeling pipeline is run.")

        if use_consensus:
            pred_query = f"""
                SELECT
                    loan_sequence_number,
                    monthly_reporting_period,
                    property_state,
                    avg_score,
                    consensus_count,
                    consensus_flag
                FROM {pred_table}
                WHERE {where_clause}
                ORDER BY avg_score DESC
                LIMIT {top_n}
            """
        else:
            pred_query = f"""
                SELECT
                    loan_sequence_number,
                    monthly_reporting_period,
                    property_state,
                    model_name,
                    score,
                    flag
                FROM {pred_table}
                WHERE {where_clause}
                ORDER BY score DESC
                LIMIT {top_n}
            """
        try:
            pred_df = run_query(pred_query)
        except Exception:
            pred_df = pd.DataFrame()

        if not pred_df.empty:
            pred_df["monthly_reporting_period"] = pd.to_datetime(pred_df["monthly_reporting_period"])
            if use_consensus:
                pred_df = pred_df.rename(columns={
                    "loan_sequence_number": "Loan ID",
                    "monthly_reporting_period": "Report Month",
                    "property_state": "State",
                    "avg_score": "Risk Score",
                    "consensus_count": "Model Agreement",
                    "consensus_flag": "High-Confidence",
                })
            else:
                pred_df = pred_df.rename(columns={
                    "loan_sequence_number": "Loan ID",
                    "monthly_reporting_period": "Report Month",
                    "property_state": "State",
                    "model_name": "Model",
                    "score": "Risk Score",
                    "flag": "High-Confidence",
                })

            pred_df["Report Month"] = pd.to_datetime(pred_df["Report Month"]).dt.strftime("%Y-%m-%d")
            st.dataframe(pred_df, width="stretch", hide_index=True)

            # Prediction visuals (after table)
            st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)
            c1, c2, c3 = st.columns(3)

            # Score distribution (sampled)
            dist_query = f"""
                SELECT {score_col} AS score
                FROM {pred_table}
                WHERE {where_clause}
                LIMIT 5000
            """
            dist_df = run_query(dist_query)
            if not dist_df.empty:
                chart_header(
                    c1,
                    "Score Distribution",
                    "Histogram of risk scores for filtered loans. Scores range 0-1; higher means higher predicted risk.",
                )
                fig = px.histogram(
                    dist_df,
                    x="score",
                    nbins=30,
                    labels={"score": "Risk Score"},
                    color_discrete_sequence=[ACCENT_2],
                )
                c1.plotly_chart(style_plotly(fig), width="stretch")

            # Top risk states
            state_query = f"""
                SELECT property_state AS state, AVG({score_col}) AS avg_score
                FROM {pred_table}
                WHERE {where_clause}
                GROUP BY property_state
                ORDER BY avg_score DESC
                LIMIT 10
            """
            state_pred_df = run_query(state_query)
            if not state_pred_df.empty:
                chart_header(
                    c2,
                    "Top-Risk States",
                    "Average risk score by state for the current filters. Taller bars = higher predicted risk.",
                )
                fig = px.bar(
                    state_pred_df,
                    x="state",
                    y="avg_score",
                    labels={"state": "State", "avg_score": "Avg Risk Score"},
                    color_discrete_sequence=[ACCENT_3],
                )
                c2.plotly_chart(style_plotly(fig), width="stretch")

            # Risk over time
            trend_query = f"""
                SELECT monthly_reporting_period, AVG({score_col}) AS avg_score
                FROM {pred_table}
                WHERE {where_clause}
                GROUP BY monthly_reporting_period
                ORDER BY monthly_reporting_period
            """
            trend_pred_df = run_query(trend_query)
            if not trend_pred_df.empty:
                trend_pred_df["monthly_reporting_period"] = pd.to_datetime(trend_pred_df["monthly_reporting_period"])
                chart_header(
                    c3,
                    "Risk Over Time",
                    "Average risk score by month. Rising line indicates increasing predicted risk over time.",
                )
                fig = px.line(
                    trend_pred_df,
                    x="monthly_reporting_period",
                    y="avg_score",
                    labels={"monthly_reporting_period": "Month", "avg_score": "Avg Risk Score"},
                    color_discrete_sequence=[ACCENT_1],
                )
                c3.plotly_chart(style_plotly(fig), width="stretch")
        elif not stats_df.empty:
            st.info("No predictions found for the selected filters.")
else:
    st.info("Predictions will appear after the modeling pipeline is run.")

# Trend
section_header(
    "Trends Over Time",
    "Time series of your selected portfolio metric, average UPB, and interest rate.",
)
if fdf.empty:
    st.warning("No data for the selected filters. Try expanding the date range or states.")
    trend = pd.DataFrame(columns=["monthly_reporting_period", "metric_rate", "avg_upb", "avg_rate"])
else:
    fdf["metric_weighted"] = fdf[metric] * fdf["loan_records"]
    fdf["upb_weighted"] = fdf["avg_upb"] * fdf["loan_records"]
    fdf["rate_weighted"] = fdf["avg_rate"] * fdf["loan_records"]

    trend = (
        fdf.groupby("monthly_reporting_period", as_index=False)
        .agg(
            loan_records=("loan_records", "sum"),
            metric_weighted=("metric_weighted", "sum"),
            upb_weighted=("upb_weighted", "sum"),
            rate_weighted=("rate_weighted", "sum"),
        )
    )
    trend["metric_rate"] = trend["metric_weighted"] / trend["loan_records"]
    trend["avg_upb"] = trend["upb_weighted"] / trend["loan_records"]
    trend["avg_rate"] = trend["rate_weighted"] / trend["loan_records"]
    trend = trend.drop(columns=["metric_weighted", "upb_weighted", "rate_weighted"])

trend_tabs = st.tabs(["Delinquency/Prepay", "Average UPB", "Average Rate"])
with trend_tabs[0]:
    fig = px.line(
        trend,
        x="monthly_reporting_period",
        y="metric_rate",
        labels={"metric_rate": metric_label, "monthly_reporting_period": "Month"},
        color_discrete_sequence=[ACCENT_2],
    )
    st.plotly_chart(style_plotly(fig), width="stretch")

with trend_tabs[1]:
    fig = px.line(
        trend,
        x="monthly_reporting_period",
        y="avg_upb",
        labels={"avg_upb": "Average UPB", "monthly_reporting_period": "Month"},
        color_discrete_sequence=[ACCENT_3],
    )
    st.plotly_chart(style_plotly(fig), width="stretch")

with trend_tabs[2]:
    fig = px.line(
        trend,
        x="monthly_reporting_period",
        y="avg_rate",
        labels={"avg_rate": "Average Rate", "monthly_reporting_period": "Month"},
        color_discrete_sequence=[ACCENT_1],
    )
    st.plotly_chart(style_plotly(fig), width="stretch")

# State comparison
if state is not None and state_col and state_col in state.columns:
    section_header(
        "State Comparison",
        "Compares the selected metric across states (top 20 by rate).",
    )
    state_bar = px.bar(
        state.sort_values("delinq_rate_3p", ascending=False).head(20),
        x=state_col,
        y="delinq_rate_3p",
        labels={"delinq_rate_3p": "3+ Delinquency Rate", state_col: "State"},
        color_discrete_sequence=[ACCENT_3],
    )
    st.plotly_chart(style_plotly(state_bar), width="stretch")

# Upload section
section_header_with_note(
    "Upload New Data",
    "Upload CSV or Parquet to preview new records before scoring in Databricks.",
    "Upload CSV or Parquet to preview for future scoring.",
)
upload = st.file_uploader(
    "Upload file",
    type=["csv", "parquet"],
    label_visibility="collapsed",
)
if upload is not None:
    if upload.name.endswith(".csv"):
        uploaded_df = pd.read_csv(upload)
    else:
        uploaded_df = pd.read_parquet(upload)
    st.caption("Upload received. This is a preview of your data; scoring can be run in Databricks.")
    st.dataframe(uploaded_df.head(200), width="stretch", hide_index=True)

# Yearly summary
section_header(
    "Yearly Summary",
    "Year-level aggregation for context and quick comparison.",
)
st.dataframe(yearly, width="stretch", hide_index=True)

# Data preview
show_raw = st.toggle("Show underlying data (filtered)", value=False)
if show_raw:
    section_header(
        "Underlying Data (Filtered)",
        "Shows the aggregated monthly records after filters are applied.",
    )
    st.caption("This table shows the aggregated monthly records after your filters are applied.")
    st.dataframe(fdf, width="stretch", hide_index=True)
