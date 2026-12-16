# Quality at Source and Post-Transformation Quality

In a data system, a record can be **right at the source yet wrong after processing**, or already wrong when entered by a user and continue propagating through downstream layers. Therefore, Data Quality controls must be placed at multiple points in the pipeline and inspect both **business meaning** and technical structure.

This lesson belongs to the **Foundation** chapter of the **DATA_QUALITY** module. Quality is examined across six dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Learners will use data profiling, SQL, and a Java example to identify bad data, define metrics, reconcile post-transformation outputs, and design quality gates in pipelines.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish quality controls **at source**, **in the landing/ingestion zone**, and **post-transformation**.
2. Write quality rules aligned with data contracts and field semantics.
3. Detect dropped records, JOIN row multiplication, conversion errors, date shifts, and post-processing latency.
4. Reconcile inputs against outputs using **matching scope, cutoff time, and data grain**.
5. Decide when to block a pipeline, quarantine records, alert, or send errors back to the source system.

## 2. Two Checkpoints Answer Two Different Questions

**Source data quality** is the quality of data produced or supplied by an originating system, before cleaning and transformations can mask errors. Sources may be forms, transactional databases, APIs, partner files, or event streams. Measurement can happen directly inside the source application or at the landing zone (*landing/raw*) using an immutable copy preserving original information.

**Post-transformation data quality** is the quality of datasets that have undergone filtering, standardization, JOINs, mapping, deduplication, unit conversion, or aggregation. It must satisfy the **output contract** and invariants between inputs and outputs. A pipeline succeeding technically does not prove the output is right.

| Aspect | At Source | Post-Transformation |
|---|---|---|
| Question | Are source records complete, valid, and trustworthy? | Did transformations yield complete, accurate results without introducing new errors? |
| Target | Raw fields, business keys, events, capture timestamps | Target tables, target keys and grain, derived values, inter-table relationships |
| Typical errors | Missing order ID, invalid negative amount, out-of-domain value, late event | JOIN row multiplication, mistaken order filtering, timezone date shift, wrong FX rate |
| Evidence | Profiling, input validation rules, source contracts, event logs | Target schema/key checks, row-count/amount reconciliation, relationship and business-logic checks |
| Action | Block at source, send feedback, quarantine records, request fix from source owner | Halt target publishing, fix logic/reference data, rerun batch and reconcile |

An error appearing in a target table is **not necessarily** caused by the transformation. During investigation, always trace from target records back to source records and the rule versions applied.

## 3. Running Scenario: Order Pipeline

A sales system provides order snapshots to the pipeline:

```text
Sales application
    │
    ▼
raw_orders ──[source quality checks]──► quarantine_orders (erroneous records)
    │                                        └─► feedback to source data owner
    ▼
stg_orders_accepted ──[JOIN FX rates, standardize date, convert currency]
    │
    ▼
fact_orders ──[post-transform checks]──► reports / dashboards
    │
    └──► if failed: keep previous release, alert, fix, and rerun
```

**Data contract for this example**:

- `raw_orders(order_id, customer_id, amount, currency, order_ts, updated_at, ingested_at, status)` stores snapshots for **one processing period**; each valid `order_id` has only one record. If production uses CDC with multiple versions per order, change the source check key to an appropriate event/version key and define the rule for selecting the latest version.
- `amount` is the original order amount of type `NUMERIC`, non-negative; `currency` is `VND` or `USD`; `order_ts` is a timezone-aware timestamp (`TIMESTAMPTZ`). Refunds are stored separately in business workflows, so negative amounts are not used to represent refunds here.
- `fx_rates(currency, rate_date, vnd_per_unit)` holds VND exchange rates per currency unit, with **exactly one** row per `(currency, rate_date)` pair; VND/VND rate equals 1. The rate date is the order date in the `Asia/Ho_Chi_Minh` time zone.
- `stg_orders_accepted` contains only valid, verified orders in the same processing period, with one row per `order_id`.
- `fact_orders(order_id, customer_id, order_date, amount_vnd, status, source_updated_at, loaded_at)` has one row per accepted order, with VND amounts rounded to two decimal places.

This contract is a **business assumption for the lab exercise**, not a universal rule for all e-commerce systems. Rules around order statuses, refunds, cancellations, and FX schedules must be confirmed by business owners in real systems.

## 4. Assessing Quality at Source

### 4.1. Profile Before Setting Thresholds

Data profiling reveals distributions, missing rates, unusual values, duplicate keys, and freshness. The example below uses **PostgreSQL 15+** syntax; `raw_orders` holds data for the period under inspection:

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE order_id IS NULL OR btrim(order_id) = ''
    ) AS missing_order_id,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL OR btrim(customer_id) = ''
    ) AS missing_customer_id,
    COUNT(*) FILTER (
        WHERE amount IS NULL OR amount < 0
    ) AS invalid_amount,
    COUNT(*) FILTER (
        WHERE currency IS NULL OR currency NOT IN ('VND', 'USD')
    ) AS invalid_currency,
    COUNT(*) FILTER (
        WHERE order_ts IS NULL OR updated_at IS NULL
    ) AS missing_business_time,
    MIN(amount) AS min_amount,
    MAX(amount) AS max_amount,
    MAX(ingested_at) AS latest_ingested_at
FROM raw_orders;
```

These are **per-rule error counts**, which may count a single row multiple times. To compute *erroneous record rate*, combine conditions into a per-row flag and count rows with at least one error. When the denominator is 0, never default the error rate to 0%; flag the empty period for separate inspection.

Check business key duplicates with a separate query, avoiding counting `NULL` values as a valid key:

```sql
SELECT order_id, COUNT(*) AS occurrences
FROM raw_orders
WHERE order_id IS NOT NULL AND btrim(order_id) <> ''
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY occurrences DESC, order_id;
```

When assessing **accuracy**, you cannot merely check `amount >= 0` and conclude the amount is right. Reconcile against authoritative sources such as payment receipts or summed order line items, and clearly define where taxes, shipping fees, and discounts are included.

### 4.2. Checking Freshness and Business Context

`ingested_at` measures when the record reached landing; `updated_at` reflects when the source updated it. These two fields answer different questions:

```sql
SELECT
    EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MAX(ingested_at))) / 60
        AS minutes_since_last_ingest,
    EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MAX(updated_at))) / 60
        AS minutes_since_last_source_update
FROM raw_orders;
```

If the source generates no new orders, increasing time since last update **does not automatically** mean the pipeline is lagging. In such cases, rely on source heartbeats/manifests, processing schedules, or agreed event watermarks. Also distinguish *event occurrence time* (`order_ts`), *source update time* (`updated_at`), and *pipeline ingestion time* (`ingested_at`), as they serve different SLAs.

## 5. Post-Transformation Quality Controls

A valid source record can still become bad target data due to processing logic. Examples:

- A USD order matches two FX rate rows → `JOIN` generates two orders in the target table.
- The pipeline uses UTC to derive `order_date` while business uses Vietnam time → orders near midnight get assigned the wrong date.
- An `INNER JOIN` with an FX table missing a date → orders get silently dropped.
- The pipeline rounds before multiplying by the exchange rate, or picks run-date FX instead of order-date FX → VND amounts are wrong.
- A `status` filter changes without updating the contract → accepted order counts drop unexpectedly.

### 5.1. Check Reference Tables Before JOIN

```sql
-- Each (currency, rate_date) must have exactly one exchange rate.
SELECT currency, rate_date, COUNT(*) AS matches
FROM fx_rates
GROUP BY currency, rate_date
HAVING COUNT(*) <> 1;

-- Missing matching FX row must raise an error/quarantine,
-- not silently drop orders via INNER JOIN.
SELECT s.order_id, s.currency, s.order_ts
FROM stg_orders_accepted AS s
LEFT JOIN fx_rates AS r
    ON r.currency = s.currency
   AND r.rate_date =
       (s.order_ts AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
WHERE r.currency IS NULL;
```

In production, enforce `UNIQUE(currency, rate_date)` and `vnd_per_unit > 0` on the FX table, plus source verification policies for rates. Matching the right number of rows in a JOIN does not guarantee the exchange rates themselves are accurate.

### 5.2. Check Keys, Required Fields, and Row Counts

```sql
SELECT
    COUNT(*) AS target_rows,
    COUNT(*) FILTER (
        WHERE order_id IS NULL OR customer_id IS NULL
           OR order_date IS NULL OR amount_vnd IS NULL
    ) AS incomplete_rows,
    COUNT(order_id) - COUNT(DISTINCT order_id)
        AS duplicate_non_null_order_ids,
    COUNT(*) FILTER (WHERE amount_vnd < 0) AS negative_amount_rows
FROM fact_orders;
```

Reconcile **within the same data period**, assuming `stg_orders_accepted` and `fact_orders` both hold only the current snapshot and each valid order must appear exactly once at the target:

```sql
WITH expected AS (
    SELECT COUNT(*) AS n FROM stg_orders_accepted
),
actual AS (
    SELECT COUNT(*) AS n,
           COUNT(DISTINCT order_id) AS unique_n
    FROM fact_orders
)
SELECT
    expected.n AS accepted_orders,
    actual.n AS target_rows,
    actual.unique_n AS distinct_target_orders,
    actual.n - expected.n AS row_count_difference
FROM expected CROSS JOIN actual;
```

Equal row counts **are not enough**: one dropped order can be masked by one duplicated order. Perform a two-way key set check:

```sql
-- Present in valid input but missing in output.
SELECT s.order_id
FROM stg_orders_accepted AS s
LEFT JOIN fact_orders AS f ON f.order_id = s.order_id
WHERE f.order_id IS NULL;

-- Present in output but missing in valid input.
SELECT f.order_id
FROM fact_orders AS f
LEFT JOIN stg_orders_accepted AS s ON s.order_id = f.order_id
WHERE s.order_id IS NULL;
```

If the target table stores multi-period history, filter by `batch_id`/watermark or locked time window before reconciling. Never compare total historical rows against a single period's input.

### 5.3. Check Formulas, Consistency, and Timeliness

Verify VND amounts against the business-approved formula: **VND amount = ROUND(original amount × FX rate on order date in Vietnam time, 2)**.

```sql
SELECT
    f.order_id,
    f.amount_vnd AS actual_vnd,
    ROUND(s.amount * r.vnd_per_unit, 2) AS expected_vnd
FROM fact_orders AS f
JOIN stg_orders_accepted AS s ON s.order_id = f.order_id
JOIN fx_rates AS r
    ON r.currency = s.currency
   AND r.rate_date =
       (s.order_ts AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
WHERE f.amount_vnd IS DISTINCT FROM
      ROUND(s.amount * r.vnd_per_unit, 2);
```

This query must accompany the **target key, unique FX rate, and non-missing FX rate** checks from earlier sections; otherwise, JOINs can hide unmatched records. To verify true accuracy, reference FX rates must also be periodically reconciled against an independent authoritative source.

Check dates by comparing `fact_orders.order_date` against the date derived from `order_ts` in the specified time zone. Check data latency directly from both timestamps:

```sql
SELECT
    COUNT(*) FILTER (
        WHERE source_updated_at IS NULL OR loaded_at IS NULL
    ) AS missing_timestamps,
    COUNT(*) FILTER (
        WHERE loaded_at - source_updated_at > INTERVAL '15 minutes'
    ) AS late_rows
FROM fact_orders;
```

The **15-minute mark is only an SLA example**, suited to near-real-time pipelines with reliable source clocks. During historical data *backfills* or intentionally late-arriving event processing, separate SLAs, watermarks, and metric slices are needed to avoid false alerts.

## 6. Illustrating Erroneous Record Handling in Java

SQL suits measuring and reconciling datasets; validating right at the ingestion service in Java provides early feedback for invalid records. The snippet below uses **Java 17+** and returns error codes without silently altering raw data:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public final class OrderQuality {
    public record RawOrder(
        String orderId,
        String customerId,
        BigDecimal amount,
        String currency,
        Instant orderTs
    ) {}

    public static List<String> validateSource(RawOrder row) {
        List<String> errors = new ArrayList<>();
        if (row.orderId() == null || row.orderId().isBlank())
            errors.add("ORDER_ID_REQUIRED");
        if (row.customerId() == null || row.customerId().isBlank())
            errors.add("CUSTOMER_ID_REQUIRED");
        if (row.amount() == null
                || row.amount().compareTo(BigDecimal.ZERO) < 0)
            errors.add("INVALID_AMOUNT");
        if (row.currency() == null
                || !Set.of("VND", "USD").contains(row.currency()))
            errors.add("UNSUPPORTED_CURRENCY");
        if (row.orderTs() == null)
            errors.add("ORDER_TIME_REQUIRED");
        return errors;
    }
}
```

Each check should store `batch_id`/`event_id`, `rule_id`, source record key, error reason, rule version, and detection time in an access-controlled quarantine area. Avoid logging full personal data. Dropping, fixing, or replaying records requires explicit rules: e.g., `INVALID_AMOUNT` goes back to the source owner for confirmation, while missing FX rates require fixing the reference table and rerunning the JOIN.

## 7. Metrics, Thresholds, and Quality Gates

| Metric | Calculation or Condition | Location | Example Response |
|---|---|---|---|
| Source invalid record rate | Rows violating at least one rule / total source rows | Raw / ingestion | Quarantine and send errors to source owner; alert if over threshold |
| Source duplicate key rate | Excess rows per agreed key / rows with valid keys | Source | Block period if contract requires unique keys |
| FX rate coverage | Valid orders matching exactly one rate / valid orders needing conversion | Pre- or post-JOIN | Block publishing if rates are missing or duplicated |
| Record conservation | Target orders vs. accepted orders, plus key-set reconciliation | Post-transform | Block on missing, extra, or duplicate keys |
| Converted amount error rate | Target orders deviating from standard formula / reconciled orders | Post-transform | Block data serving financial reports |
| Source-to-target latency | `loaded_at - source_updated_at`, measure p95/p99 and SLA breach rate | Post-transform | Alert/escalate per contract |

Thresholds like **0 duplicate records** or **0 miscalculated order amounts** may be mandatory for financial fact tables; latency warning thresholds or missing-field rates depend on risk and agreement with business owners. Never apply one number across all data sources.

The workflow at each checkpoint should be:

1. **Define contract:** owner, grain, keys, required fields, timestamps, business rules, SLA, and thresholds.
2. **Measure before and after:** store figures by period/batch, source name, pipeline version, and rule version; build baselines to detect spikes.
3. **Classify:** blocking errors, row-level quarantine errors, or publishable warnings; document who approves exceptions.
4. **Fix at the right layer:** fix source if inputs are wrong; fix logic, lookup tables, or schedule if transformation caused the bug.
5. **Controlled rerun:** ensure idempotent replay without creating duplicates; re-verify invariants and log results.

Monitor dashboards over time to spot sudden error spikes, missing data per source/customer segment, schema drift, failed load schedules, and latency. Each alert should contain **rule ID, data period, affected record count, link to the run, and accountable owner** to enable investigation.

## 8. Investigation Example: Source Passes While Output Fails

In a processing period there are **1,000** source records: **10** violate source rules and are quarantined; **990** enter `stg_orders_accepted`. Because `fx_rates` contains two rows for the same currency/date pair, two orders each match two exchange rates. Consequently `fact_orders` ends up with **992 rows** yet only **990 distinct `order_id`s**.

Diagnosis:

- Source checks caught and quarantined the 10 bad records as designed.
- Post-transform checks detected `target_rows = 992` differing from `accepted_orders = 990` and found two excess key rows.
- The `fx_rates` uniqueness query pinpointed the duplicated rate pair, identifying JOIN row multiplication as the root cause.
- Remediation involves fixing/validating the FX table, adding key constraints, idempotently rebuilding the affected period, and rerunning count, key-set, and amount reconciliations.

Do not resolve this lazily with `SELECT DISTINCT` on the target table: the two multiplied rows might have different converted amounts, and doing so hides the underlying reference-data defect.

## 9. Self-Check Exercise

Suppose the system has three valid orders in `stg_orders_accepted`:

| order_id | amount | currency | order_ts (UTC) |
|---|---:|---|---|
| O-101 | 100.00 | USD | 2026-11-10 16:30:00+00 |
| O-102 | 200000.00 | VND | 2026-11-10 08:00:00+00 |
| O-103 | 50.00 | USD | 2026-11-10 17:30:00+00 |

`fx_rates` has USD rate on **2026-11-10** as **25,000 VND/USD**, on **2026-11-11** as **25,100 VND/USD**, and VND on both days as **1**. Determine `order_date` and `amount_vnd` for each order; then imagine the USD rate on Nov 11 is duplicated into two rows and name which two checks catch the bug.

<details>
<summary>Answer and Explanation</summary>

Vietnam time is UTC+7: O-101 has local date Nov 10 and amount **2,500,000 VND**; O-102 has date Nov 10 and amount **200,000 VND**; O-103 falls at **00:30 on Nov 11**, so its amount is **1,255,000 VND**. If the Nov 11 USD rate is duplicated, `GROUP BY currency, rate_date HAVING COUNT(*) > 1` catches it in the reference table; row-count/unique-key checks on `fact_orders` detect that O-103 was duplicated after the JOIN.

</details>

## 10. Takeaways for System Design

**At source**, validate the input contract and preserve raw data evidence. **Post-transformation**, validate the output contract and end-to-end invariants such as record conservation, uniqueness, monetary formulas, and time zones. One check layer cannot substitute for the other. Data quality is genuinely controlled only when every defect has detection metrics, traceable lineage, an accountable owner, and a verified fix/rerun process.
