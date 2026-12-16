# Consistency Between Detail Records and Aggregated Data

## 1. Why Do Equal Totals Still Not Prove Data Consistency?

A revenue report in a **DATA_QUALITY** system might show:

- Total amount computed from **order line items**: **550** currency units.
- Total amount in the **aggregated order table**: also **550**.

Looking at those two numbers, an operations team can easily conclude the data matches. Yet underneath there could be **an order with an amount discrepancy, an order missing an aggregate record, and an aggregate record with no detail lines**. These discrepancies **cancel each other out in the grand total**.

**Consistency** measures the degree to which data representations adhere to defined relationships: across fields, between detail lines and aggregated data, between two systems, or across processing times. It differs from:

- **Completeness:** were all expected rows, orders, batches, and partitions received?
- **Validity:** do types, domains, states, and formats match the contract?
- **Accuracy:** does the data match verified invoices, ledgers, or real-world events?
- **Uniqueness:** is the same key duplicated?
- **Timeliness:** does data arrive and refresh within SLA?

Detail–summary reconciliation is central to the **Consistency** chapter, yet reaching a reliable conclusion requires coordinating all five other dimensions. An equal `SUM` is only **evidence warranting further inspection**, not a substitute for verifying keys, grain, scope, status, and data timing.

### Learning Objectives

After this lesson, learners will be able to:

1. Identify the exact **grain** of detail records, summary records, and reconciliation grouping keys.
2. Write an explicit **aggregation contract**: filters, formulas, units, rounding, timing, and exceptions.
3. Distinguish **value mismatch**, **missing detail**, **missing summary**, **duplicate records**, and **not yet evaluable**.
4. Use **PostgreSQL** to recompute totals from details, perform `FULL OUTER JOIN`, and measure discrepancies per bucket.
5. Use **Java 17/BigDecimal** to aggregate, reconcile, and emit traceable reason codes.
6. Set up metrics, coverage, quality gates, anomaly alerts, quarantine, and idempotent replay.

## 2. Start with Grain and Business Keys

A sales system may simultaneously store:

| Data Layer | Grain | Identifying Key | Example Value |
|---|---|---|---|
| **Detail lines** `order_items` | One line item of an order in a snapshot. | `(batch_id, source_system, order_id, line_id)` | 2 items × 100, discount 10. |
| **Order-level summary** `order_headers` | One order in the same snapshot. | `(batch_id, source_system, order_id)` | Order total 240. |
| **Daily by source summary** `daily_sales` | One business date, one source, one currency. | `(business_date, source_system, currency_code)` | Sum of completed orders for the day. |
| **System-wide report** | One period/normalized currency. | `(period, metric_version, reporting_currency)` | Period total revenue. |

**Grain** answers "what does one row represent?". If detail is at the **line-item** level and summary is at the **order** level, you cannot join the two raw tables on `order_id` and run `SUM(header.total_amount)`: an order with three line items will add the order total **three times**.

### 2.1. Business Keys Differ from Ingestion Keys

`ingest_row_id` helps trace every received row, including duplicate records. However, the key used for detail–summary checks is typically `source_system + order_id` within the same `batch_id`. Two sources can both use `order_id = '1001'` for two completely different orders; grouping solely by `order_id` produces wrong results.

If the data comes from **multi-version CDC/events**, the same `order_id` may validly appear across many events. In that case, you must determine the snapshot "latest effective version at cutoff" before reconciling. Never pick an arbitrary row via `MAX(updated_at)` if multiple events share the same timestamp without a deterministic tie-breaking rule.

### 2.2. Status and Population

An illustrative filter: aggregate only **billable line items** and orders in recognized valid statuses at the cutoff point. `CANCELLED` orders or refunded line items require dedicated policies; if one side includes them and the other excludes them, totals will diverge even when both individual pipelines compute accurately.

Before running, fix:

1. `dataset_id`, `batch_id`, or reporting period.
2. `source_system` and currency `currency_code`.
3. Version/current-state selection rule and **cutoff/watermark** for both sources.
4. Statuses included in the metric and handling of cancellations, refunds, fees/taxes.
5. Formula version, decimal places, and rounding policy.
6. Manifest or expected counts to detect cases where **both detail and summary are absent**.

## 3. Define the Aggregation Contract Before Writing SQL

In this lesson, a line item has:

- `quantity`: positive integer quantity.
- `unit_price`: non-negative unit price.
- `line_discount`: **total discount for the entire line**, not per-unit discount.

Per the training contract:

\[
\mathrm{LineNet}
= \mathrm{quantity}\times\mathrm{unit\_price}
-\mathrm{line\_discount}
\]

\[
\mathrm{ExpectedOrderTotal}(o)
= \sum_{\ell\in\mathrm{IncludedLines}(o)}
\mathrm{LineNet}(\ell)
\]

\[
\mathrm{Difference}(o)
=\mathrm{DeclaredOrderTotal}(o)
-\mathrm{ExpectedOrderTotal}(o)
\]

The value consistency rule applies when **both sides have exactly one object at the required grain**, all included lines are valid, and both sides share **the same currency**:

\[
\mathrm{PASS}
\iff |\mathrm{Difference}(o)|\leq \epsilon
\]

For the example, `epsilon = 0.01` in training currency units. **This is an assumed threshold**, not a default policy for VND or all financial cases. For finalized revenue in whole currency units with `numeric(18,2)`, the business may require exact match; for taxes, exchange rates, and fees, thresholds must be based on approved rounding rules.

**Note on rounding:** `SUM(ROUND(line_amount, 2))` and `ROUND(SUM(line_amount), 2)` are not always equal. You must specify whether rounding occurs at the line level, order level, or period end, and never use `float/double` to sum money when exact decimal values are required. In the SQL and Java examples, values are `numeric`/`BigDecimal` already at the appropriate decimal scale.

### 3.1. Things `SUM` Must Not Mask

| Situation | Why Dangerous? | How to Handle |
|---|---|---|
| `quantity = NULL` on a row | `SUM` may ignore the null result and total only remaining rows. | Have completeness/validity rules; **do not certify** reconciliation with missing inputs. |
| Duplicate `line_id` within an order | Line may be summed twice. | Check uniqueness at detail grain before summing. |
| Summary table has two rows for the same order | JOIN may multiply rows or emit two declared totals. | Check uniqueness on the header side; do not pick `MAX(total)` to hide duplicates. |
| Two orders in different currencies | Arithmetic sum may match yet lack economic meaning. | Group by currency, or convert with approved rate/source/timing. |
| Header includes tax/fees while detail only has merchandise | Formulas differ on the two sides. | Align metric definitions before evaluating. |
| One side is 10:00 snapshot, the other 09:45 | Late orders or status updates cause drift. | Synchronize watermarks/cutoffs; flag insufficient context when needed. |
| Source sends neither detail nor header | No rows exist for `FULL JOIN` to detect. | Check against manifest/expected keys and source SLA. |

## 4. Example: Grand Totals Match While Three Error Types Coexist

Suppose snapshot `B-001` has eight line items, same source `WEB`, and same currency `VND`. All rows below are valid under the lesson's formula.

### 4.1. Detail Data

| Order | Line | Quantity | Unit Price | Line Discount | Line Net |
|---|---|---:|---:|---:|---:|
| `O01` | `L1` | 2 | 100 | 10 | **190** |
| `O01` | `L2` | 1 | 50 | 0 | **50** |
| `O02` | `L1` | 3 | 40 | 20 | **100** |
| `O03` | `L1` | 1 | 80 | 0 | **80** |
| `O03` | `L2` | 2 | 30 | 5 | **55** |
| `O04` | `L1` | 1 | 15 | 0 | **15** |
| `O05` | `L1` | 2 | 25 | 0 | **50** |
| `O05` | `L2` | 1 | 10 | 0 | **10** |
| **Total** | **8 lines** | **13** | | | **550** |

Totals computed from details:

- `O01 = 190 + 50 = 240`.
- `O02 = 100`.
- `O03 = 80 + 55 = 135`.
- `O04 = 15`.
- `O05 = 50 + 10 = 60`.

### 4.2. Header Data and Reconciliation Results

The summary table contains orders `O01`, `O02`, `O03`, `O05`, and `O06`:

| Order | Detail Total | Header Total | Discrepancy (header − detail) | Result |
|---|---:|---:|---:|---|
| `O01` | 240 | 240 | 0 | **PASS** |
| `O02` | 100 | 100 | 0 | **PASS** |
| `O03` | 135 | 130 | −5 | **FAIL — TOTAL_MISMATCH** |
| `O04` | 15 | Missing | N/A | **NOT_EVALUATED — MISSING_HEADER** |
| `O05` | 60 | 60 | 0 | **PASS** |
| `O06` | Missing | 20 | N/A | **NOT_EVALUATED — MISSING_DETAIL** |
| **Overall** | **550** | **550** | **0** | **Cannot conclude PASS** |

The header total is `240 + 100 + 130 + 60 + 20 = 550`, **equal to the detail total**. However:

1. `O03` has an actual discrepancy of **5**.
2. `O04` lacks a summary record, valued at **15** on the detail side.
3. `O06` has a summary of **20** but no detail lines.

The three discrepancies offset each other: `−5 −15 +20 = 0` (when taking **header minus detail** over the entire population). Reconciling **per order** exposes the issues.

This example also distinguishes **errors with comparison evidence** from **insufficient data to compare**: `O03` is a `FAIL` on the monetary rule; `O04` and `O06` are `NOT_EVALUATED` for monetary comparison **yet must simultaneously trigger `FAIL` on the corresponding object-presence rule**.

### 4.3. Proper Denominators for Metrics

Across the six distinct order keys in the union of both sides:

- **3 PASS**, **1 FAIL**, **2 NOT_EVALUATED** for the total-comparison rule.
- **Reconciliation failure rate among evaluated** = `1 / (3 + 1) = 25%`.
- **Evaluation coverage across the six observed keys** = `(3 + 1) / 6 ≈ 66.67%`.
- **Observed error rate of the monetary rule alone across observed keys** = `1 / 6 ≈ 16.67%`.
- If combined with separate rules `MISSING_HEADER` and `MISSING_DETAIL`, **3/6** orders have at least one observable issue, i.e., **50%**, though that is **a different rule set**, not the monetary-comparison rule's standalone rate.

In production, the **expected** key set must come from a manifest/authoritative source: if both sides omit `O07`, unioning the two tables **cannot know `O07` exists**. Never use the 6 keys in this example as a default denominator for every batch.

## 5. PostgreSQL: Standalone Illustrative Exercise with CTEs

The following query uses `VALUES` to construct eight detail rows and five headers, then **aggregates details before JOINing**. Do not JOIN headers to individual detail lines and sum `order_total`.

```sql
WITH detail(
    batch_id, source_system, order_id, line_id,
    quantity, unit_price, line_discount
) AS (
    VALUES
        ('B-001','WEB','O01','L1',2,100.00::numeric,10.00::numeric),
        ('B-001','WEB','O01','L2',1, 50.00,0.00),
        ('B-001','WEB','O02','L1',3, 40.00,20.00),
        ('B-001','WEB','O03','L1',1, 80.00,0.00),
        ('B-001','WEB','O03','L2',2, 30.00,5.00),
        ('B-001','WEB','O04','L1',1, 15.00,0.00),
        ('B-001','WEB','O05','L1',2, 25.00,0.00),
        ('B-001','WEB','O05','L2',1, 10.00,0.00)
),
headers(batch_id, source_system, order_id, declared_total) AS (
    VALUES
        ('B-001','WEB','O01',240.00::numeric),
        ('B-001','WEB','O02',100.00),
        ('B-001','WEB','O03',130.00),
        ('B-001','WEB','O05', 60.00),
        ('B-001','WEB','O06', 20.00)
),
detail_totals AS (
    SELECT batch_id, source_system, order_id,
           COUNT(*) AS line_count,
           SUM(quantity * unit_price - line_discount) AS detail_total
    FROM detail
    GROUP BY batch_id, source_system, order_id
),
header_totals AS (
    SELECT batch_id, source_system, order_id, declared_total
    FROM headers
)
SELECT
    COALESCE(d.order_id, h.order_id) AS order_id,
    d.line_count,
    d.detail_total,
    h.declared_total AS header_total,
    h.declared_total - d.detail_total AS difference,
    CASE
        WHEN d.order_id IS NULL THEN 'MISSING_DETAIL'
        WHEN h.order_id IS NULL THEN 'MISSING_HEADER'
        WHEN ABS(h.declared_total - d.detail_total) <= 0.01
            THEN 'PASS'
        ELSE 'TOTAL_MISMATCH'
    END AS reason_code,
    SUM(COALESCE(d.detail_total, 0)) OVER ()
        AS all_detail_total,
    SUM(COALESCE(h.declared_total, 0)) OVER ()
        AS all_header_total
FROM detail_totals AS d
FULL OUTER JOIN header_totals AS h
  ON d.batch_id = h.batch_id
 AND d.source_system = h.source_system
 AND d.order_id = h.order_id
ORDER BY order_id;
```

The results in order `O01`–`O06` are `PASS`, `PASS`, `TOTAL_MISMATCH`, `MISSING_HEADER`, `PASS`, and `MISSING_DETAIL`. Both grand-total columns **equal 550** on every result row, yet they **must not substitute for per-order status**.

### Why Is `FULL OUTER JOIN` Crucial?

- `INNER JOIN` returns only orders present on **both sides**, silently dropping `O04` and `O06`.
- `LEFT JOIN` from details keeps `O04` but fails to detect `O06`.
- `FULL OUTER JOIN` preserves both kinds of orphan records, allowing distinction between missing details and missing headers.

The `FULL OUTER JOIN` query still **cannot detect keys missing from both sides**; you must verify against a manifest or expected-order population. Also, the illustrative query assumes **headers are unique, detail rows are valid, and both share the same snapshot**; on real data, verify those prerequisites before declaring the result consistent.

## 6. PostgreSQL: Safe Reconciliation on Pipeline Data

Assume two tables locked to **the same `batch_id`, watermark, and rule version**:

```text
dq_detail_current(
    batch_id text,
    source_system text,
    order_id text,
    line_id text,
    quantity integer,
    unit_price numeric(18,2),
    line_discount numeric(18,2),
    currency_code text,
    item_state text
)

dq_header_current(
    batch_id text,
    source_system text,
    order_id text,
    declared_total numeric(18,2),
    currency_code text,
    header_state text
)
```

The example contract reconciles only `item_state = 'INCLUDED'` and `header_state IN ('OPEN','PAID')`. If the business has other statuses, confirm them before applying. Keys `batch_id`, `source_system`, and `order_id` must be populated per completeness/validity rules; if keys are missing, log **KEY_MISSING** and do not certify the batch, rather than silently filtering those rows out.

The SQL below **validates data within each group before comparing amounts**:

```sql
WITH eligible_detail AS (
    SELECT *
    FROM dq_detail_current
    WHERE batch_id = :batch_id
      AND item_state = 'INCLUDED'
),
eligible_header AS (
    SELECT *
    FROM dq_header_current
    WHERE batch_id = :batch_id
      AND header_state IN ('OPEN', 'PAID')
),
detail_by_order AS (
    SELECT
        batch_id, source_system, order_id,
        COUNT(*) AS detail_rows,
        COUNT(DISTINCT line_id) AS distinct_line_ids,
        COUNT(*) FILTER (
            WHERE line_id IS NULL OR BTRIM(line_id) = ''
               OR quantity IS NULL OR quantity <= 0
               OR unit_price IS NULL OR unit_price < 0
               OR line_discount IS NULL OR line_discount < 0
               OR currency_code IS NULL OR BTRIM(currency_code) = ''
               OR (quantity IS NOT NULL AND unit_price IS NOT NULL
                   AND line_discount IS NOT NULL
                   AND line_discount > quantity * unit_price)
        ) AS invalid_detail_rows,
        COUNT(DISTINCT currency_code) AS currency_count,
        MIN(currency_code) AS detail_currency,
        SUM(
            CASE
                WHEN quantity > 0 AND unit_price >= 0
                     AND line_discount >= 0
                     AND line_discount <= quantity * unit_price
                THEN quantity * unit_price - line_discount
                ELSE NULL
            END
        ) AS recomputed_total
    FROM eligible_detail
    GROUP BY batch_id, source_system, order_id
),
header_by_order AS (
    SELECT
        batch_id, source_system, order_id,
        COUNT(*) AS header_rows,
        COUNT(*) FILTER (
            WHERE declared_total IS NULL OR declared_total < 0
               OR currency_code IS NULL OR BTRIM(currency_code) = ''
        ) AS invalid_header_rows,
        MAX(declared_total) AS declared_total,
        MAX(currency_code) AS header_currency
    FROM eligible_header
    GROUP BY batch_id, source_system, order_id
),
joined AS (
    SELECT
        COALESCE(d.batch_id, h.batch_id) AS batch_id,
        COALESCE(d.source_system, h.source_system) AS source_system,
        COALESCE(d.order_id, h.order_id) AS order_id,
        d.detail_rows, d.distinct_line_ids, d.invalid_detail_rows,
        d.currency_count, d.detail_currency, d.recomputed_total,
        h.header_rows, h.invalid_header_rows,
        h.header_currency, h.declared_total,
        CASE
            WHEN d.order_id IS NULL THEN 'MISSING_DETAIL'
            WHEN h.order_id IS NULL THEN 'MISSING_HEADER'
            WHEN h.header_rows <> 1 THEN 'DUPLICATE_HEADER'
            WHEN d.invalid_detail_rows > 0
                 OR d.detail_rows <> d.distinct_line_ids
                 OR d.currency_count <> 1
                 OR h.invalid_header_rows > 0
                THEN 'INVALID_RECONCILIATION_INPUT'
            WHEN d.detail_currency <> h.header_currency
                THEN 'CURRENCY_MISMATCH'
            WHEN ABS(h.declared_total - d.recomputed_total) > 0.01
                THEN 'TOTAL_MISMATCH'
            ELSE 'OK'
        END AS reason_code
    FROM detail_by_order AS d
    FULL OUTER JOIN header_by_order AS h
      ON d.batch_id = h.batch_id
     AND d.source_system = h.source_system
     AND d.order_id = h.order_id
)
SELECT
    batch_id, source_system, order_id,
    detail_rows, header_rows,
    recomputed_total, declared_total,
    declared_total - recomputed_total AS difference,
    CASE
        WHEN reason_code = 'OK' THEN 'PASS'
        WHEN reason_code IN ('TOTAL_MISMATCH', 'CURRENCY_MISMATCH')
            THEN 'FAIL'
        ELSE 'NOT_EVALUATED'
    END AS reconciliation_outcome,
    reason_code
FROM joined
ORDER BY source_system, order_id;
```

**Key points to understand accurately:**

1. `COUNT(DISTINCT line_id)` detects duplicate or missing line IDs when compared against `COUNT(*)`. If multi-version CDC exists for a line, run only on **a confirmed current snapshot**, never silently applying `DISTINCT` across events before duplicate checks.
2. `SUM(...)` skips `NULL`. Thus the query computes `invalid_detail_rows` **separately** and refuses to certify when any row lacks valid inputs; do not use the sum of remaining rows to mark PASS.
3. `MAX(declared_total)` in `header_by_order` **is purely a placeholder to return one row**. When `header_rows > 1`, the result is marked `DUPLICATE_HEADER` and **does not** accept `MAX` as the valid header.
4. `currency_count = 1` and `detail_currency = header_currency` ensure monetary amounts in different units are never summed. If conversion is required, use an exchange-rate rule with effective time and governed reference source.
5. `MISSING_HEADER` and `MISSING_DETAIL` are **NOT_EVALUATED for the total-comparison check**, yet should emit a **FAIL on the object-presence rule** to govern order-level completeness.
6. The query assumes source/order keys on both tables have already been verified. If `source_system` or `order_id` is `NULL`, `=` join conditions will not match; check key errors **prior** to this step.
7. If an order has **0 INCLUDED lines** while the header is valid, `MISSING_DETAIL` is only accurate when the contract **mandates** every header to have at least one billable line. If the business allows zero-line orders, define a separate outcome (e.g., `NOT_APPLICABLE`) after confirmation.

### 6.1. Checking Ineligible Keys Before Reconciliation

Do not silently filter out rows missing keys from the comparison and treat the remainder as the full batch:

```sql
SELECT
    'DETAIL' AS data_side,
    COUNT(*) AS invalid_key_rows
FROM dq_detail_current
WHERE batch_id = :batch_id
  AND item_state = 'INCLUDED'
  AND (
       source_system IS NULL OR BTRIM(source_system) = ''
    OR order_id IS NULL OR BTRIM(order_id) = ''
    OR line_id IS NULL OR BTRIM(line_id) = ''
  )
UNION ALL
SELECT
    'HEADER' AS data_side,
    COUNT(*) AS invalid_key_rows
FROM dq_header_current
WHERE batch_id = :batch_id
  AND header_state IN ('OPEN','PAID')
  AND (
       source_system IS NULL OR BTRIM(source_system) = ''
    OR order_id IS NULL OR BTRIM(order_id) = ''
  );
```

If `invalid_key_rows > 0`, log a separate error and do not certify the entire batch as fully reconciled. Choosing between row-level quarantine and blocking the entire partition depends on severity, business meaning of the key, and consumer agreements.

## 7. Classic Discrepancies in Multi-Layer Aggregated Systems

### 7.1. Fanout When Joining Detail Table with Header

For example, `O01` has two line items and header `declared_total = 240`. Wrong query:

```sql
-- WRONG for summing header totals: each header is repeated per detail line.
SELECT SUM(h.declared_total)
FROM dq_header_current AS h
JOIN dq_detail_current AS d
  ON d.batch_id = h.batch_id
 AND d.source_system = h.source_system
 AND d.order_id = h.order_id
WHERE h.batch_id = :batch_id
  AND h.order_id = 'O01';
-- May return 480 instead of 240 because O01 has two detail lines.
```

**Correct approach:** aggregate details at `(batch_id, source_system, order_id)`, verify headers are unique at that grain, and then perform a one-to-one JOIN. If daily reporting is needed, aggregate **from already reconciled orders** by `business_date + currency_code + source_system`.

### 7.2. Cancellations, Refunds, and State Changes

An order may have had two line items, then a partial refund or cancellation. If the header already subtracted the refund while details still include refunded lines, the original formula rule does not fit. Options depend on contract:

- Exclude cancelled lines and sum only `INCLUDED` lines.
- Store negative adjustment entries separately and compute **net revenue** per accounting principles.
- Reconcile current snapshot and reconcile **delta figures** by event in two separate measurements.

Do not share a single `SUM(price * quantity)` expression across gross sales, net sales, and cash received. Those are **metrics with different meanings**, requiring separate rule versions and reconciliation sources.

### 7.3. Timing, Latency, and Incomplete Data States

A batch receiving details at 10:00 while headers update at 10:05 may exhibit temporary drift. Policies are needed:

- **Shared cutoff:** do both sides contain all events effective before the same milestone?
- **Allowed lateness:** how long to wait for late data, and have watermarks confirmed completeness?
- **As-of semantics:** use state at the same point in time or latest current?
- **Reconciliation mode:** continuous preliminary checks or final checks after period close?

With insufficient watermark/manifest, mark `NOT_EVALUATED` with reason `SNAPSHOT_INCOMPLETE`; **do not** conclude source data is wrong merely because the two sides have not synced yet. Yet do not turn every mismatch into "pending": overdue SLAs must trigger timeliness alerts and appropriate quality gates.

### 7.4. Currencies, Exchange Rates, Taxes, and Rounding

Do not add `100 USD` and `100 VND` and compare to `200` as if they shared a unit. For multi-currency reporting, convert based on:

- Source currency and reporting currency.
- Exchange rate from an approved source, with `rate_version` and `effective_at`.
- Rounding rules and decimal precision at line/order/period levels.
- Rate timing: order placement, revenue recognition, or payment settlement.

When computing money in SQL, `numeric` avoids binary floating-point errors; Java uses `BigDecimal` and `compareTo`. Discrepancy thresholds should use **meaningful units** (absolute value, relative ratio, or both) and define handling for `0`.

## 8. Java 17: Aggregating Details and Reconciling Headers

The following example accepts detail lines and headers selected from **the same snapshot**, with business keys already validated by completeness rules. It groups by `(sourceSystem, orderId)`, detects duplicate `lineId` and headers before comparing, and uses `BigDecimal` for monetary arithmetic.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class DetailSummaryReconciler {
    public enum Outcome { PASS, FAIL, NOT_EVALUATED }

    public record Key(String sourceSystem, String orderId) {}

    public record Detail(
        Key key, String lineId, int quantity,
        BigDecimal unitPrice, BigDecimal lineDiscount,
        String currency
    ) {}

    public record Header(
        Key key, BigDecimal declaredTotal, String currency
    ) {}

    public record Result(
        Key key, Outcome outcome, String reasonCode,
        BigDecimal detailTotal, BigDecimal headerTotal
    ) {}

    private static final BigDecimal TOLERANCE = new BigDecimal("0.01");

    private static final class Bucket {
        final Set<String> lineIds = new HashSet<>();
        BigDecimal total = BigDecimal.ZERO;
        String currency;
        int invalidRows;

        void add(Detail d) {
            if (d.lineId() == null || d.lineId().isBlank()
                    || !lineIds.add(d.lineId())) {
                invalidRows++;
            }
            if (d.currency() == null || d.currency().isBlank()) {
                invalidRows++;
            } else if (currency == null) {
                currency = d.currency();
            } else if (!currency.equals(d.currency())) {
                invalidRows++;
            }

            if (d.quantity() <= 0 || d.unitPrice() == null
                    || d.lineDiscount() == null
                    || d.unitPrice().signum() < 0
                    || d.lineDiscount().signum() < 0) {
                invalidRows++;
                return;
            }

            BigDecimal gross = d.unitPrice()
                .multiply(BigDecimal.valueOf(d.quantity()));
            if (d.lineDiscount().compareTo(gross) > 0) {
                invalidRows++;
                return;
            }
            total = total.add(gross.subtract(d.lineDiscount()));
        }
    }

    private static void requireKey(Key key) {
        if (key == null || key.sourceSystem() == null
                || key.sourceSystem().isBlank()
                || key.orderId() == null || key.orderId().isBlank()) {
            throw new IllegalArgumentException(
                "Missing business key; route this row to key validation");
        }
    }

    public static List<Result> reconcile(
        List<Detail> details, List<Header> headers
    ) {
        Objects.requireNonNull(details);
        Objects.requireNonNull(headers);
        Map<Key, Bucket> byDetail = new LinkedHashMap<>();
        Map<Key, List<Header>> byHeader = new HashMap<>();

        for (Detail d : details) {
            Objects.requireNonNull(d);
            requireKey(d.key());
            byDetail.computeIfAbsent(d.key(), k -> new Bucket()).add(d);
        }
        for (Header h : headers) {
            Objects.requireNonNull(h);
            requireKey(h.key());
            byHeader.computeIfAbsent(
                h.key(), k -> new ArrayList<>()).add(h);
        }

        Set<Key> keys = new LinkedHashSet<>(byDetail.keySet());
        keys.addAll(byHeader.keySet());

        List<Result> results = new ArrayList<>();
        for (Key key : keys) {
            Bucket detail = byDetail.get(key);
            List<Header> headerList = byHeader.get(key);

            if (detail == null) {
                results.add(new Result(
                    key, Outcome.NOT_EVALUATED,
                    "MISSING_DETAIL", null, headerList.get(0).declaredTotal()));
                continue;
            }
            if (headerList == null) {
                results.add(new Result(
                    key, Outcome.NOT_EVALUATED,
                    "MISSING_HEADER", detail.total, null));
                continue;
            }
            if (headerList.size() != 1) {
                results.add(new Result(
                    key, Outcome.NOT_EVALUATED,
                    "DUPLICATE_HEADER", detail.total, null));
                continue;
            }
            Header header = headerList.get(0);
            if (detail.invalidRows > 0 || detail.currency == null
                    || header.declaredTotal() == null
                    || header.declaredTotal().signum() < 0
                    || header.currency() == null
                    || header.currency().isBlank()) {
                results.add(new Result(
                    key, Outcome.NOT_EVALUATED,
                    "INVALID_INPUT", detail.total, header.declaredTotal()));
                continue;
            }
            if (!detail.currency.equals(header.currency())) {
                results.add(new Result(
                    key, Outcome.FAIL,
                    "CURRENCY_MISMATCH", detail.total, header.declaredTotal()));
                continue;
            }

            BigDecimal delta = header.declaredTotal().subtract(detail.total);
            if (delta.abs().compareTo(TOLERANCE) > 0) {
                results.add(new Result(
                    key, Outcome.FAIL, "TOTAL_MISMATCH",
                    detail.total, header.declaredTotal()));
            } else {
                results.add(new Result(
                    key, Outcome.PASS, "OK",
                    detail.total, header.declaredTotal()));
            }
        }
        return List.copyOf(results);
    }
}
```

**Intentional limitations:**

- The function should only accept **a fixed batch/snapshot**. `Key` in the example contains source and order ID because the batch is pre-selected; if passing multiple batches simultaneously, add `batchId` to the key.
- `requireKey` throws on missing keys so **rows are not silently lost**. The orchestrator must catch errors in the key-validation step, record completeness/validity violations, and route rows appropriately **before certifying reconciliation**; do not catch and ignore while still reporting `PASS`.
- If a `Bucket` has invalid or duplicate rows, the partial sum **must not be used to conclude PASS**. `INVALID_INPUT` is `NOT_EVALUATED` for the reconciliation rule; separate detail rules must return `FAIL` to assign accountability.
- `MISSING_HEADER` and `MISSING_DETAIL` also do not prove monetary values are wrong; they yield `NOT_EVALUATED` for the comparison yet signal completeness/object-relationship errors.
- Java `BigDecimal.compareTo` compares numeric values accurately; do not use `double` or `BigDecimal.equals` to compare numbers differing only in scale if the contract treats `10.0` and `10.00` as equivalent.

With the dataset in Section 4, loaded into `Detail`/`Header` from the same snapshot, the function returns **3 PASS**, **1 FAIL/TOTAL_MISMATCH**, **1 NOT_EVALUATED/MISSING_HEADER**, and **1 NOT_EVALUATED/MISSING_DETAIL**.

## 9. Measuring Consistency and Coverage

A dashboard should not store only an overall match rate. It needs **counting units, denominators, and incident types**:

| Metric | Numerator | Denominator | Meaning |
|---|---|---|---|
| **Reconciliation pass rate** | `PASS` orders when both sides have sufficient inputs | `PASS + FAIL` orders | Among comparable orders, how many match? |
| **Reconciliation failure rate** | `FAIL` orders on the comparison relationship | `PASS + FAIL` orders | Actual mismatch rate within the evaluated set. |
| **Reconciliation coverage** | `PASS + FAIL` orders | Orders **expected to be reconciled** | How many orders had enough information to verify? |
| **Missing-header rate** | Expected keys missing header | Expected keys | How many orders are missing from the summary layer? |
| **Missing-detail rate** | Expected keys missing detail | Expected keys | How many orders are missing source detail lines? |
| **Duplicate-key rate** | Key groups with duplicate rows | Groups/rows at defined grain | Could amounts be multiplied in joins/aggregates? |
| **Absolute discrepancy** | `SUM(ABS(header_total − detail_total))` over pairs with sufficient inputs | Currency units; also report order count | How much discrepancy is masked by opposing errors? |
| **Batch/source presence** | Batches or partitions received completely | Batches/partitions per manifest | Are both sides missing simultaneously? |

In the example, `O03` differs by 5, so **total absolute discrepancy over evaluated pairs** is 5. If you only compute `ABS(SUM(header_total) − SUM(detail_total))` over all six orders, the result is **0**, hiding both the value discrepancy and the missing records.

Order-level reconciliation should include:

- **Counts**: line-item count, total quantity, distinct order count.
- **Totals**: by currency, status, and business period.
- **Discrepancy distribution**: absolute level, ratio to header (only when denominator is meaningful), threshold-breaching buckets.
- **Coverage**: expected orders, orders present on each side, orders with sufficient data, orders lacking data.
- **Lineage/versioning**: `run_id`, `rule_version`, `aggregation_version`, `snapshot_cutoff`, `source_watermark`.

### 9.1. SQL Measuring Against the Expected Key Set

Assume `dq_expected_order_keys` has one row per order needing reconciliation in `run_id`; `dq_reconciliation_results` stores **one final result** of the reconciliation rule for the same `run_id` and order key. Both tables must have uniqueness constraints so the JOIN does not multiply rows:

```sql
WITH expected AS (
    SELECT source_system, order_id
    FROM dq_expected_order_keys
    WHERE run_id = :run_id
),
outcomes AS (
    SELECT source_system, order_id, outcome, reason_code
    FROM dq_reconciliation_results
    WHERE run_id = :run_id
      AND rule_version = :rule_version
),
joined AS (
    SELECT
        e.source_system, e.order_id,
        r.outcome, r.reason_code
    FROM expected AS e
    LEFT JOIN outcomes AS r
      ON r.source_system = e.source_system
     AND r.order_id = e.order_id
)
SELECT
    COUNT(*) AS expected_orders,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (
        WHERE outcome = 'NOT_EVALUATED' OR outcome IS NULL
    ) AS missing_or_not_evaluated,
    COUNT(*) FILTER (
        WHERE reason_code = 'MISSING_HEADER'
    ) AS missing_header,
    COUNT(*) FILTER (
        WHERE reason_code = 'MISSING_DETAIL'
    ) AS missing_detail,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'FAIL')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS','FAIL')), 0
        ), 2
    ) AS failure_rate_evaluated_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS reconciliation_coverage_pct
FROM joined;
```

This query **does not automatically detect** results belonging to keys **outside** the expected set; add an anti-join from `dq_reconciliation_results` → `dq_expected_order_keys` to detect orphan results. If `expected_orders = 0`, return `NULL/N/A` for rates and re-check the manifest instead of defaulting to "100% consistent."

**Do not infer overall quality from a pre-filtered sample:** if 100 initial orders yield only 60 orders with sufficient data to compare and all 60 PASS, the pass rate among evaluated is **100%**, yet coverage is only **60%**. Both must be reported, and the quality gate should consider blocking publication.

## 10. Pipeline Monitoring, Error Quarantine, and Anomaly Handling

A pipeline can operate through the following stages:

```mermaid
flowchart TD
    A["Raw detail + raw header + manifest"] --> B["Data profiling and key checks"]
    B --> C["Select snapshot/cutoff and valid states"]
    C --> D["Check duplicates, NULLs, currency, line formula"]
    D --> E["GROUP BY at proper grain"]
    E --> F["FULL OUTER JOIN groups"]
    F --> G["PASS / FAIL / NOT_EVALUATED + reason"]
    G --> H["Metrics: mismatch + missing + coverage"]
    H --> I{"Quality gate and SLA met?"}
    I -->|Met| J["Publish verified data"]
    I -->|Not met| K["Quarantine, alert, owner investigation"]
    K --> L["Fix source/mapping + idempotent replay"]
    L --> C
```

### 10.1. Choosing Actions by Reason Code

| Reason Code | Detection | Recommended Response |
|---|---|---|
| `TOTAL_MISMATCH` | Both sides have sufficient data, total discrepancy exceeds tolerance. | Isolate order; investigate pricing logic, discounts, fees/taxes, version. |
| `MISSING_HEADER` | Details exist without a corresponding summary. | Check aggregation job, status, and cutoff time; do not fabricate a 0 header. |
| `MISSING_DETAIL` | Header exists without details. | Check detail ingestion flow, status filters, and manifest; do not assume a zero-item order. |
| `DUPLICATE_HEADER` | Multiple summaries at the same grain. | Block row multiplication; investigate CDC/upsert and uniqueness. |
| `DUPLICATE_LINE` | Two rows carry the same line-item key in the snapshot. | Verify retries/duplicate events; do not arbitrarily `DISTINCT` if valid update events exist. |
| `INVALID_RECONCILIATION_INPUT` | Quantity, money, line ID, or currency invalid. | Quarantine/record underlying rule defect; do not use partial `SUM` as evidence. |
| `SNAPSHOT_INCOMPLETE` | Watermark/cutoff/manifest incomplete on either side. | Mark `NOT_EVALUATED`, wait within SLA, then alert on freshness if overdue. |

### 10.2. Anomaly Alerts by Segment

Signals can be monitored by `source_system`, `business_date`, `currency_code`, product, and region:

1. **Mismatch spikes after changing discount formula** on only one product: compare aggregate and detail logic versions.
2. **Missing-header increases while detail row count stays stable:** check aggregation job schedule/partitions.
3. **Header-only increases for a single partner:** partner may send totals early while details arrive late, or status filtering is wrong.
4. **Absolute discrepancy increases while net discrepancy stays near 0:** positive and negative errors are offsetting; analyze at the proper grain.
5. **`NOT_EVALUATED` rises while FAIL rate drops:** not proof of quality improvement; pipeline may lack inputs to measure.
6. **Batch empty on both sides:** only manifests/scheduled counts detect complete data absence.

For financial data, log evidence with `run_id`, `batch_id`, `source_system`, `order_id`, `rule_id`, `rule_version`, `aggregation_version`, `reason_code`, both amounts, discrepancy, and detail group IDs. Do not push sensitive info or raw documents to unpermissioned alert channels.

### 10.3. Replay and Historical Comparison

Reprocessing can be:

- **Reproduce:** use the same raw snapshot, cutoff, formula/rule version, and references to recreate old results.
- **Re-evaluate:** use fixed formulas or data, **generate new results** under a different version/run, and compare before–after.

Overwriting old totals makes it hard to tell whether a change came from a source fix, discount formula change, late-arriving items, or retry duplication. Use idempotency keys for loading and preserve run history, while keeping **one final result** per `(run, business_key, rule_version)` when computing metrics.

## 11. Practice Exercises

### Exercise 1 — Matching Totals Yet Errors Persist

Using the data in Section 4:

1. Compute the sum from the eight detail lines, the sum of the five headers, and explain why the two totals are equal.
2. List the `PASS`, `FAIL`, and `NOT_EVALUATED` keys for the `order_total` rule.
3. Compute the failure rate on **comparable** groups and coverage over the six observed keys.
4. If we add a rule "every order must have both detail and header," how many orders **have at least one defect**?
5. Why can `SUM(ABS(header_total − detail_total))` only be computed on pairs with sufficient data, while missing `O04/O06` require separate metrics?

### Exercise 2 — Wrong Grain and Duplicates

Order `O10` has three line items with net values `100`, `80`, and `20`; header `declared_total = 200`.

1. What happens if you JOIN header directly with the three lines and run `SUM(h.declared_total)`?
2. If one `line_id` is ingested twice due to a retry, will `SUM` from details still equal 200? Which key detects the duplicate?
3. If the header table has two rows for the same `(batch_id, source_system, order_id)` both showing 200, should you take `MAX` or `DISTINCT` and mark PASS? Explain.
4. If all three line items and the header reside in a multi-version CDC table, what fields and processing order must the snapshot-freezing rule provide?

### Exercise 3 — Missing Data and SLA

A batch manifest expects **100 orders**. At reconciliation time, only **90 orders** have both detail and header, of which 85 match amounts and 5 differ. Another 6 orders have detail only, 2 have header only; and **2 orders** appear on neither side.

1. Compute the failure rate among the 90 eligible orders, coverage out of 100 expected orders, and count of unevaluated orders.
2. Why can `FULL OUTER JOIN` not find the 2 orders absent from both sides?
3. Propose how to construct `expected_order_keys` and separate metrics for missing-header/missing-detail; how should orders outside the manifest be handled?
4. If the detail source arrives late within SLA, when should you return `NOT_EVALUATED` versus alerting or blocking publish?

### Exercise 4 — Writing SQL/Java

1. Write PostgreSQL following the sequence: key check → detail grouping → header uniqueness check → `FULL OUTER JOIN` → reason classification → metric calculation.
2. Add a **single-currency** constraint at line and header level to Java `DetailSummaryReconciler`; write a test ensuring `100 USD` cannot reconcile with `100 VND`.
3. Test `NULL` values in `quantity` or `unit_price` in SQL; explain why `SUM` can return a sum of remaining lines and when `NOT_EVALUATED` must be returned.
4. Test tolerance `0.01` with differences of exact `0.01` and `0.02`; explain the role of rounding rules.
5. Create a `reproduce` case and a `re-evaluate` case after changing the fee formula, noting what metadata must be recorded for comparison.

### Answers and Verification Hints

**Exercise 1:** detail sum `550`, header sum `550`. `PASS = {O01,O02,O05}`, `FAIL = {O03}`, `NOT_EVALUATED = {O04,O06}`. Failure rate among evaluated: `1/4 = 25%`; coverage over six observed keys: `4/6 ≈ 66.67%`. If the rule set also treats a missing side as a presence failure, three orders `O03/O04/O06` have issues, i.e., `3/6 = 50%`. However, missing counterparts must not be converted into a `TOTAL_MISMATCH` with a verified monetary gap.

**Exercise 2:** Direct JOIN of details with headers produces three rows carrying `declared_total=200`, so `SUM(h.declared_total)=600`, wrong compared to 200. Aggregate details first; check duplicates on `(batch_id, source_system, order_id, line_id)` after selecting the right snapshot; two headers at the same grain are a uniqueness defect, never hide them with `MAX`. For CDC, require event version/order, effective time, tombstone status, and a deterministic tie-break rule.

**Exercise 3:** Eligible total `90`, with `85 PASS`, `5 FAIL`, so failure rate `5/90 ≈ 5.56%`. Coverage `90/100 = 90%`; **10 unevaluated orders** comprising 6 missing headers, 2 missing details, and 2 absent from both. If the two sides differ in period/cutoff, do not attribute monetary errors before the grace window expires, yet still monitor freshness and SLA escalations.

**Exercise 4:** With tolerance `0.01` and comparison `ABS(delta) <= 0.01`, a difference of **exact 0.01** is `PASS`; **0.02** is `FAIL`. If values lack aligned scale/rounding, normalize per contract before applying thresholds; never "fix" data by choosing a tolerance large enough to mask defects.

## 12. Checklist for Implementing Detail–Summary Reconciliation

1. **Right grain:** identify keys for each detail line, order, daily aggregate, and expected population.
2. **Right scope:** align batch, cutoff, statuses, sources, products, currency, time range, and rule version.
3. **Right formula:** clarify quantity, unit price, discount, taxes/fees, refunds, and rounding level; use `numeric/BigDecimal`.
4. **Trustworthy inputs:** check `NULL`, value domains, duplicates, statuses, and completeness before `SUM`.
5. **Non-multiplying JOIN:** aggregate details first, verify unique headers, use `FULL OUTER JOIN` to detect orphans.
6. **Detect total absence:** compare against manifest/expected keys, check batch presence and completeness.
7. **Four explicit statuses:** `PASS`, `FAIL`, `NOT_APPLICABLE`, and `NOT_EVALUATED`; never treat unevaluated results as passing.
8. **Proper metric denominators:** pass/failure rates within comparable set, coverage over expected set, absolute discrepancy, two-sided missingness, and impacted counts.
9. **Monitorable:** track trends by source/region/product/period; alert on watermarks, late data, duplicates, and formula bugs.
10. **Controlled remediation:** preserve raw and lineage, reason codes, owners, quality gates, quarantine, idempotent replay, and rule version history.

**Key Takeaways:** Consistency between detail records and aggregated data does not mean "two final totals are equal." The system must prove that **each entity at the right grain, key, scope, and point in time** is aggregated under the same formula, while clearly identifying missing, duplicate, or insufficiently evidenced entities. Only by storing both group-level discrepancies and coverage can DATA_QUALITY uncover defects masked by offsetting sums, handle faulty records, and maintain reliable SQL/Java pipelines.
