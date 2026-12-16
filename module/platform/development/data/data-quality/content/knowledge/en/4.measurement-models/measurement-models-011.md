# Storing Metric History to Compare Evaluation Runs

## Learning Objectives

In the **Measurement Models** chapter of the **DATA_QUALITY** module, a metric reflects data quality only for **a specific scope, point in time, rule version, and evaluation run**. If a system keeps only the latest result, operations cannot answer:

- Did data completeness improve after fixing the pipeline?
- Did today's error rate rise because source data worsened, because more records became eligible, or because the metric definition changed?
- When a backfill alters a previous day's numbers, what was reported originally and what does the recomputed version show now?
- Which run did the incident start in, which sources/segments were impacted, and how long did recovery take?

This lesson guides **persisting metric history**, preserving evidence to compare evaluation runs, detect anomalies, and trace data remediation decisions. This supports the DATA_QUALITY module goal: evaluating **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, combining profiling, SQL/Java, defect control, and pipeline monitoring.

After this lesson, learners will be able to:

1. Design **metric identifiers, rule versions, evaluation runs, time windows, and segments** so results remain comparable.
2. Store **numerators, denominators, PASS/FAIL/UNKNOWN**, out-of-scope counts, and source metadata instead of percentages alone.
3. Distinguish **historical time series across periods**, **multiple revisions of the same period**, **provisional results**, and **final results**.
4. Use **PostgreSQL** to persist append-only history, select effective current results, query trends, and reproduce past reports as of an earlier point in time.
5. Integrate result persistence from **Java 17**, validate counting invariants, and design handling for retries, backfills, and schema/definition changes.
6. Recognize misleading comparisons and design context-aware quality alerts.

> **Principle:** "98% pass rate today vs. 96% yesterday" is meaningful only when **both measurements share the same concept**, with matching grain, applicability, classification rules, unit, and equivalent windows. Persist both the **measurement definition and computed evidence**.

## 1. Why Keep History Instead of Overwriting with the Latest Value?

Suppose a dashboard shows the pass rate of PAID orders having a payment reference:

| Business Period | Run | Passing Numerator | Eligible Denominator | Pass Rate | Notes |
|---|---|---:|---:|---:|---|
| Nov 05 | Initial evaluation | 92 | 100 | 92.00% | Initial cutoff |
| Nov 05 | Recomputed after backfill | 96 | 102 | 94.12% | Additional and fixed records arrived |
| Nov 06 | Next period evaluation | 104 | 110 | 94.55% | A different business period |

Two **types of comparison** must be kept separate:

- **Period-over-period comparison:** comparing the effective result for Nov 05 (**96/102**) with Nov 06 (**104/110**). Difference is roughly **+0.43 percentage points**.
- **Revision comparison within the same period:** comparing the initial Nov 05 result (**92/100**) with its recomputed result (**96/102**). Difference is roughly **+2.12 percentage points**. This is a **revision of understanding/counts for the same period**, not day-over-day quality improvement.

Always overwriting Nov 05's row destroys evidence of why the original report showed 92%. Keeping both and summing them into daily reports **double-counts the period**. Therefore, we must both **preserve history** and enforce a rule selecting the effective result when analyzing trends.

## 2. Defining the Identity of a Comparable Measurement

### 2.1. Separate Metric Definition, Evaluation Run, and Metric Result

Three distinct entities:

| Entity | Answers the Question | Example |
|---|---|---|
| **Metric definition** | **What** is measured, with what formula and rules? | `PAID_REFERENCE_COMPLETENESS`, version 1 |
| **Evaluation run** | For **which period**, from which snapshot, when computed, and how complete? | Run `RUN-20261105-A` for Nov 05 |
| **Metric result** | Within that run, for which segment, **how many were counted**? | Segment ALL, PASS 92, FAIL 6, UNKNOWN 2, E 100 |

One **run** can emit many metrics or segments. One **metric** can be evaluated repeatedly across many runs. Never make `metric_id` the sole primary key of a history table, or every run will overwrite the prior one.

### 2.2. Comparison Contract

When comparing two results, verify compatibility across these attributes:

| Component | What Must Stay Consistent | Risk When Changed |
|---|---|---|
| **Metric ID + version** | Meaning, formula, PASS/FAIL/UNKNOWN rules | Rate shifts due to new rule |
| **Data product + source** | Table/API type, source scope, authoritative source | Comparing across different systems |
| **Grain / counting unit** | One order, one event, or one customer | Counting rows instead of entities |
| **Scope** | Channel, market, transaction-type filters | Test orders suddenly included |
| **Eligibility** | Who is subject to the rule and exclusions | Numerator/denominator shift even when data is unchanged |
| **Segment** | ALL, channel, region, partner type; segment schema | Merging non-equivalent groups |
| **Time** | Event time/ingestion time, timezone, window length | Comparing a 23-hour day with a 24-hour day or unfinalized periods |
| **Finality** | FINAL vs. PROVISIONAL; watermark/backfill | Provisional period lacks complete data |
| **Unit / value type** | Record, key, byte, percentage, minute, currency | Summing/comparing incompatible units |

**Metric version** must increment when the result's semantics change—such as changing the denominator from "received orders" to "expected orders," changing the latency limit from 5 minutes to 10 minutes, changing UNKNOWN handling, or changing grain from events to orders. Fixing a calculation bug under the same definition can create a **new recomputation run** under the same metric version, linked to the old run, with a documented fix reason.

Code changes that **do not alter semantics** should still record `pipeline_version`, commit/build, or configuration for traceability if discrepancies arise.

### 2.3. Two Time Axes to Preserve

A DQ result typically carries **at least two timestamps**:

- **Data time evaluated:** `window_start` to `window_end`, following **[start, end)** convention. This bounds the entities belonging to the period.
- **Knowledge time of result:** `evaluated_at` (when computed), `recorded_at` (when persisted to history). A past period can be recomputed today.

Often **`source_watermark_at`** is also needed: the event timestamp up to which the source/pipeline confirms completeness per policy. `source_snapshot_id` distinguishes input data versions for the same period.

~~~mermaid
flowchart LR
    A["Period Nov 05<br/>event time"] --> B["Run A: initial<br/>Nov 06"]
    A --> C["Run C: backfill<br/>Nov 08"]
    D["Period Nov 06<br/>event time"] --> E["Run B: initial<br/>Nov 07"]
    B -. "superseded by" .-> C
    C --> F["Current effective trend"]
    E --> F
    B --> G["Reproduce historical report"]
~~~

Distinguish **"What did users see on Nov 07?"** from **"What is our best current calculation for Nov 05?"**. Both queries can return different results, and both are valuable.

## 3. Fields to Store Alongside Every Metric

A minimal history record should store:

| Group | Suggested Fields | Meaning |
|---|---|---|
| **Identity** | `run_id`, `metric_id`, `metric_version`, `segment_key` | Unique identifier of one result |
| **Lineage** | `data_product`, `source_snapshot_id`, `pipeline_version` | Traces data and code used |
| **Period** | `window_start`, `window_end`, timezone/period convention | Business window, [start, end) |
| **Observation times** | `source_watermark_at`, `evaluated_at`, `recorded_at` | Tracks completeness and reproduces state |
| **Status** | `PROVISIONAL` / `FINAL`, `supersedes_run_id` | Distinguishes provisional, finalized, and revised runs |
| **Denominator & results** | `eligible_count`, `pass_count`, `fail_count`, `unknown_count` | Recomputes rates, analyzes confidence |
| **Input partitioning** | `input_count`, `scope_count`, `not_applicable_count`, `unknown_eligibility_count`, `out_of_scope_count` | Catches wrong denominators and dropped samples |
| **Operations** | owner, incident ID, remediation status, revision reason | Connects trends to corrective action |

For each metric with eligible set **E**, define three mutually exclusive partitions:

~~~text
eligible_count = pass_count + fail_count + unknown_count

scope_count = eligible_count
            + not_applicable_count
            + unknown_eligibility_count

input_count = scope_count + out_of_scope_count
~~~

These three invariants hold only if all counts share **the same entity set and same grain**. They do not themselves prove all expected data arrived: detecting **pre-ingestion record loss** also requires `source_expected_count` or trusted source reconciliation.

Rates should be **computed from raw counts**, never treating rounded percentages as input data:

~~~text
strict_pass_pct = 100 × pass_count / eligible_count

fail_pct        = 100 × fail_count / eligible_count

unknown_pct     = 100 × unknown_count / eligible_count
~~~

When `eligible_count = 0`, rates must be **NULL/N/A**. Never convert to 100%, which makes an empty pipeline look like perfect quality.

## 4. Storage Model in PostgreSQL

The example below is an **illustrative schema**, runnable on PostgreSQL. It separates **definitions**, **runs**, and **results**, storing each run as a new record. In production, add access controls, retention policies, owner validation, and scale-appropriate indexes.

### 4.1. Versioned Metric Definition Table

~~~sql
CREATE TABLE dq_metric_definition (
    metric_id          text NOT NULL,
    metric_version     integer NOT NULL CHECK (metric_version >= 1),
    dimension          text NOT NULL CHECK (
        dimension IN (
            'COMPLETENESS', 'VALIDITY', 'ACCURACY',
            'CONSISTENCY', 'UNIQUENESS', 'TIMELINESS'
        )
    ),
    grain_description  text NOT NULL,
    scope_description  text NOT NULL,
    eligibility_rule   text NOT NULL,
    pass_rule          text NOT NULL,
    unit_of_measure    text NOT NULL,
    owner_team         text NOT NULL,
    PRIMARY KEY (metric_id, metric_version)
);
~~~

`eligibility_rule` and `pass_rule` are **approved human-readable descriptions**, never dynamically concatenated into executable SQL. Production deployments should link rules to controlled code/config versions and store a corresponding hash or commit for audits.

### 4.2. Per-Run History Table

~~~sql
CREATE TABLE dq_evaluation_run (
    run_id               text PRIMARY KEY,
    data_product         text NOT NULL,
    window_start         timestamptz NOT NULL,
    window_end           timestamptz NOT NULL,
    source_snapshot_id   text NOT NULL,
    pipeline_version     text NOT NULL,
    source_watermark_at  timestamptz,
    evaluated_at         timestamptz NOT NULL,
    recorded_at          timestamptz NOT NULL
                         DEFAULT CURRENT_TIMESTAMP,
    state                text NOT NULL CHECK (
        state IN ('PROVISIONAL', 'FINAL')
    ),
    supersedes_run_id    text UNIQUE
                         REFERENCES dq_evaluation_run (run_id),
    CHECK (window_start < window_end)
);
~~~

- `run_id` identifies **one evaluation run with fixed results**. A retry of the same run must produce the exact same persisted numbers; if counts change, issue a **new run**.
- `supersedes_run_id` indicates a formal revision replacing a prior run; its **UNIQUE** constraint prevents two revisions from directly superseding the same run into competing branches.
- One run may contain many metric/segment results. **Example convention:** each run represents a complete result set; a revision replaces the entire run for the same data product and window. If revising a single metric independently, version results at **metric + segment** granularity, or regenerate the full metric suite before superseding.
- To enforce that a revision **only supersedes a FINAL run with matching data product/window** without cycles, add application checks or appropriate triggers/constraints; simple foreign keys do not enforce all of these business invariants.

In practice, **PROVISIONAL** runs can be saved separately for incomplete data; only **FINAL** runs are selected for formal trend aggregation under the illustrative policy.

### 4.3. Metric Results Table and Invariants

~~~sql
CREATE TABLE dq_metric_result (
    run_id                    text NOT NULL
                              REFERENCES dq_evaluation_run (run_id),
    metric_id                 text NOT NULL,
    metric_version            integer NOT NULL,
    segment_key               text NOT NULL DEFAULT 'ALL',
    input_count               bigint NOT NULL,
    scope_count               bigint NOT NULL,
    eligible_count            bigint NOT NULL,
    pass_count                bigint NOT NULL,
    fail_count                bigint NOT NULL,
    unknown_count             bigint NOT NULL,
    not_applicable_count      bigint NOT NULL,
    unknown_eligibility_count bigint NOT NULL,
    out_of_scope_count        bigint NOT NULL,
    PRIMARY KEY (
        run_id, metric_id, metric_version, segment_key
    ),
    FOREIGN KEY (metric_id, metric_version)
        REFERENCES dq_metric_definition (metric_id, metric_version),
    CHECK (
        input_count >= 0 AND scope_count >= 0
        AND eligible_count >= 0 AND pass_count >= 0
        AND fail_count >= 0 AND unknown_count >= 0
        AND not_applicable_count >= 0
        AND unknown_eligibility_count >= 0
        AND out_of_scope_count >= 0
    ),
    CHECK (
        eligible_count = pass_count + fail_count + unknown_count
    ),
    CHECK (
        scope_count = eligible_count
                    + not_applicable_count
                    + unknown_eligibility_count
    ),
    CHECK (
        input_count = scope_count + out_of_scope_count
    )
);
~~~

**Never double-count the same group when aggregating.** `segment_key = 'ALL'` is a pre-aggregated total, not an independent segment to be summed alongside `channel=WEB` and `channel=APP`. To support multi-dimensional segmentation in production, use a normalized dimension/segment table with explicit keys and versions rather than free-form strings.

**Preserving immutable data:** the append-only principle here is an **application/operational convention**, not complete database-level protection. Restrict `UPDATE/DELETE` privileges, configure auditing, and enforce adjustment policies so applications cannot silently alter published counts. Primary keys, foreign keys, and CHECK constraints block part of the mistakes, but do not replace access control.

## 5. Example: Three Evaluation Runs, Two Business Periods

Suppose we measure **rate of PAID orders having a payment reference** in `order_snapshot`. Each order is one unit of measurement; denominator is PAID orders in reporting scope; a non-blank payment reference is PASS. Assume the business owner approved the rules.

### 5.1. Declare the Metric Definition

~~~sql
INSERT INTO dq_metric_definition (
    metric_id, metric_version, dimension,
    grain_description, scope_description,
    eligibility_rule, pass_rule,
    unit_of_measure, owner_team
) VALUES (
    'PAID_REFERENCE_COMPLETENESS', 1, 'COMPLETENESS',
    'One order_id per daily snapshot',
    'Active production orders, WEB or APP',
    'payment_state = PAID',
    'payment_reference non-NULL and non-blank after trim',
    'ORDER', 'Data Operations'
);
~~~

This checks only **presence of a reference**; it does not prove the transaction exists in the payment system. Accuracy requires a separate reconciliation metric.

### 5.2. Record Three Runs

~~~sql
INSERT INTO dq_evaluation_run (
    run_id, data_product,
    window_start, window_end,
    source_snapshot_id, pipeline_version,
    source_watermark_at, evaluated_at, recorded_at,
    state, supersedes_run_id
) VALUES
(
    'RUN-20261105-A', 'order_snapshot',
    TIMESTAMPTZ '2026-11-05 00:00:00+07',
    TIMESTAMPTZ '2026-11-06 00:00:00+07',
    'snapshot-20261105-first', 'pipeline-1.0',
    TIMESTAMPTZ '2026-11-06 07:00:00+07',
    TIMESTAMPTZ '2026-11-06 08:00:00+07',
    TIMESTAMPTZ '2026-11-06 08:01:00+07',
    'FINAL', NULL
),
(
    'RUN-20261106-A', 'order_snapshot',
    TIMESTAMPTZ '2026-11-06 00:00:00+07',
    TIMESTAMPTZ '2026-11-07 00:00:00+07',
    'snapshot-20261106-first', 'pipeline-1.0',
    TIMESTAMPTZ '2026-11-07 07:00:00+07',
    TIMESTAMPTZ '2026-11-07 08:00:00+07',
    TIMESTAMPTZ '2026-11-07 08:01:00+07',
    'FINAL', NULL
),
(
    'RUN-20261105-B', 'order_snapshot',
    TIMESTAMPTZ '2026-11-05 00:00:00+07',
    TIMESTAMPTZ '2026-11-06 00:00:00+07',
    'snapshot-20261105-backfill', 'pipeline-1.0',
    TIMESTAMPTZ '2026-11-08 07:00:00+07',
    TIMESTAMPTZ '2026-11-08 08:00:00+07',
    TIMESTAMPTZ '2026-11-08 08:01:00+07',
    'FINAL', 'RUN-20261105-A'
);
~~~

**Key point:** Run B re-evaluates **period Nov 05**, even though it was computed and recorded on **Nov 08**. Never shift it into period Nov 08 simply because `evaluated_at` falls on that date.

### 5.3. Record Results with Raw Counts

~~~sql
INSERT INTO dq_metric_result (
    run_id, metric_id, metric_version, segment_key,
    input_count, scope_count, eligible_count,
    pass_count, fail_count, unknown_count,
    not_applicable_count, unknown_eligibility_count,
    out_of_scope_count
) VALUES
(
    'RUN-20261105-A', 'PAID_REFERENCE_COMPLETENESS', 1, 'ALL',
    120, 110, 100,
    92, 6, 2,
    8, 2, 10
),
(
    'RUN-20261106-A', 'PAID_REFERENCE_COMPLETENESS', 1, 'ALL',
    132, 122, 110,
    104, 4, 2,
    10, 2, 10
),
(
    'RUN-20261105-B', 'PAID_REFERENCE_COMPLETENESS', 1, 'ALL',
    123, 113, 102,
    96, 5, 1,
    9, 2, 10
);
~~~

Checking one record:

~~~text
RUN-20261105-B:
input = 123 = scope 113 + out_of_scope 10
scope = 113 = eligible 102 + not_applicable 9 + unknown_eligibility 2
eligible = 102 = pass 96 + fail 5 + unknown 1

strict_pass_pct = 96 / 102 × 100 ≈ 94.12%
~~~

UNKNOWN must not automatically count as PASS; when evidence needed to evaluate is missing, report the unverified portion separately.

### 5.4. View Full History and Raw Rates

~~~sql
SELECT
    r.run_id,
    (r.window_start AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date,
    r.evaluated_at,
    r.state,
    r.supersedes_run_id,
    m.metric_id,
    m.metric_version,
    m.segment_key,
    m.pass_count,
    m.fail_count,
    m.unknown_count,
    m.eligible_count,
    round(
        100.0 * m.pass_count / nullif(m.eligible_count, 0), 2
    ) AS strict_pass_pct
FROM dq_evaluation_run AS r
JOIN dq_metric_result AS m USING (run_id)
WHERE m.metric_id = 'PAID_REFERENCE_COMPLETENESS'
  AND m.metric_version = 1
  AND m.segment_key = 'ALL'
ORDER BY r.window_start, r.evaluated_at;
~~~

Output includes **both runs A and B for Nov 05**. This query serves **auditing and run inspection**, not period-over-period trends: plotting both Nov 05 points would duplicate that date on a chart.

## 6. Selecting Effective Results to Compare Periods

In this example model, a revised **FINAL** run links via `supersedes_run_id` and completely replaces the prior FINAL run. Thus, to retrieve the **effective** result set, exclude FINAL runs that already have a direct FINAL replacement.

~~~sql
WITH effective_runs AS (
    SELECT r.*
    FROM dq_evaluation_run AS r
    WHERE r.state = 'FINAL'
      AND r.data_product = 'order_snapshot'
      AND NOT EXISTS (
          SELECT 1
          FROM dq_evaluation_run AS newer
          WHERE newer.supersedes_run_id = r.run_id
            AND newer.state = 'FINAL'
      )
),
history AS (
    SELECT
        r.window_start,
        r.window_end,
        m.metric_id,
        m.metric_version,
        m.segment_key,
        m.pass_count,
        m.eligible_count,
        100.0 * m.pass_count
              / nullif(m.eligible_count, 0) AS pass_pct
    FROM effective_runs AS r
    JOIN dq_metric_result AS m USING (run_id)
    WHERE m.metric_id = 'PAID_REFERENCE_COMPLETENESS'
      AND m.metric_version = 1
      AND m.segment_key = 'ALL'
),
compared AS (
    SELECT
        h.*,
        lag(h.pass_pct) OVER (
            PARTITION BY h.metric_id,
                         h.metric_version,
                         h.segment_key
            ORDER BY h.window_start
        ) AS previous_pass_pct
    FROM history AS h
)
SELECT
    (window_start AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date,
    pass_count, eligible_count,
    round(pass_pct, 2) AS strict_pass_pct,
    round(pass_pct - previous_pass_pct, 2)
        AS change_percentage_points
FROM compared
ORDER BY window_start;
~~~

**Expected result:**

| Business Date | Numerator | Denominator | Rate | Change vs. Prior Period |
|---|---:|---:|---:|---:|
| 2026-11-05 (run B) | 96 | 102 | 94.12% | N/A |
| 2026-11-06 (run A) | 104 | 110 | 94.55% | **+0.43 percentage points** |

If an intermediate period has no data, `lag` picks the **most recent prior period that has a result**, which may be several days earlier. When comparing strictly against "yesterday" or "last week," **join on fixed calendar keys** or a business calendar table instead of assuming adjacent rows are consecutive periods.

**Two rates with different denominators must still show numerator/denominator.** A percentage-point delta indicates ratio shift; it does not convey scale, impact, or confidence when sample sizes are small.

### 6.1. Comparing Evaluation Runs for the Same Period

To see how a backfill changed results, join the revising run and the superseded run:

~~~sql
SELECT
    old_run.run_id AS previous_run_id,
    new_run.run_id AS revised_run_id,
    (new_run.window_start AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date,
    old_metric.pass_count AS old_pass,
    old_metric.eligible_count AS old_eligible,
    new_metric.pass_count AS new_pass,
    new_metric.eligible_count AS new_eligible,
    round(
        100.0 * old_metric.pass_count
              / nullif(old_metric.eligible_count, 0), 2
    ) AS old_pct,
    round(
        100.0 * new_metric.pass_count
              / nullif(new_metric.eligible_count, 0), 2
    ) AS new_pct,
    round(
        100.0 * new_metric.pass_count
              / nullif(new_metric.eligible_count, 0)
      - 100.0 * old_metric.pass_count
              / nullif(old_metric.eligible_count, 0), 2
    ) AS revision_change_pp
FROM dq_evaluation_run AS new_run
JOIN dq_evaluation_run AS old_run
  ON new_run.supersedes_run_id = old_run.run_id
JOIN dq_metric_result AS old_metric
  ON old_metric.run_id = old_run.run_id
JOIN dq_metric_result AS new_metric
  ON new_metric.run_id = new_run.run_id
 AND new_metric.metric_id = old_metric.metric_id
 AND new_metric.metric_version = old_metric.metric_version
 AND new_metric.segment_key = old_metric.segment_key
WHERE new_run.run_id = 'RUN-20261105-B'
  AND old_metric.metric_id = 'PAID_REFERENCE_COMPLETENESS';
~~~

Result: period **Nov 05** saw numerator increase **92 → 96**, denominator increase **100 → 102**, rate rise **92.00% → 94.12%**, a **+2.12 percentage-point** delta. Incident reports must clarify that this change resulted from **backfill/data correction**, rather than interpreting it as quality improving over time.

### 6.2. Reproducing Results Known at a Past Point in Time

To answer "At noon on 2026-11-07, which FINAL version was recorded for Nov 05?", filter on **`recorded_at`** and select the latest run **existing as of that timestamp**:

~~~sql
WITH candidates AS (
    SELECT
        r.run_id,
        r.window_start,
        r.window_end,
        r.recorded_at,
        m.metric_id,
        m.metric_version,
        m.segment_key,
        m.pass_count,
        m.eligible_count,
        row_number() OVER (
            PARTITION BY r.data_product,
                         r.window_start, r.window_end,
                         m.metric_id, m.metric_version, m.segment_key
            ORDER BY r.recorded_at DESC, r.run_id DESC
        ) AS rn
    FROM dq_evaluation_run AS r
    JOIN dq_metric_result AS m USING (run_id)
    WHERE r.state = 'FINAL'
      AND r.data_product = 'order_snapshot'
      AND r.recorded_at <=
          TIMESTAMPTZ '2026-11-07 12:00:00+07'
      AND r.window_start =
          TIMESTAMPTZ '2026-11-05 00:00:00+07'
      AND r.window_end =
          TIMESTAMPTZ '2026-11-06 00:00:00+07'
      AND m.metric_id = 'PAID_REFERENCE_COMPLETENESS'
      AND m.metric_version = 1
      AND m.segment_key = 'ALL'
)
SELECT run_id, pass_count, eligible_count,
       round(100.0 * pass_count
             / nullif(eligible_count, 0), 2) AS pass_pct
FROM candidates
WHERE rn = 1;
~~~

The result is **RUN-20261105-A = 92%**, since Run B was recorded on Nov 08. Changing the point-in-time cutoff to Nov 09 yields **RUN-20261105-B ≈ 94.12%**.

Using `row_number` fits **the example's convention**: each new FINAL run for a window/metric supersedes the entire previous one, `recorded_at` reflects publication time, and no competing correction branches exist. Systems with multi-stage approvals, out-of-order arrivals, or per-metric corrections must use a more explicit **validity/publication-version relationship**; never simply pick the largest timestamp and assume it is authoritative.

## 7. From SQL Results to Persisting History in Java

Java can compute metrics in a pipeline, validate invariants, and persist results via JDBC. The example below writes **one result record**, assuming the run header was created in **the same transaction** and the metric definition already exists. Create the run and insert all metric results within **one transaction** so a header never commits with only partial segment results.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Optional;

public final class MetricHistoryWriter {
    public record Counts(
            long input,
            long scope,
            long eligible,
            long pass,
            long fail,
            long unknown,
            long notApplicable,
            long unknownEligibility,
            long outOfScope) {

        public void validate() {
            if (input < 0 || scope < 0 || eligible < 0
                    || pass < 0 || fail < 0 || unknown < 0
                    || notApplicable < 0 || unknownEligibility < 0
                    || outOfScope < 0) {
                throw new IllegalArgumentException("Counts must not be negative");
            }
            if (eligible != pass + fail + unknown
                    || scope != eligible
                              + notApplicable + unknownEligibility
                    || input != scope + outOfScope) {
                throw new IllegalArgumentException(
                        "Invalid numerator/denominator partition");
            }
        }

        public Optional<BigDecimal> strictPassPct() {
            if (eligible == 0) {
                return Optional.empty();
            }
            return Optional.of(BigDecimal.valueOf(pass)
                    .multiply(BigDecimal.valueOf(100))
                    .divide(BigDecimal.valueOf(eligible),
                            2, RoundingMode.HALF_UP));
        }
    }

    // Call while the run's transaction is open.
    public static void insertResult(
            Connection cn, String runId, String metricId,
            int metricVersion, String segmentKey, Counts c)
            throws SQLException {

        c.validate();

        String sql = """
            INSERT INTO dq_metric_result (
                run_id, metric_id, metric_version, segment_key,
                input_count, scope_count, eligible_count,
                pass_count, fail_count, unknown_count,
                not_applicable_count, unknown_eligibility_count,
                out_of_scope_count
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """;

        try (PreparedStatement ps = cn.prepareStatement(sql)) {
            ps.setString(1, runId);
            ps.setString(2, metricId);
            ps.setInt(3, metricVersion);
            ps.setString(4, segmentKey);
            ps.setLong(5, c.input());
            ps.setLong(6, c.scope());
            ps.setLong(7, c.eligible());
            ps.setLong(8, c.pass());
            ps.setLong(9, c.fail());
            ps.setLong(10, c.unknown());
            ps.setLong(11, c.notApplicable());
            ps.setLong(12, c.unknownEligibility());
            ps.setLong(13, c.outOfScope());
            ps.executeUpdate();
        }
    }
}
~~~

The Java class intentionally **does not use `UPDATE`** to overwrite counts of an already recorded run. If a retry hits a primary-key conflict, the orchestrator should:

1. Read back the record for `run_id + metric_id + version + segment`.
2. If all invariant fields **match identically**, treat the retry as already succeeded without writing a duplicate.
3. If counts or metadata **differ**, raise a conflict error and require running under a **new run ID linked via revision**, never silently overwriting old data.

Inside one transaction, write the **run header before results**, confirm the expected number of metrics/segments, and then **COMMIT**. If any step fails, **ROLLBACK** so a partially populated run is never published. The snippet above is a **child writer method**, so transaction management and publication state belong to the calling service.

Also note a technical limit: summing counts in Java `long` can overflow for huge datasets, and PostgreSQL `bigint` has bounds. In practice, validate bounds or use overflow-checked addition (`Math.addExact`) when volumes can be massive.

## 8. Cases That Easily Create False Trends

### 8.1. Changing the Denominator or Definition

First measuring completeness across **all received orders**, and later across only **PAID orders**, can make the rate jump sharply even if zero records were fixed. This is a **break in series** caused by a new definition.

How to handle it:

- Increment **`metric_version`** and record the effective timestamp.
- On dashboards, mark the series break or split chart lines by version.
- If before/after comparison under one definition is needed, **backfill the new version onto past periods** (if sufficient raw data remains).
- Never stitch two differently versioned series together and claim improvement without proving equivalence.

### 8.2. Changing Segments or Data Mix

Suppose WEB scores 98% and APP scores 80%. Yesterday 90% of orders were WEB; today 50% are WEB. The overall rate drops even though **every channel maintained identical quality**. This is a **sample-mix** shift; to diagnose root causes, compare equivalent segments and inspect each segment's denominator.

When an overall metric is needed, compute:

~~~text
overall_pass_rate = SUM(pass_count)
                  / SUM(eligible_count)
~~~

Apply `SUM` only across **disjoint segments that cleanly partition the target set**. Never include the `ALL` row in the sum; never take an unweighted mean of percentages having different denominators.

### 8.3. Recounting Data During Replays or Pipeline Fixes

A job replaying events can inflate `input_count` and `eligible_count` if the pipeline lacks idempotency keys. Metric history must link to **snapshot ID, run ID, grain, business keys, and deduplication mechanisms**. Under **at-least-once** processing, never use raw message arrival count as the unique denominator unless message deliveries are specifically what is being measured.

A valid correction preserves **past result history**, appends a new entry, and attaches **reason, approver, and incident reference**.

### 8.4. Unfinalized Periods and Late-Arriving Events

When computing timeliness rates, distinguish:

- **Event time:** when the event occurred.
- **Ingestion time:** when the system received it.
- **Evaluation time:** when the DQ check ran.
- **Publication/record time:** when the result appeared in the history store.

If Nov 05 still has events arriving on Nov 06, the Nov 06 morning run may be **PROVISIONAL** until watermark/grace period passes. Once closed, write a separate **FINAL** record; if backfilled later, write a new revision record.

**Do not turn PROVISIONAL into FINAL by mutating the recorded historical row** if the system claims to be append-only. Better to insert a new FINAL run or use an audited publication/validity table. `source_watermark_at` must reflect source policy, never assuming current wall-clock time proves all events arrived.

### 8.5. Zero or Very Small Denominators

If `eligible_count = 0`, strict pass rate is undefined. With tiny denominators, a 1-record shift creates huge swings. For example:

- 9/10 passing = **90%**.
- 10/10 passing = **100%**.
- Difference of **10 percentage points**, yet only **1 more passing record** on the same denominator of 10.

Dashboards should display **P, D, rate, scope, and UNKNOWN volume**. For statistical alerting, account for sample size, segments, seasonality, and proper estimators; critical transaction-level business controls may still demand immediate action.

### 8.6. Quality Dimensions Do Not Share One Default Definition

| DQ Dimension | History Metric Example | What to Preserve When Comparing |
|---|---|---|
| **Completeness** | PAID orders with reference / total PAID orders | Eligibility, NULL/blank/sentinels, unarrived records |
| **Validity** | Orders with domain status / orders required to have status | Domain/version and parser; regex vs. true parser |
| **Accuracy** | Transactions matching reconciliation source / transactions requiring verification | Reconciled coverage, authoritative source version, UNKNOWN |
| **Consistency** | Orders whose amount matches line items / orders eligible for check | Rounding rules, currency unit, snapshots of both systems |
| **Uniqueness** | Keys appearing once / total keys | Key-based vs. excess-row counting; grain and dedup |
| **Timeliness** | Events ingested within SLA / events subject to SLA | Threshold, event time, watermark, and expected event count source |

An "accuracy" series checking only format does not become accuracy merely by keeping the same metric name across evaluation runs. Accuracy requires an **independent source of truth**, reconciliation rules, and evidence; insufficient evidence is **UNKNOWN**, never implicitly PASS.

## 9. Monitoring and Detecting Anomalies from History

Metric history enables detecting:

- **Quality degradation:** strict pass rate falls, `FAIL` count rises, defects concentrate in a source/segment.
- **Loss of coverage:** input/scope/eligible counts drop sharply even while pass rate stays high.
- **Loss of decidability:** unknown rate or unknown eligibility climbs.
- **Latency anomalies:** timeliness/freshness drops, watermark stalls, FINAL period runs behind schedule.
- **Remediation impact:** before/after fix comparison, error rates, quarantined rows, recovery time, and backfilled volume.
- **Definition shifts:** metric version or filters changed near the time a metric shifted.

Example computing period-over-period delta of **`FAIL` count** and strict pass rate across the effective series (reusing the `effective_runs` CTE from section 6):

~~~sql
WITH effective_runs AS (
    SELECT r.*
    FROM dq_evaluation_run AS r
    WHERE r.state = 'FINAL'
      AND r.data_product = 'order_snapshot'
      AND NOT EXISTS (
          SELECT 1
          FROM dq_evaluation_run AS newer
          WHERE newer.supersedes_run_id = r.run_id
            AND newer.state = 'FINAL'
      )
),
series AS (
    SELECT
        r.window_start,
        m.fail_count,
        m.unknown_count,
        m.eligible_count,
        100.0 * m.pass_count
              / nullif(m.eligible_count, 0) AS pct
    FROM effective_runs AS r
    JOIN dq_metric_result AS m USING (run_id)
    WHERE m.metric_id = 'PAID_REFERENCE_COMPLETENESS'
      AND m.metric_version = 1
      AND m.segment_key = 'ALL'
)
SELECT
    (window_start AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date,
    fail_count,
    fail_count - lag(fail_count) OVER (
        ORDER BY window_start
    ) AS fail_count_delta,
    unknown_count,
    eligible_count,
    round(pct, 2) AS pass_pct
FROM series
ORDER BY window_start;
~~~

The SQL above is a **trend inspection query**, not a complete anomaly detection algorithm. In operations, compare against **baselines by hour, weekday, segment, and seasonality**, with appropriate business thresholds and sample sizes. A severe erroneous event may require blocking individually even when overall system error rates remain low.

### 9.1. Do Not Store Only a Single Percentage

A history record should allow displaying side by side:

| What to View | Question Operators Can Answer |
|---|---|
| **Pass rate, fail rate, unknown rate** | How are quality and certainty changing? |
| **Numerator and denominator counts** | Did quality change, or did sample mix/scale change? |
| **Input, scope, eligible, excluded** | Were rows lost, or did measurement conditions shrink or drift? |
| **Per source / segment** | Which system, region, or group originated the errors? |
| **Run/metric version, watermark** | Which results are comparable, and which are incomplete? |
| **Revision history** | Who modified it, and why did historical numbers change? |

When multiple consumption goals exist, also store links to the **decisions being protected**. For instance, for fulfillment systems, a PAID order lacking transaction verification may need to **be held**, regardless of whether the global rate remains above reporting thresholds.

## 10. Operational Policies and History Storage

### 10.1. Safe Write Flow

~~~mermaid
flowchart TD
    A["Select source + period + metric version"] --> B["Lock snapshot and scope"]
    B --> C["Compute P/F/Q/D + remaining buckets"]
    C --> D{"Invariants pass?"}
    D -->|No| E["Halt publish + alert"]
    D -->|Yes| F["Write run + results in transaction"]
    F --> G["Verify all metrics/segments present"]
    G --> H["Publish PROVISIONAL or FINAL"]
    H --> I["Aggregate history + alerts"]
    I --> J["Backfill/correction needed?"]
    J -->|Yes| K["Create new run, link supersedes"]
    K --> C
~~~

Essential operational requirements:

1. **Never publish half-computed results:** write header and results in the same transaction, verifying the full metric and version set.
2. **Idempotency:** the same run ID and inputs must produce identical records. Retries must not double-count; different data requires a separately identified correction.
3. **Never silently rewrite history:** use revision/supersedes links, approver, reason, and audit logs; preserve read access to prior history.
4. **Version management:** metric definitions should be immutable once published; if logic changes, create a new version.
5. **Lineage metadata:** store snapshot ID, pipeline version, period `[start, end)`, watermark, and exclusion rules.
6. **Monitor the history store itself:** failed runs, periods missing FINAL, duplicate-key results, missing metrics/segments, evaluation-to-publication latency.
7. **Security and retention:** store aggregated counts, keeping PII out of metric tables; when failed keys/details must be stored, isolate them in access-controlled quarantine stores. Define retention, archival, and retrieval of published versions.

### 10.2. When to Use Snapshots, Event Logs, or Dedicated Metric Stores?

| Storage Pattern | Best Fit | Notes |
|---|---|---|
| **Append-only relational tables** | Moderate metric volume needing clean SQL/auditing | Keys, indexes by metric/period, time partitioning |
| **Time-series database / metrics platform** | Frequent observation, low-latency alerting | May enforce rolling retention; need separate metadata store for audits |
| **Historical tables on lake/warehouse** | High-dimensional slicing, large batches, long-term reconciliation | Organize partitions, snapshot lineage, and schema versions |
| **Event log + materialized views** | Event-driven reconstruction of publication states | Control event ordering, duplicates, corrections, and projections |

A practical setup uses a **monitoring system** for operational alerting and a **versioned history store** for analytics, auditing, and long-term comparison. Never assume a time-series storing only `metric_id, timestamp, value` suffices: definitions, denominators, and correction lineage can be lost.

## 11. Practice Exercises

### Exercise 1. Distinguishing Two Types of Change

There are three results:

- Nov 05, run A: 92/100 = 92%.
- Nov 05, run B after backfill: 96/102 ≈ 94.12%.
- Nov 06, run C: 104/110 ≈ 94.55%.

Compute the **revision delta** and the **period-over-period delta using current effective results**. Explain why both must not be interpreted as quality improving over time.

### Exercise 2. Choosing History Keys

A system stores `metric_id, measured_at, pass_pct` and runs every 5 minutes. It does not distinguish source, version, segment, or business period. Propose the minimum keys and metadata to add to prevent overwrites, duplicates, and invalid comparisons.

### Exercise 3. Good Rate When Data Is Lost

Yesterday received 10,000 records with 9,700 valid. Today the pipeline received only 1,000 records with 990 valid. Valid rate rose from **97% → 99%**. Can you conclude data got better? Name the counts and evidence needed to verify.

### Exercise 4. Changing Rules Without Changing Names

A timeliness rule used to be **event-to-ingestion ≤ 10 minutes**, then changed to **≤ 5 minutes**. A project owner wants to stitch both series together because both share the name `ORDER_TIMELINESS`. What will you do so charts do not mislead?

### Exercise 5. Comparing Across Different Sample Sizes

Channel WEB has 80/100 passing records, APP has 9/10 passing. Compute the correct combined rate and explain why averaging the two channel rates is wrong without specified weights.

### Answers and Hints

1. **Nov 05 revision:** 94.1176% − 92% ≈ **+2.12 percentage points**. **Period-over-period:** 94.5455% − 94.1176% ≈ **+0.43 percentage points**. The revision delta reflects updated source/counts **for the exact same period**.
2. Minimum needed: `run_id`, `metric_id + metric_version + segment_key`, data product/source, window `[start,end)`, grain, snapshot/watermark, `evaluated_at/recorded_at`, state, numerator/denominator, and correction link.
3. **Cannot conclude yet.** Need expected source count, received inputs, parser rejections, quarantine count, eligibility, source/version, pipeline status, and segments. The rate may have risen simply because 9,000 records never arrived.
4. Create a **new metric version** or new series; clearly annotate the threshold change. To compare across periods, recompute past periods under the same 5-minute threshold from raw data, if available.
5. Correct combined rate = **(80 + 9) / (100 + 10) = 89/110 ≈ 80.91%**. The simple average of 80% and 90% is 85%, which is wrong if the goal is the rate across **all 110 records**.

## 12. Pre-Publication Checklist for DQ History Series

- [ ] Every metric has **ID, version, DQ dimension, formula, grain, scope, eligibility, owner**.
- [ ] Every run has **run ID**, data product, snapshot ID, pipeline version, period `[start,end)`, evaluation and recording timestamps.
- [ ] Results store **PASS, FAIL, UNKNOWN, eligible denominator**, out-of-scope, not-applicable, and unknown-eligibility counts.
- [ ] Validated **partition invariants**, NULL/N/A when denominator is 0, and no double-counting of replayed records.
- [ ] Distinguished **PROVISIONAL / FINAL**, watermark, late arrivals, and publication schedule.
- [ ] Implemented **revision/supersedes** mechanics; old runs are never deleted or silently overwritten.
- [ ] Supports querying both **current effective results** and **results published at a past point in time**.
- [ ] Compares runs only when **metric version, grain, scope, segment, time semantics, and rules** are equivalent.
- [ ] Charts always show **numerator, denominator, sample size, and version info**; never bridge missing periods without annotation.
- [ ] Monitors **volume, freshness, fail/unknown rate, revision frequency, missing runs**, and consumer impact.
- [ ] Has policies for **access control, audit, retention, owner, and incident linkage**.

**Conclusion:** Storing data quality metric history means preserving **how we measured, what we measured, raw counts, timestamps, sources, and versions**, alongside every revision. Only with this evidence can a DATA_QUALITY team compare periods fairly, spot real shifts, pinpoint root causes, assess remediation effectiveness, and supply trustworthy results for business decisions.
