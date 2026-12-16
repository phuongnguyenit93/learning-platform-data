# Impact Assessment and Historical Threshold Calibration

## Learning Objectives

In the **Operations and Improvement** chapter of the **DATA_QUALITY** service, a rule such as "alert when the late record rate exceeds 1%" may look simple, yet adjusting the threshold from 1% to 2% can both **reduce false alerts** and **miss real incidents**. Whenever data shifts in customer mix, source, measurement window, or finality, the exact same rate can carry a completely different meaning. Tuning thresholds by intuition or picking whichever cutoff turns a dashboard green is not data quality improvement.

This lesson walks through the workflow for **impact assessment and historical threshold calibration**: defining the measurement contract, freezing evidence, splitting training and validation chronologically, comparing **precision, recall, false positives/false negatives, and business cost**, and deploying under controlled guardrails. `DATA_QUALITY` evaluates data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; the central example measures the **confirmed late event rate**, paired with guardrails for missing data, unverified states, and critical failures.

After this lesson, learners will be able to:

1. Distinguish **alert thresholds, quality thresholds, SLOs/SLAs, data validity rules, safety bounds, and publication release gates**.
2. Define **numerator, denominator, eligible population, grain, timezone, cutoff, source/reference/rule versions, and label freeze timestamps**.
3. Use historical data under a **consistent metric contract**, checking missing/duplicate events, uncertain labels, and non-`FINAL` periods.
4. Compute median, MAD, quantiles, exceedance rates, and per-cohort distributions without mistaking statistics for ground truth.
5. Split time-series history into **TRAIN / VALIDATION / LIVE**, preventing look-ahead leakage.
6. Construct **TP/FP/FN/TN confusion matrices**, precision/recall, alert volume, and cost-based scores.
7. Analyze the fixture of **12 TRAIN days, 8 VALIDATION days, and 1 non-FINAL LIVE day**, each expecting 1,000 events.
8. Select candidate **>2%** on `TRAIN`, compare against the old **>1%** threshold, and preserve the **critical-event guardrail**.
9. Practice PostgreSQL and Java 17 for profiling, comparing candidate thresholds, golden tests, and mutation checks.
10. Recognize **segment-mix shift, seasonality, baseline contamination, delayed labels, small sample sizes, and concept drift**.
11. Prepare **shadow/canary rollouts, change bounds, monitoring, approvals, rollback, and audit trails**.
12. Explain why **fewer alerts do not mean better data** and why backtesting alone cannot prove causal impact.

> **Principle:** Threshold calibration **changes how data quality is detected and acted upon**, rather than fixing source data quality itself. Every change requires an objective, historical evidence under the same contract, error costs, guardrails, out-of-sample verification, and rollback capability to the prior version.

## 1. Identify Which Threshold Is Being Changed

### 1.1. Alert Thresholds Differ from Validity Rules

| Type | Example | Calibrate via History? | Risk |
|---|---|---|---|
| **Rule validity** | Non-negative amount; non-NULL `order_id` | Not merely because errors occur frequently; changes require business approval/versioning | Legalizing bad values |
| **Operational alert threshold** | Alert when daily late rate exceeds 2% | Yes, using evidence, cost, SLO, and guardrails | Missed incidents if set too high |
| **SLO/policy threshold** | At least 99% processed on time | Only changed via governance/consumer agreement | Quietly lowering commitments |
| **Safety bound** | One confirmed critical violation → escalation | Never fold into aggregate threshold if mandatory standalone | Critical incident masked by averages |
| **Statistical anomaly threshold** | Robust z-score exceeds limit | Yes, after checking segments/seasonality | Drift or small sample noise |
| **Publication release gate** | Source `FINAL`, complete expected IDs, zero unknown blockers | Never waive simply because alerts dropped | Releasing unverified data |

A data quality rule can **FAIL on specific records** even while the operational alert stays silent because the aggregate rate did not cross the threshold. Alert `OFF` never turns `FAIL` records into `PASS`.

### 1.2. Late-Ingestion Measurement Contract

~~~text
data_product                  daily_ingestion_quality
logical_event_grain           one stable event_id
evaluation_grain              one UTC event day
source_snapshot               SRC-HIST-v1
rule_version                  TIMELINESS-5MIN-v1
event_at                      UTC event timestamp
received_at                   UTC ingestion timestamp
late                          received_at - event_at > 300 seconds
eligible_population           due logical events per independent manifest
expected_events_per_day       1000
unknown_evidence              events not yet evaluated as late/not-late
final_rate_numerator          confirmed late events
final_rate_denominator        expected eligible logical events
final_rate_allowed_only_if    source FINAL, ID coverage complete, unknown=0
alert_criterion               final late rate > configured threshold
critical_guardrail            independently verified critical_fail_count > 0
decision                      ALERT / NO_ALERT / HOLD_UNVERIFIED
~~~

The strict **`>`** sign is intentional: a day at exactly **2.00%** does not trigger **>2%**. If policy requires **`>=`**, it must be versioned, re-scored across the alert set, and never treated as preserving old evaluation outputs.

### 1.3. The Denominator Must Not Shrink to Arrived Events

Suppose 100 events are expected yet only 80 arrive, with 1 late: `1/80 = 1.25%` differs from `1/100 = 1%`. **Neither is a trustworthy final incident rate** while 20 expected IDs remain unverified. Reconcile the expected-ID manifest against the actual ID set rather than substituting `COUNT(observed)` for the denominator.

If 200 out of 1,000 events are **`UNKNOWN`** due to timeouts or access errors, `late_confirmed/1,000` is merely a **diagnostic lower bound**, not the final rate. With `UNKNOWN > 0`, return **`HOLD`/`UNKNOWN`** or report explicit interval bounds rather than assuming `NO_ALERT`.

### 1.4. Identical Contract Before and After Tuning

Lock every component: **source/tenant/channel**, identity and dedup rules, eligible/N/A logic, time window and timezone, late cutoff, watermark, reference snapshot, rule version, numerator/denominator, reviewed incident labels, and label freeze timestamp. Never compare an old threshold measuring *late/received* against a new threshold measuring *late/eligible* as if both meant the same metric.

## 2. Calibration Objective: Reduce Errors Without Lowering Standards

### 2.1. Confusion Matrix

Each day with sufficient evidence receives an **incident label** via independent incident review decoupled from the late rate.

| Prediction | Incident YES | Incident NO |
|---|---|---|
| **ALERT** | **TP**: true detection | **FP**: false alarm |
| **NO_ALERT** | **FN**: missed incident | **TN**: true silence |

\[
\operatorname{Precision}=\frac{TP}{TP+FP},\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

\[
\operatorname{FPR}=\frac{FP}{FP+TN},
\qquad
\operatorname{AlertRate}=\frac{TP+FP}{N}.
\]

If a denominator equals 0, report **`N/A`/undefined** rather than defaulting precision to `100%` or recall to `0%`. Do not rely on classification accuracy alone when incidents are rare, because a "never alert" policy can look deceptively accurate.

### 2.2. Illustrative Cost Weights

In the fixture, assign **2 cost units per FP** (triaging false alarms) and **10 units per FN** (missed incidents). `TP`/`TN` carry cost = 0 in this simplified objective function:

\[
\operatorname{Cost}=2\times FP+10\times FN.
\]

These are **not measured financial costs**. An organization must approve weights based on incident impact, customer harm, on-call fatigue, recovery effort, compliance, and capacity. A candidate that lowers cost yet violates minimum recall or masks a critical event **is ineligible for deployment**.

### 2.3. Pre-Established Guardrails

- Never weaken rule-level correctness across the six DQ dimensions just to suppress alerts.
- **Confirmed critical events** still escalate independently of aggregate percentages.
- Classify as `FINAL` only when source finality, expected-ID coverage, unknown count, and rule execution are complete.
- Candidates are optimized strictly on **`TRAIN`**—never peek at holdout to tune thresholds.
- Changes carry an owner, version, alert budget, FN constraint, and rollback plan.
- Incident labels are independent with an explicit review/freeze timestamp; never derive labels from the threshold itself.

## 3. Historical Fixture: 12 TRAIN, 8 VALIDATION, 1 LIVE

### 3.1. Scope, Source, and Split

~~~text
dataset               HIST-2026-11-v1 (synthetic)
source_snapshot       SRC-HIST-v1
timeliness_rule       TIMELINESS-5MIN-v1
date_zone             UTC
expected_population   1000 logical IDs per day
TRAIN                 2026-11-01 through 2026-11-12
VALIDATION            2026-11-13 through 2026-11-20
LIVE                  2026-11-21, source_final=false
incident_label        INCIDENT-REVIEW-v1, independent review
candidate_thresholds  >1.00%, >2.00%, >3.00%
current_threshold     >1.00%
critical_guardrail    critical_fail_count > 0
cost_per_FP           2
cost_per_FN           10
~~~

`TRAIN` and `VALIDATION` dates are **non-overlapping and chronologically ordered**. This is a synthetic learning dataset, **not internal company data or a real benchmark**. Incident labels are treated as reviewed/frozen from business evidence **independent of the metric**, not defined by 1%, 2%, or 3%.

### 3.2. Twelve TRAIN Days

| ID | UTC Date | Late/1,000 | Rate | Incident confirmed? | Critical |
|---|---|---:|---:|---|---:|
| T01 | 11/01 | 4 | 0.4% | No | 0 |
| T02 | 11/02 | 7 | 0.7% | No | 0 |
| T03 | 11/03 | 9 | 0.9% | No | 0 |
| T04 | 11/04 | 12 | 1.2% | No | 0 |
| T05 | 11/05 | 15 | 1.5% | No | 0 |
| T06 | 11/06 | 18 | 1.8% | No | 0 |
| **T07** | 11/07 | **22** | **2.2%** | **Yes** | 0 |
| T08 | 11/08 | 25 | 2.5% | No | 0 |
| **T09** | 11/09 | **30** | **3.0%** | **Yes** | 0 |
| **T10** | 11/10 | **45** | **4.5%** | **Yes** | 0 |
| T11 | 11/11 | 12 | 1.2% | No | 0 |
| **T12** | 11/12 | **60** | **6.0%** | **Yes** | 0 |

`TRAIN` contains **4 incident days** and **8 non-incident days**. `T08` has a 2.5% rate yet review confirmed no threshold-worthy incident impact; `T07` has a 2.2% rate with an incident. **No single cutoff on one aggregate rate** perfectly separates these two cases. Record label evidence, business impact, and confirmation rationale from the review.

### 3.3. Eight Independent VALIDATION Days

| ID | UTC Date | Late/1,000 | Rate | Incident confirmed? | Critical |
|---|---|---:|---:|---|---:|
| V13 | 11/13 | 6 | 0.6% | No | 0 |
| V14 | 11/14 | 13 | 1.3% | No | 0 |
| V15 | 11/15 | 19 | 1.9% | No | 0 |
| **V16** | 11/16 | **23** | **2.3%** | **Yes** | 0 |
| V17 | 11/17 | 28 | 2.8% | No | 0 |
| **V18** | 11/18 | **35** | **3.5%** | **Yes** | 0 |
| **V19** | 11/19 | **49** | **4.9%** | **Yes** | 0 |
| **V20** | 11/20 | **17** | **1.7%** | **Yes** | **1** |

`V20` has **one independently confirmed critical violation**, yet its late rate is only 1.7%. The **`critical_fail_count > 0`** protection policy must be established as a guardrail **before inspecting `VALIDATION` results**. Adding that rule only after seeing `V20` to rescue holdout scores constitutes **look-ahead/data snooping**. In the fixture, the guardrail is mandatory upfront and held constant across all candidates.

### 3.4. LIVE Day Must Not Be Used to Learn Thresholds

~~~text
event_date          2026-11-21
split               LIVE
source_final        false
expected_events     1000
observed_events     1000
confirmed_late      20
unknown_evidence    200
critical_fail_count 0
incident_label      unavailable
evaluation_state    HOLD_NOT_FINAL
final_late_rate     NULL / not computed
~~~

The confirmed late ratio **20/1000 = 2%** is only a **preliminary diagnostic** figure, insufficient to issue `NO_ALERT`. Never include `LIVE` in confusion matrices, `TRAIN` statistics, or improvement claims.

## 4. Select Thresholds on TRAIN, Then Independently Check VALIDATION

### 4.1. Three Candidate Thresholds on TRAIN

Under condition **`rate > threshold`**:

| Threshold | Alert days | TP | FP | FN | TN | Precision | Recall | Cost |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **>1%** | 9/12 | 4 | 5 | 0 | 3 | 4/9 ≈ 44.44% | 4/4 = 100% | **10** |
| **>2%** | 5/12 | 4 | 1 | 0 | 7 | 4/5 = 80% | 4/4 = 100% | **2** |
| **>3%** | 2/12 | 2 | 0 | 2 | 8 | 2/2 = 100% | 2/4 = 50% | **20** |

`TRAIN` selects **>2%** by illustrative cost: lowest among all three candidates with zero missed `TRAIN` incident days. Compared to old `>1%`, **alerts drop `9 → 5` (−44.44%)**, **FP drops `5 → 1` (−80%)**, and **FN remains 0**.

**Never conclude that incidents dropped by 80% or that source data improved.** Underlying daily late counts did not change at all; only **how often alerts fired and how many alerts did not correspond to incident labels** changed.

### 4.2. Baseline Statistics Are Reference Only

Across the eight `TRAIN` days reviewed as non-incident, sorted late rates are:

~~~text
0.4%, 0.7%, 0.9%, 1.2%, 1.2%, 1.5%, 1.8%, 2.5%
~~~

Median = **1.2%**, median absolute deviation **MAD = 0.4 percentage points**, so `median + 3 × MAD` = **2.4%**. Interpolating **`percentile_cont(0.95)`** across those eight values yields **2.255%**.

These are **statistical baseline suggestions/candidates**, not guaranteed ground truth. For example, `>2.255%` misses **`T07 = 2.2%`** even though review confirmed an incident. Above all, 8 normal days are far too few to trust p95 stability; seasonality, segmentation, labels, uncertainty, and error costs must still be examined.

### 4.3. VALIDATION Evaluation (Without Re-Selecting Thresholds)

| Policy | Alerts | TP | FP | FN | TN | Precision | Recall | Cost |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Old: >1%** | 7/8 | 4 | 3 | 0 | 1 | 4/7 ≈ 57.14% | 100% | **6** |
| **New: >2% standalone** | 4/8 | 3 | 1 | 1 | 3 | 3/4 = 75% | 3/4 = 75% | **12** |
| **>2% OR critical>0** | 5/8 | 4 | 1 | 0 | 3 | 4/5 = 80% | 4/4 = 100% | **2** |

Without the critical guardrail, `>2%` **misses `V20`**, raising cost from 6 to 12 on `VALIDATION` despite looking better on `TRAIN`. Policy **`>2% OR independently verified critical > 0`**, using the guardrail established upfront, still escalates `V20` and achieves **4 TP, 1 FP, 0 FN, 3 TN**.

With only eight validation days, percentages like 80% or 100% **cannot reliably represent production**. Never keep tweaking candidates against a tiny holdout until numbers look good; if a new policy must be tested after seeing holdout, gather a **fresh validation period**.

### 4.4. Observed Shifts in the Fixture

On `TRAIN`:

\[
\Delta\operatorname{Alert}=5-9=-4,\quad
\Delta FP=1-5=-4,\quad
\Delta FN=0.
\]

On `VALIDATION` while **keeping the mandatory guardrail**:

\[
\Delta\operatorname{Alert}=5-7=-2,\quad
\Delta FP=1-3=-2,\quad
\Delta FN=0.
\]

Dropping the guardrail causes **FN to jump from 0 to 1**. Alert rates, precision, recall, and cost must always be shown alongside **counts, denominators, time windows, source/rule/label versions, and uncertainty**.

### 4.5. Thresholds Do Not Alter FAIL Records

`T08` still has **25 confirmed late events** whether `>2%` fires or `>3%` stays quiet. Raw event timestamps, affected event IDs, source snapshot, and rule-level `FAIL` facts **remain unchanged**. An operational threshold must never rewrite numerators/denominators or turn late events into `PASS`.

## 5. Impact Assessment Cannot Look at a Single Score

### 5.1. Metrics Beyond Precision and Recall

- **Alert volume:** alerts per day, team, segment, and run; total counts might shrink while clustering into an "alert storm."
- **Investigation load:** tickets, on-call hours, and incident handling duration rather than assuming every FP has a constant real cost.
- **Detection delay:** elapsed time from violation occurrence to alert, especially for critical issues; higher thresholds can delay detection.
- **Incident impact:** affected users, records, revenue, or products—not just daily binary incident counts.
- **Data DQ invariants:** completeness, validity, accuracy, consistency, uniqueness, and timeliness facts remain unaffected by thresholds.
- **Source coverage/unknown:** low late fractions caused by dropped or missing records are not improvements.
- **SLO, policy, privacy:** new thresholds must never bypass mandatory safeguards.
- **Operational cost:** CPU/memory/storage, alert delivery, retries, and dashboard maintenance.
- **Recovery & correction:** log rollback and incident review whenever delayed labels reveal `FN`.

### 5.2. Aggregate Rates Can Rise Purely From Source Mix Shifts

Consider two channels, **WEB** and **PARTNER**, each keeping a constant internal late rate:

| Day | Segment | Eligible | Late | Rate |
|---|---|---:|---:|---:|
| A | WEB | 900 | 9 | 1% |
| A | PARTNER | 100 | 5 | 5% |
| B | WEB | 300 | 3 | 1% |
| B | PARTNER | 700 | 35 | 5% |

Day A total = **14/1000 = 1.4%**, Day B total = **38/1000 = 3.8%**. A `>2%` threshold alerts on B but not A, even though **neither segment changed internally**. This is a **composition shift**: inspect per-segment and mix-standardized rates, coverage, and volumes before assuming individual source quality degraded.

Likewise, avoid assigning bespoke thresholds to dozens of tiny segments without care: enforce minimum denominators, appropriate shrinkage/aggregation, confidence intervals, governance, and protection for high-impact cohorts.

### 5.3. Risks from History and Labels

- **Incident contamination:** if "normal" baseline days contain unlabeled incidents, p95 inflates artificially.
- **Delayed labels:** incidents take days to investigate; a label may still be unknown at decision time.
- **Censoring:** non-`FINAL` periods have incomplete denominators and must never enter the negative pool.
- **Class imbalance:** non-incident days dominate, making high accuracy misleading.
- **Calendar effects:** weekends, holidays, campaign traffic, deployments, and seasonal cycles.
- **Reference drift:** changing sources, validators, or rule versions breaks metric comparability.
- **Selection bias:** investigating only alerted days while skipping negative days biases ground truth.
- **Multiple testing:** scanning hundreds of thresholds and picking the minimum on one holdout overfits.
- **Survivorship bias:** failed pipelines missing reports or keeping only successful jobs distort history.

Store `label_freeze_at`, evidence links, and split cutoffs. Uninvestigated events must remain **`LABEL_UNKNOWN`**, never defaulting to `incident=false`.

## 6. PostgreSQL: Building Historical Data and Freezing Evidence

The SQL snippets below target **PostgreSQL 15+**, creating **`TEMP`** tables/views in one session executed in order. Never run illustrative SQL on production. **All values are synthetic fixtures**, not real production measurements or labels.

### 6.1. Daily Metric Table and Independent Expected Manifest

~~~sql
CREATE TEMP TABLE dq_hist_daily (
    event_date date PRIMARY KEY,
    day_id text NOT NULL UNIQUE,
    dataset_split text NOT NULL CHECK (
        dataset_split IN ('TRAIN','VALIDATION','LIVE')
    ),
    source_snapshot_id text NOT NULL,
    rule_version text NOT NULL,
    source_final boolean NOT NULL,
    observed_events integer NOT NULL,
    confirmed_late integer NOT NULL,
    unknown_events integer NOT NULL,
    critical_fail_count integer NOT NULL,
    CHECK (observed_events >= 0),
    CHECK (confirmed_late >= 0),
    CHECK (unknown_events >= 0),
    CHECK (critical_fail_count >= 0)
);

CREATE TEMP TABLE dq_hist_expected_manifest (
    event_date date PRIMARY KEY,
    manifest_id text NOT NULL UNIQUE,
    expected_events integer NOT NULL CHECK (
        expected_events > 0
    )
);

-- Declare expected manifest counts independently before inspecting actuals.
INSERT INTO dq_hist_expected_manifest
SELECT
    g::date,
    'MANIFEST-' || to_char(g,'YYYYMMDD'),
    1000
FROM generate_series(
    timestamp '2026-11-01',
    timestamp '2026-11-21',
    interval '1 day'
) AS g;
~~~

In this fixture, the manifest stores only **expected event counts**. Production must retain **expected logical event IDs/partition inventories** (or equivalent proof) and reconcile missing, extra, and duplicate IDs; two distinct sets of 1,000 IDs yield identical `COUNT(*)`, so **count equality does not prove full coverage**.

### 6.2. Twenty Finalized Days and One Unfinalized Day

~~~sql
INSERT INTO dq_hist_daily (
    event_date,day_id,dataset_split,
    source_snapshot_id,rule_version,source_final,
    observed_events,confirmed_late,
    unknown_events,critical_fail_count
)
SELECT
    v.event_date::date,
    v.day_id,
    v.dataset_split,
    'SRC-HIST-v1',
    'TIMELINESS-5MIN-v1',
    v.source_final,
    1000,
    v.confirmed_late,
    v.unknown_events,
    v.critical_fail_count
FROM (
    VALUES
    ('2026-11-01','T01','TRAIN',true,4,0,0),
    ('2026-11-02','T02','TRAIN',true,7,0,0),
    ('2026-11-03','T03','TRAIN',true,9,0,0),
    ('2026-11-04','T04','TRAIN',true,12,0,0),
    ('2026-11-05','T05','TRAIN',true,15,0,0),
    ('2026-11-06','T06','TRAIN',true,18,0,0),
    ('2026-11-07','T07','TRAIN',true,22,0,0),
    ('2026-11-08','T08','TRAIN',true,25,0,0),
    ('2026-11-09','T09','TRAIN',true,30,0,0),
    ('2026-11-10','T10','TRAIN',true,45,0,0),
    ('2026-11-11','T11','TRAIN',true,12,0,0),
    ('2026-11-12','T12','TRAIN',true,60,0,0),
    ('2026-11-13','V13','VALIDATION',true,6,0,0),
    ('2026-11-14','V14','VALIDATION',true,13,0,0),
    ('2026-11-15','V15','VALIDATION',true,19,0,0),
    ('2026-11-16','V16','VALIDATION',true,23,0,0),
    ('2026-11-17','V17','VALIDATION',true,28,0,0),
    ('2026-11-18','V18','VALIDATION',true,35,0,0),
    ('2026-11-19','V19','VALIDATION',true,49,0,0),
    ('2026-11-20','V20','VALIDATION',true,17,0,1),
    ('2026-11-21','L21','LIVE',false,20,200,0)
) AS v(
    event_date,day_id,dataset_split,source_final,
    confirmed_late,unknown_events,critical_fail_count
);
~~~

`V20` carries one critical violation. Note that `critical_fail_count` comes from an **independent safety rule**, never a column fabricated by peeking at incident labels.

### 6.3. Incident Review Labels Stored in a Separate Table

~~~sql
CREATE TEMP TABLE dq_hist_incident_review (
    event_date date PRIMARY KEY,
    incident_confirmed boolean NOT NULL,
    label_version text NOT NULL,
    frozen_at timestamptz NOT NULL,
    evidence_ref text NOT NULL
);

-- Labels are declared independently of late_count and thresholds.
INSERT INTO dq_hist_incident_review
SELECT
    v.event_date::date,
    v.incident_confirmed,
    'INCIDENT-REVIEW-v1',
    CASE
        WHEN v.event_date::date <= date '2026-11-12'
        THEN timestamptz '2026-11-13 08:00:00+00'
        ELSE timestamptz '2026-11-21 08:00:00+00'
    END,
    'incident-review://fixture/' || v.event_date
FROM (
    VALUES
    ('2026-11-01',false),
    ('2026-11-02',false),
    ('2026-11-03',false),
    ('2026-11-04',false),
    ('2026-11-05',false),
    ('2026-11-06',false),
    ('2026-11-07',true),
    ('2026-11-08',false),
    ('2026-11-09',true),
    ('2026-11-10',true),
    ('2026-11-11',false),
    ('2026-11-12',true),
    ('2026-11-13',false),
    ('2026-11-14',false),
    ('2026-11-15',false),
    ('2026-11-16',true),
    ('2026-11-17',false),
    ('2026-11-18',true),
    ('2026-11-19',true),
    ('2026-11-20',true)
) AS v(event_date,incident_confirmed);
~~~

The simulated `TRAIN` candidate selection time is **2026-11-13T09:00Z**, after `TRAIN` labels froze at `08:00`. `VALIDATION` labels freeze at **2026-11-21T08:00Z** for subsequent holdout evaluation. **No `LIVE` label exists for Nov 21.** This expresses *as-of* timing in backtests; production also requires verifying sufficient label evidence and cutoffs.

### 6.4. Checking Maturity, Numeric Validity, and Denominator

~~~sql
CREATE TEMP VIEW dq_hist_metric_state AS
SELECT
    d.event_date,
    d.day_id,
    d.dataset_split,
    d.source_snapshot_id,
    d.rule_version,
    d.source_final,
    e.manifest_id,
    e.expected_events,
    d.observed_events,
    d.confirmed_late,
    d.unknown_events,
    d.critical_fail_count,
    CASE
        WHEN NOT d.source_final
            THEN 'HOLD_NOT_FINAL'
        WHEN e.event_date IS NULL
            THEN 'HOLD_NO_MANIFEST'
        WHEN d.observed_events <> e.expected_events
            THEN 'BLOCKED_POPULATION'
        WHEN d.confirmed_late+d.unknown_events
                > d.observed_events
            THEN 'BLOCKED_INCONSISTENT_COUNTS'
        WHEN d.unknown_events > 0
            THEN 'HOLD_UNKNOWN_EVIDENCE'
        WHEN d.source_snapshot_id <> 'SRC-HIST-v1'
          OR d.rule_version <> 'TIMELINESS-5MIN-v1'
            THEN 'BLOCKED_METRIC_VERSION'
        ELSE 'READY'
    END AS evidence_state,
    CASE
        WHEN d.source_final
         AND e.expected_events IS NOT NULL
         AND d.observed_events=e.expected_events
         AND d.unknown_events=0
         AND d.confirmed_late<=d.observed_events
         AND d.source_snapshot_id='SRC-HIST-v1'
         AND d.rule_version='TIMELINESS-5MIN-v1'
        THEN d.confirmed_late::numeric
             / nullif(e.expected_events,0)
        ELSE NULL
    END AS final_late_rate
FROM dq_hist_daily AS d
LEFT JOIN dq_hist_expected_manifest AS e
  ON e.event_date=d.event_date;
~~~

~~~sql
SELECT
    dataset_split,evidence_state,
    count(*) AS days,
    count(*) FILTER (
        WHERE final_late_rate IS NOT NULL
    ) AS ready_rates
FROM dq_hist_metric_state
GROUP BY dataset_split,evidence_state
ORDER BY dataset_split,evidence_state;
~~~

Expected:

~~~text
TRAIN       READY           12  12
VALIDATION  READY            8   8
LIVE        HOLD_NOT_FINAL   1   0
~~~

This is an **aggregate-level guard**; production also needs identity manifests, rule execution status, orphan/duplicate IDs, source watermarks, and reference maturity. Specifically, **a critical violation may require immediate independent alerting as soon as evidence suffices**, even while the aggregate late rate is `HOLD`; never assume `HOLD` suppresses all safety signals.

### 6.5. Labelled View Including Only Ready Periods

~~~sql
CREATE TEMP VIEW dq_hist_labelled_ready AS
SELECT
    m.*,
    r.incident_confirmed,
    r.label_version,
    r.frozen_at,
    r.evidence_ref
FROM dq_hist_metric_state AS m
JOIN dq_hist_incident_review AS r
  ON r.event_date=m.event_date
WHERE m.dataset_split IN ('TRAIN','VALIDATION')
  AND m.evidence_state='READY'
  AND r.label_version='INCIDENT-REVIEW-v1'
  AND (
      (m.dataset_split='TRAIN'
       AND r.frozen_at
         <= timestamptz '2026-11-13 09:00:00+00')
      OR
      (m.dataset_split='VALIDATION'
       AND r.frozen_at
         <= timestamptz '2026-11-21 09:00:00+00')
  );
~~~

~~~sql
SELECT
    dataset_split,
    count(*) AS labelled_ready_days,
    count(*) FILTER (
        WHERE incident_confirmed
    ) AS confirmed_incident_days
FROM dq_hist_labelled_ready
GROUP BY dataset_split
ORDER BY dataset_split;
~~~

Expected **`TRAIN=12 days / 4 incidents`**, **`VALIDATION=8 days / 4 incidents`**. Unready or missing labels must stay outside confusion matrices **and place the backtest scope into `HOLD`**, rather than silently shrinking 12 days to 11 and making a candidate look better.

### 6.6. Guard Checking Day Counts Per Split

~~~sql
CREATE TEMP VIEW dq_hist_backtest_scope_gate AS
WITH expected AS (
    SELECT 'TRAIN'::text AS dataset_split,
           12::bigint AS expected_days
    UNION ALL
    SELECT 'VALIDATION', 8
),
actual AS (
    SELECT dataset_split,count(*) AS actual_days
    FROM dq_hist_labelled_ready
    GROUP BY dataset_split
)
SELECT
    e.dataset_split,
    e.expected_days,
    coalesce(a.actual_days,0) AS actual_days,
    CASE
        WHEN e.expected_days=coalesce(a.actual_days,0)
        THEN 'READY_FOR_BACKTEST'
        ELSE 'HOLD_INCOMPLETE_SCOPE'
    END AS backtest_state
FROM expected AS e
LEFT JOIN actual AS a
  ON a.dataset_split=e.dataset_split;
~~~

In the fixture, both splits are `READY`. **Never act on scores when the split guard is not `READY`**, even if a query still outputs FP/FN counts on the surviving subset.

### 6.7. Profiling Non-Incident TRAIN Baseline

~~~sql
SELECT
    percentile_cont(0.5)
        WITHIN GROUP (ORDER BY final_late_rate)
        AS median_nonincident,
    percentile_cont(0.95)
        WITHIN GROUP (ORDER BY final_late_rate)
        AS p95_nonincident
FROM dq_hist_labelled_ready
WHERE dataset_split='TRAIN'
  AND NOT incident_confirmed;
~~~

Expected **`median=0.012`** (1.2%) and **`p95=0.02255`** (2.255%). MAD can be computed next as the median of **absolute deviations from the baseline median**:

~~~sql
WITH baseline AS (
    SELECT final_late_rate
    FROM dq_hist_labelled_ready
    WHERE dataset_split='TRAIN'
      AND NOT incident_confirmed
),
median_value AS (
    SELECT percentile_cont(0.5)
        WITHIN GROUP (ORDER BY final_late_rate)
        AS med
    FROM baseline
)
SELECT
    m.med AS median_rate,
    percentile_cont(0.5) WITHIN GROUP (
        ORDER BY abs(b.final_late_rate-m.med)
    ) AS median_absolute_deviation
FROM baseline AS b
CROSS JOIN median_value AS m
GROUP BY m.med;
~~~

Expected **`MAD=0.004`** (0.4 percentage points). Statistical baselines must be computed on **`TRAIN`**—never use validation labels to filter "non-incident" days and feed them back into threshold selection.

## 7. PostgreSQL: Selecting Thresholds Strictly on TRAIN

### 7.1. Candidate List and Comparison Rule

~~~sql
CREATE TEMP TABLE dq_hist_threshold_candidates (
    candidate_id text PRIMARY KEY,
    threshold_rate numeric(8,5) NOT NULL CHECK (
        threshold_rate >= 0 AND threshold_rate <= 1
    )
);

INSERT INTO dq_hist_threshold_candidates VALUES
('GT_1PCT',0.01000),
('GT_2PCT',0.02000),
('GT_3PCT',0.03000);
~~~

Never add candidates after inspecting `VALIDATION` and re-check them on the same holdout as an "independent" validation. Candidate lists, guardrails, and cost weights must be **frozen together with the threshold experiment version**.

### 7.2. Predictions on TRAIN While Protecting Critical Events

~~~sql
CREATE TEMP VIEW dq_hist_train_decisions AS
SELECT
    c.candidate_id,
    c.threshold_rate,
    d.event_date,
    d.day_id,
    d.final_late_rate,
    d.critical_fail_count,
    d.incident_confirmed,
    (
        d.final_late_rate > c.threshold_rate
        OR d.critical_fail_count > 0
    ) AS predicted_alert
FROM dq_hist_threshold_candidates AS c
CROSS JOIN dq_hist_labelled_ready AS d
WHERE d.dataset_split='TRAIN';
~~~

In `TRAIN`, `critical_fail_count=0`, so predictions match threshold-only evaluation. Never consume any column from `VALIDATION` when evaluating or choosing candidates.

### 7.3. Confusion Matrix, Precision/Recall, and Cost

~~~sql
CREATE TEMP VIEW dq_hist_train_scores AS
WITH counts AS (
    SELECT
        candidate_id,threshold_rate,
        count(*)::integer AS evaluated_days,
        count(*) FILTER (
            WHERE predicted_alert
              AND incident_confirmed
        )::integer AS tp,
        count(*) FILTER (
            WHERE predicted_alert
              AND NOT incident_confirmed
        )::integer AS fp,
        count(*) FILTER (
            WHERE NOT predicted_alert
              AND incident_confirmed
        )::integer AS fn,
        count(*) FILTER (
            WHERE NOT predicted_alert
              AND NOT incident_confirmed
        )::integer AS tn
    FROM dq_hist_train_decisions
    GROUP BY candidate_id,threshold_rate
)
SELECT
    *,
    tp+fp AS alert_days,
    2*fp+10*fn AS weighted_cost,
    round(tp::numeric/nullif(tp+fp,0),4) AS precision,
    round(tp::numeric/nullif(tp+fn,0),4) AS recall,
    round(fp::numeric/nullif(fp+tn,0),4) AS false_positive_rate
FROM counts;
~~~

~~~sql
SELECT * FROM dq_hist_train_scores
ORDER BY threshold_rate;
~~~

Expected:

~~~text
id        evaluated  TP FP FN TN alerts cost precision recall
GT_1PCT       12      4  5  0  3    9     10  0.4444    1.0000
GT_2PCT       12      4  1  0  7    5      2  0.8000    1.0000
GT_3PCT       12      2  0  2  8    2     20  1.0000    0.5000
~~~

Always ensure **`TP + FP + FN + TN = evaluated_days`**, and every `TRAIN` candidate covers all **12 evaluated days**. Dropping even one day places the **backtest gate in `HOLD`**, rather than improving the score artificially.

### 7.4. Selection Strictly Within TRAIN

~~~sql
CREATE TEMP VIEW dq_hist_selected_threshold AS
SELECT
    candidate_id,
    threshold_rate,
    weighted_cost,
    tp,fp,fn,tn
FROM dq_hist_train_scores
WHERE evaluated_days=12
  AND fn=0
ORDER BY
    weighted_cost ASC,
    fp ASC,
    threshold_rate ASC
LIMIT 1;
~~~

~~~sql
SELECT * FROM dq_hist_selected_threshold;
~~~

Expected **`GT_2PCT`**, `threshold_rate=0.02000`, `cost=2`, `TP=4, FP=1, FN=0, TN=7`. The `fn=0` constraint checks `TRAIN` only and **does not guarantee** future `FN` will always be 0. If no candidate qualifies, the view returns zero rows; never silently pick another threshold without approval.

### 7.5. Gate Ensuring Training Data Sufficiency

~~~sql
SELECT
    CASE
        WHEN (SELECT backtest_state
              FROM dq_hist_backtest_scope_gate
              WHERE dataset_split='TRAIN')
                 = 'READY_FOR_BACKTEST'
         AND (SELECT count(*)
              FROM dq_hist_train_scores
              WHERE evaluated_days=12)=3
         AND (SELECT count(*)
              FROM dq_hist_selected_threshold)=1
        THEN 'READY_TO_FREEZE_CANDIDATE'
        ELSE 'HOLD_INVALID_TRAINING_SCOPE'
    END AS training_selection_gate;
~~~

Expected **`READY_TO_FREEZE_CANDIDATE`**. In real deployments, store candidate ID, evaluator checksum, comparison operator **`>`**, feature/schema version, label set, cost weights, training window, and approver—not merely the bare number `0.02`.

## 8. PostgreSQL: Impact Evaluation on VALIDATION

### 8.1. Three Policies Compared Independently

The old policy also includes the critical guardrail, though `V20` rate = `1.7% > 1%`, so the guardrail does not change the old threshold's decision. **`SELECTED_RATE_ONLY`** is a counterfactual **lacking the guardrail**, included solely to show the risk of dropping mandatory protection.

~~~sql
CREATE TEMP VIEW dq_hist_validation_policies AS
SELECT
    'OLD_GT_1PCT'::text AS policy_id,
    0.01000::numeric AS threshold_rate,
    true AS protect_critical
UNION ALL
SELECT
    'SELECTED_RATE_ONLY',
    s.threshold_rate,
    false
FROM dq_hist_selected_threshold AS s
UNION ALL
SELECT
    'SELECTED_WITH_CRITICAL',
    s.threshold_rate,
    true
FROM dq_hist_selected_threshold AS s;
~~~

### 8.2. Daily Holdout Decisions

~~~sql
CREATE TEMP VIEW dq_hist_validation_decisions AS
SELECT
    p.policy_id,
    p.threshold_rate,
    p.protect_critical,
    d.event_date,
    d.day_id,
    d.final_late_rate,
    d.incident_confirmed,
    d.critical_fail_count,
    (
        d.final_late_rate > p.threshold_rate
        OR (
            p.protect_critical
            AND d.critical_fail_count > 0
        )
    ) AS predicted_alert
FROM dq_hist_validation_policies AS p
CROSS JOIN dq_hist_labelled_ready AS d
WHERE d.dataset_split='VALIDATION';
~~~

~~~sql
SELECT
    policy_id,day_id,
    final_late_rate,critical_fail_count,
    incident_confirmed,predicted_alert
FROM dq_hist_validation_decisions
WHERE day_id IN ('V16','V17','V20')
ORDER BY policy_id,day_id;
~~~

`V16` (2.3%, incident) triggers all three; `V17` (2.8%, no incident) is an `FP` for all three; `V20` (1.7%, `critical=1`, incident) **is missed by `SELECTED_RATE_ONLY`**, yet detected by both `OLD` and `SELECTED_WITH_CRITICAL`.

### 8.3. Confusion Matrix on VALIDATION

~~~sql
CREATE TEMP VIEW dq_hist_validation_scores AS
WITH counts AS (
    SELECT
        policy_id,
        count(*)::integer AS evaluated_days,
        count(*) FILTER (
            WHERE predicted_alert
              AND incident_confirmed
        )::integer AS tp,
        count(*) FILTER (
            WHERE predicted_alert
              AND NOT incident_confirmed
        )::integer AS fp,
        count(*) FILTER (
            WHERE NOT predicted_alert
              AND incident_confirmed
        )::integer AS fn,
        count(*) FILTER (
            WHERE NOT predicted_alert
              AND NOT incident_confirmed
        )::integer AS tn
    FROM dq_hist_validation_decisions
    GROUP BY policy_id
)
SELECT
    *,
    tp+fp AS alert_days,
    2*fp+10*fn AS weighted_cost,
    round(tp::numeric/nullif(tp+fp,0),4) AS precision,
    round(tp::numeric/nullif(tp+fn,0),4) AS recall
FROM counts;
~~~

~~~sql
SELECT * FROM dq_hist_validation_scores
ORDER BY policy_id;
~~~

Expected:

~~~text
policy                    days TP FP FN TN alerts cost precision recall
OLD_GT_1PCT                 8   4  3  0  1    7      6 0.5714    1.0000
SELECTED_RATE_ONLY          8   3  1  1  3    4     12 0.7500    0.7500
SELECTED_WITH_CRITICAL      8   4  1  0  3    5      2 0.8000    1.0000
~~~

With only 8 validation days, every rate carries wide uncertainty and cannot be claimed as true production recall. Never use holdout to iterate on extra candidates/guardrails and still treat it as an independent holdout.

### 8.4. Non-FINAL LIVE Must Stay Outside Scores

~~~sql
SELECT
    day_id,dataset_split,
    evidence_state,final_late_rate,
    confirmed_late,unknown_events
FROM dq_hist_metric_state
WHERE dataset_split='LIVE';
~~~

Expected **`L21, HOLD_NOT_FINAL, NULL final_late_rate, confirmed_late=20, unknown=200`**. That is not a proven `NO_ALERT` day.

### 8.5. Alert OFF Does Not Erase Rule Failures

~~~text
EVENT_RULE:
  confirmed_late=25
  expected_eligible=1000
  affected_late_event_count=25
  late_rate=2.50%

ALERT_POLICY_GT_3PCT:
  predicted_alert=false

QUALITY_FACTS:
  25 events are still late
  source rows, identity and numerator remain unchanged
~~~

If a dashboard equates `alert=false` with "zero late events," consumers are misled. Separate **rule facts**, **alert decisions**, and **publication decisions** in storage and APIs.

## 9. PostgreSQL: Golden Oracle for Confusion Matrices

### 9.1. Independently Declared Expected Counts

Expected counts are derived from the fixture and declared literally; never generate expected rows from the same query computing actual scores.

~~~sql
CREATE TEMP TABLE dq_hist_golden_scores (
    scope text NOT NULL,
    policy_id text NOT NULL,
    expected_days integer NOT NULL,
    expected_tp integer NOT NULL,
    expected_fp integer NOT NULL,
    expected_fn integer NOT NULL,
    expected_tn integer NOT NULL,
    expected_alerts integer NOT NULL,
    expected_cost integer NOT NULL,
    PRIMARY KEY(scope,policy_id)
);

INSERT INTO dq_hist_golden_scores VALUES
('TRAIN','GT_1PCT',12,4,5,0,3,9,10),
('TRAIN','GT_2PCT',12,4,1,0,7,5,2),
('TRAIN','GT_3PCT',12,2,0,2,8,2,20),
('VALIDATION','OLD_GT_1PCT',8,4,3,0,1,7,6),
('VALIDATION','SELECTED_RATE_ONLY',8,3,1,1,3,4,12),
('VALIDATION','SELECTED_WITH_CRITICAL',8,4,1,0,3,5,2);
~~~

### 9.2. FULL OUTER JOIN Between Expected and Actual

~~~sql
CREATE TEMP VIEW dq_hist_score_mismatches AS
WITH actual AS (
    SELECT
        'TRAIN'::text AS scope,
        candidate_id AS policy_id,
        evaluated_days,tp,fp,fn,tn,alert_days,
        weighted_cost
    FROM dq_hist_train_scores
    UNION ALL
    SELECT
        'VALIDATION',
        policy_id,
        evaluated_days,tp,fp,fn,tn,alert_days,
        weighted_cost
    FROM dq_hist_validation_scores
)
SELECT
    coalesce(g.scope,a.scope) AS scope,
    coalesce(g.policy_id,a.policy_id) AS policy_id,
    g.expected_days,a.evaluated_days AS actual_days,
    g.expected_tp,a.tp,
    g.expected_fp,a.fp,
    g.expected_fn,a.fn,
    g.expected_tn,a.tn,
    g.expected_alerts,a.alert_days,
    g.expected_cost,a.weighted_cost AS actual_cost
FROM dq_hist_golden_scores AS g
FULL JOIN actual AS a
  ON a.scope=g.scope
 AND a.policy_id=g.policy_id
WHERE g.scope IS NULL
   OR a.scope IS NULL
   OR g.expected_days IS DISTINCT FROM a.evaluated_days
   OR g.expected_tp IS DISTINCT FROM a.tp
   OR g.expected_fp IS DISTINCT FROM a.fp
   OR g.expected_fn IS DISTINCT FROM a.fn
   OR g.expected_tn IS DISTINCT FROM a.tn
   OR g.expected_alerts IS DISTINCT FROM a.alert_days
   OR g.expected_cost IS DISTINCT FROM a.weighted_cost;
~~~

~~~sql
SELECT * FROM dq_hist_score_mismatches
ORDER BY scope,policy_id;
~~~

Expected **0 mismatch rows**. This oracle guards `TP`/`FP`/`FN`/`TN` arithmetic against the fixture, **not whether incident labels themselves are true**. Labels still require independent review/audit and evidence.

### 9.3. Assert Full Scope and Fixture Verdict

~~~sql
DO $$
BEGIN
    IF (SELECT count(*)
        FROM dq_hist_expected_manifest) <> 21
    THEN
        RAISE EXCEPTION 'Expected 21 manifest days';
    END IF;

    IF (SELECT count(*)
        FROM dq_hist_labelled_ready
        WHERE dataset_split='TRAIN') <> 12
    THEN
        RAISE EXCEPTION 'TRAIN scope incomplete';
    END IF;

    IF (SELECT count(*)
        FROM dq_hist_labelled_ready
        WHERE dataset_split='VALIDATION') <> 8
    THEN
        RAISE EXCEPTION 'VALIDATION scope incomplete';
    END IF;

    IF (SELECT count(*)
        FROM dq_hist_score_mismatches) <> 0
    THEN
        RAISE EXCEPTION 'Golden score mismatch';
    END IF;

    IF (SELECT candidate_id
        FROM dq_hist_selected_threshold) <> 'GT_2PCT'
    THEN
        RAISE EXCEPTION 'Selected threshold changed';
    END IF;

    IF (SELECT evidence_state
        FROM dq_hist_metric_state
        WHERE day_id='L21') <> 'HOLD_NOT_FINAL'
    THEN
        RAISE EXCEPTION 'LIVE maturity guard failed';
    END IF;

    IF (SELECT final_late_rate
        FROM dq_hist_metric_state
        WHERE day_id='L21') IS NOT NULL
    THEN
        RAISE EXCEPTION 'LIVE final rate must be NULL';
    END IF;
END $$;
~~~

These assertions validate the **fixture**, not a claim that production policy should always use 2%. Every new dataset, rule, or label version requires fresh review and validation.

## 10. PostgreSQL: Mutation Tests When Historical Data Changes

Run each mutation inside its own transaction and **`ROLLBACK` before the next mutation**. Never execute these on production data.

### 10.1. Mutation A — Changing Operator `>` to `>=`

~~~sql
SELECT
    day_id,
    final_late_rate,
    final_late_rate > 0.03::numeric
        AS strict_gt_3pct,
    final_late_rate >= 0.03::numeric
        AS inclusive_ge_3pct
FROM dq_hist_metric_state
WHERE day_id='T09';
~~~

`T09` has rate **0.0300**: `strict_gt_3pct` is **`false`**, `inclusive_ge_3pct` is **`true`**. A single character changes classification; comparators must be versioned and verified via a regression oracle.

### 10.2. Mutation B — Making T08 Lack Sufficient Evidence

~~~sql
BEGIN;

UPDATE dq_hist_daily
SET unknown_events=100
WHERE day_id='T08';

SELECT day_id,evidence_state,final_late_rate
FROM dq_hist_metric_state
WHERE day_id='T08';

SELECT *
FROM dq_hist_backtest_scope_gate
WHERE dataset_split='TRAIN';

SELECT
    candidate_id,evaluated_days,
    tp,fp,fn,tn,weighted_cost
FROM dq_hist_train_scores
ORDER BY candidate_id;

ROLLBACK;
~~~

`T08` shifts to **`HOLD_UNKNOWN_EVIDENCE`**, `final_rate=NULL`, `TRAIN` drops to **11 labelled-ready days**, and the scope gate becomes `HOLD`. Skipping the gate makes `>2%` look artificially better only because **one `FP` vanished from scoring**, not because the data improved.

### 10.3. Mutation C — Missing Incident Label for T07

~~~sql
BEGIN;

DELETE FROM dq_hist_incident_review
WHERE event_date=date '2026-11-07';

SELECT *
FROM dq_hist_backtest_scope_gate
WHERE dataset_split='TRAIN';

SELECT
    candidate_id,evaluated_days,tp,fp,fn,tn
FROM dq_hist_train_scores
ORDER BY candidate_id;

ROLLBACK;
~~~

`TRAIN` drops to 11 labelled days and the gate becomes **`HOLD_INCOMPLETE_SCOPE`**. Never turn missing labels into non-incidents or assume unreviewed days are negatives.

### 10.4. Mutation D — Losing Critical Evidence for V20

~~~sql
BEGIN;

UPDATE dq_hist_daily
SET critical_fail_count=0
WHERE day_id='V20';

SELECT
    policy_id,day_id,predicted_alert,
    incident_confirmed
FROM dq_hist_validation_decisions
WHERE day_id='V20'
ORDER BY policy_id;

SELECT
    policy_id,tp,fp,fn,tn,weighted_cost
FROM dq_hist_validation_scores
WHERE policy_id='SELECTED_WITH_CRITICAL';

SELECT *
FROM dq_hist_score_mismatches
WHERE scope='VALIDATION';

ROLLBACK;
~~~

Policy **`>2% OR critical`** now misses `V20` and reverts to **`TP=3, FP=1, FN=1, TN=3, cost=12`**; the golden oracle catches the regression. Production must protect critical evidence with strict write permissions, audit trails, and frozen references, preventing anyone from erasing critical signals to suppress alerts.

### 10.5. Mutation E — V19 Is No Longer FINAL

~~~sql
BEGIN;

UPDATE dq_hist_daily
SET source_final=false
WHERE day_id='V19';

SELECT day_id,evidence_state,final_late_rate
FROM dq_hist_metric_state
WHERE day_id='V19';

SELECT *
FROM dq_hist_backtest_scope_gate
WHERE dataset_split='VALIDATION';

ROLLBACK;
~~~

`V19` drops out of the final confusion matrix, leaving `VALIDATION` with 7 days; the gate transitions to **`HOLD_INCOMPLETE_SCOPE`**. Never publish new scores across 7 days as if comparing over the same 8-day population.

### 10.6. Mutation F — LIVE Finalizes While 200 Events Remain UNKNOWN

~~~sql
BEGIN;

UPDATE dq_hist_daily
SET source_final=true
WHERE day_id='L21';

SELECT
    day_id,evidence_state,final_late_rate,
    unknown_events
FROM dq_hist_metric_state
WHERE day_id='L21';

ROLLBACK;
~~~

`L21` shifts from `HOLD_NOT_FINAL` to **`HOLD_UNKNOWN_EVIDENCE`**; `final_rate` remains `NULL` because `unknown=200`. Source `FINAL` is a **necessary but not sufficient condition**.

### 10.7. Mutation G — Changing Rule Duration Without Versioning the Threshold

~~~sql
BEGIN;

UPDATE dq_hist_daily
SET rule_version='TIMELINESS-10MIN-v2'
WHERE day_id='T06';

SELECT day_id,evidence_state,final_late_rate
FROM dq_hist_metric_state
WHERE day_id='T06';

SELECT *
FROM dq_hist_backtest_scope_gate
WHERE dataset_split='TRAIN';

ROLLBACK;
~~~

`T06` becomes **`BLOCKED_METRIC_VERSION`**, `final_rate=NULL`, and the `TRAIN` scope goes `HOLD`. Changing the lateness cutoff from 5 minutes to 10 minutes alters the **meaning of the metric**, not merely the alert threshold on an unchanged metric.

### 10.8. Mutation H — Missing Manifest for T05

~~~sql
BEGIN;

DELETE FROM dq_hist_expected_manifest
WHERE event_date=date '2026-11-05';

SELECT day_id,evidence_state,final_late_rate
FROM dq_hist_metric_state
WHERE day_id='T05';

SELECT *
FROM dq_hist_backtest_scope_gate
WHERE dataset_split='TRAIN';

ROLLBACK;
~~~

`T05` turns into **`HOLD_NO_MANIFEST`**; never automatically substitute 1,000 observed records as the expected population.

## 11. SQL: Detecting Composition Shift

### 11.1. Two Sources With Unchanged Internal Late Rates

~~~sql
CREATE TEMP TABLE dq_hist_segment_mix (
    scenario_day text NOT NULL,
    source_segment text NOT NULL,
    eligible_count integer NOT NULL,
    late_count integer NOT NULL,
    PRIMARY KEY(scenario_day,source_segment)
);

INSERT INTO dq_hist_segment_mix VALUES
('A','WEB',900,9),
('A','PARTNER',100,5),
('B','WEB',300,3),
('B','PARTNER',700,35);
~~~

### 11.2. Compare Within Each Segment

~~~sql
SELECT
    scenario_day,
    source_segment,
    eligible_count,late_count,
    round(late_count::numeric
        / nullif(eligible_count,0),4) AS late_rate
FROM dq_hist_segment_mix
ORDER BY scenario_day,source_segment;
~~~

Expected:

~~~text
A PARTNER  100   5  0.0500
A WEB      900   9  0.0100
B PARTNER  700  35  0.0500
B WEB      300   3  0.0100
~~~

### 11.3. Compare Aggregate Rates

~~~sql
SELECT
    scenario_day,
    sum(eligible_count) AS total_eligible,
    sum(late_count) AS total_late,
    round(sum(late_count)::numeric
        / nullif(sum(eligible_count),0),4)
        AS aggregate_rate
FROM dq_hist_segment_mix
GROUP BY scenario_day
ORDER BY scenario_day;
~~~

Expected **`A = 14/1000 = 0.014`**, **`B = 38/1000 = 0.038`**. An aggregate `>2%` threshold alerts only on `B`, even though internal rates stay fixed at `WEB=1%` and `PARTNER=5%`. Always inspect **segment-mix weights, volumes, standardized baselines**, and small-sample limits before diagnosing aggregate drift.

## 12. Java 17: Controlled Threshold Backtesting

The Java 17 program below uses **`record`, `LocalDate`, `Instant`, and `BigDecimal`** to demonstrate the workflow on the same fixture. It is a **single-process offline simulation**, unconnected to any alerting platform and modifying no live thresholds. Combine both Java blocks **12.1 and 12.2** in order into one file **`HistoricalThresholdCalibrationInspector.java`**; the first block opens the class and the second adds `main` and closes it.

### 12.1. Dataset, Maturity Guard, Policy, and Confusion Matrix

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class HistoricalThresholdCalibrationInspector {

    enum Split { TRAIN, VALIDATION, LIVE }

    record Day(
        int number,
        String dayId,
        LocalDate date,
        Split split,
        int expected,
        int observed,
        int late,
        int unknown,
        int critical,
        boolean sourceFinal,
        String sourceSnapshotId,
        String ruleVersion,
        Boolean incidentConfirmed,
        Instant labelFrozenAt
    ) {}

    record Policy(
        String policyId,
        BigDecimal thresholdRate,
        boolean criticalGuard
    ) {}

    record Confusion(
        int tp,int fp,int fn,int tn
    ) {
        int alerts() {
            return tp+fp;
        }

        int evaluated() {
            return tp+fp+fn+tn;
        }

        int weightedCost() {
            return 2*fp+10*fn;
        }
    }

    static final String SOURCE_SNAPSHOT =
        "SRC-HIST-v1";

    static final String RULE_VERSION =
        "TIMELINESS-5MIN-v1";

    static final Instant TRAIN_LABEL_AS_OF =
        Instant.parse("2026-11-13T09:00:00Z");

    static final Instant VALIDATION_LABEL_AS_OF =
        Instant.parse("2026-11-21T09:00:00Z");

    // Incident labels are independent of late counts.
    static final Set<Integer> REVIEWED_INCIDENT_DAYS =
        Set.of(7,9,10,12,16,18,19,20);

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static Day day(int n,int late,int critical) {
        boolean live=n==21;
        Split split=n<=12
            ? Split.TRAIN
            : n<=20 ? Split.VALIDATION : Split.LIVE;

        String prefix=n<=12 ? "T" : n<=20 ? "V" : "L";
        String id=prefix+String.format(
            java.util.Locale.ROOT,"%02d",n);

        return new Day(
            n,id,LocalDate.of(2026,11,n),split,
            1000,1000,late,live ? 200 : 0,
            critical,!live,
            SOURCE_SNAPSHOT,RULE_VERSION,
            live ? null : REVIEWED_INCIDENT_DAYS.contains(n),
            live ? null : n<=12
                ? Instant.parse("2026-11-13T08:00:00Z")
                : Instant.parse("2026-11-21T08:00:00Z")
        );
    }

    static List<Day> history() {
        return List.of(
            day(1,4,0),
            day(2,7,0),
            day(3,9,0),
            day(4,12,0),
            day(5,15,0),
            day(6,18,0),
            day(7,22,0),
            day(8,25,0),
            day(9,30,0),
            day(10,45,0),
            day(11,12,0),
            day(12,60,0),
            day(13,6,0),
            day(14,13,0),
            day(15,19,0),
            day(16,23,0),
            day(17,28,0),
            day(18,35,0),
            day(19,49,0),
            day(20,17,1),
            day(21,20,0)
        );
    }

    static String evidenceState(Day d) {
        if (!d.sourceFinal()) {
            return "HOLD_NOT_FINAL";
        }
        if (d.expected()<=0) {
            return "HOLD_NO_MANIFEST";
        }
        if (d.observed()!=d.expected()) {
            return "BLOCKED_POPULATION";
        }
        if (d.late()<0 || d.unknown()<0
                || d.critical()<0
                || d.late()+d.unknown()>d.observed()) {
            return "BLOCKED_INCONSISTENT_COUNTS";
        }
        if (d.unknown()>0) {
            return "HOLD_UNKNOWN_EVIDENCE";
        }
        if (!SOURCE_SNAPSHOT.equals(
                d.sourceSnapshotId())
                || !RULE_VERSION.equals(
                    d.ruleVersion())) {
            return "BLOCKED_METRIC_VERSION";
        }
        return "READY";
    }

    static List<Day> labelledReady(
            List<Day> rows,Split target) {
        List<Day> result=new ArrayList<>();
        Instant cutoff=target==Split.TRAIN
            ? TRAIN_LABEL_AS_OF
            : VALIDATION_LABEL_AS_OF;

        for (Day d : rows) {
            if (d.split()!=target) {
                continue;
            }
            if (!"READY".equals(evidenceState(d))) {
                continue;
            }
            if (d.incidentConfirmed()==null
                || d.labelFrozenAt()==null
                || d.labelFrozenAt().isAfter(cutoff)) {
                continue;
            }
            result.add(d);
        }
        return List.copyOf(result);
    }

    static boolean completeScope(
            List<Day> all,Split target) {
        int expectedDays=target==Split.TRAIN
            ? 12 : target==Split.VALIDATION ? 8 : 0;

        return expectedDays>0
            && labelledReady(all,target).size()==expectedDays;
    }

    static boolean predict(Day d,Policy p) {
        check("READY".equals(evidenceState(d)),
            "No final decision on unfinished day");

        // Exact comparison late / expected > threshold
        // <=> late > threshold * expected.
        boolean exceeds =
            BigDecimal.valueOf(d.late()).compareTo(
                p.thresholdRate().multiply(
                    BigDecimal.valueOf(d.expected())
                )
            ) > 0;

        return exceeds
            || (p.criticalGuard() && d.critical()>0);
    }

    static Confusion score(
            List<Day> rows,Policy p) {
        int tp=0,fp=0,fn=0,tn=0;

        for (Day d : rows) {
            check(d.incidentConfirmed()!=null,
                "Need frozen independent incident label");
            boolean alert=predict(d,p);
            boolean incident=d.incidentConfirmed();

            if (alert && incident) {
                tp++;
            } else if (alert) {
                fp++;
            } else if (incident) {
                fn++;
            } else {
                tn++;
            }
        }
        return new Confusion(tp,fp,fn,tn);
    }

    static void assertConfusion(
            Confusion a,
            int tp,int fp,int fn,int tn,int cost,
            String label) {
        check(
            a.tp()==tp && a.fp()==fp
            && a.fn()==fn && a.tn()==tn
            && a.weightedCost()==cost,
            label + " actual=" + a);
    }

    static Day withUnknown(Day d,int unknown) {
        return new Day(
            d.number(),d.dayId(),d.date(),d.split(),
            d.expected(),d.observed(),d.late(),unknown,
            d.critical(),d.sourceFinal(),
            d.sourceSnapshotId(),d.ruleVersion(),
            d.incidentConfirmed(),d.labelFrozenAt());
    }

    static Day withCritical(Day d,int critical) {
        return new Day(
            d.number(),d.dayId(),d.date(),d.split(),
            d.expected(),d.observed(),d.late(),
            d.unknown(),critical,d.sourceFinal(),
            d.sourceSnapshotId(),d.ruleVersion(),
            d.incidentConfirmed(),d.labelFrozenAt());
    }

    static List<Day> replace(
            List<Day> all,Day replacement) {
        List<Day> updated=new ArrayList<>();
        for (Day d : all) {
            updated.add(d.number()==replacement.number()
                ? replacement : d);
        }
        return List.copyOf(updated);
    }

    static Day find(List<Day> all,int number) {
        for (Day d : all) {
            if (d.number()==number) {
                return d;
            }
        }
        throw new IllegalArgumentException(
            "Fixture day not found: "+number);
    }
~~~

**Technical note:** `BigDecimal` evaluates **`late > threshold × expected`**, so an exact `3%` boundary never suffers from division rounding. Source ID, rule version, label freeze timestamp, and `FINAL` status serve as **evidence independent of the threshold**.

### 12.2. Selecting on TRAIN, Checking Holdout, and Testing Failure Mutations

~~~java
    public static void main(String[] args) {
        List<Day> all=history();

        check(all.size()==21,
            "21 fixture days expected");

        Set<Integer> uniqueDays=new HashSet<>();
        for (Day d : all) {
            check(uniqueDays.add(d.number()),
                "Duplicate day in historical fixture");
            check(d.expected()==1000,
                "Independent expected count per day");
        }

        check(completeScope(all,Split.TRAIN),
            "TRAIN requires 12 labelled ready days");
        check(completeScope(all,Split.VALIDATION),
            "VALIDATION requires 8 labelled ready days");

        List<Day> train =
            labelledReady(all,Split.TRAIN);

        Policy old=new Policy(
            "GT_1PCT",new BigDecimal("0.01"),true);
        Policy proposed=new Policy(
            "GT_2PCT",new BigDecimal("0.02"),true);
        Policy high=new Policy(
            "GT_3PCT",new BigDecimal("0.03"),true);

        Confusion t1=score(train,old);
        Confusion t2=score(train,proposed);
        Confusion t3=score(train,high);

        // Golden outcomes, declared independently from the fixture.
        assertConfusion(t1,4,5,0,3,10,"TRAIN >1%");
        assertConfusion(t2,4,1,0,7,2,"TRAIN >2%");
        assertConfusion(t3,2,0,2,8,20,"TRAIN >3%");

        check(t1.evaluated()==12
              && t2.evaluated()==12
              && t3.evaluated()==12,
              "Three candidates need identical TRAIN scope");

        // Only TRAIN is visible during candidate selection.
        List<Policy> eligibleCandidates =
            List.of(old,proposed,high).stream()
                .filter(p -> score(train,p).fn()==0)
                .toList();

        Policy selected=eligibleCandidates.stream()
            .min(Comparator
                .comparingInt(
                    (Policy p) ->
                        score(train,p).weightedCost())
                .thenComparingInt(
                    p -> score(train,p).fp())
                .thenComparing(Policy::thresholdRate))
            .orElseThrow();

        check(selected.policyId().equals("GT_2PCT"),
            "Train selection must be >2%");

        // Score holdout only after freezing the selected candidate.
        List<Day> validation =
            labelledReady(all,Split.VALIDATION);

        Policy rateOnly=new Policy(
            "SELECTED_RATE_ONLY",
            selected.thresholdRate(),false);

        Policy withCritical=new Policy(
            "SELECTED_WITH_CRITICAL",
            selected.thresholdRate(),true);

        Confusion vOld=score(validation,old);
        Confusion vRateOnly=score(validation,rateOnly);
        Confusion vSafe=score(validation,withCritical);

        assertConfusion(
            vOld,4,3,0,1,6,
            "VALIDATION old policy");

        assertConfusion(
            vRateOnly,3,1,1,3,12,
            "VALIDATION unsafe threshold-only");

        assertConfusion(
            vSafe,4,1,0,3,2,
            "VALIDATION with critical guard");

        Day day20=find(all,20);
        check(day20.incidentConfirmed()
              && day20.critical()==1,
              "Independent critical incident V20");

        check(!predict(day20,rateOnly)
              && predict(day20,withCritical),
              "Critical signal prevents V20 miss");

        // T09 rate is exactly 3.00%, not >3%.
        Day day9=find(all,9);
        check(!predict(day9,high),
            "Strict greater-than matters at boundary");

        Day live=find(all,21);
        check(live.incidentConfirmed()==null
              && live.unknown()==200
              && evidenceState(live)
                  .equals("HOLD_NOT_FINAL"),
              "LIVE has no final binary outcome");

        // Mutation: T08 lacks sufficient evidence.
        List<Day> unknownT08=replace(
            all,withUnknown(find(all,8),100));

        check(!completeScope(
                unknownT08,Split.TRAIN),
            "Missing TRAIN evidence blocks calibration");

        check(evidenceState(
                find(unknownT08,8))
                .equals("HOLD_UNKNOWN_EVIDENCE"),
            "UNKNOWN is not clean data");

        // Mutation: V20 critical evidence is lost.
        List<Day> noCriticalV20=replace(
            all,withCritical(day20,0));

        Confusion unsafeMutation=score(
            labelledReady(
                noCriticalV20,Split.VALIDATION),
            withCritical);

        assertConfusion(
            unsafeMutation,3,1,1,3,12,
            "Removing critical evidence must fail oracle");

        System.out.println(
            "TRAIN_DAYS=12 VALIDATION_DAYS=8 LIVE=1");
        System.out.println(
            "TRAIN_1PCT=TP4_FP5_FN0_TN3_COST10");
        System.out.println(
            "TRAIN_2PCT=TP4_FP1_FN0_TN7_COST2");
        System.out.println(
            "TRAIN_3PCT=TP2_FP0_FN2_TN8_COST20");
        System.out.println(
            "TRAIN_SELECTED=GT_2PCT");
        System.out.println(
            "VALIDATION_OLD=TP4_FP3_FN0_TN1_COST6");
        System.out.println(
            "VALIDATION_RATE_ONLY="
                + "TP3_FP1_FN1_TN3_COST12");
        System.out.println(
            "VALIDATION_WITH_CRITICAL="
                + "TP4_FP1_FN0_TN3_COST2");
        System.out.println(
            "L21=HOLD_NOT_FINAL_UNKNOWN200");
        System.out.println(
            "MUTATIONS=T08_INCOMPLETE_V20_CRITICAL_LOSS");
        System.out.println("GOLDEN_CONFUSION=PASS");
    }
}
~~~

### 12.3. Expected Output

~~~text
TRAIN_DAYS=12 VALIDATION_DAYS=8 LIVE=1
TRAIN_1PCT=TP4_FP5_FN0_TN3_COST10
TRAIN_2PCT=TP4_FP1_FN0_TN7_COST2
TRAIN_3PCT=TP2_FP0_FN2_TN8_COST20
TRAIN_SELECTED=GT_2PCT
VALIDATION_OLD=TP4_FP3_FN0_TN1_COST6
VALIDATION_RATE_ONLY=TP3_FP1_FN1_TN3_COST12
VALIDATION_WITH_CRITICAL=TP4_FP1_FN0_TN3_COST2
L21=HOLD_NOT_FINAL_UNKNOWN200
MUTATIONS=T08_INCOMPLETE_V20_CRITICAL_LOSS
GOLDEN_CONFUSION=PASS
~~~

**This is expected output for the fixture, not output from a live Java execution or production benchmark.** The program does not start Flink/Kafka, read signed records from an incident management system, or alter live alert thresholds. Real production systems must persist event-level manifests, check duplicate IDs, enforce evidence lineage, access controls, and transaction/replay behavior.

### 12.4. Important Limitations of the Java Fixture

- The fixture provides **`expected count = 1,000/day`**, not individual event IDs; production must reconcile identity sets and duplicate deliveries.
- Incident labels are declared separately from late counts yet remain synthetic data, unrepresentative of real customer incident logs.
- Every day shares an identical denominator; real systems must handle shifts in traffic and population mix.
- Costs `2`/`10` are hypothetical, not measured financial costs.
- `critical_count` is modeled as independent evidence requiring attestation/audit in production.
- Eight validation days cannot prove long-term recall; uncertainty bounds, multi-season datasets, and shadow/canary stages are needed before deciding.

## 13. Operationalizing the Calibrated Threshold

### 13.1. A Proposal Must Carry an Evidence Dossier

Never store just "old 1%, new 2%." A proposal needs:

~~~text
change_id / data_product / metric_id / rule_version
current_policy_id / candidate_policy_id / comparator
old_threshold / new_threshold / units / eligible_population
source_snapshot / manifest_id / source_final
label_source / label_version / label_frozen_at
TRAIN start/end / VALIDATION start/end / selection_as_of
candidate_list / cost weights / selection constraints
TP,FP,FN,TN / precision / recall / alert volume
critical_guardrail_version / required_release_guards
segment_results / minimum sample sizes / uncertainty
shadow_run_id / canary_scope / rollback_policy_version
owner / approver / effective_from / expiry/review_date
evidence_refs / producer_impact / consumer_impact
~~~

An illustrative configuration:

~~~yaml
policy_id: TIMELINESS-ALERT-v2
metric_id: confirmed_late_rate
rule_version: TIMELINESS-5MIN-v1
source_snapshot: SRC-HIST-v1
evaluation_grain: UTC_day
comparator: ">"
threshold_rate: 0.02000
critical_guardrail:
  enabled: true
  condition: "verified_critical_fail_count > 0"
  version: CRITICAL-GUARD-v1
eligibility:
  require_source_final: true
  require_expected_id_coverage: true
  maximum_unknown_count: 0
calibration:
  train_start: "2026-11-01"
  train_end: "2026-11-12"
  validation_start: "2026-11-13"
  validation_end: "2026-11-20"
  selection_as_of: "2026-11-13T09:00:00Z"
  label_version: INCIDENT-REVIEW-v1
  false_positive_cost: 2
  false_negative_cost: 10
rollout:
  mode: SHADOW_THEN_CANARY
  approval_required: true
  owner: data-quality-owner
~~~

This is **illustrative only**, not an authorized production config. Changing an alert threshold must never automatically disable the critical guardrail or business release policy.

### 13.2. Shadow Mode Shares Data Without Paging Twice

In shadow mode, the old and new policies read the **same immutable source snapshot, metric facts, and evaluation version**. Both record decisions, yet only the incumbent policy pages/tickets on-call. Reconcile:

- **Old-only alerts:** real incidents or `FP`? Were high-impact users excluded when raising the threshold?
- **New-only alerts:** critical guardrail trigger, source-specific exception, or routing bug?
- **Both-alert:** were duplicate pages sent, or did detection latency shift?
- **Both-silent:** sample negative days to prevent missed incidents during labeling.
- **HOLD/UNKNOWN:** never count as `TN`; check source maturity, manifests, and dependencies.
- **Critical:** never delay escalation simply because the aggregate late rate is not `FINAL` yet.

Shadow mode neither alters rule-level `FAIL` facts, automatically improves source quality, nor proves the causal impact of a live rollout.

### 13.3. Canary Rollout With Version Rollback Procedure

1. Freeze the policy artifact, guardrails, source/label versions, and approvals.
2. Verify `TRAIN`/`VALIDATION` are **`READY`** with zero golden mismatches.
3. Run shadow over incoming traffic without emitting duplicate production pages.
4. Review old/new discrepancies across affected IDs, incidents, and segments.
5. Select canary cohorts representative of sources, traffic, weekdays, and peaks per policy.
6. Enable the new `policy_version` within bounded scope, persisting delivery IDs/idempotency keys.
7. Measure false-alert workload, incident recall, critical coverage, and detection delay.
8. Expand scope only when **pre-defined** safety criteria and approvals are met.
9. Preserve the ability to roll back `v2 → v1` while keeping `v2`'s historical evaluation decisions intact.
10. Verify across multiple operational cycles post-deployment, including peaks and seasonal periods as needed.

Canarying exclusively on `WEB` cannot represent `PARTNER` when late rates differ. **Never A/B test by disabling critical alerts** for any cohort requiring protection.

### 13.4. Rollout Acceptance and Stop Criteria

| Criterion | Acceptable When | Halt Rollout When |
|---|---|---|
| **DQ facts** | Raw/accepted record IDs and failed-event facts remain identical | Logical events are dropped or duplicated |
| **Coverage** | Expected IDs, checks, and unknowns are fully tracked | A non-`FINAL` period is reported as `NO_ALERT` |
| **Safety** | Critical escalation remains complete and timely | Confirmed critical event fails to alert |
| **Recall/impact** | Missed incidents stay within risk limits | High-severity case is missed |
| **Alert burden** | FP/ticket workload measurably drops | Alert storm or deduplication bug occurs |
| **Timeliness** | Detection delay stays within SLO | Higher threshold delays detection unacceptably |
| **Segments** | Small high-impact cohorts remain protected | Critical cohort is masked by aggregate rate |
| **Audit** | Decision, source, and policy are reproducible | Policy version or evidence is missing |

A holdout showing **0 FN across 4 incidents** still carries high uncertainty. Never treat four successes as proving 100% recall across all future conditions.

### 13.5. Version-Safe Rollback

Rolling back `>2%` to `>1%` never edits or deletes historical `v2` evaluations:

~~~text
policy_effective_at / policy_retired_at
policy_version / rule_version / source_snapshot
evaluation_run_id / input_evidence_digest
predicted_alert / emitted_alert / delivery_id
trigger_reason: RATE / CRITICAL / HOLD
incident_label_when_available / label_review_at
rollback_change_id / owner / approval / rationale
~~~

Upon rollback, identify old-only alerts suppressed during `v2` for review while preventing **duplicate pages** for incidents already acknowledged. Separate alert decision history from alert-delivery side effects.

### 13.6. When Should You Recalibrate?

Open a new calibration review whenever segment mix or baseline rates shift persistently, realized precision/recall fall outside bounds, on-call burden climbs, source/rule/reference versions change, new SLAs arrive, incidents are detected late, unknown/coverage metrics degrade, or major holidays/seasonality occur.

**Never reflexively loosen thresholds every time data degrades.** The right fix is often repairing the producer or pipeline, not muting the alarm.

## 14. Post-Deployment Monitoring and Continuous Improvement

### 14.1. Dashboards Must Separate Three Layers

- **DQ facts layer:** expected/observed/distinct event IDs, confirmed late count, all six DQ dimensions, unknowns, source/reference `FINAL` flags, and affected key sets.
- **Detection layer:** policy ID, threshold/operator, guardrail, predicted/delivered alerts, suppression/dedup, `FP`/`FN`, detection delay, and label review lag.
- **Impact layer:** affected users/records, severity, SLA breaches, remediation duration, and rollback cost.

Showing only "alerts down 40%" without DQ facts and incident outcomes incentivizes hiding alerts instead of fixing defects.

### 14.2. Monitoring Metric Contract

| Metric | Formula/Scope | Role |
|---|---|---|
| **Rule failure rate** | `confirmed_late / eligible_expected` when `FINAL` | Did source data genuinely improve? |
| **Manifest coverage** | `matched_expected_IDs / expected_IDs` | Are records or partitions missing? |
| **Unknown rate** | `unverifiable_eligible / expected_eligible` | How much remains unverified? |
| **Alert rate** | `alert_days / fully_evaluated_days` | Noise level of the policy |
| **Precision** | `TP / (TP + FP)` over reviewed labels | Are alerts worth paging for? |
| **Recall** | `TP / (TP + FN)` over reviewed labels | Are incidents being missed? |
| **FPR** | `FP / (FP + TN)` | False alarms on negative days |
| **Critical recall** | `detected_critical / confirmed_critical` | Safety guardrail effectiveness |
| **Detection delay** | `alert_emitted_at - first_affected_event` | Promptness of detection |
| **Label review lag** | `incident_frozen_at - event_day` | Ground-truth latency |
| **Investigation burden** | Ticket minutes per period | Real on-call cost |
| **Per-segment outcomes** | Cohort rate, coverage, `FP`/`FN` | Are low-volume sources masked? |
| **Audit coverage** | Reproducible policy/evidence runs / all runs | Can decisions be replayed? |

Never take an unweighted average of per-segment rates to infer overall performance. Sum **properly scoped numerators and denominators** or standardize with declared weights.

### 14.3. Late Labels Never Rewrite Decision History

An incident may finish review long after a policy returned `NO_ALERT`. Store two layers of evidence:

~~~text
event_day / source_snapshot / event_manifest
original_policy_id / original_decision / decision_as_of
original_evidence_digest / alert_delivery_id
incident_review_id / incident_label / label_frozen_at
assessment_revision / previous_assessment_ref
~~~

Never pretend operators "already knew" a future incident label. When review updates a label, create an **audited assessment revision** without overwriting previously emitted alert decisions.

### 14.4. Alerts Drop While a Critical FN Occurs

If alert count drops 30% while late rates stay flat and a bug causes a missed critical incident, calibration cannot be declared successful. Halt the rollout, restore the critical path, reconcile affected incidents, inspect source/guardrail evidence, declare severity, roll back if warranted, replay idempotently, and add regression tests.

### 14.5. Policy-Editing and Labeling Permissions Must Be Separated

Never give the same actor unchecked authority to alter thresholds, incident labels, raw metrics, and golden expected values. Enforce least privilege, peer review, policy digests, approvals, audit trails, and access-controlled evidence stores. Never leak raw customer IDs or PII into unnecessary logs or chat.

### 14.6. Controlled Improvement Loop

~~~mermaid
flowchart TD
    A["Freeze history and reviewed labels"] --> B["Profile cohorts, trend and seasonality"]
    B --> C["Choose candidates on TRAIN"]
    C --> D["Apply business cost and guardrails"]
    D --> E["Score frozen VALIDATION"]
    E --> F{"Evidence and uncertainty sufficient?"}
    F -->|No| G["Investigate or gather new evidence"]
    F -->|Yes| H["Shadow, canary and approve"]
    H --> I["Monitor FP, FN, latency and DQ facts"]
    I --> J{"Critical miss or regression?"}
    J -->|Yes| K["Rollback, incident and remediation"]
    J -->|No| L["Scheduled controlled baseline update"]
    G --> A
    K --> A
    L --> A
~~~

When refreshing a baseline, record **window, reference distribution, rule version, and review decision**. Never continuously absorb unfixed incidents into a "new normal." Confirmed incidents may be excluded from statistical baseline samples per policy, **yet must never be omitted from quality and incident-impact reports**.

## 15. Anti-Patterns to Avoid

### 15.1. Loosening Thresholds Until Dashboards Turn Green

If source latency doubles, raising the threshold to get fewer alerts hides a real regression. Investigate producers, partition lag, schemas, references, intermittent feeds, and consumer impact.

### 15.2. Deriving Incident Labels From the Old Threshold

If `incident_confirmed` is merely an alias for `old_alert`, backtesting becomes a circular proof that the old threshold is right. Labels require independent review, including sampling negative days that never fired alerts.

### 15.3. Tuning Thresholds on VALIDATION and Still Calling It Holdout

Adding extra thresholds or critical guards only after seeing `V20` and reporting results as independent verification is data snooping. Require a **fresh holdout or prospective shadow**, and disclose retrospective analyses explicitly.

### 15.4. Treating UNKNOWN or NOT_RUN as TN

Missing partitions or checker errors disappearing from scores artificially shrink `FP` counts. The scope gate must go **`HOLD`**, backed by operational alerts whenever evaluation fails to run.

### 15.5. Using Observed Counts as the Denominator When Records Drop

Observing 500 of 1,000 expected events is not full coverage. Never report `late/observed` as a final late rate when the manifest is incomplete.

### 15.6. Letting Aggregate Rates Mask Critical Incidents

`V20` has a `1.7%` rate and `critical=1`; a standalone `>2%` threshold misses it. Critical escalation must stay independent of aggregate rate thresholds, properly versioned and audited.

### 15.7. Concluding From One Season or Small Cohort

`TRAIN=12` and `VALIDATION=8` only illustrate mechanics. They provide no guarantee on production CIs or recall, especially for low-traffic tenants, long tails, or holidays. Multi-season data, segment coverage, and uncertainty reporting are mandatory.

### 15.8. Confusing Fewer Alerts With Fewer DQ Failures

Alert count measures detection behavior; `late_count` is a DQ fact. Fewer `FP`s ease on-call load yet do nothing by themselves to improve source completeness, validity, accuracy, consistency, uniqueness, or timeliness.

### 15.9. Changing Comparators or Units Without Versioning

`0.02` as a fraction differs from `2` percent; `>` differs from `>=`. Policies must specify units, comparators, rounding, thresholds, effective timestamps, and full change history.

### 15.10. Claiming Causal Impact From Offline Backtesting

Offline backtests replay static history; they do not prove on-call remediation, traffic, or data behavior stays unchanged post-deploy. Properly designed shadow/canary runs with clear scope limitations are required.

## 16. Hands-On Exercises

### Exercise 1 — Distinguish Alert Thresholds from Validity Rules

A system enforces `order_id IS NOT NULL` while alerting when late rate exceeds `2%`. Can you raise the threshold to `5%` to make `NULL` `order_id` rows valid?

### Exercise 2 — Grain and Eligible Population

A metric counts late events per UTC day, yet the source delivers one event ID three times due to retries. Which grain, identity, and denominator should compute the final late rate?

### Exercise 3 — Non-FINAL Source

Expected `1,000` events, observed `1,000`, `confirmed_late=20`, `unknown=200`, `source_final=false`. May the system emit `NO_ALERT` under threshold `>2%`?

### Exercise 4 — UNKNOWN Even When Source Is FINAL

Keep all numbers from Exercise 3 but set `source_final=true`. Can you compute a final late rate and declare `PASS`/`NO_ALERT`?

### Exercise 5 — `>` vs `>=`

`T09` has `30` late events out of `1,000` (`3%`). How do `rate > 3%` and `rate >= 3%` differ in their decisions?

### Exercise 6 — Compute TP/FP/FN/TN on TRAIN for `>1%`

Using the 12 `TRAIN` days table, count alerted incidents, alerted non-incidents, missed incidents, and quiet non-incidents.

### Exercise 7 — Precision, Recall, and Alert Rate for `>1%`

From Exercise 6, calculate precision, recall, false-positive rate, and alert fraction.

### Exercise 8 — Score `>2%` on TRAIN

Which days trigger `>2%`? Compute `TP`/`FP`/`FN`/`TN` and weighted cost with `FP=2`/`FN=10`.

### Exercise 9 — Score `>3%` on TRAIN

Which days trigger? Why can precision hit `100%` while the policy remains unacceptable?

### Exercise 10 — Select Threshold on TRAIN

Among `>1%`, `>2%`, and `>3%`, apply `cost = 2FP + 10FN` and constraint `FN = 0` to choose. May you inspect `VALIDATION` labels to revise your choice?

### Exercise 11 — Compute Alert Reduction

Old `>1%` produces 9 alert days on `TRAIN`, while new `>2%` produces 5. How many alerts dropped, and by what percentage?

### Exercise 12 — Compute False-Positive Reduction

`FP` falls from `5` to `1`. What are the absolute and relative reductions? Does that mean source data errors dropped?

### Exercise 13 — Labels Independent of Threshold

`T08` is `2.5%` late with no incident; `T07` is `2.2%` late with an incident. Can any single threshold on late rate distinguish them cleanly?

### Exercise 14 — Baseline Median

The eight non-incident `TRAIN` days have rates `0.4; 0.7; 0.9; 1.2; 1.2; 1.5; 1.8; 2.5` (%). Compute the median.

### Exercise 15 — Median Absolute Deviation

Compute the `MAD` across the eight rates in Exercise 14, plus `median + 3 × MAD` in percentage points.

### Exercise 16 — Continuous p95

Using `percentile_cont(0.95)` over the eight sorted rates from Exercise 14, what is the interpolated value?

### Exercise 17 — p95 Threshold vs Incidents

If you deploy `>2.255%` from non-incident `TRAIN` p95, would it miss `T07 = 2.2%`? Why is p95 not automatically optimal?

### Exercise 18 — Validate `>1%`

Identify which days among `V13..V20` alert when `rate > 1%`. Compute `TP`/`FP`/`FN`/`TN`.

### Exercise 19 — Validate Standalone `>2%`

Which days alert? Compute `TP`/`FP`/`FN`/`TN` and cost.

### Exercise 20 — Why Is `V20` Special?

`V20` has `17/1000 = 1.7%` late and `critical_count = 1`. Why does standalone `>2%` miss it, and what condition must a safe policy include?

### Exercise 21 — Validate Policy With Critical Guardrail

Compute `TP`/`FP`/`FN`/`TN`, alert count, precision, recall, and cost for `>2% OR critical > 0`.

### Exercise 22 — Compare Costs Across TRAIN and VALIDATION

Rate-only `>2%` outperforms `>1%` on `TRAIN` yet performs worse on `VALIDATION`. Explain using exact labels and cost numbers.

### Exercise 23 — Risk of Adding Guardrails After Viewing Holdout

If the ops team adds the critical guardrail only after inspecting `V20`'s label, can `V20`'s outcome still count as an independent validation? What is the right fix?

### Exercise 24 — Missing Label Creating Artificially Better Scores

Delete `T07`'s incident label. Why is it invalid to report 11-day scores as though the 12-day check stayed intact?

### Exercise 25 — UNKNOWN Making False Positives Disappear Artificially

`T08` is a false positive for `>2%`. If `T08` turns `unknown` and drops from scoring, what does `FP` become? Does that represent real improvement?

### Exercise 26 — Different Source Snapshots or Rule Versions

One day uses `late > 10 minutes` while others use `late > 5 minutes`. Can they share a single historical backtest without segmentation or normalization?

### Exercise 27 — Delayed Review Labels

`T12` incident confirmation completes at `08:00 UTC` on Nov 13, and candidate selection runs at `09:00` that day. Can `T12` be used in `TRAIN`? What if the label froze on Nov 14 instead?

### Exercise 28 — Differences Between TRAIN, VALIDATION, and LIVE

Explain why `LIVE` Nov 21 cannot enter the confusion matrix and why you must not keep re-picking candidates on `VALIDATION`.

### Exercise 29 — Impact of Segment Mix Shift

Day A: `WEB 900/late 9`, `PARTNER 100/late 5`; Day B: `WEB 300/late 3`, `PARTNER 700/late 35`. Compute aggregate rates and state what happened to each channel's internal quality.

### Exercise 30 — Simpson / Composition Effect

A dashboard reports late rate rising from `1.4%` to `3.8%`. Which additional pieces of evidence are needed before concluding individual source pipelines degraded?

### Exercise 31 — False-Positive Cost vs False-Negative Cost

If `FP` cost rises from `2` to `5` while `FN` stays `10`, recalculate costs for all three `TRAIN` thresholds. Does the winning candidate necessarily change?

### Exercise 32 — Changing Missed-Incident Cost

If `FN` cost rises from `10` to `30` while `FP` cost stays `2`, how do the three `TRAIN` candidates score? Which threshold is cheapest on the fixture?

### Exercise 33 — Accuracy on Imbalanced Data

If 99 out of 100 days have zero incidents, what accuracy does an always-`NO_ALERT` policy get? Why is that inadequate for safety assessment?

### Exercise 34 — Rate With Zero Denominator

A segment has zero eligible events for the day. What must be reported when precision, recall, or late rate encounters a zero denominator?

### Exercise 35 — Rule Facts Must Not Be Altered

A day records `25` confirmed late out of `1,000`, so `>3%` does not alert. Can you delete those 25 failures or report `PASS` data quality?

### Exercise 36 — Shadow Mode and Duplicate Alerts

If old and new policies both page on the same event, what operational failure occurs? How should shadow mode execute?

### Exercise 37 — Non-Representative Canary

If you canary solely on `WEB` (1% late) and roll out straight across `PARTNER` (5% late), what is the risk? What canary design is better?

### Exercise 38 — Rollback and Version History

Policy `v2` rolls back to `v1`. May you `UPDATE`/delete historical `v2` evaluation decisions? Must suppressed old-only alerts be reconciled?

### Exercise 39 — Distinguishing Better Detection From Better DQ

`FP` drops 80% while source `confirmed late-count` stays flat. What is the accurate statement about calibration vs source quality?

### Exercise 40 — Designing Production Calibration End-to-End

You oversee `DATA_QUALITY` over a full year of multi-tenant data with late events, missing partitions, delayed incident reviews, critical feeds, and seasonality. Design the full pipeline covering threshold selection, versioning, guardrails, offline validation, shadow/canary, monitoring, audit, privacy, rollback, and business impact measurement.

### Answers and Guidance

1. **No.** `order_id` required is a validity/completeness rule backed by a data contract; alert thresholds control paging behavior only and never rewrite raw records or rule verdicts.
2. Grain is **one logical `event_id`**, counting at most one effect after deduplication/versioning. The denominator is **expected eligible IDs from an independent manifest** per UTC day once source is `FINAL` and `unknown=0`.
3. **No.** Source is non-`FINAL` with 200 `UNKNOWN` events; `L21` must return `HOLD_NOT_FINAL` with `NULL` final rate rather than `NO_ALERT` based on `20/1000 = 2%`.
4. **Not yet.** Having 200 `UNKNOWN` puts it in `HOLD_UNKNOWN_EVIDENCE` despite `source_final=true`; resolve evidence gaps before issuing a binary decision.
5. **`>3%` stays silent** because `30/1000 = 3%` is not strictly greater than `3%`; **`>=3%` alerts**. The comparator is part of the versioned policy contract.
6. **`TP=4, FP=5, FN=0, TN=3`**. Incident days `T07`/`T09`/`T10`/`T12` all alert; non-incident false alerts occur on `T04`/`T05`/`T06`/`T08`/`T11`.
7. Precision **`4/9 ≈ 44.44%`**; recall **`4/4 = 100%`**; FPR **`5/8 = 62.5%`**; alert rate **`9/12 = 75%`**.
8. `>2%` alerts on **`T07, T08, T09, T10, T12`**: `TP=4, FP=1` (`T08`), `FN=0, TN=7`, cost **`2 × 1 = 2`**.
9. `>3%` alerts on **`T10, T12`**: `TP=2, FP=0, FN=2` (`T07`, `T09`), `TN=8`; precision is 100% yet recall is 50%, cost **20**, failing `FN=0` on `TRAIN`.
10. Select **`>2%`** (`cost=2, FN=0`), beating `>1%` (`cost=10`) and `>3%` (`cost=20`). Never inspect `VALIDATION` labels while choosing the candidate.
11. **4 fewer alerts**; relative drop **`4/9 ≈ 44.44%`**. This measures alert frequency reduction, not fewer incidents.
12. **`FP` drops by 4**, relative **`4/5 = 80%`** on `TRAIN`. Source data and `late_count` never changed—only alert classification on the fixture changed.
13. No single threshold on aggregate rate cleanly separates `T07` (2.2%, incident) from `T08` (2.5%, no incident) since the higher rate had no incident. Additional impact/causal evidence is needed.
14. Median of the eight sorted rates is the average of positions 4 and 5: **`(1.2 + 1.2) / 2 = 1.2%`**.
15. Absolute deviations from `1.2%`: `[0.8, 0.5, 0.3, 0, 0, 0.3, 0.6, 1.3]` percentage points. Sorted: `[0, 0, 0.3, 0.3, 0.5, 0.6, 0.8, 1.3]`; `MAD = (0.3 + 0.5) / 2` = **`0.4` percentage points**. `Median + 3 × MAD` = **`2.4%`**.
16. With `n=8`, 0-based interpolated index `(n−1) × 0.95 = 6.65`: `0.65` between `1.8%` and `2.5%` → **`2.255%`**.
17. **Yes**, `2.2%` does not exceed `2.255%`; p95 describes baseline dispersion rather than optimizing `FN`/`FP` costs directly, and small `n` yields wide uncertainty.
18. `>1%` alerts on **`V14, V15, V16, V17, V18, V19, V20`**: `TP=4` (`V16`, `V18`, `V19`, `V20`), `FP=3` (`V14`, `V15`, `V17`), `FN=0, TN=1` (`V13`).
19. `>2%` alerts on **`V16, V17, V18, V19`**: `TP=3, FP=1` (`V17`), `FN=1` (`V20`), `TN=3` (`V13`, `V14`, `V15`), cost **`2 + 10 = 12`**.
20. `1.7%` stays under `2%`, so rate-only returns `NO_ALERT`. An **independent critical guardrail `verified_critical_count > 0`** forces escalation on `V20` regardless of aggregate rate.
21. **`TP=4, FP=1, FN=0, TN=3`**, `5` alerts, precision **`4/5 = 80%`**, recall **`4/4 = 100%`**, cost **2**. Guardrail was defined upfront prior to checking holdout.
22. On `TRAIN`, `>2%` costs `2` vs old `10`; on `VALIDATION`, rate-only `>2%` costs `12` vs old `6` due to missing **`V20`**. Keeping the critical guardrail preserves validation cost `2` in the fixture; never remove safety guardrails when raising thresholds.
23. **No.** Holdout was used to tune the policy via `V20`'s label; a fresh holdout or prospective shadow/canary is needed. In this fixture, the guardrail was pre-declared upfront.
24. Losing `T07` shrinks `TRAIN` to 11 labelled-ready days and removes an incident from `FN`/`TP`. **`HOLD_INCOMPLETE_SCOPE`**; never compare partial scores against the 12-day oracle.
25. Removing `T08` drops `>2%`'s `FP` from `1 → 0` and cost `2 → 0`, yet evaluates only 11 days—**reduced evidence**, not genuine false-alarm reduction. Split gate holds.
26. **Not directly.** 5-minute and 10-minute lateness rules measure different definitions and numerators; backfill/normalize onto the same `rule_version` or analyze separately with a bridge reconciliation.
27. Frozen at `08:00` prior to `09:00` selection means **`T12` is valid in `TRAIN`**. If frozen on Nov 14, the label was unknown at the Nov 13 decision cutoff: exclude it as `LABEL_UNKNOWN`/`HOLD`.
28. `LIVE` is non-`FINAL`, has 200 unknowns, and lacks labels, so no final `TP`/`FP`/`FN`/`TN` exist. `VALIDATION` is an independent check; iteratively re-picking candidates on it creates data snooping.
29. Day A: **`(9+5)/(900+100) = 14/1000 = 1.4%`**; Day B: **`(3+35)/(300+700) = 38/1000 = 3.8%`**. `WEB` stays 1% and `PARTNER` stays 5%; only segment mix changed.
30. Inspect **per-segment numerators/denominators, weights, traffic, schema/rule versions, source/unknown coverage, SLAs, event-time mix, and independent incidents** before diagnosing pipeline degradation.
31. With `FP=5, FN=10`: `>1%` = **`5 × 5 = 25`**, `>2%` = **`1 × 5 = 5`**, `>3%` = **`2 × 10 = 20`**. On the fixture `>2%` still wins, though real policies also enforce explicit constraints.
32. With `FP=2, FN=30`: `>1%` = **`10`**, `>2%` = **`2`**, `>3%` = **`60`**. `>2%` stays lowest in `TRAIN`; critical safety rules are never traded off against cost.
33. Always-`NO_ALERT` scores **`99/100 = 99%` accuracy** yet **`0/1 = 0%` recall** on rare incidents, risking severe impact.
34. **`N/A`/undefined**—never collapse `0/0` into `0%` or `100%`; report sample size `0` and apply explicit fallback/roll-up policy.
35. **No.** Rule-level late events remain `25` (`2.5%`); alert `OFF` under `>3%` never turns the source into `PASS` or erases affected IDs.
36. Duplicate pages inflate on-call fatigue and tickets and can multiply downstream side effects. Shadow evaluates both policies while **only the incumbent policy emits pages**, with the shadow policy logging evidence only.
37. `WEB` is unrepresentative of `PARTNER`; false-alert budgets, baselines, and critical impact can differ. Canaries require source/traffic/weekday stratification, minimum samples, safety guardrails, and rollback readiness.
38. **Never `UPDATE` or delete `v2` history.** Retain versioned policy/evaluation/delivery logs, review **old-only suppressed alerts**, and avoid duplicate paging when replaying post-rollback.
39. The detector now produces **fewer `FP`s on identical inputs** (valuable operationally), while **source late failures did not drop**. Report both metrics separately rather than claiming source quality improved.
40. Lock **source/manifest/label/rule versions**, split chronologically into `TRAIN`/`VALIDATION`, keep non-`FINAL`/unknown periods `HOLD` via scope guards; profile cohorts, seasonality, `MAD`/quantiles, and independent impact labels; choose thresholds via costs, minimum recall, and immutable critical rules; audit confusion/decisions with SQL/Java golden and mutation tests; run shadow/canary, check idempotent alert delivery and detection delay; monitor DQ facts, `FP`/`FN`, label lags, and customer impact; enforce policy approvals, PII protection, and version-safe rollback.

## 17. Threshold Calibration Checklist in DATA_QUALITY

- [ ] Defined the **target problem to reduce**: `FP`, `FN`, detection delay, on-call burden, or impact.
- [ ] Separated **rule validity, alert threshold, SLO, critical guard, and release gate**.
- [ ] Never used alert thresholds to mutate raw source facts or mask rule-level `FAIL`.
- [ ] Specified **business entity, source, grain, event-time window, and timezone**.
- [ ] Built an **independent expected-ID manifest** reconciling missing, extra, and duplicate IDs.
- [ ] Recorded source snapshot, reference snapshot, metric/rule version, and `evaluation_as_of`.
- [ ] Consistently defined numerator, denominator, and eligible/N/A populations.
- [ ] Non-`FINAL`/`UNKNOWN` days are never scored as binary `PASS`/`NO_ALERT`.
- [ ] Retained `ERROR`/`NOT_RUN` statuses whenever checkers fail to finish, never defaulting to `TN`.
- [ ] Incident labels come from **independent review**, not generated from the old threshold.
- [ ] Labels carry review evidence, version, and `frozen_at` locked prior to decision cutoff.
- [ ] History includes **negative days** to avoid selection/survivorship bias.
- [ ] Split `TRAIN`/`VALIDATION` chronologically without mixing or tuning on holdout.
- [ ] Recorded candidate list, comparison operator (`>` or `>=`), units, and rounding rules.
- [ ] Profiled median/MAD/quantiles, seasonal effects, and cohort distributions.
- [ ] Did not treat p95 as ground truth or a universally safe cutoff.
- [ ] Collected adequate observations/labels and reported uncertainty and sample sizes.
- [ ] Computed `TP`/`FP`/`FN`/`TN` confusion matrices per candidate on `TRAIN`.
- [ ] Computed precision/recall/FPR/alert rate with **accurate denominators**.
- [ ] Reported `N/A` on zero denominators instead of fabricated success rates.
- [ ] Reviewed `FP`/`FN` cost weights with the business rather than treating fixture `2`/`10` as real.
- [ ] Locked recall/`FN` and critical safety constraints **prior to threshold selection**.
- [ ] Never disabled critical guardrails when tuning aggregate thresholds.
- [ ] Added boundary tests for `>` vs `>=`, percent vs fraction, and rounding precision.
- [ ] Applied train-only selection and gave the chosen policy an immutable ID.
- [ ] Used `VALIDATION` solely to **verify** the selected policy, never to re-select.
- [ ] Acquired a **fresh holdout or prospective shadow** if holdout inspired policy changes.
- [ ] Maintained a literal, independent golden oracle for confusion matrices and affected IDs.
- [ ] Added mutation tests for missing labels, missing manifests, non-`FINAL` sources, and rising unknowns.
- [ ] Added mutation tests for dropped/masked critical signals and metric rule version drift.
- [ ] Prevented dropped days from making `FP`/`FN` appear artificially better.
- [ ] Never claimed fewer alerts mean fewer incidents or fewer source defects.
- [ ] Analyzed mix shifts, holidays, weekdays, seasons, sources, and new traffic.
- [ ] Monitored per-segment diagnostics with minimum sample denominator bounds.
- [ ] Captured severity and customer impact context beyond daily incident counts.
- [ ] Ran shadow on identical immutable inputs without emitting duplicate pages.
- [ ] Executed canary over representative sources/tenants/traffic with a rollback plan.
- [ ] Kept critical escalation active even while aggregate late rates stay `HOLD`.
- [ ] Measured detection delay, alert deliveries, investigation burden, and business impact.
- [ ] Tracked unknown rate, manifest coverage, and rule execution inventory.
- [ ] Configured automated/manual stop rules on critical misses, `FN` spikes, or DQ fact divergence.
- [ ] Stored policy artifact version, source/label evidence digests, approvals, and owner.
- [ ] Ensured rollback preserves finalized alert-decision and evaluation history.
- [ ] Enforced idempotent alert delivery and reviewed old-only suppressed alerts.
- [ ] Separated permissions so threshold reviewers cannot unilaterally rewrite incident labels or goldens.
- [ ] Protected sensitive data using secure evidence pointers and access-controlled audit logs.
- [ ] Maintained a periodic review cadence and versioned baseline updates without normalizing incidents.
- [ ] Reported backtest metrics explicitly as **offline**, making no unproven causal claims.
- [ ] Verified all other DQ dimensions alongside the central timeliness metric.

**Conclusion:** **Impact assessment and historical threshold calibration** must start with **an exact metric contract, population, evidence-backed incident labels, and chronological splitting**, then compare thresholds using **TP/FP/FN/TN, business cost, safety constraints, and uncertainty**. The fixture shows **`>2%`** cuts `FP` on `TRAIN` versus **`>1%`**, yet standalone **`>2%`** misses incident `V20` on `VALIDATION`; keeping the **upfront critical guardrail** is what protects severe low-rate incidents. The non-`FINAL` `LIVE` day must `HOLD` rather than masquerading as "no alerts." Together, SQL/Java, golden oracles, shadow/canary runs, audits, and rollback prove a policy change **improves detection** without distorting the truth about source data quality.
