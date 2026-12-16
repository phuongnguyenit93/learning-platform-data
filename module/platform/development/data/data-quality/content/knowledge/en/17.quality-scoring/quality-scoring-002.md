# Normalizing Indicators Before Aggregating Scores

A dataset has **97% completeness**, **100 duplicate records**, **p95 latency of 13 minutes**, and **98% accuracy within a verified sample**. Can we simply add these four numbers and average them to produce a **data quality score**? No: these numbers have **different units**, **different denominators**, **different good/bad directions**, and **different confidence levels**.

Even when everything is converted to a 0–100 scale, a high average score can still mask a critical defect: payment data might score very well across five dimensions yet **have no transaction key reconciliation at all**. Therefore, the work before aggregation is not merely converting to percentages; it is building **measurement contracts, semantically meaningful normalization functions, policies for missing indicators, and blocking gates for mandatory rules**.

This lesson is in the **Quality Scoring** chapter of the **DATA_QUALITY** module. Within the module's scope, data is evaluated across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than format checks alone. Learners practice data profiling, building rules and metrics, anomaly detection, handling bad records, pipeline monitoring, and quality control using **SQL/PostgreSQL and Java**. The focus of this lesson is **reproducibly normalizing metrics before computing a composite score**.

> **Principle:** Metrics sharing the same `[0,1]` scale are not automatically **comparable**. They must also share the same data scope, observation window, denominator contract, semantic direction, measurement status, and rule version.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **raw counts**, **unit-bearing metrics**, **normalized scores**, **dimension scores**, and **composite scores**.
2. Design a metric contract specifying **grain, numerator/denominator, cutoff time, thresholds, good/bad direction, confidence, weight, and version**.
3. Convert **good rates**, **bad rates**, and **lower-is-better quantities** onto `[0,1]` without losing meaning.
4. Explain why **percentages, defect row counts, minutes, and verified sample rates** must not be summed directly.
5. Distinguish states: **measured**, **not applicable**, **no data**, **not final**, **unverified evidence**, and **gate violation**.
6. Compute weighted scores and enforce **hard quality gates** independently of the average.
7. Use PostgreSQL SQL to store contracts, normalize metrics, verify coverage, and compute composite results defensively.
8. Use Java 17+ and `BigDecimal` to implement the same formulas, handle invalid values, and validate weights.
9. Detect denominator errors, inverted metric directions, scope mismatches, missing evidence, double counting, and metric drift.
10. Solve worked exercises, including cases where a **high composite score must still be BLOCKed**.

## 2. Five Layers of a Scoring System

A scoring pipeline should be separated into five layers:

```text
Raw / curated data + manifests + source evidence
                     │
                     ▼
              1. Data profiling
   row counts, NULLs, duplicate keys, rule failures,
   timestamps, distributions, verified samples
                     │
                     ▼
           2. Metric calculation
  numerator, denominator, units, scope, as_of
                     │
                     ▼
        3. Metric validation + normalization
  status + score in [0,1] + raw metric + reason
                     │
                     ▼
       4. Dimension scores + weighted aggregate
  completeness / validity / accuracy / consistency /
  uniqueness / timeliness
                     │
                     ├────► 5a. Hard rules / SLA gate
                     │            │
                     └────────────┴────► release decision
                                 PASS / REVIEW / BLOCK /
                                 NOT_MEASURABLE
```

Terminology:

| Layer | Example | Should It Be Mixed With Other Layers? |
|---|---|---|
| **Raw count** | 100 duplicate rows in 10,000 rows | Do not add to 97% or 13 minutes. |
| **Raw metric** | Duplicate-excess rate = 1% | Has a defined unit/direction and denominator. |
| **Normalized metric score** | Uniqueness score = 0.99 | Good scale `0` to `1`, per **published function**. |
| **Dimension score** | Uniqueness = 0.99 | Can combine multiple metrics **within the same dimension** via explicit rules. |
| **Overall score** | 96.45/100 | Valid only within policy scope; never replaces gate status. |

**0 means "lowest quality under the approved normalization function"; 1 means "best under that function."** It does not inherently represent the **probability that data is true**. A score of 0.98 does not mean every decision based on the data is 98% likely to be right.

## 3. Six Quality Dimensions Have Different Yardsticks

The following table gives measurement examples; each dimension may require **multiple rules**, not just one metric.

| Dimension | Illustrative Raw Metric | Direction | Denominator Caveat |
|---|---|---|---|
| **Completeness** | `present_required_fields / expected_required_fields` | Higher is better | Denominator must include **expected** fields/records. |
| **Validity** | `valid_values / values_checked` | Higher is better | `values_checked` requires consistent schema/rule and scope. |
| **Accuracy** | `verified_correct / verified_sample_size` | Higher is better | Verified sample; requires representative sampling design. |
| **Consistency** | `inconsistent_pairs / eligible_compared_pairs` | Lower is better | Include only pairs where both sides are eligible for comparison. |
| **Uniqueness** | `duplicate_excess_rows / eligible_rows` | Lower is better | Business key + grain must be defined upfront. |
| **Timeliness** | `p95_publication_latency_ms` | Lower is better | Start/end timestamps, cutoff, and units must be consistent. |

**Do not assume one metric fully represents an entire dimension.** For example, a high `valid_values/values_checked` rate does not guarantee cross-table relationships hold; a good `p95 latency` may still miss a critical release window. Production systems must tie each metric to **consumer, rule, and impact**.

### 3.1. Distinguishing Percentages and Ratios

- `97%` may be stored as `0.97` on a `0–1` scale or `97` on a `0–100` scale.
- `duplicate_rate = 0.01` is **1% excess rows**, not 0.01%.
- `13 minutes` is a duration and cannot be compared directly to `0.97`.
- `95th percentile = 13 minutes` does not mean the same thing as **13% late records**.
- `missing_rows = 100` does not convey severity without knowing whether expected data is 200 or 20 million rows.

Contracts must specify `raw_unit`, `normalized_unit`, `direction`, and exact formulas to prevent 100x, 1,000x, or 60,000x unit errors.

## 4. Metric Contracts: Normalization Starts Before Formulas

Example metric specification:

```text
metric_id: completeness.required_fields
dimension: COMPLETENESS
scope_id: tenant=T1;dataset=order_fact;consumer=finance
grain: (tenant_id, order_id, field_name)
source_snapshot_id: snap-2026-12-10-v1
metric_window: [2026-12-09T00:00:00Z, 2026-12-10T00:00:00Z)
as_of: 2026-12-10T09:00:00Z
raw_measure: 9700 present / 10000 expected
raw_unit: fraction
direction: HIGHER_IS_BETTER
normalization_kind: GOOD_RATE
score_range: [0,1]
weight: 0.25
evidence: manifest + mandatory-field rule result
rule_version: dq-rule-v7
policy_version: score-policy-v1
is_final: true
```

A solid contract must answer at least these questions:

1. **Unit of observation:** A record, a field value, a key pair, a check execution, a release window, or a verification sample?
2. **Scope:** Which source, tenant, dataset, consumer, and run mode?
3. **Timing:** Which window is measured; what `as_of`; is the period closed?
4. **Numerator/denominator:** What exact sets are counted; do rules exclude any records from the denominator?
5. **Unit and direction:** Percent, fraction, count, ms, minutes; is higher or lower better?
6. **Normalization function:** `target/fail` thresholds, clipping, zero handling, decimal precision?
7. **Measurement status:** Is the result backed by evidence, final, and reproducible?
8. **Weight:** Decision authority and rationale for weighting, weight sum, and pass threshold?
9. **Hard gates:** Which defects must block regardless of a high score?
10. **Versioning:** How will changes to rules, sources, thresholds, policies, or formulas affect historical comparability?

### 4.1. Same Metric Name Can Mean Different Things

Two sources both report `completeness=98%`, yet:

- Source A computes `non_null_cells / total_cells`, including optional fields.
- Source B computes `present_mandatory_fields / expected_mandatory_fields`.
- Source C computes `received_rows / expected_rows`.

You cannot merge these three numbers and still call them **the same completeness**. You need `metric_definition_version` and either group **by matching denominator** or keep them as separate metrics.

### 4.2. A Common Cutoff Is a Core Requirement

If completeness is computed at 09:00 while timeliness and uniqueness are computed at 11:00 after a pipeline backfill, the composite score mixes **different data states**. Track:

```text
run_id
scope_id
policy_version
as_of
source_snapshot_id
metric_definition_versions
finalization/manifest evidence
```

Record this metadata on every scoring run—do not store just `96.45`. For mutable data, `as_of` alone is insufficient: you need **immutable snapshots, changelogs, or time travel** to reproduce the original metric.

## 5. Normalizing Good Rates: HIGHER_IS_BETTER

Let numerator `a` be the count of **passing** units and denominator `n` be the count of eligible units checked:

\[
r_{\text{good}}=\frac{a}{n},\qquad 0\le a\le n,\quad n>0
\]

Direct normalization:

\[
s_{\text{good}}=r_{\text{good}}
\]

For example, `9,700/10,000=0.97`, so `score=0.97`, equivalent to 97 points on a 100-point scale.

**Checks required before dividing:**

- `n>0` and both counts have verified evidence.
- `a≥0`, `a≤n`; `a>n` is **invalid data**—never use `LEAST(a/n,1)` to hide bugs.
- The numerator is a **subset** of the denominator by definition.
- No double-counting or missing sources distorting the denominator.
- Snapshot is finalized and rule version is valid.
- `n=0` is **NO_ELIGIBLE_ROWS/NOT_APPLICABLE**, not a default score of 1 or 0.

Systems may design a **target-based score** instead of linear `s=r`—for example, requiring 99% to score 1. However, you must publish the function and semantics: 0.99 will no longer directly mean 99% of data passed. **Never change formulas silently between periods.**

## 6. Normalizing Bad Rates: LOWER_IS_BETTER

Let `b` be the count of **violating** units and `n` be the count of eligible units:

\[
r_{\text{bad}}=\frac{b}{n},\qquad 0\le b\le n,\quad n>0
\]

To put all scores on a "1 is best" convention, invert via:

\[
s_{\text{bad}}=1-r_{\text{bad}}
\]

Example:

```text
duplicate_excess_rows = 50
eligible_rows         = 10,000

duplicate_excess_rate = 50/10,000 = 0.005 = 0.5%
uniqueness_score      = 1 - 0.005 = 0.995 = 99.5/100
```

Do not forget the **definition of excess rows**: if a key has 4 rows, excess rows `=4−1=3`, not 4. When expecting one row per key, this formula measures physically excess records over eligible rows. However, if the business legitimately permits multiple historical rows per key, counting that way will falsely flag valid rows.

### 6.1. Why Not Apply `1−r` to Every Lower-Is-Better Metric?

`p95 latency = 13 minutes` **is not a ratio**. `1−13` produces a meaningless negative number. Similarly, `count_duplicate=100` cannot become `1−100` without a denominator.

Before selecting a formula, classify metrics into:

- `GOOD_RATE`: pass rate, `s = a/n`.
- `BAD_RATE`: defect rate, `s = 1−b/n`.
- `DURATION_LOWER`: lower-is-better duration requiring **target and fail boundaries**.
- `OTHER_DOMAIN_SPECIFIC`: business-owner-approved function with dedicated tests.
- `NON_AGGREGATABLE`: excluded from composite scores until properly normalized.

## 7. Normalizing Durations or Thresholded Quantities

Suppose the metric is **p95 latency from source publication until data is ready for the consumer**, measured in **milliseconds**:

- `target=10 minutes=600,000 ms`: desired threshold met.
- `fail=40 minutes=2,400,000 ms`: at or above this level, score is 0.
- `x`: observed non-negative p95 latency.

An illustrative **piecewise** function:

\[
s_{\text{latency}}(x)=
\begin{cases}
1,&0\le x\le T\\
\dfrac{F-x}{F-T},&T<x<F\\
0,&x\ge F
\end{cases}
\]

where `T=600,000 ms` and `F=2,400,000 ms`, with `F>T`.

If `x=13 minutes=780,000 ms`:

\[
s_{\text{latency}}=\frac{2{,}400{,}000-780{,}000}
{2{,}400{,}000-600{,}000}
=\frac{1{,}620{,}000}{1{,}800{,}000}=0.90
\]

Thus **13 minutes normalizes to 0.90**, yet **13 minutes still breaches the 10-minute target**. If the use case treats `p95≤10 minutes` as a hard SLA, the status must be **BLOCK** even though the timeliness component scored 0.90.

**Do not mistake this illustrative formula for an industry standard.** Setting `F` to four times `T` is just an example; each metric requires target, fail boundaries, and business cost calibration. Across multiple sources, keep timestamp definitions and units consistent; never substitute `MAX(latency)` for `p95` or average per-batch `p95` values and call it period-wide `p95`.

### 7.1. Lower-Is-Better Metrics That Are Not Durations

Examples:

- Number of missed release windows.
- Matching error cost.
- Referential key violation count.
- Reconciliation monetary discrepancy.

Do not force the duration function above onto metrics with **discontinuous thresholds or regulatory significance**. A single missing payment transaction may require an immediate **BLOCK**, rather than "normalizing to 0.99 because total event volume is huge."

### 7.2. Never Pick Min–Max From the Current Batch Alone

A familiar normalization:

\[
s=\frac{x-\min(x)}{\max(x)-\min(x)}
\]

can work for single-batch visualization, but is **dangerous for quality scoring** if min and max are taken **from the current batch**:

- A dataset's score can change even when its own quality hasn't changed, simply because another dataset changed.
- When all values are equal, the denominator becomes 0.
- The worst dataset is always forced to 0 or 1 depending on direction, **independent of actual SLAs**.
- Two periods using different min/max bounds cannot be compared.

If using min–max, use **fixed, versioned reference bounds, explicit direction, and out-of-range handling**—or better yet, **approved business thresholds**.

## 8. Normalization Must Check Measurement Status

| Status | Meaning | Include in Composite? |
|---|---|---|
| `OK` | Valid raw metric, final snapshot, verified evidence, valid function | Yes, per policy. |
| `MISSING_METRIC` | Required metric result is absent | **No**; composite status `NOT_MEASURABLE`. |
| `NO_ELIGIBLE_ROWS` | Zero denominator for a rate metric | **No** if contract requires measurement; may be `NOT_APPLICABLE` under approved scope. |
| `NOT_FINAL` | Data not yet finalized; records may be missing/late | **No** for official decisions. |
| `UNVERIFIED_EVIDENCE` | Source, reconciliation, sampling, or timestamps unverified | **No**. |
| `INVALID_RAW_METRIC` | Negative, numerator > denominator, wrong unit, or schema mismatch | **No**; handle as measurement error. |
| `INCOMPATIBLE_SCOPE` | Metric from a different period/tenant/snapshot/policy | **No**; do not mix. |
| `NOT_APPLICABLE` | Rule genuinely does not apply per contract | Only under an approved **dedicated weight policy**. |
| `HARD_RULE_FAILED` | Measurement valid, but violates a mandatory rule | Score may be displayed, **but decision is BLOCK**. |

**Never use a single value 0 to mean three different things:** "true quality is 0," "unmeasurable," and "not applicable." They carry completely different consequences.

### 8.1. Risk of Dropping Missing Metrics and Renormalizing Weights

Suppose three dimensions have weights `0.5, 0.3, 0.2`. If the `0.5` dimension is missing and the system computes:

\[
\frac{0.3s_2+0.2s_3}{0.3+0.2}
\]

the result may look **very good**, even though the single most important dimension **was never measured**. That is how scores get "artificially inflated by missing data" when left unchecked.

**Default policy in this lesson:** if any required metric is missing → **`NOT_MEASURABLE`, no official overall score published**. If a dimension is confirmed `NOT_APPLICABLE`, switch to a **different policy version** or weight profile approved for that scope; never silently re-divide weights across remaining metrics.

### 8.2. Never Default Failed Measurements to 0 and Call Them Measured

Setting unverified metrics to 0 can be useful as a **worst-case scenario bound**, provided it is labeled `CONSERVATIVE_BOUND` or `SCENARIO`—**not a measured quality score**. Similarly, replacing `NULL` with 1 under the assumption "no errors seen means pass" is a grave mistake.

## 9. Weighted Aggregation: Right Formula, Right Meaning

With `k` valid normalized scores `s_i∈[0,1]` and non-negative weights `w_i`:

\[
S=\sum_{i=1}^{k}w_i s_i,\qquad
w_i\ge0,\qquad \sum_{i=1}^{k}w_i=1
\]

Display score on a 100-point scale:

\[
\operatorname{QualityScore}_{100}=100S
\]

Example assuming **each dimension is represented by exactly one metric**:

| Dimension | Raw Metric | Normalization | Score `s_i` | Weight `w_i` | Contribution `w_i s_i` |
|---|---|---|---:|---:|---:|
| Completeness | 9,700/10,000 required fields present | `GOOD_RATE` | 0.970 | 0.25 | 0.24250 |
| Validity | 9,600/10,000 values pass rule | `GOOD_RATE` | 0.960 | 0.20 | 0.19200 |
| Accuracy | 196/200 values in verified sample match | `GOOD_RATE` | 0.980 | 0.15 | 0.14700 |
| Consistency | 100/10,000 compared pairs mismatch | `BAD_RATE` | 0.990 | 0.15 | 0.14850 |
| Uniqueness | 50/10,000 excess duplicate rows | `BAD_RATE` | 0.995 | 0.10 | 0.09950 |
| Timeliness | p95 = 13 min; target 10, fail 40 min | `DURATION_LOWER` | 0.900 | 0.15 | 0.13500 |
| **Total** | | | | **1.00** | **0.96450** |

Result:

\[
S=0.9645,\qquad\operatorname{QualityScore}_{100}=96.45
\]

**Important note:** `0.9645` is a **policy-defined composite index**, not "96.45% of records are correct" or "the probability that data is right is 96.45%."

### 9.1. A Score of 96.45 Can Still Be BLOCKed

In the same example, suppose the finance consumer requires:

```text
Critical timeliness rule:
  p95_publication_latency_ms <= 600000  (10 minutes)
```

Observed `780000 ms` = 13 minutes → **violates mandatory SLA**. Decision:

```text
weighted_quality_score = 96.45/100
metric_status          = all six measured
critical_sla_status    = FAIL
release_decision       = BLOCK
```

Never use a high average score to **compensate** for late data on a deadline-critical decision. Display **score and decision** as **two separate outputs**.

### 9.2. Weights Are Not Statistical Denominators

Completeness's weight of 0.25 indicates **policy priority**, not that completeness is measured over 25% of total records. Each metric keeps its own denominator. When weights are set by consumer risk, record the approver and sensitivity analysis results.

**Common mistake:** Assigning a high weight to an easy-to-pass metric with large volume and treating that as proof of high overall quality. Weights must reflect **risk and usage purpose**, not ease of measurement.

## 10. Aggregate by Row/Batch Before or After Computing Rates?

### 10.1. Period-Wide Rates Must Sum Numerators and Denominators

Two batches with validity data:

| Batch | Passed | Checked | Validity |
|---|---:|---:|---:|
| A | 990 | 1,000 | 99% |
| B | 80 | 100 | 80% |

Taking the simple average of the two rates:

\[
(99\%+80\%)/2=89.5\%
\]

The true rate **across all checked rows** when each row carries equal weight:

\[
r_{\mathrm{pooled}}=\frac{990+80}{1000+100}
=\frac{1070}{1100}\approx97.2727\%
\]

These two calculations answer different questions:

- **89.5%:** A **typical batch**, weighting each batch equally.
- **97.27%:** A **typical checked row/value**, weighting each row equally.

If the goal is overall row-level quality, use **total numerator / total denominator**, not an average of batch percentages. For metrics broken down by merchant/tenant, state explicitly whether each **entity** or each **record** carries equal weight.

### 10.2. Never Average Percentiles

You cannot compute a period-wide `p95` by averaging daily or per-source `p95` values. You need:

- Raw latency data or distribution structures/sketches that support exact or bounded-error quantile merging.
- Clear rules for time windows, missing timestamps, late events, and counting each event once.
- A clear distinction between the percentile over **all events** and the average of per-**release** percentiles.

A reporting system that only stores daily p95s cannot accurately reconstruct monthly p95 via `AVG(daily_p95)`. If only summaries exist, record **AGGREGATION_UNSUPPORTED** or collect raw/distribution sketches.

### 10.3. One Row Can Violate Multiple Rules

If one row both lacks a required field and has an invalid format, adding `missing_rows+invalid_rows` **double-counts that row**. To measure the rate of **records with at least one defect**, use `COUNT(DISTINCT business_key)` or flag the union at the target grain.

Composite scores across multiple rules must declare them as **separate indicators that can co-occur**, never claiming an arbitrary sum equals total errors or "clean record rate."

## 11. Confidence in Accuracy and Sampled Metrics

True accuracy often requires an **authoritative source of truth** or human-verified sample. In our example, `196/200=98%` accuracy comes from **200 selected and adjudicated cases**.

However:

- If you only sample records that are **easy to reconcile**, 98% may be **biased** relative to the full dataset.
- If the sample is non-random, binomial confidence intervals do not automatically apply to the entire population.
- If all 200 rows come from one merchant or one day, observations are not independent like 200 stratified rows.
- If reviewers disagree or the source of truth is unreliable, you need a separate **adjudication confidence** metric.
- If samples can change after QA, record `sample_id`, `sampling_method`, `source_version`, `gold_label_version`, and `reviewer/decision`.

A rough estimate of uncertainty for an **independent random sample** is:

\[
SE(\hat p)\approx\sqrt{\frac{\hat p(1-\hat p)}{n}}
\]

With `p=0.98` and `n=200`, `SE≈0.0099`, or about **0.99 percentage points**. This approximation does not replace **Wilson intervals or proper survey design** (especially near 0 or 1). Never present `98%` as exact or equal in certainty to checking all 10,000 rows.

### 11.1. Equal Normalized Scores Do Not Imply Equal Certainty

`100/100=1.00` and `1,000,000/1,000,000=1.00` yield the same normalized score yet carry vastly different amounts of evidence. If the 100-row sample was biased, the gap is even wider.

Report alongside the score:

```text
normalized_score
numerator / denominator
population_size / coverage
sample_method / sample_size
confidence_status / uncertainty interval (if available)
evidence_status / source_version
```

**Never report "uncertainty=0" simply because the system did not compute an interval.** Missing estimation is not absolute certainty.

## 12. PostgreSQL: Defining Versioned Policies and Raw Metrics

SQL examples use **PostgreSQL 15+**. Each metric in this lesson is one of `GOOD_RATE`, `BAD_RATE`, or `DURATION_LOWER`. Each dimension has **exactly one metric** in the illustrative policy; production policies may have multiple metrics per dimension, requiring **within-dimension weights** and two-tier aggregation.

### 12.1. Metric Contract Configuration Table

```sql
CREATE TABLE dq_score_metric_contract (
    scope_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    metric_id TEXT NOT NULL,
    dimension TEXT NOT NULL,
    measure_kind TEXT NOT NULL,
    weight NUMERIC(8,6) NOT NULL,
    target_ms NUMERIC(18,3),
    fail_ms NUMERIC(18,3),
    min_required_score NUMERIC(8,6) NOT NULL DEFAULT 0,
    is_critical BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (scope_id, policy_version, metric_id),
    CHECK (dimension IN (
        'COMPLETENESS', 'VALIDITY', 'ACCURACY',
        'CONSISTENCY', 'UNIQUENESS', 'TIMELINESS'
    )),
    CHECK (measure_kind IN (
        'GOOD_RATE', 'BAD_RATE', 'DURATION_LOWER'
    )),
    CHECK (weight > 0 AND weight <= 1),
    CHECK (min_required_score BETWEEN 0 AND 1),
    CHECK (
        (measure_kind = 'DURATION_LOWER'
         AND target_ms IS NOT NULL
         AND fail_ms IS NOT NULL
         AND target_ms >= 0
         AND fail_ms > target_ms)
        OR
        (measure_kind <> 'DURATION_LOWER'
         AND target_ms IS NULL
         AND fail_ms IS NULL)
    )
);
```

**Policy-level checks required:** Weight sum equals 1; all mandatory metrics are present; each metric maps to one dimension; normalization functions and thresholds have owners/approvals; published versions are immutable. Row-level `CHECK` constraints **do not verify the weight sum**.

### 12.2. Raw Metric Observation Table

```sql
CREATE TABLE dq_score_metric_observation (
    run_id TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    metric_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    measured_as_of TIMESTAMPTZ NOT NULL,
    numerator BIGINT,
    denominator BIGINT,
    measured_ms NUMERIC(18,3),
    is_final BOOLEAN NOT NULL,
    evidence_verified BOOLEAN NOT NULL,
    evidence_ref TEXT,
    PRIMARY KEY (run_id, scope_id, policy_version, metric_id),
    FOREIGN KEY (scope_id, policy_version, metric_id)
        REFERENCES dq_score_metric_contract (
            scope_id, policy_version, metric_id
        )
);
```

`numerator` represents **passing** units for `GOOD_RATE` and **violating** units for `BAD_RATE`. `denominator` is the eligible unit count for that metric. For `DURATION_LOWER`, use only `measured_ms` and leave `numerator/denominator=NULL`.

**Do not enforce `numerator/denominator NOT NULL` in DDL** because the system must record **unmeasured** states with reasons; however, during scoring, missing values must be **blocked**. In production, separate duration/rate subtypes and add `metric_definition_version`, `source_manifest_id`, `sample_method`, and evidenced finalization status.

If an observation is missing, the system must catch `MISSING_METRIC` via a `LEFT JOIN` from the contract. **Never query only observations and take `AVG(score)`**, as absent metrics will vanish silently.

## 13. SQL: Normalizing Each Metric With Data Validation

`$1=run_id`, `$2=scope_id`, and `$3=policy_version`.

```sql
WITH joined AS (
    SELECT
        c.scope_id,
        c.policy_version,
        c.metric_id,
        c.dimension,
        c.measure_kind,
        c.weight,
        c.target_ms,
        c.fail_ms,
        c.min_required_score,
        c.is_critical,
        o.run_id,
        o.source_snapshot_id,
        o.measured_as_of,
        o.numerator,
        o.denominator,
        o.measured_ms,
        o.is_final,
        o.evidence_verified
    FROM dq_score_metric_contract AS c
    LEFT JOIN dq_score_metric_observation AS o
      ON o.scope_id = c.scope_id
     AND o.policy_version = c.policy_version
     AND o.metric_id = c.metric_id
     AND o.run_id = $1
    WHERE c.scope_id = $2
      AND c.policy_version = $3
),
validated AS (
    SELECT
        *,
        CASE
            WHEN run_id IS NULL
                THEN 'MISSING_METRIC'
            WHEN is_final IS FALSE
                THEN 'NOT_FINAL'
            WHEN evidence_verified IS FALSE
                THEN 'UNVERIFIED_EVIDENCE'
            WHEN measure_kind IN ('GOOD_RATE', 'BAD_RATE')
             AND (
                numerator IS NULL
                OR denominator IS NULL
                OR numerator < 0
                OR denominator <= 0
                OR numerator > denominator
                OR measured_ms IS NOT NULL
             )
                THEN 'INVALID_RAW_METRIC'
            WHEN measure_kind = 'DURATION_LOWER'
             AND (
                measured_ms IS NULL
                OR measured_ms < 0
                OR numerator IS NOT NULL
                OR denominator IS NOT NULL
             )
                THEN 'INVALID_RAW_METRIC'
            ELSE 'OK'
        END AS metric_status
    FROM joined
),
normalized AS (
    SELECT
        *,
        CASE
            WHEN metric_status <> 'OK' THEN NULL
            WHEN measure_kind = 'GOOD_RATE'
                THEN numerator::NUMERIC / denominator
            WHEN measure_kind = 'BAD_RATE'
                THEN 1 - numerator::NUMERIC / denominator
            WHEN measure_kind = 'DURATION_LOWER'
             AND measured_ms <= target_ms THEN 1::NUMERIC
            WHEN measure_kind = 'DURATION_LOWER'
             AND measured_ms >= fail_ms THEN 0::NUMERIC
            WHEN measure_kind = 'DURATION_LOWER'
                THEN (fail_ms - measured_ms)
                     / (fail_ms - target_ms)
            ELSE NULL
        END AS normalized_score
    FROM validated
)
SELECT
    metric_id,
    dimension,
    measure_kind,
    numerator,
    denominator,
    measured_ms,
    metric_status,
    ROUND(normalized_score, 6) AS normalized_score,
    weight,
    CASE
        WHEN metric_status <> 'OK' THEN NULL
        WHEN is_critical
         AND normalized_score < min_required_score
            THEN 'HARD_GATE_FAIL'
        ELSE 'NO_HARD_GATE_FAILURE'
    END AS metric_gate_status
FROM normalized
ORDER BY dimension, metric_id;
```

### 13.1. Why Use `CASE` and `NUMERIC`?

- `numerator::NUMERIC / denominator` avoids integer division truncation.
- `CASE` checks denominators, negative rates, or rates > 1 **before computing the score**.
- Durations are validated first: missing or negative values do not enter the piecewise function.
- `metric_status` preserves the root reason instead of masking with `COALESCE(score, 1)` or `COALESCE(score, 0)`.
- `ROUND(...,6)` in `SELECT` is for **display only**; internal normalized values remain unrounded before aggregation.

**When data is untrustworthy:** Having `is_final=TRUE` and `evidence_verified=TRUE` on an observation does not automatically prove all timestamps or denominators are right. Those two flags are only valid when backed by real **manifest/reconciliation evidence, rules, and audits**. Outside the query, verify matching source snapshots, scopes, and metric definition versions.

### 13.2. Check Ordering Affects Reason Codes

The query prioritizes `NOT_FINAL` over `INVALID_RAW_METRIC`. To record **all** violations on a metric instead of the first matching reason, use a multi-reason table or independent flags. Do not count multiple reasons on one metric as multiple distinct failing metrics.

`accuracy` rules using verified samples must carry `sampling_method` and `gold_reference_version`; never treat a manually toggled `evidence_verified=TRUE` flag as scientific proof for all scopes.

## 14. SQL: Computing Composite Scores Without Hiding Missing Metrics

To make the sequence clear, the following is a **self-contained query** combining validation, normalization, and aggregation. It uses the same tables and three parameters as Section 13.

```sql
WITH joined AS (
    SELECT c.*, o.run_id, o.source_snapshot_id,
           o.measured_as_of, o.numerator,
           o.denominator, o.measured_ms,
           o.is_final, o.evidence_verified
    FROM dq_score_metric_contract AS c
    LEFT JOIN dq_score_metric_observation AS o
      ON c.scope_id = o.scope_id
     AND c.policy_version = o.policy_version
     AND c.metric_id = o.metric_id
     AND o.run_id = $1
    WHERE c.scope_id = $2
      AND c.policy_version = $3
),
validated AS (
    SELECT *,
        CASE
            WHEN run_id IS NULL THEN 'MISSING_METRIC'
            WHEN is_final IS FALSE THEN 'NOT_FINAL'
            WHEN evidence_verified IS FALSE
                THEN 'UNVERIFIED_EVIDENCE'
            WHEN measure_kind IN ('GOOD_RATE', 'BAD_RATE')
             AND (
                numerator IS NULL OR denominator IS NULL
                OR denominator <= 0 OR numerator < 0
                OR numerator > denominator
                OR measured_ms IS NOT NULL
             ) THEN 'INVALID_RAW_METRIC'
            WHEN measure_kind = 'DURATION_LOWER'
             AND (
                measured_ms IS NULL OR measured_ms < 0
                OR numerator IS NOT NULL
                OR denominator IS NOT NULL
             ) THEN 'INVALID_RAW_METRIC'
            ELSE 'OK'
        END AS metric_status
    FROM joined
),
normalized AS (
    SELECT *,
        CASE
            WHEN metric_status <> 'OK' THEN NULL
            WHEN measure_kind = 'GOOD_RATE'
                THEN numerator::NUMERIC / denominator
            WHEN measure_kind = 'BAD_RATE'
                THEN 1 - numerator::NUMERIC / denominator
            WHEN measure_kind = 'DURATION_LOWER'
             AND measured_ms <= target_ms THEN 1::NUMERIC
            WHEN measure_kind = 'DURATION_LOWER'
             AND measured_ms >= fail_ms THEN 0::NUMERIC
            ELSE (fail_ms - measured_ms)
                 / (fail_ms - target_ms)
        END AS score
    FROM validated
),
summary AS (
    SELECT
        COUNT(*) AS contract_metrics,
        COUNT(DISTINCT dimension) AS contract_dimensions,
        SUM(weight) AS total_weight,
        COUNT(*) FILTER (
            WHERE metric_status = 'OK'
        ) AS measured_metrics,
        COUNT(DISTINCT source_snapshot_id) FILTER (
            WHERE metric_status = 'OK'
        ) AS source_snapshots,
        COUNT(DISTINCT measured_as_of) FILTER (
            WHERE metric_status = 'OK'
        ) AS as_of_count,
        SUM(weight * score) AS weighted_score,
        COALESCE(BOOL_OR(
            is_critical AND (
                metric_status <> 'OK'
                OR score < min_required_score
            )
        ), FALSE) AS critical_failed
    FROM normalized
)
SELECT
    contract_metrics,
    measured_metrics,
    total_weight,
    CASE
        WHEN contract_metrics = 6
         AND contract_dimensions = 6
         AND measured_metrics = contract_metrics
         AND ABS(total_weight - 1) <= 0.000001
         AND source_snapshots = 1
         AND as_of_count = 1
        THEN ROUND(100 * weighted_score, 2)
        ELSE NULL
    END AS quality_score_100,
    CASE
        WHEN contract_metrics <> 6
          OR contract_dimensions <> 6
            THEN 'POLICY_INCOMPLETE'
        WHEN ABS(total_weight - 1) > 0.000001
          OR total_weight IS NULL
            THEN 'INVALID_WEIGHTS'
        WHEN measured_metrics <> contract_metrics
            THEN 'NOT_MEASURABLE'
        WHEN source_snapshots <> 1 OR as_of_count <> 1
            THEN 'INCOMPATIBLE_SCOPE'
        WHEN critical_failed
            THEN 'BLOCK'
        WHEN weighted_score < 0.95
            THEN 'REVIEW'
        ELSE 'PASS'
    END AS release_decision
FROM summary;
```

**Explanation:**

- The demo has **6 metrics, one per dimension**, so it checks `contract_metrics=6` and `contract_dimensions=6`. Production policies with multiple metrics per dimension must replace this with **versioned policy coverage / required-metric rules** rather than hardcoding 6.
- `LEFT JOIN` catches absent metrics; if any metric lacks reliable data, `measured_metrics < contract_metrics` and **no official score is released**.
- `total_weight=1` is invariant; never re-divide weights over remaining metrics.
- All metrics must share `source_snapshot_id` and `measured_as_of` in this example. For multiple valid input sources or dimensions measured across managed windows, define an explicit **run manifest** rather than forcing identical IDs.
- `quality_score_100` may still be shown **even when `release_decision='BLOCK'`** due to a hard rule, provided all metrics are measurable. That explains "high score yet blocked from release."
- The `0.95` threshold is an **illustrative composite review threshold** and must never replace mandatory business hard rules.
- For historical evaluation, result/metadata tables must record `run_id`, contract/version, raw numerators/denominators, snapshot, and evidence. **Never overwrite** an existing run when policy changes.

### 14.1. One Remaining Production Gap to Avoid

Checking `source_snapshots=1` on observations **does not itself prove** the snapshot contains all source rows or that all metrics used the business-correct cohort. Verify manifests, watermarks, reference sources, grain, and rule names before executing this SQL. When accuracy comes from a separate sample, `source_snapshot_id` may point to the main data snapshot while `sample_id` is tracked separately; validate the corresponding evidence link.

## 15. Java 17+: Normalization and Aggregation With BigDecimal

The example below keeps raw counts as `long` and uses `BigDecimal` for division and weighted scoring to avoid floating-point errors. It models a policy of **exactly six metrics**, each carrying finality and evidence flags.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class QualityScoreNormalizer {
    enum Kind { GOOD_RATE, BAD_RATE, DURATION_LOWER }

    record MetricContract(
        String id, String dimension, Kind kind,
        BigDecimal weight, BigDecimal targetMs,
        BigDecimal failMs, BigDecimal minRequiredScore,
        boolean critical
    ) {}

    record Observation(
        Long numerator, Long denominator,
        BigDecimal measuredMs,
        boolean isFinal, boolean evidenceVerified
    ) {}

    record Component(
        String metricId, String status, BigDecimal score
    ) {}

    record Overall(
        String decision, BigDecimal score100,
        List<Component> components
    ) {}

    static BigDecimal dec(String value) {
        return new BigDecimal(value);
    }

    static void validateContract(MetricContract c) {
        if (c == null || c.id() == null || c.id().isBlank()
                || c.dimension() == null || c.dimension().isBlank()
                || c.kind() == null || c.weight() == null
                || c.minRequiredScore() == null
                || c.weight().compareTo(BigDecimal.ZERO) <= 0
                || c.weight().compareTo(BigDecimal.ONE) > 0
                || c.minRequiredScore().compareTo(BigDecimal.ZERO) < 0
                || c.minRequiredScore().compareTo(BigDecimal.ONE) > 0)
            throw new IllegalArgumentException(
                "Invalid metric contract"
            );

        if (c.kind() == Kind.DURATION_LOWER) {
            if (c.targetMs() == null || c.failMs() == null
                    || c.targetMs().signum() < 0
                    || c.failMs().compareTo(c.targetMs()) <= 0)
                throw new IllegalArgumentException(
                    "Invalid duration thresholds"
                );
        } else if (c.targetMs() != null || c.failMs() != null) {
            throw new IllegalArgumentException(
                "Rate metric cannot use duration boundaries"
            );
        }
    }

    static Component normalize(
            MetricContract c, Observation x) {
        validateContract(c);

        if (x == null)
            return new Component(c.id(), "MISSING_METRIC", null);
        if (!x.isFinal())
            return new Component(c.id(), "NOT_FINAL", null);
        if (!x.evidenceVerified())
            return new Component(
                c.id(), "UNVERIFIED_EVIDENCE", null
            );

        BigDecimal score;
        if (c.kind() == Kind.GOOD_RATE
                || c.kind() == Kind.BAD_RATE) {
            if (x.numerator() == null || x.denominator() == null
                    || x.denominator() <= 0
                    || x.numerator() < 0
                    || x.numerator() > x.denominator()
                    || x.measuredMs() != null)
                return new Component(
                    c.id(), "INVALID_RAW_METRIC", null
                );

            BigDecimal rate = BigDecimal.valueOf(x.numerator())
                .divide(BigDecimal.valueOf(x.denominator()),
                        12, RoundingMode.HALF_UP);
            score = c.kind() == Kind.GOOD_RATE
                ? rate : BigDecimal.ONE.subtract(rate);
        } else {
            if (x.measuredMs() == null
                    || x.measuredMs().signum() < 0
                    || x.numerator() != null
                    || x.denominator() != null)
                return new Component(
                    c.id(), "INVALID_RAW_METRIC", null
                );

            BigDecimal ms = x.measuredMs();
            if (ms.compareTo(c.targetMs()) <= 0) {
                score = BigDecimal.ONE;
            } else if (ms.compareTo(c.failMs()) >= 0) {
                score = BigDecimal.ZERO;
            } else {
                score = c.failMs().subtract(ms)
                    .divide(
                        c.failMs().subtract(c.targetMs()),
                        12, RoundingMode.HALF_UP
                    );
            }
        }

        if (score.compareTo(BigDecimal.ZERO) < 0
                || score.compareTo(BigDecimal.ONE) > 0)
            return new Component(
                c.id(), "INVALID_NORMALIZED_SCORE", null
            );

        return new Component(c.id(), "OK", score);
    }

    static Overall aggregate(
            List<MetricContract> contracts,
            Map<String, Observation> observations) {
        if (contracts == null || observations == null)
            throw new IllegalArgumentException("Missing inputs");

        Map<String, Boolean> seen = new HashMap<>();
        BigDecimal weights = BigDecimal.ZERO;
        BigDecimal weighted = BigDecimal.ZERO;
        boolean missing = false;
        boolean hardGateFail = false;
        List<Component> components =
            new java.util.ArrayList<>();

        for (MetricContract c : contracts) {
            validateContract(c);
            if (seen.putIfAbsent(c.id(), true) != null)
                throw new IllegalArgumentException(
                    "Duplicate metric id"
                );
            weights = weights.add(c.weight());

            Component result = normalize(
                c, observations.get(c.id())
            );
            components.add(result);

            if (!result.status().equals("OK")) {
                missing = true;
                continue;
            }
            weighted = weighted.add(
                c.weight().multiply(result.score())
            );
            if (c.critical()
                    && result.score().compareTo(
                        c.minRequiredScore()) < 0) {
                hardGateFail = true;
            }
        }

        // Demo: exactly one metric per quality dimension.
        if (contracts.size() != 6
                || weights.compareTo(BigDecimal.ONE) != 0)
            return new Overall(
                "INVALID_POLICY", null, components
            );

        if (missing)
            return new Overall(
                "NOT_MEASURABLE", null, components
            );

        BigDecimal score100 = weighted.multiply(
            BigDecimal.valueOf(100)
        ).setScale(2, RoundingMode.HALF_UP);

        String decision = hardGateFail
            ? "BLOCK"
            : weighted.compareTo(dec("0.95")) < 0
              ? "REVIEW" : "PASS";

        return new Overall(
            decision, score100, components
        );
    }

    public static void main(String[] args) {
        List<MetricContract> policy = List.of(
            new MetricContract(
                "completeness", "COMPLETENESS", Kind.GOOD_RATE,
                dec("0.25"), null, null, dec("0.95"), true
            ),
            new MetricContract(
                "validity", "VALIDITY", Kind.GOOD_RATE,
                dec("0.20"), null, null, dec("0"), false
            ),
            new MetricContract(
                "accuracy", "ACCURACY", Kind.GOOD_RATE,
                dec("0.15"), null, null, dec("0"), false
            ),
            new MetricContract(
                "consistency", "CONSISTENCY", Kind.BAD_RATE,
                dec("0.15"), null, null, dec("0"), false
            ),
            new MetricContract(
                "uniqueness", "UNIQUENESS", Kind.BAD_RATE,
                dec("0.10"), null, null, dec("0"), false
            ),
            new MetricContract(
                "timeliness", "TIMELINESS",
                Kind.DURATION_LOWER,
                dec("0.15"), dec("600000"), dec("2400000"),
                dec("1.00"), true
            )
        );

        Map<String, Observation> x = Map.of(
            "completeness",
            new Observation(9700L, 10000L, null, true, true),
            "validity",
            new Observation(9600L, 10000L, null, true, true),
            "accuracy",
            new Observation(196L, 200L, null, true, true),
            "consistency",
            new Observation(100L, 10000L, null, true, true),
            "uniqueness",
            new Observation(50L, 10000L, null, true, true),
            "timeliness",
            new Observation(
                null, null, dec("780000"), true, true
            )
        );

        Overall result = aggregate(policy, x);
        System.out.println(result.score100()); // 96.45
        System.out.println(result.decision());  // BLOCK
        for (Component component : result.components()) {
            System.out.println(
                component.metricId() + " = "
                + component.status() + " / "
                + component.score()
            );
        }
    }
}
```

### 15.1. Similarities and Differences With SQL

- Both Java and SQL handle **`GOOD_RATE`, `BAD_RATE`, and `DURATION_LOWER`** with identical formulas.
- Both treat missing, unfinalized, or unverified metrics as **unmeasurable**, never substituting 0 or 1.
- Weights `0.25+0.20+0.15+0.15+0.10+0.15=1`; score is **96.45**.
- Timeliness `0.90<1.00` with `critical=true` → **BLOCK**, even though the score exceeds the 95 overall threshold.
- Java compares via `BigDecimal.compareTo` so `1.0` and `1.00` match in value; `equals` distinguishes scale.
- Both examples check **one metric per dimension**. Production must check the full dimension list, metric coverage, `scope/as_of/snapshot` compatibility, and advanced rules.

**Code limitation:** The Java demo does not connect to a database, verify manifests, generate accuracy samples, compute latency percentiles, or quantify uncertainty. It consumes raw observations **already measured accurately** by trusted pipelines. A program that runs and returns `96.45` still yields untrustworthy results if the input metric contracts are wrong.

## 16. Designing Multiple Metrics Within a Dimension

For example, **completeness** might include:

- `required_field_completeness`.
- `required_row_coverage`.
- `reference_field_presence`.

There are two common patterns.

### 16.1. Aggregate Within Dimensions, Then Across Dimensions

\[
S_d=\sum_{j=1}^{m_d}v_{dj}s_{dj},
\qquad\sum_jv_{dj}=1
\]

\[
S_{\mathrm{overall}}=\sum_dw_dS_d,
\qquad\sum_dw_d=1
\]

where:

- `v_dj` is the **within-dimension metric weight** in dimension `d`.
- `w_d` is the **between-dimension weight**.

This structure preserves the intent "Completeness is weighted at 25%" even when adding a new completeness metric. With a flat table where every metric carries a global weight, adding three completeness metrics without rebalancing can unintentionally inflate that dimension's priority.

### 16.2. Avoid Double-Counting the Same Evidence

If `required_field_completeness` and `non_null_rate` measure the same set of fields, giving both large weights **penalizes the same defect twice**. Correlated metrics are not strictly forbidden, but you should:

1. Compare each metric's objective and grain.
2. Identify **overlapping evidence** across rules.
3. Decide whether to keep, drop, or rebalance weights by risk.
4. Check composite score sensitivity when one dimension degrades.
5. Align with downstream goals rather than optimizing the score on itself.

A score should be easy to explain (**"why did it rise or fall?"**), not an opaque output of dozens of hard-to-trace weights.

## 17. Monitoring, Baselines, and Release Decisions

### 17.1. Track Raw Numbers, Scores, and Statuses Together

Minimum dashboard fields:

| Field | Why Is It Needed? |
|---|---|
| `run_id, scope_id, dataset, policy_version` | Reproducibility and accurate filtering |
| `raw_value, unit, numerator, denominator` | Prove why a score changed |
| `normalized_score, direction, normalizer_version` | Audit normalization functions |
| `weight, dimension_score, overall_score` | Explain contributions |
| `metric_status, evidence_status` | Never hide missing metrics |
| `hard_gate_status, release_decision` | High scores cannot offset violations |
| `as_of, source_snapshot_id, manifest_id` | Prevent mixing points in time |
| `sample_count, sampling_method, confidence_status` | Never confuse small samples with full censuses |
| `reviewer, override_reason, incident_id` | Audit exceptions |
| `baseline_score_distribution, drift_indicator` | Detect post-deploy shifts |

When the composite score drops, explain **which metric caused it** and whether it came from **raw values, denominators, weights, or normalizers**. A policy change lowering the score does not prove data degraded.

### 17.2. Do Not Let Score Shifts Mask Data Changes

Suppose NULL rows rise from 10 to 100 while the denominator drops from 10,000 to 1,000 due to a missing partition. The NULL rate jumps sharply, yet **the missing source partition is the primary risk**.

Effective monitoring tracks concurrently:

- Volume / manifest coverage / missing source partitions.
- Numerators, denominators, and per-metric scores.
- Normalized scores by policy version.
- Hard-rule violation counts and business exposure.
- Baselines, distribution shifts, and anomaly counts.
- Late data, backfills, retries/quarantine, and post-recovery reconciliations.

**Do not optimize solely for averages.** A few records affecting large transactions may outweigh thousands of minor defects. For defects with varying severity, add an **exposure-weighted impact** metric or hard gates rather than tweaking weights subjectively.

## 18. Policy Change Process and Incident Handling

### 18.1. Changing Thresholds or Weights

When migrating from `policy_v1` to `policy_v2`:

1. **Freeze a validation dataset** with consistent `as_of` and evidence sources.
2. Run both policies on **the same raw metric observations**, never two different sample sets.
3. Compare measures, dimension scores, overall scores, and **release decisions**.
4. Count transitions: `PASS→BLOCK`, `BLOCK→PASS`, `PASS→REVIEW`, and `NOT_MEASURABLE→...`.
5. Inspect metrics whose functions, units, or denominators changed; **do not bundle unrelated changes** without explanation.
6. Run **sensitivity analysis** on weights and verify critical failure modes remain blocked by hard gates.
7. Obtain sign-off from data owners and consumers; record `approval_id` and effective date.
8. Roll out in shadow/canary mode, monitor post-deploy, and keep rollback ready.
9. Preserve **historical v1 scores**; never overwrite past reports to make them look like v2 ran.
10. If reports must be restated, record original vs replacement, cause, and approver.

### 18.2. Runbook for Anomalous Scores

1. Identify `dataset/scope/run/policy` and the metric/dimension contributing most to the change.
2. Check **source manifests, watermarks, and finality status**.
3. Inspect raw counts, numerators/denominators, violation lists, and grain uniqueness.
4. Verify units, normalization functions, HIGHER/LOWER direction, thresholds, and source versions.
5. Check sample coverage, accuracy rules, and whether reference data arrived late.
6. Compare against seasonal/cohort baselines to separate real business shifts from pipeline incidents.
7. For data defects, quarantine or block consumers via hard gates, fix source/transforms, and replay idempotently.
8. Reconcile raw → accepted/quarantine → published; never drop records or double-count money.
9. Create a new run storing both new results and the prior incident; never erase historical violation evidence.
10. Add regression tests to prevent formula or policy bugs from recurring.

## 19. Common Normalization Pitfalls

| Pitfall | Consequence | Correct Approach |
|---|---|---|
| Summing 97%, 100 defect rows, and 13 minutes | No common unit; meaningless score | Classify metric kind and apply dedicated normalizer |
| Inverting metric direction wrongly | Higher error rate increases score | `BAD_RATE: 1−bad/eligible` |
| `1−duration` when duration is in minutes | Negative scores, broken semantics | Versioned `target/fail` function in consistent units |
| `NULL→1` because "no errors seen" | Masks unmeasured metrics | `MISSING_METRIC/NOT_MEASURABLE` |
| `NULL→0` and calling it measured | Equates missing measurements with zero quality | Dedicated status; scenario bounds if needed |
| Zero denominator returning score 100 | Empty dataset scored as perfect | `NO_ELIGIBLE_ROWS` and coverage gates |
| Numerator > denominator clipped via `LEAST(...,1)` | Hides counting or join bugs | `INVALID_RAW_METRIC` |
| Averaging percentages across differently sized batches | Wrong row-level quality rate | `SUM(numerator)/SUM(denominator)` |
| Averaging daily p95 values | Not period-wide p95 | Raw latencies or mergeable quantile sketches |
| Redistributing weights of missing metrics automatically | Inflated score when hard dimensions are missing | Mandatory policy coverage |
| Ignoring hard failures because composite score is high | Dangerous data released | Independent score and release decision |
| Using current batch min/max to define scale | Cross-period comparisons break | Fixed versioned thresholds/baselines |
| Rounding each component before summing | Drift at gate boundaries | Keep precision; round on display |
| Mixing scopes or timestamps | Score represents no single data state | Consistent `run_id/as_of/source_snapshot` |
| Treating convenience-sample accuracy as full-population | Biased and overconfident | Sample design, gold truth, uncertainty |
| Double-counting correlated metrics | Single defect penalized multiple times | Hierarchical weighting and correlation review |
| Overwriting historical scores with new policy | Breaks reproducibility and audit | Versioning, shadow runs, restatements |

## 20. Practice Exercises With Solutions

### 20.1. Exercise A — Normalize Six Metrics and Compute Composite Score

Given a finalized snapshot and valid metric contracts:

| Metric | Observation | Weight |
|---|---|---:|
| Completeness, good rate | `9700/10000` | 0.25 |
| Validity, good rate | `9600/10000` | 0.20 |
| Accuracy, good rate | `196/200` | 0.15 |
| Consistency, bad rate | `100/10000` | 0.15 |
| Uniqueness, bad rate | `50/10000` | 0.10 |
| Timeliness, duration lower | `13 minutes`, target 10, fail 40 | 0.15 |

**Questions:**

1. Compute the normalized score for each metric.
2. Compute the composite score on a 0–100 scale.
3. If timeliness has a hard rule `p95≤10 minutes`, can it `PASS`?
4. Can the composite score be called "the percentage of correct records"?

**Answer A:**

```text
Completeness = 9700/10000 = 0.970
Validity     = 9600/10000 = 0.960
Accuracy     = 196/200    = 0.980
Consistency  = 1-100/10000= 0.990
Uniqueness   = 1-50/10000 = 0.995
Timeliness   = (40-13)/(40-10) = 0.900

Weighted sum =
  0.25×0.970 + 0.20×0.960 + 0.15×0.980
+ 0.15×0.990 + 0.10×0.995 + 0.15×0.900
= 0.96450

QualityScore = 96.45/100
Hard timeliness rule = FAIL
Release decision = BLOCK
```

The composite score is **not** the percentage of correct records. It is purely an index under the defined **normalization functions and weights**. Mandatory SLA breaches still result in `BLOCK`.

### 20.2. Exercise B — Different Denominators

Two batches:

```text
Batch A: 990 valid / 1000 checked = 99%
Batch B:  80 valid /  100 checked = 80%
```

**Task:** Compute the average of batch percentages and the row-wide validity rate. If a consumer asks "how likely is an arbitrary row from these two batches to pass the rule in the measured set," which figure applies?

**Answer B:**

- Average of two batches: `(99%+80%)/2=89.5%`.
- Row-wide rate: `(990+80)/(1000+100)=1070/1100≈97.2727%`.
- If each row is weighted equally and the two batches form the complete set, use **97.27%**. That does not make 89.5% wrong for every question: it answers **"average batch"** rather than **"average row."**

### 20.3. Exercise C — Should Missing Metrics Reallocate Weights?

A policy has three metrics with weights `(0.5, 0.3, 0.2)`. The `0.5` metric is unmeasured. The remaining two metrics score `0.98` and `1.00`.

**Questions:**

1. If you naively renormalize the remaining weights, what is the score?
2. Is that a valid official quality score under a policy requiring all three?
3. If the missing metric occurred because there were genuinely no eligible objects, how should it be handled?

**Answer C:**

```text
Naive reweight:
  (0.3×0.98 + 0.2×1.00)/(0.3+0.2)
= (0.294 + 0.2)/0.5
= 0.988 = 98.8/100
```

However, **98.8 is not an official score** when the 0.5 metric is mandatory: return **`NOT_MEASURABLE`** with the reason. If the metric is genuinely `NOT_APPLICABLE`, the business owner needs a **versioned policy/weight profile for that scope**, rather than dropping it from the denominator at scoring time.

### 20.4. Exercise D — Unit Conversion for Time

A timeliness metric has a target of **600,000 ms** and a fail boundary of **2,400,000 ms**. A system emits `x=900000` with metadata stating the unit is **milliseconds**.

**Questions:**

1. Convert `x` to minutes.
2. Compute the piecewise score.
3. If a worker mistakes `900000` for **seconds**, what happens?
4. If `x=-10`, should it be clamped to 0 and scored 1?

**Answer D:**

1. `900,000 ms = 900 seconds = 15 minutes`.
2. `s=(2400000-900000)/(2400000-600000)=1500000/1800000=0.833333...`.
3. Misreading the unit causes **severely wrong scores and SLA decisions**. Always validate `raw_unit`/schema before normalizing.
4. **No.** Negative durations indicate `INVALID_RAW_METRIC` or timestamp/clock errors; never silently clamp to 0.

### 20.5. Exercise E — Accuracy From Small Samples

A dataset has 1,000,000 records. A tester checks **100 easy-to-reconcile rows** and finds **100 correct**.

**Tasks:**

1. What is the normalized score on **this sample**?
2. Can we conclude 100% of records in the full dataset are accurate?
3. What metadata and verification steps are required before feeding this score into an overall score?

**Answer E:**

1. `100/100=1.00` on **the selected sample**.
2. **No.** Convenience sampling introduces selection bias, and 100 observations do not prove one million rows are correct.
3. Require `sampling_method`, `sample_id`, gold/reference source, sample distribution across segments, reviewer/adjudication records, sampling uncertainty, `run_id/as_of/rule_version`, and minimum sample-size criteria. Until reliable, mark **`UNVERIFIED_EVIDENCE` or `INSUFFICIENT_SAMPLE`**, never 1 for the entire population.

### 20.6. Exercise F — Adding a Second Metric in the Same Dimension

Suppose completeness carries a 0.25 weight in the overall score. A team proposes adding `row_coverage` alongside `required_field_presence`.

**Questions:**

1. Should both metrics keep 0.25 and be summed alongside the other dimensions as before?
2. If completeness keeps its 0.25 weight, how can weights be split within the dimension?
3. When adding a metric checking the same NULL error at the same grain, what must be checked?

**Answer F:**

1. **No.** Completeness would balloon to **0.50** without rebalancing, distorting policy priorities.
2. For instance, set `v_field=0.6` and `v_row=0.4` **within the dimension**, with dimension weight `w_completeness=0.25`. Completeness then contributes `0.25×(0.6×s_field+0.4×s_row)`.
3. Check grain, actual rows/fields measured, overlapping evidence, error correlation, and double-counting impact; bump policy version and run historical comparisons before rollout.

## 21. Key Takeaways

**Normalizing indicators before aggregating scores** is the workflow of **validating measurement contracts → checking completeness and evidence → identifying good/bad direction and units → applying normalization functions to [0,1] → validating statuses and weights → computing composite scores → enforcing independent hard gates**. Good rates use `a/n` and bad rates use `1−b/n`; durations like latency require versioned **target/fail boundaries**, never `1−minutes`. When denominators are missing, evidence is lacking, snapshots are unfinalized, or scopes mismatch, report **unmeasurable**—never pad with 0 or 1 to look good. Preserve **raw values, numerators/denominators, `as_of`, source snapshots, scores, weights, policy versions, and gate statuses** so scores remain explainable, comparable, investigable, and auditable. A high composite score is meaningful only when **every critical dimension has been properly measured and no hard-rule violation is hidden**.
