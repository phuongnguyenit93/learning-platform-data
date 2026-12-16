# Building a Baseline for a Dataset

On one day a system receives 10,000 orders; the next day it receives only 7,400. Is that a pipeline outage, normal business fluctuation, or a holiday effect? The answer cannot come from checking data types and `NULL` fields alone. We need to know **what the dataset normally looks like under comparable conditions**, then compare the current period against that reference.

In the **Data Profiling** chapter of the **DATA_QUALITY** module, a *data quality baseline* is a confirmed set of **metrics, distributions, comparison scopes, and reference periods**. A baseline helps detect unusual shifts, calibrate alerts, and measure the impact of a pipeline release. It does not by itself prove data accuracy and does not replace mandatory business rules.

This lesson presents the profiling workflow, metrics across the six dimensions (**completeness, validity, accuracy, consistency, uniqueness, and timeliness**), building versioned baselines in SQL, interpreting shifts, and using Java to produce appropriate responses.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **single-period data profile**, a **multi-period baseline**, **acceptance thresholds**, and **anomaly alerts**.
2. Select data samples and comparison segments aligned with source, load schedule, seasonality, and intended use.
3. Construct metrics with explicit formulas, denominators, and measurement timestamps in PostgreSQL.
4. Build baselines from verified historical periods while avoiding learning from incident-tainted data.
5. Combine baselines with hard rules to decide `PASS`, `WARN`, or `BLOCK`.
6. Maintain audit trails, track changes, and revalidate baselines when pipelines or business logic change.

## 2. Getting the Concepts Right

| Concept | Nature | Example |
|---|---|---|
| **Data profile** | Snapshot of characteristics of a specific dataset | Today's batch has 10,000 rows, with 0.12% missing `customer_id`. |
| **Baseline** | Reference range or distribution of **comparable** profiles | Normal Mondays have a median of 10,075 orders. |
| **Business threshold (hard rule)** | Condition data must satisfy, often regardless of history | Zero duplicate transaction keys; zero ledger reconciliation discrepancies. |
| **Drift/anomaly threshold** | Deviation from baseline requiring investigation | Row count drops >20% below comparable-weekday median. |
| **Data drift** | Data characteristics or distributions shift | Share of orders from API rises from 10% to 45%. |
| **Schema drift** | Data structure or contract changes | `amount_vnd` changes type or is dropped. |

**Never use a baseline to legitimize broken data.** If 5% of orders routinely lack a required key, "5% is normal" merely describes the current state; the quality goal may still be **0% missing keys**. Conversely, a large deviation from baseline is not always a bug: launching in a new market or running a sales campaign can produce genuine growth.

A baseline is **observational evidence**, whereas acceptance thresholds are **decisions driven by risk and intended use**. Both must work together.

## 3. Choosing the Right Dataset and Comparison Scope

### 3.1. Establish an Observation Contract Before Profiling

For each dataset, document:

- **Unit of observation:** is one row an order, a status-change event, or a line item? Is uniqueness keyed by `order_id`, `event_id`, or a composite?
- **Period scope:** a `batch_id`, business day, `event_time` window, or `ingestion_time` window? Are there late arrivals, *backfills*, or multi-version CDC records?
- **Source and versions:** originating system, schema version, ETL/ELT logic, reference tables, normalization rules.
- **Consumers and tasks:** hourly dashboards, revenue reporting, fraud detection, or exploratory research?
- **Comparison cohorts:** source, region, product, status, day of week, peak season, real-time vs. batch ingestion mode.
- **Trust and access control:** must sensitive fields be masked, aggregated, or access-restricted before storing profiles?

For example, comparing Sunday's order count against Monday's median easily causes false alerts. Comparing a historical backfill against a real-time batch is worse, because their latency distributions are fundamentally different. Select the **cohort** (comparable group) before interpreting metrics.

### 3.2. Measure Both Aggregate and Segmented Levels

Suppose system-wide missing customer ID rate is just 0.2%, while partner source A is missing 12%. Looking only at totals misses the breakdown in a smaller source. Measure at minimum:

1. **Full batch:** row counts, unique keys, overall defect rates, completion time.
2. **By key source or segment:** missingness, domain errors, row counts, and latency.
3. **Across time:** hour, day of week, closing period, or season matching business cadence.

Overly tiny segments create noisy rates: 1 defect in 5 rows equals 20%. Persist **numerators, denominators, and historical period counts**, and define minimum data rules before trusting a baseline.

## 4. Running Scenario: Batched Order Data

Assume the source schema is:

```sql
-- PostgreSQL 15+. Illustrative DDL; do not run on existing tables.
CREATE TABLE raw_orders (
    batch_id          TEXT NOT NULL,
    source_system     TEXT,
    order_id          TEXT,
    customer_id       TEXT,
    amount_vnd        NUMERIC(18,2),
    status            TEXT,
    order_ts          TIMESTAMPTZ,
    ingested_at       TIMESTAMPTZ
);
```

Assumptions for this example:

- `batch_id` identifies one daily intake of **newly created orders**; each valid order appears **once per (`batch_id`, `source_system`)**. If order IDs overlap across sources, never check uniqueness on `order_id` alone across the entire batch.
- `source_system` must be present; `order_id` must not be `NULL` or blank after trimming; `customer_id` may be missing depending on purchase flow.
- `amount_vnd` must be present and **non-negative**; statuses belong to `CREATED`, `PAID`, `CANCELLED`. Refunds, negative values, or zeros must be verified in real systems.
- `order_ts` is new-order creation time and `ingested_at` is pipeline receipt time, both with time zones. For **new-order** streams, ingestion lag is `ingested_at - order_ts`. If a source sends snapshots containing **historical orders**, measure lag from source update/heartbeat time rather than treating old order age as pipeline lag.
- Volume baselines compare only **completed batches of comparable business days**, never mixing incomplete batches into history.

This is a **hypothetical contract for learning**, not a universal business standard. If a system uses CDC or allows multiple versions per order, adjust grain and duplicate logic accordingly.

Baseline lifecycle flow:

```text
raw_orders (current batch)
       │
       ├─► hard rule / source contract checks ─► errors to handle
       │
       └─► data profiling ─► batch profile
                                      │
      verified historical profiles ───┤
                    │                 ▼
             normalize cohort       compare
                    │                 │
                    ▼                 ▼
            versioned baseline     alerts + explanations
                                      │
                            remediate / approve / monitor
```

## 5. Designing the Core Metric Suite

A solid baseline combines **dataset operational metrics** (row counts, schema, distributions) with **rule-based quality metrics**.

| Category | Metrics and interpretation | Notes |
|---|---|---|
| Volume | Total rows, distinct keys, rows/source | A sudden drop may mean lost data or real business change. |
| Completeness | Count/rate of missing `order_id`, `customer_id`, `order_ts` | Must define `NULL`, empty, whitespace, and placeholders like `N/A`. |
| Validity | Count of `amount_vnd < 0` or out-of-set `status` | Checks business rules, not just storage types. |
| Uniqueness | **Excess rows** by (`source_system`, `order_id`) in batch | Never treat blank keys as valid keys; measure blank keys separately. |
| Timeliness | p50/p95/p99 ingestion lag, rows exceeding SLA | Exclude broken timestamp pairs from quantiles, but report timestamp defects separately. |
| Consistency | Row/amount deltas across raw, staging, and target at same grain | When filtering valid rows, reconcile against *accepted* sets rather than raw totals. |
| Accuracy | Monetary deltas against authoritative payment ledger/receipts | Cannot infer accuracy from min/max or validity checks alone. |
| Distribution | Amount p50/p95, shares by status, source, region, product group | Compare distributions by segment to catch drift masked in totals. |

For every percentage, specify **numerator / denominator × 100%**, percentage units, and zero-denominator behavior. To compare periods of different sizes, retain **both absolute counts and rates**. When accuracy lacks a reference source, mark `NOT_MEASURED` instead of passing it.

### 5.1. Single-Batch Profiling Query in PostgreSQL

Parameter `$1` is the `batch_id` supplied by the application. The query returns **one profile per `source_system`**:

```sql
WITH scoped AS (
    SELECT
        source_system,
        NULLIF(BTRIM(order_id), '') AS order_key,
        NULLIF(BTRIM(customer_id), '') AS customer_key,
        amount_vnd, status, order_ts, ingested_at
    FROM raw_orders
    WHERE batch_id = $1
)
SELECT
    source_system,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE order_key IS NULL)
        AS missing_order_ids,
    COUNT(order_key) - COUNT(DISTINCT order_key)
        AS duplicate_order_excess,
    COUNT(*) FILTER (WHERE customer_key IS NULL)
        AS missing_customer_ids,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE customer_key IS NULL)
        / NULLIF(COUNT(*), 0), 3
    ) AS missing_customer_pct,
    COUNT(*) FILTER (
        WHERE amount_vnd IS NULL OR amount_vnd < 0
    ) AS invalid_amounts,
    COUNT(*) FILTER (
        WHERE status IS NULL
           OR status NOT IN ('CREATED', 'PAID', 'CANCELLED')
    ) AS invalid_statuses,
    COUNT(*) FILTER (
        WHERE order_ts IS NULL OR ingested_at IS NULL
    ) AS missing_timestamps,
    COUNT(*) FILTER (
        WHERE ingested_at < order_ts
    ) AS negative_latency,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(
            EPOCH FROM (ingested_at - order_ts)
        ) / 60.0
    ) FILTER (
        WHERE order_ts IS NOT NULL
          AND ingested_at IS NOT NULL
          AND ingested_at >= order_ts
    ) AS p95_ingest_latency_minutes,
    MIN(amount_vnd) AS min_amount,
    MAX(amount_vnd) AS max_amount
FROM scoped
GROUP BY source_system
ORDER BY source_system NULLS FIRST;
```

**Reading the profile:**

- `duplicate_order_excess` measures excess rows by key *within each source*. If an ID appears 3 times, there are 2 excess rows. `NULL` and blank strings are isolated in `missing_order_ids`.
- A `source_system IS NULL` group also appears if source is missing; this is a contract violation requiring investigation. Never merge it silently into another source.
- Rows with missing timestamps or `ingested_at < order_ts` are excluded from p95. If zero valid-lag rows exist, p95 is `NULL` and must be marked **unmeasurable**, not 0 minutes.
- The query returns **0 rows** on an empty batch; verify batch existence and expected sources via a separate manifest/schedule check. Never interpret an empty result as "zero defects."
- `min_amount` and `max_amount` flag extremes but do not prove monetary accuracy. Add valid-set amount p50/p95 when analyzing distributions.

Example batch-presence check:

```sql
SELECT COUNT(*) AS batch_rows
FROM raw_orders
WHERE batch_id = $1;
```

If the schedule expects data yet `batch_rows = 0`, the quality gate must report **NO_DATA**; if a source manifest provides expected row counts, reconcile actual vs. manifest counts.

### 5.2. Profiling Statuses and Distributions, Not Just Error Counts

Suppose canceled orders suddenly spike. This could be real customer behavior or a status-mapping bug:

```sql
SELECT
    source_system,
    status,
    COUNT(*) AS rows_in_status,
    ROUND(
        100.0 * COUNT(*)
        / NULLIF(
            SUM(COUNT(*)) OVER (PARTITION BY source_system), 0
        ), 2
    ) AS pct_within_source
FROM raw_orders
WHERE batch_id = $1
GROUP BY source_system, status
ORDER BY source_system, rows_in_status DESC;
```

If unfamiliar statuses appear, check **validity**; if statuses remain valid while shares shift sharply, treat that as a **drift** signal requiring explanation. Keep these two signals out of a single generic "error" bucket.

### 5.3. Measuring Accuracy Requires a Reference

For `PAID` orders, amounts can be compared against a finalized payment ledger **if** both share the exact amount definition (taxes, fees, discounts) and reconciliation window. Verify key uniqueness on both sides before joining:

```sql
-- Assumes payment_ledger(batch_id, source_system,
--                        order_id, settled_vnd)
SELECT
    s.source_system,
    s.order_id,
    s.amount_vnd AS source_amount,
    p.settled_vnd AS authoritative_amount
FROM raw_orders AS s
JOIN payment_ledger AS p
  ON p.batch_id = s.batch_id
 AND p.source_system = s.source_system
 AND p.order_id = s.order_id
WHERE s.batch_id = $1
  AND s.status = 'PAID'
  AND s.amount_vnd IS DISTINCT FROM p.settled_vnd;
```

This checks only discrepancies on **matched records**. Add `LEFT JOIN`/`FULL JOIN` checks for records missing on either side per contract, handle split entries/refunds, and confirm `payment_ledger` is truly authoritative. Without a reference, report only that "accuracy is unverified."

## 6. Collecting History and Creating Reproducible Baselines

### 6.1. Which Profiles Belong in a Baseline?

Using **8–12 weeks** of history is recommended where available, then checking stability rather than applying the same length blindly to every system. Each historical profile should record:

- `run_date` (business date in consistent time zone), `batch_id`, `source_system`, `run_mode` (e.g., `NORMAL` or `BACKFILL`);
- row counts, error counts and rates, latency percentiles, key distributions;
- schema, pipeline, data contract, and rule-set versions; batch **completion** state;
- flags for confirmed incidents, special campaigns, scope changes, and backfills;
- verifier, profile write timestamp, metric formula version, and retention policy.

**Include only periods confirmed comparable:** complete batches, no unresolved severe incidents, identical grain, and identical metric rule version. Do not automatically strip every outlier; if seasonal spikes recur legitimately, isolate them into their own cohort or annotate them.

### 6.2. Example Historical Profile Table

Suppose the system stores `dq_profile_daily` with columns:

```text
run_date DATE
batch_id TEXT
source_system TEXT
run_mode TEXT
total_rows BIGINT
missing_customer_pct NUMERIC
duplicate_order_excess BIGINT
invalid_amounts BIGINT
p95_ingest_latency_minutes DOUBLE PRECISION
is_complete BOOLEAN
is_approved_for_baseline BOOLEAN
profile_rule_version TEXT
```

**One row represents exactly one (`run_date`, `source_system`, `run_mode`)** for the active profile version. If multiple reruns occur on the same day, select **one finalized version** rather than feeding all reruns into the baseline as independent days.

To compute a **per-source and weekday** baseline for normal batches, where `$1` is inclusive start date and `$2` is exclusive end date, using only approved profiles:

```sql
SELECT
    source_system,
    EXTRACT(ISODOW FROM run_date)::int AS weekday_iso,
    COUNT(*) AS observed_days,
    PERCENTILE_CONT(0.50) WITHIN GROUP (
        ORDER BY total_rows
    ) AS median_rows,
    PERCENTILE_CONT(0.05) WITHIN GROUP (
        ORDER BY total_rows
    ) AS p05_rows,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY total_rows
    ) AS p95_rows,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY missing_customer_pct
    ) AS p95_missing_customer_pct,
    COUNT(p95_ingest_latency_minutes)
        AS days_with_valid_latency,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY p95_ingest_latency_minutes
    ) AS p95_of_daily_p95_latency
FROM dq_profile_daily
WHERE run_date >= $1::date
  AND run_date <  $2::date
  AND run_mode = 'NORMAL'
  AND is_complete IS TRUE
  AND is_approved_for_baseline IS TRUE
  AND profile_rule_version = 'orders-profile-v1'
GROUP BY source_system, EXTRACT(ISODOW FROM run_date)
HAVING COUNT(*) >= 6
ORDER BY source_system, weekday_iso;
```

Design notes:

- `ISODOW` = 1 for Monday, …, 7 for Sunday. Compare strictly within the same weekday; segment further by hour/closing cycle if needed.
- `median_rows` resists extreme days better than the arithmetic mean. `p05_rows` and `p95_rows` describe the observed range, **not** mandatory quality bounds.
- `p95_of_daily_p95_latency` is the 95th percentile of **daily p95 latencies**, distinct from p95 over all raw records pooled. State definitions clearly to avoid comparing mismatched metrics.
- `HAVING COUNT(*) >= 6` is an **illustrative minimum period count**. Six days are usually too few for stable tail estimates; increase sample size or flag weak baselines in production.
- `COUNT(p95_ingest_latency_minutes)` shows how many periods had valid latency data; if only a few periods are valid, do not enforce this quantile as a blocking gate.

Computed baselines should be **frozen into an immutable baseline version** capturing history window, cohort definition, formulas, incident-exclusion policy, effective date, and approver. Dynamic queries over shifting history can make the exact same batch receive different verdicts on different days.

### 6.3. Numerical Example and Interpretation

Across eight comparable **Mondays**, one source's order counts were:

```text
9,700  9,900  9,980  10,050  10,100  10,200  10,350  10,400
```

Median = `(10,050 + 10,100) / 2 = 10,075`. If the current Monday receives 7,400 orders, the relative change is:

```text
delta_pct = 100 × (7,400 - 10,075) / 10,075
          ≈ -26.55%
```

If an alert rule triggers on a **>20% drop from the same-weekday median**, today warrants investigation. Yet to confirm pipeline data loss, check the expected manifest count, real traffic shifts, batch status, and affected source groups. A public holiday can genuinely reduce orders.

For skewed data, add **MAD** (*median absolute deviation*: median of absolute deviations from the median) or historical quantiles. On small cohorts, repeated values, or skewed distributions, MAD can equal 0; never divide by zero MAD or treat it as absolute certainty. Pair with minimum volume guards, sample-size checks, and business context.

## 7. Comparing the Current Batch Against a Baseline

Assume a frozen baseline table exists:

```text
dq_baseline_v1(
    baseline_version TEXT,
    source_system TEXT,
    weekday_iso INT,
    median_rows DOUBLE PRECISION,
    min_history_days INT
)
```

Example volume anomaly check for a closed day (`$1` = current date, `$2` = baseline version):

```sql
SELECT
    p.run_date,
    p.source_system,
    p.total_rows,
    b.median_rows,
    CASE
        WHEN b.baseline_version IS NULL
            THEN 'NO_BASELINE'
        WHEN b.min_history_days < 6 OR b.median_rows <= 0
            THEN 'INSUFFICIENT_BASELINE'
        WHEN p.is_complete IS NOT TRUE
            THEN 'INCOMPLETE_BATCH'
        WHEN p.total_rows < b.median_rows * 0.80
            THEN 'VOLUME_DROP_ALERT'
        ELSE 'WITHIN_VOLUME_BAND'
    END AS volume_check
FROM dq_profile_daily AS p
LEFT JOIN dq_baseline_v1 AS b
  ON b.baseline_version = $2
 AND b.source_system = p.source_system
 AND b.weekday_iso = EXTRACT(ISODOW FROM p.run_date)::int
WHERE p.run_date = $1::date
  AND p.run_mode = 'NORMAL';
```

`VOLUME_DROP_ALERT` is an **investigation signal**. Deciding `BLOCK` vs. `WARN` depends on consumer impact and corroborating evidence. For example, if the source manifest confirms 10,000 orders while only 7,400 arrived and a report requires completeness, block publication. If the source genuinely had only 7,400 orders, log the explanation rather than flagging a missing-record defect.

**Note:** `min_history_days` here counts closed historical periods for the cohort; it is not sufficient proof of statistical reliability. Production designs should also store actual sample counts, dispersion, missingness flags, campaign calendars, and per-source alert levels.

### 7.1. Combining Hard Rules and Baselines

| Check | Kind | Example result | Action |
|---|---|---|---|
| Duplicate order keys = 0 | Hard rule | 2 excess rows | **BLOCK** datasets used for billing/order counts |
| Negative amounts = 0 | Illustrative hard rule | 0 rows | Passes this rule |
| Row count drops >20% vs. cohort median | Baseline anomaly | −26.55% | **WARN/investigate**; escalate to BLOCK if data loss is confirmed |
| Missing customer ID rate jumps 0.05% → 0.30% | Quality drift | 0.30% | Alert and slice by source; gate per consumer threshold |
| p95 ingestion lag rises 5 → 18 minutes | Drift + SLA | 18 minutes | If SLA is 10 minutes, handle as SLA breach per policy |

Never collapse metrics into a single "quality score" that lets good scores mask severe errors. A good baseline also tracks **unmeasured gaps** and confidence levels, not just averages.

## 8. Java Example: Interpreting Profiles and Emitting Alerts

The **Java 17+** snippet below shows a simple evaluator. Missing/duplicate required keys trigger `BLOCK`; volume drops vs. baseline trigger `WARN`. Missing baselines are surfaced explicitly for investigation rather than silently passing.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

public final class BaselineGate {
    public enum Decision { PASS, WARN, BLOCK }

    public record Profile(
        long totalRows,
        long missingOrderIds,
        long duplicateOrderExcess
    ) {}

    public record Baseline(
        BigDecimal medianRows,
        int historyDays
    ) {}

    public record Result(Decision decision, List<String> reasons) {}

    public static Result evaluate(Profile current, Baseline baseline) {
        List<String> blocks = new ArrayList<>();
        List<String> warnings = new ArrayList<>();

        if (current.totalRows() == 0)
            blocks.add("EMPTY_EXPECTED_BATCH");
        if (current.missingOrderIds() > 0)
            blocks.add("MISSING_ORDER_ID");
        if (current.duplicateOrderExcess() > 0)
            blocks.add("DUPLICATE_ORDER_ID");

        if (baseline == null || baseline.historyDays() < 6
                || baseline.medianRows() == null
                || baseline.medianRows().signum() <= 0) {
            warnings.add("BASELINE_NOT_READY");
        } else {
            BigDecimal minimumExpected = baseline.medianRows()
                .multiply(new BigDecimal("0.80"));
            if (BigDecimal.valueOf(current.totalRows())
                    .compareTo(minimumExpected) < 0) {
                warnings.add("VOLUME_DROP_VS_BASELINE");
            }
        }

        if (!blocks.isEmpty())
            return new Result(Decision.BLOCK, List.copyOf(blocks));
        if (!warnings.isEmpty())
            return new Result(Decision.WARN, List.copyOf(warnings));
        return new Result(Decision.PASS, List.of());
    }
}
```

This is a **logic illustration**, not a complete gate: `EMPTY_EXPECTED_BATCH` is appropriate only when the contract requires non-empty batches; real systems must also verify **completion state, expected sources, accuracy, SLAs, use-case thresholds, and unmeasured metrics**. Ensure the baseline matches source, day, run mode, and version before invoking.

## 9. Threshold Selection and Operational Monitoring

A baseline becomes useful when translated into verifiable operations:

1. **Start with invariant rules:** keys, schemas, monetary formulas, input/output row reconciliation after filtering, required statuses, and SLAs. These tie to risk and data-owner approval.
2. **Establish change signals:** volume deltas, missingness rates, quantiles, `status`/`source_system` shares; compare within matching cohorts.
3. **Observe before blocking:** backtest on history to inspect alert volume, special days, and false-positive rates. Promote to blocking gates only when consequences are understood and evidence is solid.
4. **Build response routing:** every alert needs `dataset`, `batch_id`, `rule_id`, current metric, baseline version, delta, source, and on-call owner.
5. **Log verification outcomes:** source incident, transformation bug, intentional product change, or real business swing; record the decision and fix.
6. **Review periodically:** update thresholds with approval when business or system behavior changes, recording effective dates and enabling old/new version comparisons.

### 9.1. When Must a Baseline Be Rebuilt?

Common triggers include schema or normalization changes, filter rule updates, new sources, sustained campaigns, SLA updates, batch-to-streaming shifts, changed `order_id` semantics, or altered KPI formulas. In those cases:

- Mark the change timestamp and **do not mix pre-change and post-change numbers** as one homogeneous distribution.
- If the change is confirmed valid, create a **new baseline version** over an appropriate history window; consider running old and new in parallel to compare first.
- Never auto-retrain daily on unverified incident batches, or the baseline will gradually normalize degrading quality (*baseline contamination*).
- Retain old versions to explain historical decisions and support audits.

### 9.2. Risks of Relying on Baselines Alone

| Mistake | Consequence | Prevention |
|---|---|---|
| Including all history, even pipeline outages | Lowers standards and masks recurring failures | Use only eligible periods and store incident flags |
| Comparing holidays with normal weekdays | Seasonality triggers false alerts | Use calendar/weekday-aware cohorts |
| Using system-wide averages | Masks failures in smaller sources | Store profiles by source, segment, and sample count |
| Dropping `NULL`s from p95 without reporting drops | Latency metrics look artificially better | Track missing timestamps and negative lags separately |
| Relaxing hard rules when history is poor | Monetary/duplicate defects still pass | Keep mandatory rules independent |
| Comparing metrics from two formula versions | Triggers false drift conclusions | Version formulas, schemas, rules, and backfill when needed |
| Treating distribution shift as proof of defect | Disrupts valid business data | Verify with source owner, manifest, and business events |

## 10. Guided Practice Exercise

A pipeline ingests orders from `marketplace-api` every **Monday**. The eight valid Mondays in the last 8 weeks had row counts:

```text
9,700, 9,900, 9,980, 10,050, 10,100, 10,200, 10,350, 10,400
```

Current day: **7,400 rows**, **2 excess rows from duplicate keys**, **15 rows missing `customer_id`**, `p95` latency **18 minutes**. Dashboard policy requires **zero duplicate order keys** and p95 latency **≤ 10 minutes**; profiling alerts when row count drops **>20%** below the cohort median.

Answer for yourself:

1. What are the historical median row count and today's relative change?
2. What is today's missing `customer_id` rate? What additional data is needed to judge whether it is "unusually high"?
3. Which items are hard-rule violations, and which are baseline signals? Can the pipeline `PASS`?
4. Before concluding the source lost data, which evidence must be verified?
5. If today is a backfill run rather than a normal day, how should the baseline be handled?

### Reference Answers

1. Median is **10,075 rows**; relative change `(7,400 - 10,075) / 10,075 × 100 ≈ -26.55%`, exceeding the 20% drop alert threshold.
2. Missing `customer_id` = `15 / 7,400 × 100 ≈ 0.203%`. You need a **same-source, same-cohort** baseline for customer missing rate, historical observation count, KPI impact, and purpose-specific acceptance threshold; 0.203% alone cannot prove an anomaly.
3. **Two duplicate-key rows** and **p95 18 minutes > 10-minute SLA** violate the example's explicit requirements. The **26.55% volume drop** is a baseline investigation signal. Data cannot `PASS` while a mandatory key rule fails; blocking or holding the full release depends on scope and consumer policy.
4. Check expected source manifest count, whether the batch finished, event/campaign/holiday calendars, counts by source and hour, pipeline logs, watermarks, API errors, quarantined counts, and schema changes.
5. **Backfills** have different load cadence and latency; never compare directly against a `NORMAL` baseline. Apply a dedicated backfill policy cohort and exclude backfill runs from normal daily baselines.

## 11. Key Takeaways

Baseline construction is a **governed process**, not a simple average: define contracts and grain → profile each period → select trustworthy history and matching cohorts → compute reference distributions → freeze baseline versions → compare new periods → investigate, log, and update under change control. Baselines surface **notable changes**; business rules and reconciliation evidence decide **whether data has sufficient quality for its intended use**.
