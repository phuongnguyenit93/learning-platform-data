# Aggregating Metrics Across Columns, Tables, and Data Pipelines

## Lesson Objectives

In the **DATA_QUALITY** module, data quality is evaluated across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Measuring a single `NULL` rate or checking data types is not enough: a column can be complete yet violate its value domain, a table can have valid rows yet contain duplicate keys, and a pipeline can succeed technically while still publishing wrong numbers.

This lesson in the **Measurement Models** chapter focuses on building, computing, and **aggregating quality metrics** across three tiers:

1. **Column:** how many values in each field are missing or violate rules?
2. **Table/dataset:** how many records satisfy rules *simultaneously*; are keys, relationships, and total record counts trustworthy?
3. **Data pipeline:** with what completeness, latency, and stability is data received, validated, reconciled, and ready for publication?

After this lesson, learners will be able to define **numerators, denominators, grain, and cutoff times** for each metric; write SQL for each tier; use Java to evaluate quality gates; avoid double-counting errors or mis-averaging rates; and design monitoring and incident workflows when metrics breach thresholds.

## 1. From Individual Checks to a Three-Tier Measurement Model

A straightforward measurement architecture:

~~~mermaid
flowchart TD
    A["Raw / source: data + manifest"] --> B["Column-level profiling"]
    B --> C["Table-level record and relationship checks"]
    C --> D["Cross-stage pipeline reconciliation / controls"]
    D --> E{"Quality gate"}
    E -->|PASS / WARN| F["Publish eligible data"]
    E -->|BLOCK| G["Quarantine, investigate, replay"]
    B --> H["Metric store + dashboard"]
    C --> H
    D --> H
    E --> H
~~~

The three tiers are **related but not identical**. Having 95% of required cells populated does not guarantee 95% complete rows; when multiple rules fail on one row, total violations exceed errored rows. Moreover, a high table pass rate does not prove all source events were received or published on time.

| Tier | Unit of Observation | Example Metrics | Business Question |
| --- | --- | --- | --- |
| **Column** | One cell of one column, within a defined row set | `missing_pct`, `valid_pct`, distribution, out-of-domain rate | Is `amount_vnd` missing or invalid? |
| **Table** | Record, business key, relationship, or entire set | `complete_row_pct`, `rule_pass_pct`, duplicate keys, foreign-key mismatches | How many orders are eligible for use? |
| **Pipeline** | Source event, batch, run, partition, stage, time window | `receive_coverage_pct`, `stage_pass_pct`, `reconciliation_pct`, freshness, p95 latency, SLA run rate | Was data processed and ready as expected? |

**Core principle:** every metric must state **what is measured**, **on which population**, **at what timestamp**, and **when data is considered ready to finalize**. Under the same name "completeness," completeness of a *cell*, *row*, *source event*, *partition*, and *pipeline stage* all use different denominators.

## 2. Define Metrics Before Computing

A metric can be specified via a measurement contract:

| Attribute | Meaning | Example |
| --- | --- | --- |
| `metric_id` | Stable name, independent of dashboard labels | `orders.amount.valid_pct` |
| `dataset` and `grain` | Dataset and counted unit | Ingested row of `raw_orders` |
| `numerator` / `denominator` | Exact numerator/denominator | Rows with `amount_vnd > 0` / total checked rows |
| `filters` | Population selection rules | Transactions in target partition/closing date |
| `dimensions` | Analytical breakdown axes | Date, source, channel, status, schema version |
| `time_semantics` | Timestamp and timezone | Event date in UTC, `as_of` cutoff time |
| `rule_version` | Version of measurement definition | `v1`: positive order amount |
| `owner` and `threshold` | Owner, threshold, severity | Data owner; mandatory amount errors = 0 |
| `lineage` | Traceability back to source and run | `run_id`, `batch_id`, manifest, and pipeline version |

For any rate, the fundamental formula is:

\[
\text{Rate (\%)} = 100 \times \frac{\text{units meeting condition}}{\text{eligible units measured}}
\]

If the denominator is **0**, the rate is generally **undefined** (represented as `NULL` or `NO_DATA`), never defaulting to 0% or 100%. Also include a metric tracking **missing groups/partitions** so an empty table is never misread as "zero errors."

Frequently confused concepts:

- **Missing:** `NULL`, blank strings, or placeholder codes treated as empty by business rules. Normalize before counting.
- **Validity:** compliance with value domains, constraints, types, and business rules. `amount_vnd = 50000` can be valid yet still **inaccurate**.
- **Accuracy:** comparing values against an independent authoritative source sharing key, unit, timestamp, and state.
- **Consistency:** tables/systems/relationships do not contradict each other—such as customer ID existing in the reference table or statuses synced between two sources.
- **Uniqueness:** must specify key and grain; multiple CDC events for one order are not automatically duplicate errors.
- **Timeliness:** distinguish per-event **latency**, dataset **freshness**, and pipeline run **timeliness**.

If any of these components change, old and new metrics may no longer be comparable; increment the metric version and document the change.

## 3. Hands-On Dataset: An Order Batch

The SQL section uses **PostgreSQL** and runs sequentially within **the same session** because it uses temporary tables. This simulates a batch on Dec 10, 2026, with UTC timestamps. We assume **one raw row is one event arrival** and **each `order_id` is expected to appear only once in the batch**. In real CDC systems, replace the uniqueness rule with an appropriate event key and version.

### 3.1. Create the Raw Source

~~~sql
CREATE TEMP TABLE raw_orders (
    ingest_row_id bigint PRIMARY KEY,
    batch_id      text NOT NULL,
    order_id      text,
    customer_id   text,
    amount_vnd    numeric(14, 2),
    status        text,
    event_at      timestamptz,
    ingested_at   timestamptz
);

INSERT INTO raw_orders
 (ingest_row_id, batch_id, order_id, customer_id,
  amount_vnd, status, event_at, ingested_at)
VALUES
 (1,  'b001', 'O-100', 'C01', 120000, 'PAID',
  '2026-12-10 08:00+00', '2026-12-10 08:05+00'),
 (2,  'b001', 'O-101', 'C02',  85000, 'PAID',
  '2026-12-10 08:10+00', '2026-12-10 08:12+00'),
 (3,  'b001', 'O-102', NULL,  100000, 'PAID',
  '2026-12-10 08:20+00', '2026-12-10 08:22+00'),
 (4,  'b001', 'O-103', 'C03',   -200, 'PAID',
  '2026-12-10 08:30+00', '2026-12-10 08:31+00'),
 (5,  'b001', 'O-104', 'C04',  30000, 'UNKNOWN',
  '2026-12-10 08:40+00', '2026-12-10 08:43+00'),
 (6,  'b001', 'O-104', 'C04',  30000, 'UNKNOWN',
  '2026-12-10 08:40+00', '2026-12-10 08:44+00'),
 (7,  'b001', 'O-105', 'C05',  60000, 'PAID',
  '2026-12-10 09:00+00', '2026-12-10 10:10+00'),
 (8,  'b001', 'O-106', 'C06',  75000, 'PAID',
  '2026-12-10 09:30+00', '2026-12-10 09:35+00'),
 (9,  'b001', 'O-107', 'C07',   NULL, 'PAID',
  '2026-12-10 09:50+00', '2026-12-10 09:55+00'),
 (10, 'b001', 'O-108', 'C08',  50000, 'PAID',
  '2026-12-10 10:00+00', '2026-12-10 10:03+00');
~~~

The dataset is designed to contain multiple defect types:

| Row | Observation | Rule / Quality Dimension |
| --- | --- | --- |
| 3 | Missing `customer_id` | Completeness |
| 4 | `amount_vnd = -200` on positive-amount orders | Validity |
| 5 and 6 | Duplicate `O-104` and status `UNKNOWN` | Uniqueness and validity; **each row violates two rules** |
| 7 | Event arrived after 70 minutes vs. illustrative 30-minute threshold | Timeliness |
| 9 | Missing amount | Completeness and mandatory-amount check |
| 10 | Amount may be inaccurate despite being positive, caught via reconciliation | Accuracy |

In this example, rules for customer, amount, status, timestamps, and duplicate IDs are **hard rules**: violations prevent the row from proceeding to the next step. Late arrival is a **warning**: it may be ingested, though requiring an alert or window recomputation. This is an **illustrative policy** and must be tailored to data usage requirements.

## 4. Tier 1 — Measuring Quality by Column

### 4.1. Turning Checks into Metrics with Clear Denominators

For column `c` over `N` rows:

\[
\text{missing\_pct}(c)=100\times\frac{\text{missing\_count}(c)}{N}
\]

\[
\text{valid\_pct}(c)=100\times\frac{\text{valid\_count}(c)}{N}
\]

Here `valid_count` includes **all rows satisfying the rule** and does not treat `NULL` as valid by default. If you want to measure "valid among populated values," the denominator must be **non-empty values** and the metric must have a distinct name. Never change the denominator in a dashboard while keeping the same metric name.

### 4.2. SQL Profiling of Four Business Columns

We normalize emptiness using `BTRIM`. `order_id` and `customer_id` are valid when non-blank; `amount_vnd` is valid when positive; `status` is valid if in `NEW`, `PAID`, `CANCELLED`.

~~~sql
CREATE TEMP VIEW column_quality AS
SELECT
    c.column_name,
    COUNT(*) AS checked_values,
    COUNT(*) FILTER (WHERE c.is_missing) AS missing_values,
    COUNT(*) FILTER (WHERE c.is_valid IS TRUE) AS valid_values,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE c.is_missing)
              / NULLIF(COUNT(*), 0), 2
    ) AS missing_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE c.is_valid IS TRUE)
              / NULLIF(COUNT(*), 0), 2
    ) AS valid_pct
FROM raw_orders AS r
CROSS JOIN LATERAL (
    VALUES
      ('order_id',
       NULLIF(BTRIM(r.order_id), '') IS NULL,
       NULLIF(BTRIM(r.order_id), '') IS NOT NULL),
      ('customer_id',
       NULLIF(BTRIM(r.customer_id), '') IS NULL,
       NULLIF(BTRIM(r.customer_id), '') IS NOT NULL),
      ('amount_vnd',
       r.amount_vnd IS NULL,
       r.amount_vnd IS NOT NULL AND r.amount_vnd > 0),
      ('status',
       r.status IS NULL OR BTRIM(r.status) = '',
       COALESCE(r.status IN ('NEW', 'PAID', 'CANCELLED'), FALSE))
) AS c(column_name, is_missing, is_valid)
GROUP BY c.column_name;

SELECT *
FROM column_quality
ORDER BY column_name;
~~~

Expected result:

| Column | Checked Cells | Missing | Valid | Missing % | Valid % |
| --- | ---: | ---: | ---: | ---: | ---: |
| `order_id` | 10 | 0 | 10 | 0% | 100% |
| `customer_id` | 10 | 1 | 9 | 10% | 90% |
| `amount_vnd` | 10 | 1 | 8 | 10% | 80% |
| `status` | 10 | 0 | 8 | 0% | 80% |

A non-empty column can still be invalid: `status` has **0 missing cells** yet **2 invalid `UNKNOWN` values**. The amount column has **1 `NULL` cell** and **1 negative cell**, leaving validity at 80%.

### 4.3. Cell-Level Aggregation Requires Explicit Annotation

If all four columns are mandatory with equal weight, total checked cells = **4 × 10 = 40**, total missing cells = **2**, so **cell completeness** is:

\[
100\times\frac{40-2}{40}=95\%
\]

Compute via **total numerator / total denominator**, not by averaging column rates when columns have different denominators. If assigning custom weights to critical columns, publish the weights and business rationale.

However, **95% complete cells does not equal 95% complete rows**: the two missing cells occur in two different records, so only **8/10 rows (80%)** have all four fields present. Row-level completeness must be measured via **AND** across all mandatory fields in Tier 2.

## 5. Tier 2 — Aggregating by Record and by Table

### 5.1. Computing Per-Row Statuses

At the table tier, distinguish:

- **Violation count:** a single row may appear multiple times across multiple rules.
- **Distinct violated rows:** a row is counted once even if it fails multiple rules.
- **Duplicate excess rows:** total rows with valid keys minus distinct keys—**different** from total rows belonging to duplicate key groups.
- **Rows passing all hard rules:** eligible for the next reconciliation step.
- **Late-arriving rows:** an independent warning, not necessarily failing hard rules.

Create a view with normalized business keys; assume `order_id` must be unique within a `batch_id`:

~~~sql
CREATE TEMP VIEW order_row_checks AS
WITH grouped AS (
    SELECT
        r.*,
        NULLIF(UPPER(BTRIM(r.order_id)), '') AS order_key,
        COUNT(*) OVER (
            PARTITION BY
                r.batch_id, NULLIF(UPPER(BTRIM(r.order_id)), '')
        ) AS copies_in_batch
    FROM raw_orders r
)
SELECT
    g.*,
    (
        g.order_key IS NULL
        OR NULLIF(BTRIM(g.customer_id), '') IS NULL
        OR g.amount_vnd IS NULL
        OR g.amount_vnd <= 0
        OR (g.status IN ('NEW', 'PAID', 'CANCELLED')) IS NOT TRUE
        OR g.event_at IS NULL
        OR g.ingested_at IS NULL
        OR (g.order_key IS NOT NULL AND g.copies_in_batch > 1)
    ) AS hard_failed,
    (
        g.event_at IS NOT NULL
        AND g.ingested_at IS NOT NULL
        AND g.ingested_at - g.event_at > INTERVAL '30 minutes'
    ) AS late_arrival
FROM grouped g;
~~~

Because `OR` is used, a row with multiple defects has **a single `hard_failed = TRUE` flag**. For example, `O-104` has two duplicate rows, both also having status `UNKNOWN`; do not report "4 errored rows" by adding duplicate errors to status errors.

In the sample data, the **5 `hard_failed` rows** are rows 3, 4, 5, 6, and 9; the **5 rows passing hard rules** are 1, 2, 7, 8, and 10. Row 7 arrived late yet remains eligible for subsequent checks.

### 5.2. Computing the Table Summary

~~~sql
SELECT
    batch_id,
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(order_id), '') IS NOT NULL
          AND NULLIF(BTRIM(customer_id), '') IS NOT NULL
          AND amount_vnd IS NOT NULL
          AND NULLIF(BTRIM(status), '') IS NOT NULL
    ) AS complete_rows,
    COUNT(*) FILTER (WHERE hard_failed) AS hard_failed_rows,
    COUNT(*) FILTER (WHERE NOT hard_failed) AS hard_pass_rows,
    COUNT(*) FILTER (WHERE late_arrival) AS late_rows,
    COUNT(DISTINCT order_key) AS distinct_nonblank_orders,
    COUNT(*) FILTER (WHERE order_key IS NOT NULL)
      - COUNT(DISTINCT order_key) AS duplicate_excess_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE NOT hard_failed)
              / NULLIF(COUNT(*), 0), 2
    ) AS hard_pass_pct
FROM order_row_checks
GROUP BY batch_id;
~~~

Batch `b001` yields:

| Metric | Result |
| --- | ---: |
| `raw_rows` | 10 |
| `complete_rows` | 8 |
| `hard_failed_rows` | 5 |
| `hard_pass_rows` | 5 |
| `hard_pass_pct` | 50% |
| `late_rows` | 1 |
| `distinct_nonblank_orders` | 9 |
| `duplicate_excess_rows` | 1 |

Here **complete rows = 80%** differs from **hard rule pass = 50%**. Complete rows can still have invalid amounts, invalid statuses, or duplicate keys.

To measure **all rows belonging to duplicate key groups**, rather than excess duplicate rows, use:

~~~sql
SELECT
    COUNT(*) FILTER (
        WHERE order_key IS NOT NULL AND copies_in_batch > 1
    ) AS rows_in_duplicate_groups
FROM order_row_checks;
~~~

The result is **2**, because both `O-104` rows belong to the duplicate group; excess rows after keeping *one valid representative row* would theoretically be **1**. In real systems, never arbitrarily keep one row when the record itself is invalid or when duplicates are versioned CDC events.

### 5.3. Mapping to the Six Quality Dimensions

| Dimension | Table-Level Metric Example | What Else Is Needed? |
| --- | --- | --- |
| **Completeness** | Rate of rows with all mandatory fields | Reconcile row/partition counts against manifest to detect **entirely lost records**. |
| **Validity** | Rate of rows passing all domain rules simultaneously | State-dependent rules, e.g., refunds may validly be negative if modeled. |
| **Accuracy** | Rate of values matching authoritative source | Consider only reconcilable set; separately log key mismatches. |
| **Consistency** | Foreign key existence rate, mismatched record-pair count | Check at aligned timestamp/snapshot to avoid sync-lag false alarms. |
| **Uniqueness** | Rows in duplicate key groups and excess duplicate rows | Specify `grain` and CDC/retry policy. |
| **Timeliness** | Rate of rows exceeding latency threshold; partition freshness | Distinguish event time, ingest time, and publication time. |

If a single table-level summary metric is needed, **rate of rows passing all hard rules** is the clearest. Even so, still display per-rule details: a single score does not show whether errors lie in amounts, identifiers, or latency.

## 6. Tier 3 — Aggregating Across Pipeline Stages

A pipeline typically has stages **ingest → validate → reconcile → prepare for publish → quality gate**. Each stage has a different denominator, so raw counts must be stored under the same `run_id` or `batch_id`.

### 6.1. Reconciling Accuracy Against an Authoritative Source

Suppose the payment ledger at the same cutoff records paid amounts for the five orders passing hard rules. This is illustrative only; in production, match the exact transaction version, currency, refunds/fees, and reconciliation timestamp.

~~~sql
CREATE TEMP TABLE paid_ledger (
    order_id text PRIMARY KEY,
    ledger_amount_vnd numeric(14, 2) NOT NULL
);

INSERT INTO paid_ledger (order_id, ledger_amount_vnd)
VALUES
    ('O-100', 120000),
    ('O-101',  85000),
    ('O-105',  60000),
    ('O-106',  75000),
    ('O-108',  49000);

CREATE TEMP VIEW valid_orders AS
SELECT *
FROM order_row_checks
WHERE NOT hard_failed;

CREATE TEMP VIEW reconciled_orders AS
SELECT
    v.*,
    l.ledger_amount_vnd,
    CASE
        WHEN l.order_id IS NULL THEN 'UNMATCHED'
        WHEN v.amount_vnd = l.ledger_amount_vnd THEN 'MATCH'
        ELSE 'MISMATCH'
    END AS reconciliation_status
FROM valid_orders v
LEFT JOIN paid_ledger l
  ON l.order_id = v.order_key;

SELECT
    reconciliation_status,
    COUNT(*) AS rows_in_status
FROM reconciled_orders
GROUP BY reconciliation_status
ORDER BY reconciliation_status;
~~~

Among the five rows valid structurally and by internal business rules, **4 rows are `MATCH`**, **1 row is `MISMATCH`** (`O-108`: raw = 50,000 VND, ledger = 49,000 VND), and **0 rows are `UNMATCHED`**.

**Accuracy rate over the reconciled set** is:

\[
\frac{4\ \text{matching rows}}{5\ \text{rows with reconciliation source}} \times100 = 80\%
\]

If the payment source contained only three keys, the two missing keys could neither be counted as "accurate" nor automatically as "wrong value"; separately record **reconciliation coverage** and **unmatched count**. `LEFT JOIN` preserves unmatched rows, preventing `INNER JOIN` from silently dropping them from metrics.

### 6.2. Volume Funnel and Stage Conversion Rates

Suppose the source manifest confirms **10 raw events** emitted (including all expected arrivals). Since both use the same event unit, `expected_events` can be compared directly with `received_events`. Never compare **distinct orders** from one source directly against **events** from another.

~~~sql
WITH counters AS (
    SELECT
        10::bigint AS expected_events,
        (SELECT COUNT(*) FROM raw_orders) AS received_events,
        (SELECT COUNT(*) FROM order_row_checks
         WHERE hard_failed) AS rejected_at_validation,
        (SELECT COUNT(*) FROM valid_orders) AS validation_pass,
        (SELECT COUNT(*) FROM reconciled_orders
         WHERE reconciliation_status = 'MATCH') AS ready_for_publish,
        (SELECT COUNT(*) FROM reconciled_orders
         WHERE reconciliation_status = 'MISMATCH') AS amount_mismatch,
        (SELECT COUNT(*) FROM reconciled_orders
         WHERE reconciliation_status = 'UNMATCHED') AS unmatched_reference
)
SELECT
    *,
    ROUND(
        100.0 * received_events / NULLIF(expected_events, 0), 2
    ) AS receive_coverage_pct,
    ROUND(
        100.0 * validation_pass / NULLIF(received_events, 0), 2
    ) AS validation_pass_pct,
    ROUND(
        100.0 * ready_for_publish / NULLIF(validation_pass, 0), 2
    ) AS reconciliation_match_pct,
    ROUND(
        100.0 * ready_for_publish / NULLIF(received_events, 0), 2
    ) AS end_to_end_ready_pct
FROM counters;
~~~

Illustrative output:

<escape> </escape>

| Stage | Numerator / Denominator | Metric |
| --- | --- | ---: |
| Ingest from source | 10 / 10 source events | **100% receive coverage** |
| Pass hard rules validation | 5 / 10 received rows | **50% validation pass** |
| Reconcile against payment ledger | 4 / 5 validated rows | **80% reconciliation match** |
| Ready for publication | 4 / 10 received raw rows | **40% end-to-end ready** |

When **the same set of rows passes sequentially through filtering stages**, the multiplicative identity holds:

\[
\text{Ready ratio} =
\frac{\text{validation pass}}{\text{received}}
\times
\frac{\text{reconciliation match}}{\text{validation pass}}
=50\%\times80\%=40\%.
\]

This is the **publication-readiness rate**, **not a guarantee that 4 rows were actually published**. If the quality gate policy blocks the entire batch whenever critical errors exist, batch `b001` enters **BLOCK** status and actually published rows for this batch are **0** until remediated or approved under policy.

Multiplying stage rates **does not apply mechanically** if a stage fans one event out into multiple rows, aggregates multiple rows into one, enriches from other sources, or changes grain. In those cases, measure **input/output row counts**, **distinct keys**, **expected transformation counts**, and **lineage**, rather than calling every `output/input` ratio a "quality rate."

### 6.3. Run Success Rate, Freshness, and Latency Are Separate Metrics

A pipeline can run on schedule with bad data; conversely, a batch may require replay to recover late data. Keep separate:

- **Run reliability:** `successful_runs / scheduled_eligible_runs` in a finalized window. Define clearly whether "successful" means technical completion or passing the quality gate; track both separately.
- **Coverage:** `received_events / source_expected_events`, at matching grain and snapshot. Can exceed 100% when duplicate events occur; never cap at 100% to hide excess data.
- **Event latency:** `ingested_at - event_at` per event; record p50, p95, p99, and SLA breach count. Never average per-batch p95s to obtain an overall p95.
- **Data freshness:** `as_of - max(event_at)` of data currently available at **the stage being measured**. Raw freshness does not represent published-table freshness.
- **Publish timeliness:** minutes between publication deadline and actual publication; can track `on_time_published_partitions / due_partitions`.
- **Reconciliation coverage:** rows whose key matched the reference source / rows requiring reconciliation; keep separate from value-match rate among matched rows.

Example measuring event latency and raw freshness at a specific timestamp:

~~~sql
WITH sample AS (
    SELECT
        EXTRACT(EPOCH FROM (ingested_at - event_at)) / 60.0
            AS latency_minutes
    FROM raw_orders
    WHERE event_at IS NOT NULL AND ingested_at IS NOT NULL
)
SELECT
    COUNT(*) AS events_with_timestamps,
    COUNT(*) FILTER (WHERE latency_minutes > 30)
        AS late_over_30m_rows,
    ROUND(
        PERCENTILE_CONT(0.95)
            WITHIN GROUP (ORDER BY latency_minutes)::numeric, 2
    ) AS latency_p95_minutes
FROM sample;

SELECT
    EXTRACT(EPOCH FROM (
        TIMESTAMPTZ '2026-12-10 10:15:00+00' - MAX(event_at)
    )) / 60.0 AS raw_event_freshness_minutes,
    EXTRACT(EPOCH FROM (
        TIMESTAMPTZ '2026-12-10 10:15:00+00' - MAX(ingested_at)
    )) / 60.0 AS raw_ingest_freshness_minutes
FROM raw_orders;
~~~

In the sample: **1/10 events** arrived over 30 minutes late; `raw_event_freshness_minutes` is **15 minutes**, while `raw_ingest_freshness_minutes` is **5 minutes**. Those are two distinct semantics. If the batch remains BLOCKED, published tables can be much staler even though raw looks "fresh."

Note that `PERCENTILE_CONT` measures over currently observed rows; anomalous timestamps or clock skew must be identified and flagged—never silently clamp negative latencies to 0 without investigation.

## 7. Aggregating Metrics Properly: Common Traps

### 7.1. Sum Numerators and Denominators Before Dividing

Suppose `amount_vnd` across two partitions has:

| Partition | Valid | Total Rows | Rate |
| --- | ---: | ---: | ---: |
| A | 9 | 10 | 90% |
| B | 50 | 100 | 50% |

The arithmetic mean of the two rates is **70%**, whereas the valid rate across **all 110 rows** is:

\[
100\times\frac{9+50}{10+100} \approx 53.64\%.
\]

Because the two groups differ in size, aggregated metrics must rely on **additive counts** and corresponding denominators. Never take `AVG(valid_pct)` across differently sized groups.

SQL illustrating weighted aggregation:

~~~sql
WITH per_group(group_name, valid_rows, checked_rows) AS (
    VALUES
        ('A', 9::bigint, 10::bigint),
        ('B', 50::bigint, 100::bigint)
)
SELECT
    SUM(valid_rows) AS total_valid,
    SUM(checked_rows) AS total_checked,
    ROUND(
        100.0 * SUM(valid_rows) / NULLIF(SUM(checked_rows), 0), 2
    ) AS weighted_valid_pct
FROM per_group;
~~~

### 7.2. Do Not Sum Error Counts When Rules Overlap

If `O-104` both duplicates keys and has an invalid status, adding **2 duplicate rows** and **2 invalid-status rows** gives **4 violations**, yet only **2 physical rows** are affected in this group.

When aggregating at the table level, use an `affected_rows` metric based on **distinct row IDs**:

~~~sql
SELECT
    COUNT(*) AS checked_rows,
    COUNT(*) FILTER (WHERE hard_failed) AS affected_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE hard_failed)
              / NULLIF(COUNT(*), 0), 2
    ) AS affected_pct
FROM order_row_checks;
~~~

If errors are stored as `(ingest_row_id, rule_code)`, use `COUNT(DISTINCT ingest_row_id)` for affected rows and `COUNT(*)` for violation count. The two metrics answer two different questions.

### 7.3. Choosing Aggregation Methods by Metric Type

| Metric Type | Aggregation Across Groups/Partitions/Runs | Pitfall to Avoid |
| --- | --- | --- |
| Checked rows, per-rule errors (on disjoint groups) | `SUM` counts | Summing the same row appearing in non-disjoint groups. |
| Missing/valid rates | `SUM(numerator) / SUM(denominator)` | `AVG(percent)` across differently sized groups. |
| Rows failing multiple rules | Union by **distinct record ID** | Summing per-rule violation counts as errored rows. |
| Duplicate keys across partitions | Check keys over declared uniqueness scope | Summing duplicates if keys validly repeat across partitions. |
| p95/p99 latency | Compute from pooled observations or mergeable quantile sketches | Averaging p95 across multiple runs. |
| Source completeness | Reconcile manifests and matching scopes | Using received rows as denominator, hiding lost source data. |
| Run success rate | `successful_eligible_runs / eligible_runs` | Mixing unfinalized runs or retries into denominator without rules. |
| Accuracy | Matched reconciliations / reconcilable rows; report coverage separately | Counting only inner-joined rows, ignoring unmatched keys. |

**Simpson's paradox** can occur when group proportions shift: overall table rate rises even while every individual group worsens (or vice versa). Therefore, dashboards should allow slicing by source, time, channel, severity, and rule version alongside each group's sample size.

### 7.4. When a Composite Score Is Needed

A weighted overall score can be constructed, such as:

\[
Q_{\mathrm{weighted}}
= \sum_{d=1}^{6} w_d \times Q_d,
\quad
\sum_{d=1}^{6} w_d = 1,\quad w_d\ge0.
\]

Here each `Q_d` is normalized to the same scale and compared only when measurement criteria hold. However, **never let an overall score mask critical errors**: a batch with 50% accuracy could still score high thanks to the other dimensions. Therefore, use a **two-layer decision model**:

1. **Hard gate:** block publication if any mandatory rule fails (order ID, amounts, financial reconciliation, missing critical partitions, etc.).
2. **Score/trend:** use composite and per-dimension scores to track improvements, prioritize investigation, and evaluate SLAs.

If a dimension has not been measured yet, display **NOT_MEASURED** instead of defaulting to 100 points; composite scores should state which dimensions are covered and the policy for missing metrics.

## 8. Making Decisions in Java

SQL collects verifiable metrics. The Java layer reads those results, checks thresholds, and produces an explained decision. The example below uses **Java 17+** and standard libraries only, expressing an illustrative policy that **blocks batch publication on any hard error or ledger mismatch**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class QualityGate {
    enum Decision { PASS, WARN, BLOCK }

    record Metrics(
        long expectedEvents,
        long receivedEvents,
        long validationRejected,
        long validationPassed,
        long reconciledComparable,
        long amountMismatches,
        long unmatchedReferences,
        long lateEvents,
        long readyForPublish
    ) {}

    record Evaluation(Decision decision, List<String> reasons) {}

    static Evaluation evaluate(Metrics metrics) {
        List<String> reasons = new ArrayList<>();
        Decision decision = Decision.PASS;

        if (metrics.expectedEvents() != metrics.receivedEvents()) {
            decision = Decision.BLOCK;
            reasons.add("SOURCE_VOLUME_MISMATCH");
        }
        if (metrics.validationRejected() > 0) {
            decision = Decision.BLOCK;
            reasons.add("HARD_RULE_FAILURE");
        }
        if (metrics.amountMismatches() > 0) {
            decision = Decision.BLOCK;
            reasons.add("ACCURACY_MISMATCH");
        }
        if (metrics.unmatchedReferences() > 0) {
            decision = Decision.BLOCK;
            reasons.add("RECONCILIATION_UNMATCHED");
        }
        if (metrics.lateEvents() > 0) {
            reasons.add("LATE_ARRIVAL");
            if (decision == Decision.PASS) {
                decision = Decision.WARN;
            }
        }
        if (metrics.readyForPublish() > metrics.validationPassed()) {
            decision = Decision.BLOCK;
            reasons.add("INVALID_STAGE_COUNTS");
        }
        return new Evaluation(decision, List.copyOf(reasons));
    }

    public static void main(String[] args) {
        Metrics batch = new Metrics(
            10, // expected source events
            10, // raw rows received
             5, // rows failing hard rules
             5, // rows passing hard rules
             5, // rows with payment ledger for reconciliation
             1, // amount mismatches
             0, // missing reconciliation keys
             1, // late arrivals
             4  // eligible ready for publication
        );
        System.out.println(evaluate(batch));
    }
}
~~~

The program outputs **BLOCK** with reasons `HARD_RULE_FAILURE`, `ACCURACY_MISMATCH`, `LATE_ARRIVAL`. `LATE_ARRIVAL` is a warning and must not override the BLOCK status triggered by critical errors.

In production, replace hardcoded thresholds with **versioned data contract** configuration, verify all metrics belong to **the same run, snapshot, and policy**, handle missing metrics/empty tables, post-cutoff arrivals, and define whether **partial publish** is permitted. A quality gate must record **who approved an exception, why, and when it expires** if data is published despite breaching thresholds.

## 9. Monitoring, Traceability, and Incident Handling

### 9.1. Minimal Metric Suite for Dashboards

| Tier | Metric | Breakdown Dimensions | When It Degrades, What to Check? |
| --- | --- | --- | --- |
| Column | `missing_pct`, `invalid_pct` | Column, schema version, source | Payload, mapping, contract, blank normalization |
| Table | `hard_pass_pct`, `affected_rows` | Dataset, partition, rule version | Violated rules and list of affected keys |
| Table | `duplicate_excess_rows`, `referential_mismatch_rows` | Key, partition, business segment | Retry/CDC, joins, entity definition |
| Pipeline | `receive_coverage_pct` | Run, source, time interval | Manifest, connectivity, lost/excess events |
| Pipeline | `stage_pass_pct`, `end_to_end_ready_pct` | Per stage, batch | Which stage drops data; input/output counts |
| Pipeline | `reconciliation_match_pct`, `unmatched_count` | Reconciliation source, closing period | Reference ledger, version, status |
| Pipeline | `latency_p95`, `freshness_minutes` | Dataset, partition, cutoff time | Queue/backlog, watermark, delayed publication |
| Operations | `gate_status`, `run_success_pct` | Pipeline, environment, SLA | Execution failures, quality, replays, and exceptions |

Store metrics as records containing `metric_id`, `dimension_set`, `numerator`, `denominator`, `value`, `unit`, `rule_version`, `run_id`, `as_of`, `source_snapshot_id`, and `status`. For histograms/quantiles, store mergeable statistical summaries or samples when needed. Metric-store entries must trace back to the SQL/Java version and gate decision.

### 9.2. An Incident Response Workflow

For batch `b001` in the example:

1. **Scope the incident:** identify the five `hard_failed` rows, one ledger mismatch, and one late arrival. Do not infer total errored rows by summing all alerts since errors overlap.
2. **Quarantine and capture evidence:** log `ingest_row_id`, business key, `batch_id`, `rule_code`, reconciliation source snapshot/version, and detection timestamp; retain raw payload per policy.
3. **Investigate root causes:** missing `customer_id`, negative amount, `UNKNOWN` status, retry creating duplicate `O-104`, backlog delaying `O-105`, and amount discrepancy on `O-108`.
4. **Fix at authoritative source:** do not flip negative numbers to positive, arbitrarily pick one duplicate, or overwrite amounts from the ledger without verifying the transaction/closing period.
5. **Idempotent replay:** reload affected partitions or batches using consistent keys/versions, recompute all three metric tiers, and reconcile counts, amounts, and keys afterward.
6. **Pre-publication verification:** open the gate only when approved criteria are met; if granting an exception, record approver, scope, expiration, and impact.
7. **Prevent recurrence:** add contract/schema checks, retry limits, latency alerts, automated reconciliation; monitor trends over time.

Dashboards should store only low-cardinality labels like source, run, dataset, rule, and business segment. **Do not put `order_id`, customer IDs, or sensitive payloads into metric labels** due to high cardinality and data exposure risks; store detailed identifiers in access-controlled quarantine/audit stores.

## 10. Applied Exercises

Using the tables and views created in this lesson:

1. **Column-level measurement:** run `column_quality` and explain why `status` has zero missing values yet is only 80% valid. Change `UNKNOWN` to `PAID` on one row to see how the rates shift.
2. **Table-level measurement:** confirm counts of `hard_failed`, `complete_rows`, and `duplicate_excess_rows`. Explain why the two `O-104` rows violate two rules yet remain two affected rows.
3. **Latency measurement:** run the p95 latency query and contrast the result with `raw_event_freshness_minutes`. Explain why data can look fresh in raw yet not be ready to publish.
4. **Accuracy reconciliation:** change `O-108`'s payment ledger amount to 50,000 VND and recompute `reconciliation_match_pct`. Does the hard validation stage change?
5. **Manifest design:** suppose the source publishes **9 events** while raw contains **10 rows**; what is `receive_coverage_pct`? Can duplicate errors be concluded from this percentage alone?
6. **Aggregating multiple partitions:** given two groups with 9/10 and 50/100 valid values, calculate the overall rate and explain why the arithmetic mean of the two rates is wrong.
7. **Quality gate:** run Java with `validationRejected = 0`, `amountMismatches = 0`, `unmatchedReferences = 0`, `expectedEvents = receivedEvents`, and `lateEvents = 1`. What is the decision? When should an SLA breach block rather than merely warn?
8. **Monitoring design:** propose metric records for `orders.amount.valid_pct` and `orders.pipeline.ready_pct`, including denominator, grain, cutoff time, threshold, and trace links to run/source.

### Reference Results

The 10-row dataset has **95% cell completeness** across four mandatory fields, yet only **80% complete rows**, and **50% rows passing hard rules**. Assuming one key per batch, there is **1 excess duplicate row** and **2 rows in duplicate key groups**. Reconciling the five validated rows gives **4 matches / 5 reconciled = 80%**, so **4/10 = 40% of raw rows are ready for publication**; the illustrative quality gate remains **BLOCK** due to critical errors. Aggregating 9/10 and 50/100 yields **59/110 ≈ 53.64%**, not 70%.

## Key Takeaways

A quality measurement model is meaningful when it flows from **column values → record/table correctness → end-to-end pipeline reliability** with consistent **denominators, data grain, cutoffs, and rules**. Store **raw counts** to aggregate properly, count **distinct affected rows** when rules overlap, separate **completeness/validity** from **reconciled accuracy**, and enforce **quality gates** aligned with business impact. Good measurement must drive action: detect, quarantine, fix, replay, reconcile, and monitor continuously.
