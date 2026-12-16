# Classifying Rules by Field, Record, Dataset, and Relationship

## Lesson objectives

In the **Quality Rules** chapter of the **DATA_QUALITY** module, we evaluate data across six dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. No single check can replace a full quality control system: a value can have a valid format yet violate business logic, individually valid records can be duplicated across a set, and validated data can still disagree with a payment ledger.

This lesson classifies rules by **the scope of data that must be observed**:

1. **Field (column)** – checks a single value within the context of one column.
2. **Record (row)** – checks relationships among fields within the same record.
3. **Dataset (table/batch)** – checks across multiple records in a batch or the entire dataset.
4. **Relationship (cross-dataset)** – checks correctness across tables, entities, or systems.

After this lesson, learners can choose the right check scope, describe rules with versioned metadata, write SQL and Java checks, measure violation rates, detect anomalies, define handling severities, and place quality gates in pipelines.

## 1. Four complementary rule scopes

### 1.1. What is rule scope?

**Rule scope** answers the question: *To determine whether a violation occurred, how much data must be read and from where?* This classification is **orthogonal** to the six quality dimensions. A single dimension can be measured at multiple scopes.

| Scope | Data observed | Example rule | Commonly related dimensions |
| --- | --- | --- | --- |
| **Field** | One value and column metadata | `amount_vnd IS NOT NULL`, `currency IN ('VND', 'USD')` | Completeness, validity |
| **Record** | Multiple fields on a single row | `status = 'PAID'` must have `paid_at`; refund date cannot precede payment date | Validity, consistency, timeliness |
| **Dataset** | Multiple rows, keys, partitions, batches | No two current orders share `order_id`; all source-published events received | Uniqueness, completeness, timeliness |
| **Relationship** | Two tables/entities/systems or pipeline layers | `customer_id` exists in customer catalog; order amount matches payment ledger | Consistency, accuracy, completeness |

Do not rigidly map “one scope = one dimension.” For instance, **completeness** can be a `NULL` cell (field), a payment order missing mandatory details (record), a day with no data (dataset), or source order keys lost during warehouse ingestion (relationship/pipeline reconciliation).

~~~mermaid
flowchart TB
    R["Quality contract: business rules + SLA + authoritative source"]
    R --> F["Field: single value"]
    R --> B["Record: cross-field relationships"]
    R --> D["Dataset: keys, counts, distributions, time"]
    R --> X["Relationship: FKs, cross-system reconciliation"]
    F --> Q["Violation report by rule code"]
    B --> Q
    D --> Q
    X --> Q
    Q --> G{"Quality gate"}
    G -->|PASS / WARN| P["Dataset eligible for use"]
    G -->|BLOCK| Z["Quarantine / investigate / fix / replay"]
~~~

**Lower-scope rules do not guarantee higher-scope quality.** For example, every `order_id` is non-empty, yet two rows share the same `order_id`—that is a uniqueness failure at the dataset scope. Every `customer_id` matches the expected format, yet some IDs do not exist in the customer system—that is a relationship-scope failure.

### 1.2. Grain and scope must be clear before designing rules

A table may store **one current order**, **one order version**, or **each state-change event**. Uniqueness rules change accordingly:

- Current-state order table: at most one row per `order_id`.
- History table: the key may be `(order_id, version)`.
- Event stream/CDC: each `event_id` is unique; the same `order_id` can legitimately appear multiple times over time.

Similarly, a rule stating “events arrive within 30 minutes” must specify measuring **`ingested_at - event_at`**; a rule stating “table is fresh within 10 minutes” measures **`as_of - latest_update_time`**. Do not label both simply as `freshness`.

A rule must also state its **applicability scope**: dataset, environment, source, date partition, business status, customer segment, or cutoff time. When a source has just changed its contract, historical data from the old schema cannot be used as a baseline without adjustment.

## 2. Field scope: checking single-column domains

A field-level rule typically validates **one value** against a published definition:

| Type | Example | Notes |
| --- | --- | --- |
| Mandatory | `order_id` cannot be `NULL` or whitespace only | Define whether placeholders like `'N/A'` count as empty. |
| Type and format | Date code parses as a valid calendar date; currency code has standard format | Matching a regex does not prove a code exists in reality. |
| Value domain | `currency` belongs to supported currencies | Domain must be governed and versioned. |
| Value range | `amount_vnd > 0` for payment-collection orders | Refunds may legitimately be negative if categorized as a separate transaction type. |
| String rule | No extra whitespace in normalized identifiers | Do not silently mutate raw data without an explicit policy. |

For example, for collection orders, define `AMOUNT_POSITIVE`:

\[
\text{pass}(r)=
\begin{cases}
1 & \text{if } r.\text{amount\_vnd} \neq NULL \text{ and }r.\text{amount\_vnd}>0\\
0 & \text{otherwise}
\end{cases}
\]

In SQL, comparisons with `NULL` evaluate to **UNKNOWN**; `WHERE amount_vnd > 0` does not count `NULL` values as failures. If a column is mandatory, explicitly write `amount_vnd IS NULL OR amount_vnd <= 0` for the violation set. You cannot replace this with `COALESCE(amount_vnd, 0)` in every domain: “missing” and “negative/zero” error codes may require different remediation.

Common metric:

\[
\text{field\_invalid\_pct}=100\times\frac{\text{rows with cell violating rule}}{\text{rows eligible for the rule}}.
\]

The denominator must be explicit: **all checked rows** or **only populated rows**. If `status='NEW'` is allowed to lack `customer_id`, then a “customer mandatory” check must filter to the proper status or move to the record scope.

## 3. Record scope: checking semantics across fields

Record-level rules inspect **multiple attributes of one row** or status-dependent conditions. For example:

- If `status='PAID'`, `paid_at` is mandatory; for `status='CANCELLED'` in an order model that **has never been paid**, `paid_at` must be empty. Systems supporting post-payment cancellation need a different definition.
- `delivery_at >= created_at` when both timestamps exist, under an explicit time zone rule.
- When `currency='VND'`, `amount_vnd` is stored in VND and must not be misinterpreted as USD.
- `discount_amount <= subtotal_amount` for regular priced orders; if promotional discounts exceed item price, business approval is needed before adjusting the rule.

One formal representation:

\[
\text{status}=\text{PAID}
\Rightarrow \text{paid\_at IS NOT NULL}.
\]

In SQL, write rules as the **negation of the valid condition** or list violation conditions directly while ensuring explicit `NULL` handling. Record rules should have distinct **error codes** to separate them from single-field failures. One row can violate multiple rules; this helps diagnosis, though violation counts must never be summed as error-row counts.

## 4. Dataset scope: rules over sets, keys, and partitions

Checks requiring a view across multiple rows belong at the **dataset** scope:

| Category | Example | Measurement considerations |
| --- | --- | --- |
| Uniqueness | `order_id` does not repeat in the current-orders table | Check at the right grain; CDC may allow multiple versions. |
| Set completeness | Ingested event count matches source manifest at cutoff | `0 NULL` does not prove all rows or partitions arrived. |
| Distribution | Channel shares `WEB/APP/STORE` do not shift abnormally vs. baseline | Anomalies are **investigation signals**, not automatic errors. |
| Volume bounds | No batch receives under 70% of expected volume after window close | Low traffic or holidays may be valid. |
| Temporal integrity | Yesterday's partition is present before SLA deadline | Requires an **expected** partitions table, not just existing groups. |
| Business aggregates | Total valid amount within declared bounds | Matching totals do not guarantee identical key sets. |

When duplicate keys exist, distinguish:

- **Duplicate key groups:** how many `order_id` values have `COUNT(*) > 1`.
- **Rows in duplicate groups:** all rows carrying a duplicated key, including the “first” copy.
- **Duplicate excess rows:** sum of `COUNT(*) - 1` across duplicate groups assuming only one row is allowed.

A dataset with three rows sharing the same ID produces **1 duplicate group**, **3 rows in duplicate groups**, and **2 excess rows**. These numbers carry different meanings in alerting and impact assessment.

## 5. Relationship scope: cross-data references and reconciliation

Relationship scope checks information against **another table or system**:

- **Referential integrity:** an order's `customer_id` must exist in `customers` at the appropriate business snapshot.
- **State consistency:** a paid order must not lack a corresponding payment transaction once the sync window closes.
- **Accuracy reconciliation:** `amount_vnd` on the order equals the verified value from the payment ledger for the same transaction key, currency, cutoff period, and status.
- **Pipeline conservation:** source keys or event counts in one layer are fully preserved in the next layer per transformation design.
- **Multi-table relationship:** sum of invoice line details matches invoice header total after agreed discounts, taxes, and rounding.

Temporary absence due to **sync latency** is not necessarily wrong; rules require grace windows, watermarks, and finalization criteria. Reconciling with `INNER JOIN` hides keys existing on only one side: to measure coverage, add `LEFT JOIN`, `FULL OUTER JOIN`, or anti-joins.

**Accuracy cannot be inferred from validity.** An amount of 50,000 VND is a valid positive number yet still wrong if the verified ledger shows 55,000 VND. The reconciliation source must be an authoritative source confirmed by the business.

## 6. PostgreSQL practice: sample data and all four check scopes

The SQL snippets below use **PostgreSQL**, run sequentially within **one session**. This is synthetic learning data: each row in `raw_orders` is **one ingested source event**; within a batch, each `order_id` may appear only once. UTC illustrates event dates. In production systems, if business dates follow Vietnam time, standardize on `Asia/Ho_Chi_Minh` across sources, partitions, manifests, and dashboards.

### 6.1. Initialize data

~~~sql
CREATE TEMP TABLE raw_orders (
    ingest_row_id bigint PRIMARY KEY,
    batch_id      text NOT NULL,
    order_id      text,
    customer_id   text,
    status        text,
    amount_vnd    numeric(14, 2),
    currency      text,
    event_at      timestamptz,
    ingested_at   timestamptz,
    paid_at       timestamptz
);

INSERT INTO raw_orders
    (ingest_row_id, batch_id, order_id, customer_id, status,
     amount_vnd, currency, event_at, ingested_at, paid_at)
VALUES
    (1, 'b001', 'E001', 'C01', 'PAID', 120000, 'VND',
     '2026-12-09 08:00+00', '2026-12-09 08:02+00', '2026-12-09 08:01+00'),
    (2, 'b001', 'E002', 'C02', 'PAID',  80000, 'VND',
     '2026-12-09 08:10+00', '2026-12-09 08:13+00', '2026-12-09 08:11+00'),
    (3, 'b001', 'E003',  NULL, 'PAID',  45000, 'VND',
     '2026-12-09 08:20+00', '2026-12-09 08:25+00', '2026-12-09 08:21+00'),
    (4, 'b001', 'E004', 'C99', 'PAID',  90000, 'VND',
     '2026-12-09 08:30+00', '2026-12-09 08:32+00', '2026-12-09 08:31+00'),
    (5, 'b001', 'E005', 'C03', 'PAID',   -200, 'VND',
     '2026-12-09 08:40+00', '2026-12-09 08:42+00', '2026-12-09 08:41+00'),
    (6, 'b001', 'E005', 'C03', 'PAID',   -200, 'VND',
     '2026-12-09 08:40+00', '2026-12-09 08:43+00', '2026-12-09 08:41+00'),
    (7, 'b001', 'E006', 'C04', 'CANCELLED', 25000, 'VND',
     '2026-12-09 08:50+00', '2026-12-09 08:52+00', '2026-12-09 08:51+00'),
    (8, 'b001', 'E007', 'C05', 'PAID',  70000, 'VND',
     '2026-12-09 09:00+00', '2026-12-09 10:10+00', '2026-12-09 09:01+00'),
    (9, 'b001', 'E008', 'C01', 'PAID',  50000, 'VND',
     '2026-12-09 09:10+00', '2026-12-09 09:13+00', '2026-12-09 09:12+00'),
    (10,'b001', 'E009', 'C02', 'PAID',  60000, 'VND',
     '2026-12-09 09:20+00', '2026-12-09 09:22+00', '2026-12-09 09:21+00');

CREATE TEMP TABLE customers (
    customer_id text PRIMARY KEY
);

INSERT INTO customers(customer_id)
VALUES ('C01'), ('C02'), ('C03'), ('C04'), ('C05');

CREATE TEMP TABLE payment_ledger (
    order_id text PRIMARY KEY,
    verified_amount_vnd numeric(14, 2) NOT NULL
);

INSERT INTO payment_ledger(order_id, verified_amount_vnd)
VALUES
    ('E001', 120000),
    ('E002',  80000),
    ('E007',  70000),
    ('E008',  55000),
    ('E009',  60000);
~~~

The sample dataset has **10 rows**. Intentional defects: E003 lacks a customer; E004 references non-existent customer C99; E005 repeats twice with a negative amount; E006 is CANCELLED yet has `paid_at`, violating the **illustrative policy**; E007 arrives 70 minutes late; E008 differs from the payment ledger by 5,000 VND. Several rows contain multiple defects simultaneously.

### 6.2. Normalize keys and count frequencies before checking

~~~sql
CREATE TEMP VIEW normalized_orders AS
SELECT
    r.*,
    NULLIF(UPPER(BTRIM(order_id)), '') AS order_key,
    NULLIF(UPPER(BTRIM(customer_id)), '') AS customer_key,
    (event_at AT TIME ZONE 'UTC')::date AS event_date,
    COUNT(*) OVER (
        PARTITION BY batch_id, NULLIF(UPPER(BTRIM(order_id)), '')
    ) AS copies_in_batch
FROM raw_orders AS r;
~~~

In this example, `UPPER(BTRIM(...))` represents a case-insensitive key policy that ignores leading/trailing spaces. In real systems, do not apply this policy arbitrarily if identifiers are case-sensitive. For empty keys, `NULL` rows would share the same window partition; therefore we apply the duplicate rule only when `order_key IS NOT NULL`.

### 6.3. Build a violations table with rule code, scope, and severity

~~~sql
CREATE TEMP VIEW rule_violations AS
-- FIELD: mandatory columns and value domains
SELECT ingest_row_id, batch_id,
       'FIELD'::text AS scope, 'CUSTOMER_REQUIRED'::text AS rule_code,
       'BLOCK'::text AS severity
FROM normalized_orders
WHERE customer_key IS NULL

UNION ALL
SELECT ingest_row_id, batch_id, 'FIELD', 'AMOUNT_POSITIVE', 'BLOCK'
FROM normalized_orders
WHERE amount_vnd IS NULL OR amount_vnd <= 0

UNION ALL
SELECT ingest_row_id, batch_id, 'FIELD', 'ORDER_ID_REQUIRED', 'BLOCK'
FROM normalized_orders
WHERE order_key IS NULL

UNION ALL
SELECT ingest_row_id, batch_id, 'FIELD', 'STATUS_ALLOWED', 'BLOCK'
FROM normalized_orders
WHERE (status IN ('NEW', 'PAID', 'CANCELLED')) IS NOT TRUE

UNION ALL
SELECT ingest_row_id, batch_id, 'FIELD', 'CURRENCY_VND', 'BLOCK'
FROM normalized_orders
WHERE currency IS DISTINCT FROM 'VND'

-- RECORD: relationships among fields within the same record.
-- Illustrative model allowing CANCELLED only prior to payment.
UNION ALL
SELECT ingest_row_id, batch_id, 'RECORD', 'CANCELLED_WITH_PAID_AT', 'BLOCK'
FROM normalized_orders
WHERE status = 'CANCELLED' AND paid_at IS NOT NULL

UNION ALL
SELECT ingest_row_id, batch_id, 'RECORD', 'PAID_WITHOUT_PAID_AT', 'BLOCK'
FROM normalized_orders
WHERE status = 'PAID' AND paid_at IS NULL

UNION ALL
SELECT ingest_row_id, batch_id, 'RECORD', 'LATE_ARRIVAL', 'WARN'
FROM normalized_orders
WHERE event_at IS NOT NULL AND ingested_at IS NOT NULL
  AND ingested_at - event_at > INTERVAL '30 minutes'

-- DATASET: duplicate keys cannot be detected by inspecting a single row.
UNION ALL
SELECT ingest_row_id, batch_id, 'DATASET', 'DUPLICATE_ORDER_ID', 'BLOCK'
FROM normalized_orders
WHERE order_key IS NOT NULL AND copies_in_batch > 1

-- RELATIONSHIP: customer_id exists but has no referenced record.
UNION ALL
SELECT o.ingest_row_id, o.batch_id,
       'RELATIONSHIP', 'ORPHAN_CUSTOMER', 'BLOCK'
FROM normalized_orders AS o
WHERE o.customer_key IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM customers AS c
      WHERE c.customer_id = o.customer_key
  );
~~~

Here `CUSTOMER_REQUIRED` applies to all rows in the example. A system allowing guest checkout or `NEW` carts may require a status-dependent condition, shifting the rule to RECORD scope. Rule codes and scopes should not be treated as immutable when business meaning changes.

`rule_violations` stores **one row per violation occurrence**. Record E005 (rows 5 and 6) triggers both `AMOUNT_POSITIVE` and `DUPLICATE_ORDER_ID`; each row appears twice. Counting only violation occurrences easily leads to wrong conclusions about how many records need handling.

### 6.4. Counting violations and affected rows accurately

~~~sql
SELECT scope, rule_code, severity, COUNT(*) AS violations
FROM rule_violations
GROUP BY scope, rule_code, severity
ORDER BY scope, rule_code;

WITH summary AS (
    SELECT
        (SELECT COUNT(*) FROM raw_orders) AS checked_rows,
        (SELECT COUNT(*) FROM rule_violations) AS violation_occurrences,
        (SELECT COUNT(DISTINCT ingest_row_id) FROM rule_violations)
            AS affected_rows,
        (SELECT COUNT(DISTINCT ingest_row_id)
         FROM rule_violations
         WHERE severity = 'BLOCK') AS blocked_rows
)
SELECT
    *,
    ROUND(100.0 * affected_rows / NULLIF(checked_rows, 0), 2)
        AS affected_pct,
    ROUND(100.0 * blocked_rows / NULLIF(checked_rows, 0), 2)
        AS blocked_pct
FROM summary;
~~~

**Reference results for the rules in the view:**

| Rule code | Scope | Severity | Violations |
| --- | --- | --- | ---: |
| `CUSTOMER_REQUIRED` | FIELD | BLOCK | 1 |
| `AMOUNT_POSITIVE` | FIELD | BLOCK | 2 |
| `CANCELLED_WITH_PAID_AT` | RECORD | BLOCK | 1 |
| `LATE_ARRIVAL` | RECORD | WARN | 1 |
| `DUPLICATE_ORDER_ID` | DATASET | BLOCK | 2 |
| `ORPHAN_CUSTOMER` | RELATIONSHIP | BLOCK | 1 |
| **Total** | | | **8** |

Three rules (`ORDER_ID_REQUIRED`, `STATUS_ALLOWED`, `CURRENCY_VND`) produce zero violations in the sample; `PAID_WITHOUT_PAID_AT` is also 0. Across **10 total rows**, we have **8 violation occurrences across 6 distinct rows (60%)**. Among them, **5 rows have at least one BLOCK rule (50%)**: 3, 4, 5, 6, 7; **1 row has only WARN**: row 8. Total violation occurrences **are not** an 80% defective-row rate.

`DUPLICATE_ORDER_ID` flags both **2 rows** carrying E005; the **excess row count**, assuming one order appears once, is **1**, computed as:

~~~sql
SELECT
    COUNT(*) FILTER (WHERE order_key IS NOT NULL)
      - COUNT(DISTINCT order_key) AS duplicate_excess_rows,
    COUNT(*) FILTER (
        WHERE order_key IS NOT NULL AND copies_in_batch > 1
    ) AS rows_in_duplicate_groups
FROM normalized_orders;
~~~

These numbers are meaningful only when `order_id` is unique in the inspected scope. If uniqueness is defined by `(source_system, order_id, version)`, adjust `PARTITION BY` and counting scope accordingly.

## 7. Dataset-scope measurement with manifests and expected partitions

Counting `NULL` or checking duplicates on **already received data** will miss an entire lost partition. Suppose the source manifest declares **3 events on Dec 08** and **11 events on Dec 09**, while ingestion received only 10 rows on Dec 09. All days are finalized, and source and target share the same time zone and **event grain**.

~~~sql
CREATE TEMP TABLE source_manifest (
    event_date date PRIMARY KEY,
    expected_events bigint NOT NULL CHECK (expected_events >= 0)
);

INSERT INTO source_manifest VALUES
    ('2026-12-08', 3),
    ('2026-12-09', 11);

WITH observed AS (
    SELECT event_date, COUNT(*) AS received_events
    FROM normalized_orders
    WHERE event_date IS NOT NULL
    GROUP BY event_date
)
SELECT
    m.event_date,
    m.expected_events,
    COALESCE(o.received_events, 0) AS received_events,
    COALESCE(o.received_events, 0) - m.expected_events AS delta_events,
    ROUND(
        100.0 * COALESCE(o.received_events, 0)
              / NULLIF(m.expected_events, 0), 2
    ) AS received_coverage_pct,
    CASE
        WHEN o.event_date IS NULL AND m.expected_events > 0
            THEN 'MISSING_PARTITION'
        WHEN COALESCE(o.received_events, 0) <> m.expected_events
            THEN 'VOLUME_MISMATCH'
        ELSE 'VOLUME_MATCH'
    END AS dataset_rule_status
FROM source_manifest m
LEFT JOIN observed o USING (event_date)
ORDER BY m.event_date;
~~~

Output:

| UTC Date | Expected | Received | Delta | Status |
| --- | ---: | ---: | ---: | --- |
| 2026-12-08 | 3 | 0 | -3 | `MISSING_PARTITION` |
| 2026-12-09 | 11 | 10 | -1 | `VOLUME_MISMATCH` |

Overall manifest event coverage is `10/14 × 100 ≈ 71.43%`; this is a complementary metric, **distinct from** `affected_pct` above. An erroneous row is still a *received* row, so the two metrics cannot be directly added or subtracted to infer post-check completeness.

Dataset-level failures such as `MISSING_PARTITION` may have **no `ingest_row_id` to flag**. The violation-management system must support `entity_type=PARTITION`, `entity_key=2026-12-08`, `rule_code`, and snapshot/manifest references. If violations can only attach to rows, empty partitions vanish from reports.

If a source legitimately reports 0 events on a day, received-to-expected ratio is **undefined**, while a volume-match rule can PASS if target is also 0 and the manifest confirms finalization. Distinguish **a finalized source with zero events** from **a disconnected pipeline receiving zero events**.

Beyond manifest dates, check for **dates having data not present in the manifest** via a `LEFT JOIN` from observed to manifest. This can indicate wrong partitioning, late arrivals, or an incomplete manifest needing investigation.

## 8. Relationship reconciliation to measure accuracy

Rows without BLOCK violations in Section 6 are **1, 2, 8, 9, 10**. All five have `status = 'PAID'` and are eligible for reconciliation against `payment_ledger` in this example. Use `LEFT JOIN` to avoid dropping keys missing from the payment source; check against the same business snapshot.

~~~sql
CREATE TEMP VIEW reconciliation_results AS
SELECT
    o.ingest_row_id,
    o.order_key,
    o.amount_vnd,
    p.verified_amount_vnd,
    CASE
        WHEN p.order_id IS NULL THEN 'UNMATCHED'
        WHEN o.amount_vnd = p.verified_amount_vnd THEN 'MATCH'
        ELSE 'MISMATCH'
    END AS reconcile_status
FROM normalized_orders o
LEFT JOIN payment_ledger p
    ON p.order_id = o.order_key
WHERE o.status = 'PAID'
  AND NOT EXISTS (
      SELECT 1
      FROM rule_violations v
      WHERE v.ingest_row_id = o.ingest_row_id
        AND v.severity = 'BLOCK'
  );

SELECT
    reconcile_status,
    COUNT(*) AS row_count
FROM reconciliation_results
GROUP BY reconcile_status
ORDER BY reconcile_status;
~~~

Result: **4 MATCH, 1 MISMATCH, 0 UNMATCHED**; row E008 records 50,000 VND in the order and 55,000 VND in the ledger. Despite being a valid positive number, the data is **inaccurate** relative to the assumed authoritative source. The match rate **over reconcilable records** is `4/5 = 80%`.

To measure reconciliation thoroughly, also compute:

- `reconciliation_coverage_pct = matched_keys / eligible_rows`, where *matched_keys* includes `MATCH` and `MISMATCH` rows.
- `accuracy_match_pct = exact_value_matches / matched_keys`, measured only on rows with a reference value to compare.
- `unmatched_count` for missing keys from **order source → ledger**, and check the reverse direction if business requires every ledger transaction to appear.

When partial payments, refunds, or multiple payments per order exist, you cannot `JOIN` one order ID to one ledger row as in this example; align **grain and aggregation** before comparing amounts. Do not flag temporary discrepancies as accuracy failures before the sync deadline passes.

## 9. Implementing rules in Java with matching codes and scopes

SQL excels at bulk profiling, uniqueness checks, and multi-table joins; Java is convenient for immediate checks at ingestion or in services. Rules in Java and SQL should share **the same `rule_code`, version, and policy** for consistent results.

The Java 17+ example below uses only the standard library. A row-checking loop handles **FIELD**, **RECORD**, and **RELATIONSHIP**; batch logic handles **DATASET**. The relationship rule is illustrated with a `Set` of customers loaded from an appropriate snapshot. In production, manage the freshness and version of this snapshot.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public class RuleScopes {
    enum Scope { FIELD, RECORD, DATASET, RELATIONSHIP }
    enum Severity { BLOCK, WARN }

    record Order(
        long rowId, String orderId, String customerId,
        String status, BigDecimal amountVnd,
        Instant eventAt, Instant ingestedAt, Instant paidAt
    ) {}

    record Violation(long rowId, Scope scope, String code,
                     Severity severity) {}

    static String key(String value) {
        if (value == null || value.isBlank()) return null;
        return value.strip().toUpperCase(Locale.ROOT);
    }

    static List<Violation> checkRows(
            List<Order> rows, Set<String> knownCustomers) {
        List<Violation> issues = new ArrayList<>();
        Map<String, Integer> frequencies = new HashMap<>();

        for (Order order : rows) {
            String orderKey = key(order.orderId());
            if (orderKey != null) {
                frequencies.merge(orderKey, 1, Integer::sum);
            }
        }

        for (Order order : rows) {
            String orderKey = key(order.orderId());
            String customerKey = key(order.customerId());

            if (orderKey == null) {
                issues.add(new Violation(order.rowId(),
                    Scope.FIELD, "ORDER_ID_REQUIRED", Severity.BLOCK));
            }
            if (customerKey == null) {
                issues.add(new Violation(order.rowId(),
                    Scope.FIELD, "CUSTOMER_REQUIRED", Severity.BLOCK));
            } else if (!knownCustomers.contains(customerKey)) {
                issues.add(new Violation(order.rowId(),
                    Scope.RELATIONSHIP, "ORPHAN_CUSTOMER", Severity.BLOCK));
            }
            if (order.amountVnd() == null ||
                    order.amountVnd().compareTo(BigDecimal.ZERO) <= 0) {
                issues.add(new Violation(order.rowId(),
                    Scope.FIELD, "AMOUNT_POSITIVE", Severity.BLOCK));
            }
            if ("CANCELLED".equals(order.status()) &&
                    order.paidAt() != null) {
                issues.add(new Violation(order.rowId(),
                    Scope.RECORD, "CANCELLED_WITH_PAID_AT", Severity.BLOCK));
            }
            if ("PAID".equals(order.status()) && order.paidAt() == null) {
                issues.add(new Violation(order.rowId(),
                    Scope.RECORD, "PAID_WITHOUT_PAID_AT", Severity.BLOCK));
            }
            if (order.eventAt() != null && order.ingestedAt() != null &&
                Duration.between(order.eventAt(), order.ingestedAt())
                    .compareTo(Duration.ofMinutes(30)) > 0) {
                issues.add(new Violation(order.rowId(),
                    Scope.RECORD, "LATE_ARRIVAL", Severity.WARN));
            }
            if (orderKey != null && frequencies.get(orderKey) > 1) {
                issues.add(new Violation(order.rowId(),
                    Scope.DATASET, "DUPLICATE_ORDER_ID", Severity.BLOCK));
            }
        }
        return List.copyOf(issues);
    }

    public static void main(String[] args) {
        Instant t = Instant.parse("2026-12-09T08:40:00Z");
        List<Order> rows = List.of(
            new Order(5, "E005", "C03", "PAID",
                new BigDecimal("-200"), t,
                t.plus(Duration.ofMinutes(2)), t.plusSeconds(60)),
            new Order(6, "E005", "C03", "PAID",
                new BigDecimal("-200"), t,
                t.plus(Duration.ofMinutes(3)), t.plusSeconds(60))
        );
        List<Violation> issues = checkRows(rows, Set.of("C03"));
        System.out.println(issues);
    }
}
~~~

Running the Java example produces **4 violation occurrences**: rows 5 and 6 each have `AMOUNT_POSITIVE` and `DUPLICATE_ORDER_ID`. That is **4 occurrences** across **2 rows**. The Java code illustrates check scopes and **does not cover all SQL rules** (such as currency check, status domain, manifest, or ledger reconciliation); in production, rule sets must be unified and cross-execution parity verified.

Checking uniqueness with a `Map` requires seeing **the entire set**; duplicates cannot be concluded from a single incoming event without state or a lookup. For streaming, key state, watermarks, and state retention must be maintained; retries or CDC change duplicate-detection policy.

## 10. Defining rules with governable metadata

Do not store only SQL/Java expressions and lose their business rationale. Each rule should have a **contract**:

| Attribute | Example | Why needed |
| --- | --- | --- |
| `rule_id` and `version` | `orders.amount_positive@v1` | Know the exact logic used on every run. |
| `scope` and `dimension` | `FIELD`, `VALIDITY` | Separate applicability scope from quality dimension. |
| `dataset` / `grain` | `raw_orders`, ingested row | Identify counting unit and keys. |
| `predicate` and `eligibility` | `amount_vnd > 0` for collection orders | Avoid misapplying rules to targets like refunds. |
| `severity` | `BLOCK` | Know the consequence of failure. |
| `owner` | Order Data Owner | Someone accountable for verifying/fixing incidents. |
| `threshold` and `window` | 0 hard errors / finalized partition | Avoid false alerts on incomplete partitions. |
| `evidence` | `run_id`, `ingest_row_id`, manifest, ledger snapshot | Sufficient context to investigate and replay. |
| `remediation` | Quarantine → fix source → replay → reconcile | Metrics must lead to action. |

Some checks do not return a row list, such as missing partitions or distribution drift. Store `entity_type` and `entity_key` by scope: **FIELD** has column and row ID, **RECORD** has row ID, **DATASET** has partition/batch, and **RELATIONSHIP** has reference key sets and reconciliation snapshots.

Violation tables need at least `rule_id`, `rule_version`, `scope`, `severity`, `dataset`, `entity_type`, `entity_key`, `batch_id`, `detected_at`, and evidence info. Never place sensitive payloads broadly in metric labels or logs; keep details in an access-controlled quarantine store.

## 11. Severity levels, thresholds, and quality gates

A practical control structure:

| Classification | Sample condition | Action |
| --- | --- | --- |
| **BLOCK – core/identity defect** | Missing `order_id`, invalid amount on paid order, duplicate current order | Quarantine row; block invalid data from entering curated layer. |
| **BLOCK – missing set or reconciliation failure** | Manifest missing finalized partition, missing source keys, ledger amount mismatch | Block publishing affected batch/dataset; investigate and re-reconcile. |
| **WARN – lateness risk** | Events arriving over 30 minutes late when business has a late-event policy | Alert on backlog, identify windows requiring recomputation. |
| **MONITOR – unverified anomaly** | Channel share shifts sharply vs. baseline | Check seasonality, sales calendar, campaigns; escalate if error evidence appears. |

Thresholds above are illustrative and must be approved by the **data owner** based on intended use. A missing-field rule may be BLOCK for financial data but only WARN for an optional descriptive column.

In a system with four rule scopes, the **quality gate** should enforce decisions at the right boundary:

- **Row-level gate:** BLOCK rows move to quarantine; valid rows continue if the pipeline supports partial publishing.
- **Batch/partition-level gate:** block the entire period if material failures, missing partitions, or reconciliation errors make aggregates untrustworthy.
- **System/source-level gate:** pause the pipeline when source schema changes incompatibly or authoritative reconciliation is lost.

**Do not publish 5 “clean” rows if the contract requires whole-batch integrity and there is evidence of a missing partition.** Allowing partial publishing must be an explicit business decision, logged and reflected in final dataset status.

### 11.1. Choosing metrics without conflating occurrences and records

| Metric | Formula | When useful |
| --- | --- | --- |
| `rule_occurrences` | `COUNT(*)` on violations table | See how often rules fire. |
| `affected_rows` | `COUNT(DISTINCT ingest_row_id)` | See how many records are impacted by at least one row-attached rule. |
| `hard_failed_rows` | Count of row IDs with `severity=BLOCK` | Decide whether hard rules pass. |
| `dataset_gap_events` | `expected_events - received_events` when short | Measure missing events vs. manifest at the same grain. |
| `relationship_unmatched_count` | Keys needing reconciliation that were not found | Track cross-system relationship coverage. |
| `accuracy_match_pct` | Value-matching rows / rows with reconciliation counterpart | Measure accuracy on matched rows; report coverage separately. |
| `late_pct` | Rows exceeding SLA / rows with both valid timestamps | Monitor timeliness. |

If a rate has a zero denominator, return `NULL`/`NO_DATA` and maintain a separate check when a dataset is expected to be non-empty. When aggregating across groups or days, **sum numerators and denominators before dividing**; never average percentages across differently sized groups.

## 12. Anomaly detection and rule monitoring across pipelines

A deterministic rule such as `amount_vnd > 0` yields a clear policy conclusion. Unusual shifts in amount distribution, a 3x jump in order volume, or a spike in p95 latency are **anomaly signals**. Escalate from alert to failure only after verifying against business events and authoritative sources.

Minimum monitoring workflow:

1. At run start, record `run_id`, source, partition, schema version, rule set, and expected timestamp.
2. After ingestion, run column profiling and field/record rules, aggregating failures by rule code.
3. Before publishing, run dataset checks (uniqueness, volume, manifest), relationship checks (FK, ledger), and window checks.
4. Generate a **PASS / WARN / BLOCK** report with denominators, violation occurrences, affected rows, evidence, and severities.
5. Alert the proper owner with rule code and partition key; avoid spamming identical alerts during retries.
6. On failure, isolate → quarantine → fix source or logic → idempotent replay → re-reconcile → allow publish per policy.
7. Retain history to track recurring defects and trends by `source_system`, `batch_id`, `rule_version`, date, and business segment.

Track both **target table freshness** and **per-event lag**. A stream receiving recent events can still carry a multi-hour backlog, and a pipeline succeeding 100% of runs can still drop an entire partition without manifest reconciliation.

## 13. Practice exercises

Using `raw_orders`, `customers`, `payment_ledger`, `source_manifest`, and the views created earlier:

1. **Classification:** assign the appropriate scope to six rules: positive amount; CANCELLED without `paid_at`; unique order key; Dec 08 event count matches manifest; customer exists; order amount matches ledger. Explain why the six quality dimensions are not the same as the four scopes.
2. **Run SQL:** create `rule_violations`; verify **8 violation occurrences, 6 affected rows, 5 BLOCK rows**. Count rows with only WARN and state the appropriate action.
3. **Distinguish uniqueness:** compare rows in duplicate groups vs. excess rows; instead of two E005 rows, insert three E005 receptions to observe the metrics.
4. **Missing-set checks:** run the manifest query to detect Dec 08 missing an entire partition and Dec 09 missing one event. Explain why `COUNT(customer_id IS NULL)` cannot catch these two incidents.
5. **Accuracy reconciliation:** explain why E008 passes the FIELD rule `AMOUNT_POSITIVE` yet fails the relationship check against the ledger. If the ledger has not yet synced, how should `UNMATCHED` be classified during that window?
6. **Conditional design:** update the policy so `NEW` may lack `customer_id` while `PAID` requires it. Identify the new rule scope and how to update the rate denominator.
7. **Grain change:** suppose the source switches to CDC storing multiple states per order. Propose the uniqueness key, late-event policy, and conditions for comparing the manifest against event counts.
8. **Monitoring and recovery:** define the quality gate for batch `b001`; describe remediation for E004, E005, E008, and missing source dates, along with metrics to recompute after replay.

### Reference answers

Using the exact rules and conditions from the example: E003 fails FIELD; E004 fails RELATIONSHIP; E005 (two rows) fails FIELD and DATASET; E006 fails RECORD; E007 receives only a timeliness WARN; E008 is flagged for **accuracy** only after ledger reconciliation. Pre-reconciliation violations total **8 occurrences across 6 rows**, with **5 BLOCK rows**, 2 rows in duplicate key groups, and 1 duplicate excess row. The manifest shows **Dec 08 received 0/3** and **Dec 09 received 10/11**, so two-partition coverage is **10/14 ≈ 71.43%**. Reconciling the five non-BLOCK PAID rows yields **4 MATCH / 5**, or 80% over comparable rows. This batch **does not qualify for as-is publishing** under the stated BLOCK policy.

## Key takeaways

**Field scope** checks individual values; **record scope** checks relationships between fields; **dataset scope** checks counts, keys, distributions, and partitions; **relationship scope** checks references and cross-system reconciliation. Reliable `DATA_QUALITY` control requires all four scopes, tying each rule to the six quality dimensions, scope, grain, version, denominator, and remediation action. When errors occur, distinguish **violation occurrences, affected rows, missing groups/partitions, and discrepancies against authoritative sources** so conclusions and publish decisions stay accurate.
