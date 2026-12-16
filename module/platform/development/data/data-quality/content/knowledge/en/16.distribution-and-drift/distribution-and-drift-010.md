# Selecting Comparison Windows and Controlled Baseline Updates

## Learning Objectives

In the **Distribution and Drift** chapter of the **DATA_QUALITY** module, detecting drift is not merely computing divergence between two datasets. **Which period are we comparing against? Is that period complete and trustworthy? Does it share the same seasonality, sources, metric definition, and cutoff time? When the distribution genuinely changes, when is updating the baseline permitted?** These decisions directly govern the trustworthiness of alerts.

If you always automatically update the baseline using the most recent weeks, a prolonged mapping defect can enter the baseline and gradually become "normal". Conversely, if you freeze an old baseline forever after a legitimate business change, the system may fire persistent alerts and cause operators to ignore real warnings. You need a process for **window selection, eligibility checks, comparison, root-cause verification, approval, versioning, and post-activation monitoring**.

This lesson aligns with **DATA_QUALITY** goals: evaluating data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness** rather than checking format alone. Learners practice **data profiling, rules/metrics, anomaly detection, defective-data handling, pipeline monitoring, and controls with PostgreSQL/Java 17**.

After studying this lesson, you can:

1. Distinguish **reference window**, **current/monitoring window**, **candidate baseline**, and **holdout/shadow window**, along with fixed, rolling, expanding, and seasonal window types.
2. Specify **grain, cohort, event time, timezone, cutoff, population, snapshot, metric version**, and the expected source set before selecting windows.
3. Choose window duration according to **business cycle, effective sample size, detection latency, noise level, and seasonality**, rather than relying on a single default number.
4. Use **Total Variation Distance (TVD)** and **Population Stability Index (PSI)** to compare categorical distributions, understanding how to handle new categories, zero frequencies, and limitations.
5. Explain why **drift is not automatically a data defect**; distinguish legitimate changes from schema/mapping defects, missing sources, and late-arriving data.
6. Build a two-version baseline from an eight-week dataset and measure drift in **PostgreSQL** and **Java 17** with verifiable figures.
7. Design the **freeze → candidate → quality gate → shadow → approval → activation → rollback** lifecycle without losing history.
8. Record **PASS/ALERT/UNKNOWN**, denominators, versions, and evidence for monitoring and decision reproducibility.

> **Key message:** Do not let an anomalous data point become the new normal merely because time has passed. A baseline is **a verified and versioned policy**, not just the average of the last few days.

## 1. Defining Baselines and Comparison Windows

### 1.1. What Is a Baseline?

A **baseline** is an accepted description of an expected distribution or behavior within a **specific data scope**, at a defined **definition version** and effective period. It can be:

- Categorical frequency distributions of **channel**, **payment_method**, **country**, **order_status**.
- Numeric distributions of **order_amount**, **latency**, **item_count**, **age** across fixed bins.
- Quantiles, medians, MAD, rates, or conditional distributions by **weekday, source, region, customer segment**.
- A statistical model trained on eligible windows.

A baseline is **not eternal truth**. It must be linked to **trusted sources**, intended usage, and approval history.

### 1.2. Reference, Monitoring, and Candidate Are Different

| Concept | Role | Example |
|---|---|---|
| **Reference window** | Data range used to construct the standard distribution | Two finalized weeks Oct 05–18 |
| **Monitoring/current window** | Range to evaluate against the active baseline | Week Oct 19–25 |
| **Candidate baseline window** | Proposed range for a new baseline; not yet officially applied | Two weeks Nov 02–15 |
| **Shadow evaluation window** | Parallel testing of the proposed baseline alongside the current baseline | Week following a channel shift |
| **Holdout window** | Independent data not used to build the candidate, used to assess impact | Week Nov 16–22 |
| **Quarantine/invalid window** | Period with verified data defects; never used as reference | Mapping-defect weeks Oct 19 and Oct 26 |

A current window with an ALERT does **not automatically** become the reference for the next period. It becomes a candidate only when appropriate **conditions and evidence** are met.

### 1.3. Drift Encompasses Multiple Concepts

- **Data/distribution drift:** the distribution of input data changes, e.g., percentage of orders across WEB/APP/STORE.
- **Covariate drift:** the distribution of feature X changes; the relationship with the label or system correctness does not necessarily change.
- **Label/prior drift:** the distribution of label Y changes; requires sufficiently mature labels and a stable definition.
- **Concept drift:** the relationship between features and labels changes; looking at the distribution of X alone is **not enough to conclude**.
- **Pipeline-induced drift:** changes in parsers, mappings, deduplication, source coverage, or schema alter the published distribution.
- **Business/seasonal drift:** genuine changes caused by seasonality, campaigns, new sources/channels, or operational policies.

In DATA_QUALITY, a drift alert is a **signal requiring root-cause analysis**, not a default assumption that data quality has degraded. Completeness, validity, accuracy, consistency, uniqueness, and timeliness must be measured by **independent rules**.

## 2. Fixing Scope Before Choosing the Number of Days

A drift measurement is meaningful only when reference and current are **comparable**.

### 2.1. Fixing Grain and Population

Example measuring **share of PAID orders by channel**:

~~~text
Metric:
  PAID_ORDER_CHANNEL_SHARE

Source grain:
  One paid order_id, deduplicated per contract.

Scope:
  One market, one order type, one verified set of
  channels WEB / APP / STORE.

Time axis:
  event_at in Asia/Ho_Chi_Minh.

Comparison unit:
  One ISO week, Monday through end of Sunday.

Counting rule:
  Each order_id contributes exactly 1 channel at the
  finalized snapshot; no row multiplication from JOINs.

Population:
  Only in-scope orders, without definition changes
  between reference and current unless versioned.
~~~

If reference only contains WEB/APP while current adds STORE, **comparison can detect a change in the category set**, but deciding "defect vs legitimate expansion" requires inspecting mapping and the source registry. Never silently drop new categories from the denominator.

### 2.2. Event Time Differs from Ingestion Time

An event occurring late Sunday that arrives next Monday belongs to the **occurrence week** if the metric describes ordering behavior; only use ingestion time if the target is **intake traffic**.

Record:

- **event_at** and timezone used for bucketing;
- **ingested_at/available_at** to know whether data were ready at evaluation time;
- **as_of/evaluated_at** when computing drift;
- **finalized_at** and criteria for FINAL;
- **source_snapshot_id** so the same run can be reproduced.

Do not use a snapshot backfilled weeks later to pretend a detector "knew" those data in the past. That is **future-information leakage via availability time**.

### 2.3. Source Completeness and Metric Versioning

Two weeks with 1,000 order_ids each look sufficiently sampled, but if one week **misses a STORE source** while having more WEB orders, shares can skew due to the system rather than the market. Before comparing, you must:

1. Reconcile **expected source × expected date/partition** from an independent manifest.
2. Check **late arrivals, expected watermark, duplicate order_id, and rejected records**.
3. Check whether **schema, channel assignment rules, PAID status, or join/mapping versions** changed.
4. Ensure **both windows are FINAL, or use a separate provisional mode with a same-progress baseline**.
5. Record scope/source changes in a **metric version or change log**.

**A current window missing sources must return UNKNOWN_INCOMPLETE**, rather than publishing PASS merely because the available shares match the baseline.

## 3. Comparison Window Types and Trade-Offs

### 3.1. Fixed/Frozen Reference

A baseline taken from **a stable, sufficiently populated, approved period**, kept unchanged until a version change occurs.

For example, weeks W1+W2 form reference Bv1; W3, W4, W5, and W6 are all compared against the **same Bv1**.

**Pros:** easy to reproduce, comparable over time, prevents drift from blending into the standard; suitable for quality alerting and auditing.

**Cons:** can become stale after legitimate business changes; requires update governance.

### 3.2. Rolling/Trailing Reference

Each current week is compared against preceding weeks, e.g., **the four most recent FINAL weeks**.

**Pros:** adapts to shifting trends without periodic approvals for every update if policy safety is proven.

**Risks:** a prolonged mapping defect can enter the baseline and gradually blind the detector. If defective weeks W3/W4 automatically enter the W5 reference, the pipeline may falsely flag W5 as "abnormal" even when W5 matches an approved new policy.

Rolling reference is suitable only with **quality gates, quarantine, exclusion rules, minimum trusted history, and versioned snapshots**; "rolling" does not mean "automatically accepting every new point".

### 3.3. Expanding Reference

The baseline accumulates from the initial point up to right before current.

**Pros:** estimation variance may be lower thanks to larger sample size.

**Risks:** overly dependent on old history and slow to react to legitimate changes; if old data had defects, they contaminate the reference for a long time. You must retain the source/role of each cohort and a strategy to exclude incompatible periods.

### 3.4. Seasonal/Stratified Reference

Compare this Monday with prior Mondays, 09:00 with equivalent 09:00s, or promotional seasons with equivalent seasons.

**Pros:** reduces false alerts caused by cyclicality.

**Risks:** splitting into too many strata shrinks sample sizes, creates NULL/zero bins, and increases maintenance overhead. Requires a holiday calendar, segment structure, and dedicated minimum sample rules.

### 3.5. Tumbling, Sliding, Event-Count, and Overlapping Windows

| Type | Example | Watch Out For |
|---|---|---|
| **Tumbling** | Each week Monday–Sunday, non-overlapping | Higher detection latency, but easy to audit |
| **Sliding** | Seven-day window updated daily | Correlated windows; consecutive alerts may reflect the same incident |
| **Event-count based** | Every 10,000 transactions forms a window | Real wall-clock duration varies per window; not directly suitable for SLAs |
| **Fixed historical** | Compared against an approved month | Easily turns stale if the market shifts |
| **Seasonal peers** | Compared against eight same-weekday weeks | Requires enough cycles and homogeneity |

Do not compare an **unfinalized 2-day current window** against a **7-day FINAL reference** without adjusting the sampling mechanism.

### 3.6. Criteria for Choosing Window Length

There is no "use seven days for all data" rule. Balance:

- **Sensitivity/latency:** short windows detect fast with high noise; long windows are stabler but detect slowly.
- **Effective sample size:** count observations and groups, not just days; a rare source may need multiple weeks.
- **Seasonality:** if weekly cycles exist, include multiple matching cycles.
- **Process changes:** the reference must never mix two incompatible metric rules.
- **Autocorrelation:** consecutive transactions or buckets may not be independent; 10,000 events do not automatically equal 10,000 independent observations.
- **Maturity delay:** windows must be mature enough for fair comparison.
- **Cost of false alarms:** thresholds, minimum effect sizes, high-risk business domains.
- **Representativeness:** the reference must match the consumer's reasonable population, not merely whatever is convenient to fetch.

A practical design may use a **tumbling week** as the publication unit alongside a **seasonal hourly dashboard** for fast detection, while assigning separate **metric_id and rule_version** values.

## 4. Measuring Distribution Differences

### 4.1. Total Variation Distance (TVD)

Given two categorical distributions over the same label set \(C\), where \(p_i\) is the baseline proportion of category i and \(q_i\) is the current proportion of category i:

\[
TVD(p,q)=\frac12\sum_{i\in C}|p_i-q_i|
\]

For non-negative probability vectors summing to 1, **0 ≤ TVD ≤ 1**:

- **0:** the two distributions have identical category shares.
- **0.10:** total one-way absolute shift is 10 percentage points.
- **1:** the two distributions share no category carrying probability mass.

TVD **does not measure record counts, source accuracy, or causality**. If current has missing data while the remaining records keep the exact same shares, TVD can still be 0.

Pros: easy to interpret, requires no division by individual category rates, and works when a category is 0 provided you construct the **union label set** and explicitly fill zero probabilities.

### 4.2. Population Stability Index (PSI)

A commonly used PSI definition:

\[
PSI(p,q)=\sum_i (q_i-p_i)\ln\frac{q_i}{p_i}
\]

This is a distribution divergence measure that is **symmetric under swapping p and q** when all proportions are positive, though it still depends on **binning/grouping**, sample size, and zero-handling policy.

When **p_i=0 or q_i=0**, the log formula is undefined in direct form. Never substitute an arbitrary epsilon and compare PSI against a universal threshold across all datasets: you need a **pre-published smoothing rule, new-category flagging, probability-sum preservation, and versioning**.

Some practitioner guides cite PSI marks like 0.1 or 0.2, but these are **not universal standards**. Action thresholds must be tested against source traits, sample size, false alarms, and business consequences.

### 4.3. Other Metrics and Limitations

| Data / Task | Suggested Metric | Watch Out For |
|---|---|---|
| Channel/status categories | TVD, PSI, Jensen–Shannon | Must handle new/unknown categories |
| Numeric continuous | Quantile drift, KS statistic, Wasserstein | Sample size, units, binning, range |
| Delayed labels | Label distribution, precision/recall by cohort | Never use immature labels |
| Hourly/daily series | Seasonal residual, median/MAD, change point | Avoid comparing different hours/weekdays |
| Missing/source coverage | Completeness, freshness, heartbeat | Do not substitute a drift score |
| Schema/category mapping | Validity, consistency, mapping audit | Do not treat schema changes as real demand |

The **KS test** for numeric data can become overly sensitive at large sample sizes, even for tiny business differences. Always report **effect size, confidence/uncertainty, and impact level** alongside p-values.

### 4.4. Reading Drift Category by Category

Overall TVD/PSI must be accompanied by:

- Counts and shares of **each category** in reference/current.
- Change in **percentage points**: \(100(q_i-p_i)\).
- **New, vanished, or UNKNOWN/OTHER** categories.
- Sample size, coverage, rejected records, and late data.
- Mapping versions and the sources contributing to shifts.

Two windows can have the same TVD = 0.20, yet one stems from legitimate APP growth while the other comes from misclassified WEB orders; root causes and actions are completely different.

## 5. Running Example: Eight-Week Order Channel Distribution

### 5.1. Synthetic Dataset and Business Evidence

Assume one market with three channels: **WEB, APP, STORE**. Each complete week in W1–W7 has **1,000 deduplicated PAID orders**. W8 is **not FINAL**, having 600 received orders and only 6/7 daily partitions at evaluation time.

| Week | Week Start | WEB | APP | STORE | Total | Status and Illustrative Evidence |
|---|---|---:|---:|---:|---:|---|
| **W1** | 2026-10-05 | 600 | 300 | 100 | 1,000 | FINAL, reference Bv1 |
| **W2** | 2026-10-12 | 600 | 300 | 100 | 1,000 | FINAL, reference Bv1 |
| **W3** | 2026-10-19 | 400 | 450 | 150 | 1,000 | FINAL, drift; **assumed confirmed mapping defect after investigation** |
| **W4** | 2026-10-26 | 200 | 600 | 200 | 1,000 | FINAL, strong drift; **assumed verified same defect** |
| **W5** | 2026-11-02 | 500 | 400 | 100 | 1,000 | FINAL, share shift **verified valid by owner** |
| **W6** | 2026-11-09 | 500 | 400 | 100 | 1,000 | FINAL, validated candidate window |
| **W7** | 2026-11-16 | 500 | 400 | 100 | 1,000 | FINAL, post-activation check for Bv2 |
| **W8** | 2026-11-23 | 300 | 240 | 60 | 600 | **PROVISIONAL**, only 6/7 expected days present |

**Two distinct assumptions:** (a) W3/W4 figures are *verified as having a mapping defect* after investigation; TVD alone does not prove that. (b) W5/W6 are **valid samples following an approved business change**, not because newer data are automatically good. In real systems, evidence must come from the source ledger, mapping versions, coverage, and owners.

W8 has a 50/40/10 split matching Bv2, but because data are missing and not FINAL, **PASS must not be concluded** from the available shares.

### 5.2. Baseline Bv1

Select **W1 + W2**, two FINAL weeks with the same metric version, no known incidents, approved as reference. Total **2,000** orders:

~~~text
Bv1:
WEB   = 1200 / 2000 = 0.60
APP   =  600 / 2000 = 0.30
STORE =  200 / 2000 = 0.10

Sum of probabilities = 1.00
~~~

Because both weeks have the exact same 1,000 orders, pooling counts and averaging weekly shares yield the same result. If weeks differ sharply in volume, **pooling counts** weights by event volume; **equal-week weighting** is a distinct metric needing its own definition.

### 5.3. Comparing W3 and W4 Against the Same Bv1

W3: \(q=(0.40, 0.45, 0.15)\).

\[
TVD(Bv1,W3)=\frac{|0.40-0.60|+|0.45-0.30|+|0.15-0.10|}{2}
=\frac{0.20+0.15+0.05}{2}=\mathbf{0.20}
\]

W4: \(q=(0.20, 0.60, 0.20)\).

\[
TVD(Bv1,W4)=\frac{0.40+0.30+0.10}{2}=\mathbf{0.40}
\]

If the illustrative policy is **alert when TVD ≥ 0.15** and the window passes the quality gate, both W3 and W4 receive **DRIFT_ALERT**.

Category breakdown:

| Category | Bv1 | W3 | W3 Delta | W4 | W4 Delta |
|---|---:|---:|---:|---:|---:|
| WEB | 60% | 40% | **−20 pp** | 20% | **−40 pp** |
| APP | 30% | 45% | **+15 pp** | 60% | **+30 pp** |
| STORE | 10% | 15% | **+5 pp** | 20% | **+10 pp** |

**pp** stands for percentage points; do not confuse a 20 percentage-point shift with a 20% relative change.

### 5.4. Comparing W5/W6 Against Bv1

W5 and W6 both have \(q=(0.50, 0.40, 0.10)\).

\[
TVD(Bv1,W5)=TVD(Bv1,W6)
=\frac{0.10+0.10+0}{2}=\mathbf{0.10}
\]

With a **0.15** threshold, they receive **PASS_DRIFT** against Bv1 if other gates pass. However, **PASS_DRIFT does not automatically approve changing the baseline**. Proposing Bv2 still requires a business rationale, a representative candidate baseline, review, and confirmation.

### 5.5. New Baseline Bv2 and W7 Holdout

Once W5 and W6 are FINAL, have full sources, are verified to match the new definition, and pass approval:

~~~text
Bv2 from W5 + W6 (2,000 orders):
WEB   = 1000 / 2000 = 0.50
APP   =  800 / 2000 = 0.40
STORE =  200 / 2000 = 0.10
~~~

Baseline Bv2 **takes effect only from week W7 (2026-11-16)**; do not overwrite W3–W6 results already published under Bv1.

W7 has the same 50/40/10 shares:

\[
TVD(Bv2,W7)=\mathbf{0.00}
\]

This is an **illustrative post-activation holdout**. One stable week W7 **does not prove** baseline Bv2 is accurate across all seasons or markets. Production requires multiple cohorts, context groups, and longer observation horizons.

### 5.6. W8 Shares Match Bv2 Yet Must Not Be Evaluated

W8 currently has WEB=300, APP=240, STORE=60, totaling 600, so the observed shares are still **50/40/10**; raw TVD against Bv2 would be 0.

However, at evaluation time, **only 6/7 expected days are present** and **is_final=false**. Policy must return:

~~~text
W8:
raw_tvd_candidate = 0.00
quality_gate      = UNKNOWN_INCOMPLETE
published_verdict = UNKNOWN_INCOMPLETE
approved_for_baseline = NO
~~~

Never turn TVD=0 into PASS when data are incomplete. The missing day could carry very different channel shares.

### 5.7. Summary of Expectations and Effective Dates

| Week | Active Baseline | TVD | Gate | Published Verdict |
|---|---|---:|---|---|
| W1, W2 | Not active yet; building Bv1 | — | FINAL | **REFERENCE_BUILD** |
| W3 | **Bv1** | **0.20** | PASS | **DRIFT_ALERT** |
| W4 | **Bv1** | **0.40** | PASS | **DRIFT_ALERT** |
| W5 | **Bv1** | **0.10** | PASS | **PASS_DRIFT**, also eligible as Bv2 candidate |
| W6 | **Bv1** | **0.10** | PASS | **PASS_DRIFT**, also eligible as Bv2 candidate |
| W7 | **Bv2** | **0.00** | PASS | **PASS_DRIFT** |
| W8 | **Bv2** | **0.00** (provisional) | FAIL maturity/coverage | **UNKNOWN_INCOMPLETE** |

You need **two metric series** to track changes relative to which baseline: drift against Bv1 and drift against Bv2 do not share the same reference. When comparing trends across versions, store **shadow scores** as well and annotate activation points.

## 6. Why Not Let the Baseline Self-Learn Every New Week?

### 6.1. Baseline Poisoning via Defective Windows

If a rolling rule selects W3+W4 **without passing quality gates**, we get:

~~~text
W3: WEB 0.40, APP 0.45, STORE 0.15
W4: WEB 0.20, APP 0.60, STORE 0.20

Corrupted baseline from W3+W4:
WEB   = 0.30
APP   = 0.525
STORE = 0.175
~~~

Comparing valid W5 \(q=(0.50, 0.40, 0.10)\) against the poisoned baseline:

\[
TVD=\frac{|0.50-0.30|+|0.40-0.525|+|0.10-0.175|}{2}
=\frac{0.20+0.125+0.075}{2}=\mathbf{0.20}
\]

With threshold 0.15, W5 triggers an alert against the defective baseline even though W5 is a legitimately assumed business period. Conversely, a lingering defect matching the shares of the newly poisoned baseline may **no longer be detected**.

### 6.2. An Overly Stale Baseline Also Creates Noise

If the metric definition or business mix changes legitimately, keeping a fixed reference forever can generate persistent alerts. The solution is not blindly accepting every new window, but rather:

1. Collect **evidence of legitimate change**.
2. Freeze the old baseline.
3. Build a **candidate baseline** from eligible cohorts.
4. Evaluate the candidate on **holdout/shadow data**.
5. Approve the new version and record **effective_from**.
6. Continue monitoring **independent metrics**, including completeness, accuracy, uniqueness, and freshness.
7. Retain rollback capability if defects emerge after activation.

In this dataset, **two candidate weeks** were chosen for illustrative math; **never assume two weeks suffice in production**. Eligible sets, length, and seasonal representation must be owner-approved based on risk and sample size.

## 7. PostgreSQL Hands-On: Versioned Baselines and Update Controls

The queries below target **PostgreSQL 15+** and use only temporary tables and views to avoid affecting production. They measure **WEB/APP/STORE** category distributions across weeks without using business-label values to decide truth automatically.

### 7.1. Weekly Data Table and Domain Constraints

~~~sql
CREATE TEMP TABLE weekly_channel_counts (
    week_start  date NOT NULL,
    channel     text NOT NULL CHECK (
        channel IN ('WEB', 'APP', 'STORE')
    ),
    paid_orders integer NOT NULL CHECK (paid_orders >= 0),
    PRIMARY KEY (week_start, channel)
);

INSERT INTO weekly_channel_counts
    (week_start, channel, paid_orders)
VALUES
    (DATE '2026-10-05', 'WEB',   600),
    (DATE '2026-10-05', 'APP',   300),
    (DATE '2026-10-05', 'STORE', 100),
    (DATE '2026-10-12', 'WEB',   600),
    (DATE '2026-10-12', 'APP',   300),
    (DATE '2026-10-12', 'STORE', 100),

    (DATE '2026-10-19', 'WEB',   400),
    (DATE '2026-10-19', 'APP',   450),
    (DATE '2026-10-19', 'STORE', 150),
    (DATE '2026-10-26', 'WEB',   200),
    (DATE '2026-10-26', 'APP',   600),
    (DATE '2026-10-26', 'STORE', 200),

    (DATE '2026-11-02', 'WEB',   500),
    (DATE '2026-11-02', 'APP',   400),
    (DATE '2026-11-02', 'STORE', 100),
    (DATE '2026-11-09', 'WEB',   500),
    (DATE '2026-11-09', 'APP',   400),
    (DATE '2026-11-09', 'STORE', 100),

    (DATE '2026-11-16', 'WEB',   500),
    (DATE '2026-11-16', 'APP',   400),
    (DATE '2026-11-16', 'STORE', 100),
    (DATE '2026-11-23', 'WEB',   300),
    (DATE '2026-11-23', 'APP',   240),
    (DATE '2026-11-23', 'STORE',  60);
~~~

Here, **PRIMARY KEY(week_start, channel)** assumes there is already a single aggregate per week and channel. If staging permits multiple revisions, you must identify the **effective version** before aggregating rather than arbitrarily taking MAX/MIN.

When a new channel appears, the CHECK constraint on a standardized table helps catch **NEW_CATEGORY** right at ingestion. Production requires a versioned mapping/taxonomy process; **never silently drop the new channel** from the denominator and never force it into STORE.

### 7.2. Separating Quality Gates from Distribution Numbers

~~~sql
CREATE TEMP TABLE weekly_quality_gate (
    week_start   date PRIMARY KEY,
    expected_days integer NOT NULL CHECK (expected_days > 0),
    observed_days integer NOT NULL CHECK (
        observed_days >= 0 AND observed_days <= expected_days
    ),
    is_final     boolean NOT NULL,
    evidence_state text NOT NULL
);

INSERT INTO weekly_quality_gate
    (week_start, expected_days, observed_days,
     is_final, evidence_state)
VALUES
    (DATE '2026-10-05', 7, 7, true,  'REFERENCE_V1_APPROVED'),
    (DATE '2026-10-12', 7, 7, true,  'REFERENCE_V1_APPROVED'),
    (DATE '2026-10-19', 7, 7, true,  'MAPPING_DEFECT_CONFIRMED'),
    (DATE '2026-10-26', 7, 7, true,  'MAPPING_DEFECT_CONFIRMED'),
    (DATE '2026-11-02', 7, 7, true,  'REFERENCE_V2_APPROVED'),
    (DATE '2026-11-09', 7, 7, true,  'REFERENCE_V2_APPROVED'),
    (DATE '2026-11-16', 7, 7, true,  'MONITOR'),
    (DATE '2026-11-23', 7, 6, false, 'PENDING_RECONCILIATION');
~~~

**Important note:** `observed_days=7` does not by itself mean the data are complete. This demo uses it as an externally verified gate. In real systems you must also measure **expected/observed source partitions, watermarks, record-count reconciliation, mapping validity, and duplicate rates**, because a day containing rows can still be missing a channel or many events.

W3/W4 illustrate a **verified root cause of a different kind**: the data have all 7 days and are FINAL, yet **channel codes were mapped incorrectly**. Therefore, they can still be scored for drift to aid investigation, while **never being allowed as a reference**.

### 7.3. Creating the Baseline Registry and Source Members

~~~sql
CREATE TEMP TABLE baseline_versions (
    baseline_version text PRIMARY KEY,
    effective_from date NOT NULL UNIQUE,
    approved_at timestamptz NOT NULL,
    approved_by text NOT NULL,
    change_reason text NOT NULL
);

INSERT INTO baseline_versions VALUES
(
    'Bv1',
    DATE '2026-10-19',
    TIMESTAMPTZ '2026-10-18 16:00:00+07',
    'data-owner',
    'Stable reference from W1/W2'
),
(
    'Bv2',
    DATE '2026-11-16',
    TIMESTAMPTZ '2026-11-15 16:00:00+07',
    'data-owner',
    'Valid channel-mix change, W5/W6 approved'
);

CREATE TEMP TABLE baseline_members (
    baseline_version text NOT NULL REFERENCES
        baseline_versions(baseline_version),
    week_start date NOT NULL REFERENCES
        weekly_quality_gate(week_start),
    PRIMARY KEY (baseline_version, week_start)
);

INSERT INTO baseline_members VALUES
    ('Bv1', DATE '2026-10-05'),
    ('Bv1', DATE '2026-10-12'),
    ('Bv2', DATE '2026-11-02'),
    ('Bv2', DATE '2026-11-09');
~~~

**Rows in `baseline_members` represent decisions approved by an owner**, not results auto-generated by picking whichever two weeks happen to have the closest proportions.

**Bv1** takes effect from W3 (Oct 19) after W2 closes. **Bv2** takes effect from W7 (Nov 16) after W6 closes, approved Nov 15. Evaluations for W3–W6 must still trace back to **Bv1**.

### 7.4. Verifying No Reference Violates the Gate

~~~sql
SELECT
    m.baseline_version,
    m.week_start,
    q.observed_days,
    q.expected_days,
    q.is_final,
    q.evidence_state
FROM baseline_members AS m
JOIN weekly_quality_gate AS q
  ON q.week_start = m.week_start
WHERE q.is_final IS NOT TRUE
   OR q.observed_days <> q.expected_days
   OR (
       m.baseline_version = 'Bv1'
       AND q.evidence_state <> 'REFERENCE_V1_APPROVED'
   )
   OR (
       m.baseline_version = 'Bv2'
       AND q.evidence_state <> 'REFERENCE_V2_APPROVED'
   );
~~~

Expected **0 rows**. This query only checks the **gates modeled** in the example. In practice you also need baseline approval ID, owner permissions, authoritative source, representativeness, schema/metric version, seasonality checks, sample size, and zero unresolved incidents.

**W3 and W4 must not be auto-selected as references** because they carry confirmed mapping-defect evidence despite having 1,000 orders and seven full days.

### 7.5. Computing Weekly Distribution Shares

~~~sql
CREATE TEMP VIEW weekly_channel_share AS
SELECT
    week_start,
    channel,
    paid_orders,
    sum(paid_orders) OVER (
        PARTITION BY week_start
    ) AS total_orders,
    paid_orders::numeric / nullif(
        sum(paid_orders) OVER (PARTITION BY week_start), 0
    ) AS channel_share
FROM weekly_channel_counts;
~~~

Verify that each week has exactly **three channels** per contract and shares sum to 1:

~~~sql
SELECT
    week_start,
    count(*) AS channel_count,
    sum(paid_orders) AS total_orders,
    round(sum(channel_share), 5) AS sum_share
FROM weekly_channel_share
GROUP BY week_start
ORDER BY week_start;
~~~

Expected for W1–W7: 3 channels per week, `total_orders=1000`, `sum_share=1`; W8 also has three channels but `total_orders=600` and is **not FINAL**. Having all three channel rows **does not replace** source-data gates.

### 7.6. Building the Reference Distribution per Version

~~~sql
CREATE TEMP VIEW baseline_channel_share AS
WITH by_category AS (
    SELECT
        m.baseline_version,
        w.channel,
        sum(w.paid_orders)::numeric AS reference_orders
    FROM baseline_members AS m
    JOIN weekly_channel_counts AS w
      ON w.week_start = m.week_start
    GROUP BY m.baseline_version, w.channel
)
SELECT
    baseline_version,
    channel,
    reference_orders,
    sum(reference_orders) OVER (
        PARTITION BY baseline_version
    ) AS total_reference_orders,
    reference_orders / nullif(
        sum(reference_orders) OVER (
            PARTITION BY baseline_version
        ), 0
    ) AS reference_share
FROM by_category;
~~~

~~~sql
SELECT
    baseline_version,
    channel,
    reference_orders,
    total_reference_orders,
    round(reference_share, 4) AS reference_share
FROM baseline_channel_share
ORDER BY baseline_version, channel;
~~~

Expected:

| Baseline | WEB | APP | STORE | Total |
|---|---:|---:|---:|---:|
| **Bv1** | 0.60 | 0.30 | 0.10 | 2,000 orders |
| **Bv2** | 0.50 | 0.40 | 0.10 | 2,000 orders |

The formula **pools counts** across approved members. In source systems where weekly volumes vary wildly, a large week receives greater weight. If the goal is to give **each week equal weight**, a different metric contract and SQL calculation are required.

### 7.7. Selecting the Baseline by Effective Date Without Looking Ahead

A baseline is active only if **effective_from ≤ current window start date** and **approved_at ≤ start of current window** in the business timezone.

~~~sql
CREATE TEMP VIEW weekly_active_reference AS
SELECT
    q.week_start,
    q.expected_days,
    q.observed_days,
    q.is_final,
    q.evidence_state,
    b.baseline_version
FROM weekly_quality_gate AS q
LEFT JOIN LATERAL (
    SELECT v.baseline_version
    FROM baseline_versions AS v
    WHERE v.effective_from <= q.week_start
      AND v.approved_at <=
          (q.week_start::timestamp AT TIME ZONE
             'Asia/Ho_Chi_Minh')
    ORDER BY v.effective_from DESC
    LIMIT 1
) AS b ON TRUE;
~~~

Expected:

~~~text
W1 -> NULL (not yet active, reference build)
W2 -> NULL (not yet active, reference build)
W3 -> Bv1
W4 -> Bv1
W5 -> Bv1
W6 -> Bv1
W7 -> Bv2
W8 -> Bv2
~~~

**Do not evaluate W3 with Bv2**: Bv2 was approved weeks after W3. Re-scoring history against Bv2 may serve retrospective analysis, but it must be a separate **shadow/research run**, never overwriting published decisions.

### 7.8. Computing TVD, PSI, and Gate Status

In the sample dataset, both baseline and current have the exact same three fixed channels with positive proportions, making the channel JOIN and PSI logarithm valid. **Production systems with new categories or zero frequencies must use category unions and a dedicated PSI zero-bin policy**.

~~~sql
CREATE TEMP VIEW weekly_drift_scores AS
WITH point_differences AS (
    SELECT
        a.week_start,
        a.baseline_version,
        w.channel,
        w.channel_share AS current_share,
        b.reference_share AS baseline_share,
        abs(w.channel_share - b.reference_share)
            AS absolute_difference,
        (w.channel_share - b.reference_share)
            * ln(w.channel_share / b.reference_share)
            AS psi_component
    FROM weekly_active_reference AS a
    JOIN weekly_channel_share AS w
      ON w.week_start = a.week_start
    JOIN baseline_channel_share AS b
      ON b.baseline_version = a.baseline_version
     AND b.channel = w.channel
),
group_scores AS (
    SELECT
        week_start,
        baseline_version,
        count(*) AS compared_categories,
        sum(absolute_difference) / 2.0 AS tvd,
        sum(psi_component) AS psi
    FROM point_differences
    GROUP BY week_start, baseline_version
)
SELECT
    a.week_start,
    a.baseline_version,
    a.expected_days,
    a.observed_days,
    a.is_final,
    a.evidence_state,
    s.compared_categories,
    s.tvd,
    s.psi,
    CASE
        WHEN a.baseline_version IS NULL
            THEN 'REFERENCE_BUILD'
        WHEN a.is_final IS NOT TRUE
          OR a.observed_days < a.expected_days
            THEN 'UNKNOWN_INCOMPLETE'
        WHEN s.tvd IS NULL
          OR s.compared_categories <> 3
            THEN 'UNKNOWN_BASELINE'
        WHEN s.tvd >= 0.15
            THEN 'DRIFT_ALERT'
        ELSE 'PASS_DRIFT'
    END AS drift_verdict
FROM weekly_active_reference AS a
LEFT JOIN group_scores AS s
  ON s.week_start = a.week_start
 AND s.baseline_version = a.baseline_version;
~~~

The numeric score **s.tvd** for W8 can still be computed on received figures, but **drift_verdict must be UNKNOWN_INCOMPLETE** because the quality gate is evaluated **before thresholds**. Never issue a final PASS or ALERT from unfinalized data.

Testing note for production code: the condition **compared_categories <> 3** relies on this example's strict three-channel contract. If the category set changes, bump the metric version and use the **union label set**; never drop a new category via JOIN and end up with a falsely low TVD.

~~~sql
SELECT
    week_start,
    baseline_version,
    observed_days,
    expected_days,
    is_final,
    round(tvd, 4) AS tvd,
    round(psi, 4) AS psi,
    drift_verdict
FROM weekly_drift_scores
ORDER BY week_start;
~~~

TVD and verdict results:

| Week | Baseline | TVD | Verdict |
|---|---|---:|---|
| W1 | NULL | N/A | REFERENCE_BUILD |
| W2 | NULL | N/A | REFERENCE_BUILD |
| W3 | Bv1 | 0.2000 | DRIFT_ALERT |
| W4 | Bv1 | 0.4000 | DRIFT_ALERT |
| W5 | Bv1 | 0.1000 | PASS_DRIFT |
| W6 | Bv1 | 0.1000 | PASS_DRIFT |
| W7 | Bv2 | 0.0000 | PASS_DRIFT |
| W8 | Bv2 | 0.0000 provisional | UNKNOWN_INCOMPLETE |

PSI in the sample dataset, rounded approximately:

~~~text
W3 vs Bv1: PSI ≈ 0.1622
W4 vs Bv1: PSI ≈ 0.7167
W5 vs Bv1: PSI ≈ 0.0470
W6 vs Bv1: PSI ≈ 0.0470
W7 vs Bv2: PSI = 0
W8 vs Bv2: PSI = 0 provisional; NOT eligible for PASS
~~~

PSI is shown to help interpret the magnitude of divergence. **TVD ≥ 0.15** is the threshold of an **illustrative rule**, not a legal or industry-wide statistical standard.

### 7.9. Category-Level Drill-Down to Find Root Causes

~~~sql
SELECT
    a.week_start,
    a.baseline_version,
    w.channel,
    w.paid_orders,
    round(w.channel_share * 100, 2)
        AS current_share_pct,
    round(b.reference_share * 100, 2)
        AS reference_share_pct,
    round(
        (w.channel_share - b.reference_share) * 100,
        2
    ) AS delta_percentage_points
FROM weekly_active_reference AS a
JOIN weekly_channel_share AS w
  ON w.week_start = a.week_start
JOIN baseline_channel_share AS b
  ON b.baseline_version = a.baseline_version
 AND b.channel = w.channel
WHERE a.week_start IN (
    DATE '2026-10-19',
    DATE '2026-10-26',
    DATE '2026-11-16'
)
ORDER BY a.week_start, w.channel;
~~~

This shows W3 WEB −20 percentage points, APP +15; W4 WEB −40, APP +30. These figures assist **mapping and business-event investigation**, without proving causality on their own when evidence is lacking.

### 7.10. Checking Data Consistency and Preventing Baseline Contamination

Independent checks that should run before candidate approval:

~~~sql
-- Find weeks with fewer than 7 days or not yet FINAL.
SELECT
    week_start,
    expected_days,
    observed_days,
    is_final,
    evidence_state
FROM weekly_quality_gate
WHERE observed_days < expected_days
   OR is_final IS NOT TRUE
ORDER BY week_start;
~~~

Expected: W8 only. To find weeks **confirmed to have mapping defects**:

~~~sql
SELECT week_start, evidence_state
FROM weekly_quality_gate
WHERE evidence_state = 'MAPPING_DEFECT_CONFIRMED'
ORDER BY week_start;
~~~

Expected: W3/W4. That is why they **do not belong in `baseline_members`**, even though drift scores are still computed and logged in history.

An organization should not allow one person to both create a candidate and approve it themselves if the contract requires **segregation of duties**. Production should include approval IDs, audit checks, baseline modification permissions, and state auditing.

## 8. Controlled Baseline Update Workflow

### 8.1. Versioning Lifecycle

~~~mermaid
flowchart TD
    A["Baseline active and frozen"] --> B["Monitor current windows"]
    B --> C{"Drift or business change?"}
    C -->|No| B
    C -->|Yes| D["Investigate cause and classify"]
    D --> E{"Data defect, incomplete, or valid change?"}
    E -->|Defect / incomplete| F["Quarantine, fix source, keep old baseline"]
    F --> B
    E -->|Verified valid| G["Propose candidate baseline"]
    G --> H["Quality gates + sufficient sample + seasonal coverage"]
    H --> I{"Passes gates?"}
    I -->|No| F
    I -->|Yes| J["Shadow / backtest / holdout"]
    J --> K["Review and audited approval"]
    K --> L{"Approved?"}
    L -->|No| A
    L -->|Yes| M["Activate new version from effective_from"]
    M --> N["Dual-monitor / canary / rollback plan"]
    N --> B
~~~

Every decision must cite sources of evidence: **metric definition, source snapshot, validator, data owner, approval ID, effective time, rationale, backtest results, and rollback plan**.

### 8.2. Gate 1 — Candidate Window Quality

A window qualifies as a candidate only when:

1. It is **FINAL**, past valid cutoffs, and reconciled against all expected sources.
2. There are no unresolved **confirmed data defect** incidents in that same period.
3. There are no unrecorded schema/mapping/version changes.
4. No duplicates/replays inflate sample counts.
5. It meets minimum sample size and category coverage per contract.
6. A **business rationale** exists when the distribution genuinely shifts.
7. Future information is never used to approve a past baseline.
8. Raw/snapshot data and access rights exist for reproduction.

A week that triggers no alerts is **not automatically high quality**. Conversely, a week with large drift backed by a proven **legitimate change** can be a candidate once it passes gates and receives approval.

### 8.3. Gate 2 — Representativeness and Avoiding Incident Learning

While two uniform weeks of 1,000 orders each make calculations easy to illustrate, production must ask:

- Are **8–12 weeks** needed to cover seasonality? That is a design suggestion, **not a fixed rule for every source**.
- Are holidays, peak days, weekends, and campaigns sufficiently represented?
- Is there a small segment where 1,000 aggregate orders still lack enough samples?
- Are points within the same customer/event correlated?
- Are confidence intervals or **day/cluster bootstraps** needed?
- Are recent cohorts affected by unadjudicated defects?

This lesson uses 2 weeks solely to make versioning clear; **never deploy a production gate merely because the example had 2,000 events**.

### 8.4. Gate 3 — Shadow, Holdout, and Regression Testing

Before activating Bv2:

- Run Bv1 and Bv2 **in parallel** on holdout windows kept separate from the baseline-building set.
- Compare **false alerts, missed defects, coverage, drift severity, and source segments**.
- Replay the W3/W4 defects: would Bv2 inadvertently treat confirmed defects as normal?
- Analyze downstream consumer impact and detect differences between small segments and aggregates.
- Ensure the new reference does not pull data from the holdout and then report accuracy on that same holdout.
- Record the new configuration: binning, threshold, segment scope, window length, and code version.

In the example, W7 matches Bv2 and acts as a **post-activation holdout**. It **must not be included in `baseline_members` of Bv2** prior to evaluation, avoiding scoring on the reference-building set itself.

### 8.5. Gate 4 — Approval, Activation, and Never Rewriting History

At minimum, an approval decision contains:

~~~yaml
baseline_version: Bv2
metric_id: PAID_ORDER_CHANNEL_SHARE
metric_version: v1
effective_from: 2026-11-16
approved_at: 2026-11-15T16:00:00+07:00
reference_windows:
  - 2026-11-02
  - 2026-11-09
reference_sample_size: 2000
approval_evidence: approved-business-change-and-source-reconciliation
threshold_tvd: 0.15
decision_policy: freeze-reference-until-next-approved-version
owner: data-owner
rollback_to: Bv1
~~~

This is an **instructional metadata sample**, not a YAML file authorized for modification in the repository. In production, metadata needs an **approval ID, audit trail, trusted snapshot locations, sources, and execution permissions**.

**Never flip W3/W4 results from DRIFT_ALERT to PASS by overwriting `reference_version`.** If re-running with Bv2 for "what-if" analysis, record **a separate shadow run**, never replacing published runs.

### 8.6. Gate 5 — Rollback and Post-Activation Monitoring

If Bv2 generates too many false alerts, misses defects, or its source sample is later found flawed:

1. Freeze Bv2 while preserving snapshots and activation rationale.
2. Re-evaluate affected cohorts against Bv1 or a newly corrected candidate.
3. If rollback is required, issue a **decision with a new effective time** instead of deleting the Bv2 record.
4. Retain history of runs that used Bv2 and link revisions/corrections.
5. Check consumers that acted on the metric: do alerts need to be re-emitted or revisions published?
6. Distinguish **policy rollback** from **fixing source data**. Changing the reference alone never fixes a mapping bug or missing events.

If rolling back to Bv1 after W7, reviewers must know which week followed which rule via **`evaluation_run_id`**, rather than guessing from "the current baseline".

## 9. Java 17 Hands-On: Reproducing Baselines and Verdicts

The Java 17 program below:

- Loads all eight weeks of the example dataset.
- Validates category counts and non-negative data.
- Builds baselines strictly from **owner-approved weeks** passing quality gates.
- Assigns the active baseline using **current week start and approval timestamp**.
- Computes **TVD/PSI**, while **refusing to emit PASS** if a window is not FINAL or lacks expected days.
- Tests expectations with assertions covering W3–W8 results.

### 9.1. Standalone Java Code

~~~java
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public final class DistributionBaselineInspector {
    enum Channel { WEB, APP, STORE }

    enum Evidence {
        REFERENCE_V1_APPROVED,
        MAPPING_DEFECT_CONFIRMED,
        REFERENCE_V2_APPROVED,
        MONITOR,
        PENDING_RECONCILIATION
    }

    enum Verdict {
        REFERENCE_BUILD,
        PASS_DRIFT,
        DRIFT_ALERT,
        UNKNOWN_INCOMPLETE,
        UNKNOWN_BASELINE
    }

    record Week(
        LocalDate start,
        Map<Channel, Integer> counts,
        int expectedDays,
        int observedDays,
        boolean isFinal,
        Evidence evidence
    ) {
        Week {
            counts = Map.copyOf(counts);
            if (expectedDays < 1 || observedDays < 0
                    || observedDays > expectedDays) {
                throw new IllegalArgumentException("Invalid day coverage");
            }
            for (Channel channel : Channel.values()) {
                Integer value = counts.get(channel);
                if (value == null || value < 0) {
                    throw new IllegalArgumentException(
                        "Missing channel or negative count: " + channel);
                }
            }
            if (counts.size() != Channel.values().length) {
                throw new IllegalArgumentException("Unexpected channel");
            }
        }

        long totalOrders() {
            long total = 0;
            for (Channel channel : Channel.values()) {
                total += counts.get(channel);
            }
            return total;
        }

        boolean complete() {
            return isFinal && observedDays == expectedDays;
        }
    }

    record Policy(
        String version,
        LocalDate effectiveFrom,
        ZonedDateTime approvedAt,
        List<LocalDate> referenceWeeks,
        Evidence requiredEvidence
    ) {
        Policy {
            referenceWeeks = List.copyOf(referenceWeeks);
        }
    }

    record Assessment(
        LocalDate weekStart,
        String baselineVersion,
        Double tvd,
        Double psi,
        Verdict verdict
    ) {}

    static final ZoneId ZONE = ZoneId.of("Asia/Ho_Chi_Minh");
    static final double THRESHOLD_TVD = 0.15;

    static Week week(
            String start, int web, int app, int store,
            int observedDays, boolean isFinal, Evidence evidence) {
        return new Week(
            LocalDate.parse(start),
            Map.of(
                Channel.WEB, web,
                Channel.APP, app,
                Channel.STORE, store
            ),
            7, observedDays, isFinal, evidence);
    }

    static Map<Channel, Double> shares(Week week) {
        long total = week.totalOrders();
        if (total <= 0) {
            throw new IllegalArgumentException("Empty count total");
        }
        Map<Channel, Double> result =
            new EnumMap<>(Channel.class);
        for (Channel channel : Channel.values()) {
            result.put(
                channel,
                week.counts().get(channel) / (double) total);
        }
        return Map.copyOf(result);
    }

    static Map<Channel, Double> buildApprovedBaseline(
            Policy policy,
            Map<LocalDate, Week> byWeek) {
        if (policy.referenceWeeks().isEmpty()) {
            throw new IllegalArgumentException("No reference members");
        }
        if (!policy.approvedAt().isBefore(
                policy.effectiveFrom().atStartOfDay(ZONE))) {
            throw new IllegalArgumentException(
                "Approval is not before effective date");
        }

        Map<Channel, Long> totals =
            new EnumMap<>(Channel.class);
        for (Channel channel : Channel.values()) {
            totals.put(channel, 0L);
        }

        for (LocalDate start : policy.referenceWeeks()) {
            Week week = byWeek.get(start);
            if (week == null || !week.complete()
                    || week.evidence() != policy.requiredEvidence()
                    || !start.isBefore(policy.effectiveFrom())) {
                throw new IllegalArgumentException(
                    "Reference quality gate FAIL: " + start);
            }
            for (Channel channel : Channel.values()) {
                totals.merge(
                    channel,
                    week.counts().get(channel).longValue(),
                    Long::sum);
            }
        }

        long denominator = 0;
        for (long count : totals.values()) {
            denominator += count;
        }
        if (denominator == 0) {
            throw new IllegalArgumentException(
                "Reference total is zero");
        }

        Map<Channel, Double> result =
            new EnumMap<>(Channel.class);
        for (Channel channel : Channel.values()) {
            result.put(channel,
                totals.get(channel) / (double) denominator);
        }
        return Map.copyOf(result);
    }

    static Policy activePolicy(
            LocalDate currentWeek,
            List<Policy> policies) {
        ZonedDateTime start = currentWeek.atStartOfDay(ZONE);
        return policies.stream()
            .filter(p -> !p.effectiveFrom().isAfter(currentWeek))
            .filter(p -> !p.approvedAt().isAfter(start))
            .max(Comparator.comparing(Policy::effectiveFrom))
            .orElse(null);
    }

    static double tvd(
            Map<Channel, Double> p,
            Map<Channel, Double> q) {
        double distance = 0;
        for (Channel c : Channel.values()) {
            distance += Math.abs(p.get(c) - q.get(c));
        }
        return distance / 2.0;
    }

    static double psi(
            Map<Channel, Double> p,
            Map<Channel, Double> q) {
        double result = 0;
        for (Channel c : Channel.values()) {
            double ref = p.get(c), current = q.get(c);
            if (ref <= 0 || current <= 0) {
                // Do not insert epsilon to mask zero bins.
                return Double.NaN;
            }
            result += (current - ref)
                * Math.log(current / ref);
        }
        return result;
    }

    static Assessment assess(
            Week current,
            List<Policy> policies,
            Map<String, Map<Channel, Double>> references) {
        Policy policy = activePolicy(current.start(), policies);
        if (policy == null) {
            return new Assessment(
                current.start(), null, null, null,
                Verdict.REFERENCE_BUILD);
        }

        Map<Channel, Double> reference =
            references.get(policy.version());
        if (reference == null) {
            return new Assessment(
                current.start(), policy.version(), null, null,
                Verdict.UNKNOWN_BASELINE);
        }

        Map<Channel, Double> now = shares(current);
        double distance = tvd(reference, now);
        double psiValue = psi(reference, now);

        if (!current.complete()) {
            return new Assessment(
                current.start(), policy.version(),
                distance, psiValue, Verdict.UNKNOWN_INCOMPLETE);
        }

        Verdict verdict = distance >= THRESHOLD_TVD
            ? Verdict.DRIFT_ALERT
            : Verdict.PASS_DRIFT;

        return new Assessment(
            current.start(), policy.version(),
            distance, psiValue, verdict);
    }

    static void assertNear(double actual, double expected) {
        if (Double.isNaN(actual)
                || Math.abs(actual - expected) > 1e-10) {
            throw new AssertionError(
                "Expected " + expected + " got " + actual);
        }
    }

    static void check(
            Assessment actual, String version,
            double expectedTvd, Verdict verdict) {
        if (!version.equals(actual.baselineVersion())
                || actual.verdict() != verdict
                || actual.tvd() == null) {
            throw new AssertionError(
                "Wrong baseline or verdict: " + actual);
        }
        assertNear(actual.tvd(), expectedTvd);
    }

    static String fmt(Double value) {
        return value == null ? "N/A"
            : String.format(Locale.ROOT, "%.4f", value);
    }

    public static void main(String[] args) {
        List<Week> weeks = List.of(
            week("2026-10-05", 600, 300, 100,
                7, true, Evidence.REFERENCE_V1_APPROVED),
            week("2026-10-12", 600, 300, 100,
                7, true, Evidence.REFERENCE_V1_APPROVED),
            week("2026-10-19", 400, 450, 150,
                7, true, Evidence.MAPPING_DEFECT_CONFIRMED),
            week("2026-10-26", 200, 600, 200,
                7, true, Evidence.MAPPING_DEFECT_CONFIRMED),
            week("2026-11-02", 500, 400, 100,
                7, true, Evidence.REFERENCE_V2_APPROVED),
            week("2026-11-09", 500, 400, 100,
                7, true, Evidence.REFERENCE_V2_APPROVED),
            week("2026-11-16", 500, 400, 100,
                7, true, Evidence.MONITOR),
            week("2026-11-23", 300, 240, 60,
                6, false, Evidence.PENDING_RECONCILIATION)
        );

        Map<LocalDate, Week> byWeek = new HashMap<>();
        for (Week week : weeks) {
            if (byWeek.putIfAbsent(week.start(), week) != null) {
                throw new IllegalArgumentException(
                    "Duplicate week " + week.start());
            }
        }

        List<Policy> policies = List.of(
            new Policy(
                "Bv1",
                LocalDate.parse("2026-10-19"),
                ZonedDateTime.of(2026, 10, 18, 16, 0, 0, 0, ZONE),
                List.of(
                    LocalDate.parse("2026-10-05"),
                    LocalDate.parse("2026-10-12")
                ),
                Evidence.REFERENCE_V1_APPROVED
            ),
            new Policy(
                "Bv2",
                LocalDate.parse("2026-11-16"),
                ZonedDateTime.of(2026, 11, 15, 16, 0, 0, 0, ZONE),
                List.of(
                    LocalDate.parse("2026-11-02"),
                    LocalDate.parse("2026-11-09")
                ),
                Evidence.REFERENCE_V2_APPROVED
            )
        );

        Map<String, Map<Channel, Double>> references =
            new HashMap<>();
        for (Policy policy : policies) {
            Map<Channel, Double> ref =
                buildApprovedBaseline(policy, byWeek);
            references.put(policy.version(), ref);
        }

        assertNear(references.get("Bv1").get(Channel.WEB), .60);
        assertNear(references.get("Bv1").get(Channel.APP), .30);
        assertNear(references.get("Bv1").get(Channel.STORE), .10);
        assertNear(references.get("Bv2").get(Channel.WEB), .50);
        assertNear(references.get("Bv2").get(Channel.APP), .40);
        assertNear(references.get("Bv2").get(Channel.STORE), .10);

        Map<LocalDate, Assessment> results = new HashMap<>();
        Map<Verdict, Integer> counts =
            new EnumMap<>(Verdict.class);
        for (Verdict v : Verdict.values()) counts.put(v, 0);

        for (Week week : weeks) {
            Assessment a = assess(
                week, policies, references);
            results.put(week.start(), a);
            counts.merge(a.verdict(), 1, Integer::sum);
            System.out.printf(
                Locale.ROOT,
                "%s ref=%s TVD=%s PSI=%s status=%s%n",
                a.weekStart(),
                a.baselineVersion(),
                fmt(a.tvd()),
                fmt(a.psi()),
                a.verdict());
        }

        check(
            results.get(LocalDate.parse("2026-10-19")),
            "Bv1", .20, Verdict.DRIFT_ALERT);
        check(
            results.get(LocalDate.parse("2026-10-26")),
            "Bv1", .40, Verdict.DRIFT_ALERT);
        check(
            results.get(LocalDate.parse("2026-11-02")),
            "Bv1", .10, Verdict.PASS_DRIFT);
        check(
            results.get(LocalDate.parse("2026-11-09")),
            "Bv1", .10, Verdict.PASS_DRIFT);
        check(
            results.get(LocalDate.parse("2026-11-16")),
            "Bv2", .00, Verdict.PASS_DRIFT);
        check(
            results.get(LocalDate.parse("2026-11-23")),
            "Bv2", .00, Verdict.UNKNOWN_INCOMPLETE);

        if (counts.get(Verdict.REFERENCE_BUILD) != 2
                || counts.get(Verdict.DRIFT_ALERT) != 2
                || counts.get(Verdict.PASS_DRIFT) != 3
                || counts.get(Verdict.UNKNOWN_INCOMPLETE) != 1
                || counts.get(Verdict.UNKNOWN_BASELINE) != 0) {
            throw new AssertionError("Wrong verdict counts");
        }

        System.out.println(
            "REFERENCE_BUILD=2, DRIFT_ALERT=2, "
            + "PASS_DRIFT=3, UNKNOWN_INCOMPLETE=1");
    }
}
~~~

The program prints eight weekly lines with TVD, PSI, and final labels. Key lines:

~~~text
2026-10-19 ref=Bv1 TVD=0.2000 ... status=DRIFT_ALERT
2026-10-26 ref=Bv1 TVD=0.4000 ... status=DRIFT_ALERT
2026-11-02 ref=Bv1 TVD=0.1000 ... status=PASS_DRIFT
2026-11-09 ref=Bv1 TVD=0.1000 ... status=PASS_DRIFT
2026-11-16 ref=Bv2 TVD=0.0000 ... status=PASS_DRIFT
2026-11-23 ref=Bv2 TVD=0.0000 ... status=UNKNOWN_INCOMPLETE
REFERENCE_BUILD=2, DRIFT_ALERT=2, PASS_DRIFT=3, UNKNOWN_INCOMPLETE=1
~~~

### 9.2. Limitations of the Demo Code

1. **Assumed gold evidence:** mapping-defect labels and business approvals are supplied from a verification source outside the algorithm. Approvals must never be generated from TVD itself and then treated as ground-truth proof.
2. **Closed channel set:** the program requires exactly WEB/APP/STORE. Production requires rules to detect **new categories** without silently folding them into existing ones.
3. **PSI zero bin:** if a category loses all observations, the example returns **Double.NaN**; production needs a dedicated handling policy rather than emitting a fake valid PSI.
4. **Sample size:** two reference weeks are illustrative only. Production requires broader seasonal coverage and representative sources proportional to impact.
5. **Evidence immutability:** the `Week` record uses `Map.copyOf` to protect counts at runtime, yet storage still needs source snapshots and audit trails.
6. **Time semantics:** `approvedAt` is timezone-aware and must precede baseline activation. In as-of replay, you also need **source data availability** to guarantee future corrections are never leaked.
7. **No automatic rollback:** the code computes metrics without replacing baselines unless explicit approval and audit exist.
8. **Rounding:** assertions use tolerances on `double`; printed output rounds to four decimals—never use formatted rounded strings in decision conditions.
9. **Drift vs accuracy:** even when W7 receives `PASS_DRIFT`, uniqueness/accuracy and source counts still need checks; TVD=0 does not prove data are error-free.
10. **Run isolation:** production must store each result separately by **`evaluation_run_id + baseline_version + metric_version`**.

## 10. Monitoring, Interpretation, and Handling Distribution Anomalies

### 10.1. On a DRIFT_ALERT, Do Not Immediately Patch the Data

A distribution alert should trigger a **structured investigation**:

| Symptom | Possible Cause | Priority Evidence |
|---|---|---|
| WEB down, APP up | Faulty WEB → APP mapping, or genuine customer channel shift | Order ledger, source channel codes, mapping version, campaigns |
| STORE disappears | Dropped collector/partition, scheduled store closures, or taxonomy change | Manifest, heartbeat, store schedules, ingest logs |
| Current sample size drops sharply | Late data, missing source, faulty filter | Expected source × date, watermark, rejection counts |
| Distribution shifts abruptly after deploy | New schema/ETL transform | Commit version, data contract, before/after sample |
| Small TVD but huge revenue skew | Channel mix intact, monetary values broken | Accuracy/amount distribution, reconciliation |
| One segment drifts strongly while total stays steady | Subgroups offsetting each other | Segment drill-down, cohort size, Simpson-like masking |
| Many ALERTs after switching baseline | Unrepresentative candidate, seasonal effect, or overly tight threshold | Shadow results, baseline member audit, seasonality |
| Drift vanishes after rolling refresh | Baseline was poisoned with defective data | Source quality gates and reference membership history |

**Do not automatically treat every DRIFT_ALERT as FAIL_DATA_DEFECT.** Remediate source data only with verified evidence, and always preserve original records for recovery.

### 10.2. Store Specific Reasons Instead of a Generic Label

A run can emit multiple independent verdicts:

~~~text
QUALITY_GATE:
  PASS / FAIL / UNKNOWN_INCOMPLETE

DISTRIBUTION_CHECK:
  PASS_DRIFT / DRIFT_ALERT / UNKNOWN_BASELINE

ROOT_CAUSE:
  CONFIRMED_MAPPING_DEFECT
  CONFIRMED_SOURCE_MISSING
  APPROVED_BUSINESS_CHANGE
  BENIGN_SEASONALITY
  UNKNOWN_REVIEW

BASELINE_MEMBERSHIP:
  APPROVED / REJECTED / PENDING

PUBLICATION:
  PROVISIONAL / FINAL / REVISED
~~~

For example, **W3** can have `QUALITY_GATE=PASS` for source completeness, `DISTRIBUTION_CHECK=DRIFT_ALERT`, and `ROOT_CAUSE=CONFIRMED_MAPPING_DEFECT`. **W8** can have numeric TVD equal to 0, yet `QUALITY_GATE=UNKNOWN_INCOMPLETE`, so `PASS_DRIFT` cannot be published.

### 10.3. Operational Metrics to Publish

| Metric | Numerator/Denominator or Unit | Purpose |
|---|---|---|
| **REFERENCE_ELIGIBILITY_RATE** | Candidate windows passing gates / proposed windows | Monitor quality of reference-building data |
| **WINDOW_COVERAGE** | Reconciled days/partitions / expected per manifest | Prevent missing data from causing false PASS |
| **FINALIZATION_DELAY** | Time from window end to FINAL | Track timeliness |
| **CURRENT_DISTRIBUTION_TVD** | \(\frac12\sum|q_i-p_i|\) | Distribution divergence per baseline version |
| **PSI** | Chosen formula with binning/smoothing version | Complementary metric |
| **DRIFT_ALERT_RATE** | Scored windows exceeding threshold / eligible windows | Alert rate; not automatically a defect rate |
| **UNKNOWN_WINDOW_RATE** | Windows lacking sources or baseline / expected windows | Surface weak coverage |
| **NEW_CATEGORY_RATE** | Events with new/unknown codes / in-scope events | Control mapping/schema drift |
| **BASELINE_AGE** | Time since last reference period or activation | Assess baseline staleness |
| **BASELINE_UPDATE_RATE** | Approved activations per period | Detect overly frequent updates |
| **REVIEW_BACKLOG** | Alerts without an owner or final verdict | Manage investigation SLA |
| **ALERT_PRECISION/RECALL** | TP/(TP+FP), TP/(TP+FN) on verified labels | Evaluate detection effectiveness |
| **BASELINE_ROLLBACK_COUNT** | Audited policy rollbacks | Monitor update risk |

**Do not prettify drift rates by excluding UNKNOWN windows** from dashboards. You may compute rates over the scored subset, provided **expected_count, scored_count, and unknown_count** are always published separately.

### 10.4. Versioned Measurement Contract

An illustrative configuration:

~~~yaml
metric_id: PAID_ORDER_CHANNEL_SHARE
metric_version: v1
grain: business_week_and_channel
event_time_zone: Asia/Ho_Chi_Minh
category_domain: [WEB, APP, STORE]
window_policy:
  monitoring: non_overlapping_7_calendar_days
  reference: approved_fixed_cohorts
  use_only_final: true
reference_policy:
  minimum_complete_windows: 2
  same_metric_version_required: true
  exclude_confirmed_defects: true
  require_owner_approval: true
drift:
  distance: total_variation_distance
  alert_threshold: 0.15
  category_policy: fail_on_unmapped_category
  zero_denominator: UNKNOWN
publication:
  incomplete_window: UNKNOWN_INCOMPLETE
  no_active_baseline: REFERENCE_BUILD
  keep_prior_runs: true
~~~

This example is for the **sample dataset**, not a universal production contract. In practice, calibrate minimum windows and sample sizes, seasonality, risk, source mix, SLAs, and approval criteria.

### 10.5. Why Sample Size and Uncertainty Matter

Two distributions with the same TVD carry different confidence depending on whether one current window has **n=50** and another has **n=100,000**. Random share fluctuations can be large in small samples.

- Set a **minimum sample size** before scoring.
- For rare groups, enforce **minimum per-category counts** or warn with `UNKNOWN_LOW_SUPPORT`.
- If transactions autocorrelate by day or customer, do not treat every transaction as an independent sample.
- Use **day/cluster bootstraps** or confidence intervals matched to the sampling design.
- When testing many categories/segments daily, manage **multiple testing** and alert grouping.
- Combine **effect-size thresholds** with business impact to avoid firing on tiny differences with tiny p-values.

**TVD=0.20** only means the share distributions differ by 20 percentage points under an aggregate measure; it does not mean 20% of records are likely defective.

### 10.6. Distribution Metrics Do Not Replace Other DQ Dimensions

A pipeline can match the baseline WEB/APP/STORE shares accurately while still:

- Dropping 40% of `order_id`s across all channels in the same proportion (**completeness fail**).
- Double-counting 20% across every channel in the same proportion (**uniqueness fail**).
- Including CANCELLED orders in the PAID cohort without altering channel shares (**validity/accuracy fail**).
- Having wrong monetary unit totals while channels remain unchanged (**accuracy fail**).
- Recording event time in UTC in one source and Vietnam time in another (**consistency fail**).
- Arriving two days past SLA while shares stay steady (**timeliness fail**).

Thus, a quality gate cannot merely ask **whether TVD is small**. It must independently reconcile input data and business definitions.

## 11. Updating Across History, Replay, and Rollback

### 11.1. Every Result Needs Full Metadata

Persist at minimum:

~~~text
evaluation_run_id
metric_id / metric_version / grain / scope
monitoring_window_start / monitoring_window_end
timezone / source_snapshot_id / as_of / finalized_at
expected_source_days / observed_source_days
baseline_version / baseline_effective_from
reference_member_window_ids
baseline_approved_at / approval_id / owner
category_counts_current / category_counts_reference
category_shares / TVD / PSI / threshold_version
quality_gate_verdict / drift_verdict / root_cause
published_at / publication_state
revision / supersedes_evaluation_run_id
~~~

If each run only stores a bare TVD number without `baseline_version`, it becomes impossible to tell whether a drop from 0.20 to 0.00 reflects genuine data improvement or a **reference replacement**.

### 11.2. Replay Must Preserve Exact As-Of State

When re-simulating history, an old data point might have been backfilled or corrected after that date. Choose between:

- **Operational as-of replay:** use only data and baselines **actually available** at that moment; useful for assessing what the detector knew back then.
- **Restated analysis:** use corrected data to understand post-investigation state; must be recorded as a **REVISED/RESTATED** run without silently replacing historical output.

The same week W3 can have:
- Original run: Bv1 and uninvestigated data → DRIFT_ALERT.
- Restated run: W3 data after fixing mapping, under the same or explicitly published policy → outcome may differ.

Never apply **Bv2**, approved on Nov 15, as though it had been active since Oct 19 in an original operational report.

### 11.3. Rollback Is a Policy Change, Not Erasing History

If a new baseline is flawed:

1. Freeze the current policy and analyze the blast radius.
2. Restore using an **approved rollback decision with an effective time**, without overwriting Bv2.
3. Send notices/revisions to impacted consumers.
4. Reconcile raw/snapshots and `baseline_members` to trace where the defective reference originated.
5. Keep both **pre-rollback and post-rollback** results alongside approvers.
6. If source data were defective, **fix the source and perform an idempotent replay**; switching baselines alone never repairs data.

### 11.4. Separating Baseline State from Metric State

In operations, maintain two monitoring views or tables:

- **Data quality:** completeness, validity, accuracy, consistency, uniqueness, timeliness, source freshness, and verified incidents.
- **Reference policy:** baseline age, active version, candidate eligibility, approval history, shadow metrics, drift alert rate, and rollbacks.

A drop in alert count after updating a baseline **does not suffice** to prove data quality improved, because the yardstick itself changed.

## 12. Practice Exercises

### Exercise 1 — Selecting Reference/Current Windows

You are monitoring PAID order counts by channel for weeks W1–W8. W1/W2 are FINAL, W3/W4 have confirmed mapping defects, W5/W6 are an approved new business phase, and W8 is missing a day and not FINAL. Identify which weeks are suitable to build Bv1, which to build Bv2, and which cannot yet serve as baselines.

### Exercise 2 — Computing TVD

Given baseline Bv1 with WEB=0.60, APP=0.30, STORE=0.10, and current W3 with 0.40/0.45/0.15, compute TVD. With threshold 0.15 and a passing quality gate, what is the verdict?

### Exercise 3 — Deeper Drift

W4 has 0.20/0.60/0.20. Compute TVD against Bv1 and the percentage-point change per channel. Why can TVD alone not confirm a mapping defect?

### Exercise 4 — Updating the Baseline

With W5 and W6 each having 500 WEB, 400 APP, and 100 STORE, compute Bv2 by pooling counts. Compare W7 with the same distribution. Why must W7 not belong to Bv2's member list if you want to evaluate it as a holdout?

### Exercise 5 — Poisoned Baseline

Suppose a rolling rule automatically picks defective W3/W4 as the reference. Compute the new baseline shares and the TVD of W5 against it. What is the lesson regarding **automatic baseline updates**?

### Exercise 6 — Zero TVD Yet Not PASS

W8 has 600 orders so far, with shares 50/40/10 matching Bv2, but only 6/7 days and `is_final=false`. Determine the verdict and list the metadata that still require reconciliation.

### Exercise 7 — Choosing Window Duration

An API receives millions of requests per hour; a rare regional segment has only 20 transactions per week. Should both use a 1-hour current window and a 7-day baseline? Name at least four criteria to weigh.

### Exercise 8 — Fixed vs Seasonal Reference

A store gets 100 orders/day on weekdays and 30 orders/day on weekends. Choose between last month's reference or same day-of-week peers? Describe how to avoid false Sunday alerts and avoid using future data.

### Exercise 9 — When a New Category Appears

Current adds a MARKETPLACE channel alongside WEB/APP/STORE. If SQL performs an INNER JOIN on the existing three categories and computes TVD only across those three, what goes wrong? Propose a handling policy and versioning approach.

### Exercise 10 — Reading PSI Figures

With Bv1=(0.6, 0.3, 0.1) and W5=(0.5, 0.4, 0.1), write out the PSI formula. What should you do if a category has reference share=0 while current share>0?

### Exercise 11 — Comparing Across Version Cutovers

October's report shows TVD 0.20, while late November's shows TVD 0. Can you conclude the data "improved by 20%"? Which fields from run history do you need to know?

### Exercise 12 — Incident and Rollback

Bv2 was activated starting W7; later it is discovered that one of the member weeks W5/W6 had corrupted source data. Propose the sequence for freeze, impact assessment, rollback, source fix, backfill, and revision publication.

### Exercise 13 — Proving PSI Is Insufficient

A source drops 40% of all `order_id`s evenly across channels; channel shares stay 60/30/10 like the baseline. What can TVD and PSI equal? Which DQ rules must catch the incident?

### Exercise 14 — Approval Contract Schema

Design minimal schemas for **baseline_versions**, **baseline_members**, and **evaluation_runs**: keys, effective dates, approval ID, reference member lineage, metric version, snapshot, and publication status.

### Exercise 15 — P/F/UNKNOWN and the Denominator

There are 20 expected weekly windows; 3 are not FINAL, 2 lack a baseline, 2 are tagged DRIFT_ALERT, and 13 PASS_DRIFT. Compute scored coverage and drift alert rate on the scored set; why can you not drop the five UNKNOWNs and report 100% controlled data?

### Answers and Guidance

1. **Bv1 from W1/W2**; **Bv2 candidate from W5/W6 after verification/approval**; confirmed-defect W3/W4 and unfinalized W8 are **ineligible as references**.
2. TVD=(0.20+0.15+0.05)/2=**0.20**, hence DRIFT_ALERT if all gates pass.
3. TVD=(0.40+0.30+0.10)/2=**0.40**. WEB −40 pp, APP +30 pp, STORE +10 pp. Source/mapping reconciliation is required before concluding the cause.
4. Bv2=(**0.50, 0.40, 0.10**), TVD(W7,Bv2)=**0**. Using W7 as both reference and holdout causes **evaluation leakage**.
5. Rolling baseline W3+W4=(**0.30, 0.525, 0.175**), TVD(W5)=**0.20**; a bad reference distorts measurement. Requires gates/freeze/approval.
6. **UNKNOWN_INCOMPLETE** despite raw TVD=0; inspect `expected_days`, `observed_days`, source manifest, cutoff, watermark, late data, and `is_final`.
7. **No**. Weigh event volume, effective sample size, seasonality, required detection latency, random variance, source lag, rare sources, and cost of false alerts.
8. Prefer **seasonal peers** such as past Sundays with enough FINAL weeks; for operational backtesting, use only data **already available before evaluation time**.
9. The JOIN can **drop the new channel from numerator and denominator**, producing a falsely low TVD. Must emit **NEW_CATEGORY**, compute over the union label set or create a **metric version + mapping approval**, never silently omit.
10. \(PSI=(-0.1)\ln(0.5/0.6)+(0.1)\ln(0.4/0.3)+0\approx\mathbf{0.0470}\). Zero bins require dedicated handling: UNKNOWN/NEW_CATEGORY or approved versioned smoothing; never compute `log(0)` blindly.
11. **No**. W7's TVD=0 is measured against **Bv2**, whereas W3/W4 compared against **Bv1**. Need `baseline_version`, `metric_version`, scope, population, maturity, snapshot, and approval history.
12. Freeze Bv2, investigate the defective member, assess W7+ runs, approve a **timestamped rollback**, repair raw/source, build a clean candidate, replay with revisions, and notify consumers.
13. If the remaining data keep exact proportions, **TVD=0, PSI=0**, despite severe data loss. Check **completeness, expected source/count, freshness, uniqueness, and reconciliation**.
14. `baseline_versions` stores **version, effective_from, approved_at/by, change_reason, metric_version**; members store **baseline_version + source_window_id/snapshot**; runs store **window, as_of, baseline_version, TVD, gate verdict, revision, supersedes_run_id**.
15. Scored=**15/20 = 75% coverage**. Drift alert rate=**2/15≈13.33%** on scored windows. The five unevaluated windows must retain **UNKNOWN/REFERENCE_BUILD** status, never treated as PASS.

## 13. Pre-Production Checklist for New Baselines

- [ ] Defined **consumer, metric/grain, categories, scope, event time, and timezone**.
- [ ] Have **expected registry/calendar**, source snapshots, cutoffs, and watermarks.
- [ ] Separated **reference, current, candidate, shadow, and holdout**.
- [ ] Selected **fixed/rolling/expanding/seasonal** based on data and risk, not a single default.
- [ ] Set **minimum windows, sample size, effective sample size, and category support**.
- [ ] Verified **FINAL/PROVISIONAL, completeness, validity, uniqueness, and mapping consistency** before scoring.
- [ ] Published **TVD/PSI alongside category counts/shares and percentage-point shifts**.
- [ ] Avoided silently dropping **new categories, missing categories, or zero bins** when computing metrics.
- [ ] Refrained from treating high drift as verified data error, or low drift as full correctness.
- [ ] Gathered evidence for **business change vs mapping defect**, reviewer sign-off, and root-cause verdict.
- [ ] Excluded confirmed incidents from **candidate references** unless governed by explicit remediation/approval policy.
- [ ] Executed **shadow, holdout, per-segment regression, and false-alert monitoring**.
- [ ] Approved **baseline_version, effective_from, approval ID, and reference membership**.
- [ ] Avoided overwriting historical runs during baseline switches or corrections.
- [ ] Included **P/F/UNKNOWN, expected/scored/unknown counts, denominators, and snapshot lineage**.
- [ ] Implemented **alert routing, rollback, idempotent replay, and auditing**.
- [ ] Measured **completeness, accuracy, consistency, uniqueness, and timeliness** independently of drift.
- [ ] Scheduled **baseline age** checks without auto-refreshing past bypassed quality gates.

**Conclusion:** Selecting comparison windows determines whether a distributional shift appears as a **meaningful signal** or as noise from seasonality, missing sources, and wrong time semantics. Baselines must be built from windows that are **high-quality, contract-aligned, and representative**, then **frozen, tested, and updated solely through approved versions**. By combining TVD/PSI, source controls, effective-time boundaries, shadow evaluation, and rollback capability, the **DATA_QUALITY** team can track drift promptly without letting defective data silently become the "new normal".
