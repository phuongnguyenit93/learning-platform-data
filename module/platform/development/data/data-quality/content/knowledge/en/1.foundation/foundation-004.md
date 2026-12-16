# Quality Dimensions and the Relationships Between Them

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the six data quality dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.
2. Choose the right scope, rules, denominators, and reference sources to measure each dimension; avoid equating well-formatted data with trustworthy data.
3. Explain why improving one dimension can sometimes degrade another and choose handling strategies aligned with the intended use of data.
4. Write SQL queries for profiling, detecting erroneous records, and calculating quality metrics; implement selected rules at the application layer in Java.
5. Design quality controls at ingestion, transformation, and serving checkpoints of a pipeline.

## 1. What Is Data Quality?

**Data quality** is the degree to which data is fit to serve a specific purpose (*fitness for use*). A data table with valid column types can still cause wrong reports, misrouted deliveries, or delayed business decisions.

For example, a sales system receives an order with a valid ID, a positive amount, and status **PAID**. Even after passing format checks, the record can still have problems if:

- The customer ID is missing (**completeness**).
- The 300,000 VND amount in the order differs from the 350,000 VND actually paid (**accuracy**).
- The status is **PAID** but there is no payment timestamp (**consistency**).
- The same order appears twice in the current-state table (**uniqueness**).
- The event only appears in reports after 70 minutes when the SLA requires 15 minutes (**timeliness**).

Therefore, syntax, data type, or schema checks are necessary but insufficient. When designing quality rules, always identify **data consumers, supported decisions, observation scope, and acceptance thresholds**.

In the **DATA_QUALITY** module, the six dimensions below form the foundation for profiling, rule and metric design, anomaly detection, erroneous-record handling, pipeline monitoring, and SQL/Java controls.

## 2. The Six Core Quality Dimensions

| Quality Dimension | Question to Answer | Order Data Example | Commonly Used Metrics |
|---|---|---|---|
| **Completeness** | Are all values or records that **should exist** present? | Order missing customer ID; source emits 1,000 events but warehouse receives only 980. | Required-value presence rate; event receipt completeness rate. |
| **Validity** | Do values conform to defined types, domains, and business rules? | Negative amount in a regular sales order table; status outside allowed set. | Percentage of values/records passing rules. |
| **Accuracy** | Does data reflect reality or a trusted reference source? | Order amount is 300,000 VND while actual paid amount is 350,000 VND. | Authoritative source match rate; error rate on verified sample. |
| **Consistency** | Do values, tables, and systems satisfy related constraints together? | Status PAID without payment timestamp; detail balances mismatch summary totals. | Cross-field/cross-table/cross-system constraint satisfaction rate. |
| **Uniqueness** | Is a logical entity represented multiple times unexpectedly? | Two rows share the same order ID in a table storing only current state. | Unique key rate; duplicate key count / excess record count. |
| **Timeliness** | Is data available and updated early enough for intended use? | Order placed at 09:00 enters the data warehouse at 10:10. | Ingestion latency, data freshness, SLA compliance rate. |

### 2.1. Completeness: More Than Checking NULL

At least three completeness scopes should be distinguished:

- **Field-level completeness:** customer ID must have a value for confirmed orders.
- **Conditional completeness:** payment timestamp must be present when the order is in status PAID, but may be absent for PENDING orders.
- **Dataset-level completeness:** every expected event from the source in a time period must arrive at the destination; counting non-NULL columns alone will not detect completely lost events.

Formula for a mandatory field:

> Completeness rate = records with a value meeting requirements / total in-scope records × 100%.

If a field is optional, missing a value is not automatically an error. An empty string, whitespace, or placeholder code such as UNKNOWN may also need to be treated as missing depending on the data contract. To measure lost events, you must have **expected counts or identifier lists from the source**, rather than looking only at the target table.

### 2.2. Validity: Following Rules Does Not Mean Matching Reality

Validity rules have multiple layers:

- **Technical:** parseable as numeric, dates/times in supported format.
- **Domain:** status belongs to PENDING, PAID, SHIPPED, CANCELLED.
- **Business:** regular sales order amounts are non-negative; delivery date cannot precede creation date if the workflow forbids it.

An amount of **300,000 VND** is valid if the rule requires non-negative values, yet still inaccurate when the real amount must be **350,000 VND**. Conversely, negative numbers in a **refund table** may be valid: rules must match the table's meaning rather than being applied rigidly everywhere.

Formula:

> Validity rate = values passing rules / in-scope values × 100%.

State the denominator explicitly: when measuring **amount_vnd >= 0**, you can separate NULL values into the completeness dimension and evaluate only non-NULL values. If the target metric is percentage of **records passing all mandatory checks**, NULL errors must be included.

### 2.3. Accuracy: Requiring Evidence of Truth

Accuracy is usually the hardest to determine because an internal check alone is insufficient to know which value is true. Verification typically relies on:

- Reconciling against an **authoritative source**: payment ledger, shipping system, original records.
- Comparing against independent measurements or manually verified data.
- Designed sampling to estimate error rates when full verification is impossible.

For example, order amount and total payment should only be compared after aligning **currency units, fees, discounts, refunds, partial payments, and cutoff timestamps**. If the reference source is also wrong, matching results do not prove the data is accurate.

> Verified accuracy rate = records matching truth/authoritative source / verified records.

Always record the verified sample size, sampling method, and reliability of the reference source. Never call a format-checking rule an accuracy measurement.

### 2.4. Consistency: Do the Parts Tell the Same Story?

Consistency can be checked at three levels:

- **Within a record:** status PAID accompanied by a payment timestamp.
- **Across records/tables:** customer ID on an order must exist in the customer master at the effective time; sum of line items matches order total within rounding rules.
- **Across systems:** completed order count in the operational system matches reports over the same time window and business definition.

Two systems can be **consistent yet both wrong** because both copied an incorrect value from the source. They can also differ temporarily due to sync lag; in that case, distinguish true violations from an **acceptable convergence window**.

### 2.5. Uniqueness: Identifying the Right Entity and Data Grain

Before counting duplicates, define the **grain**:

- **orders_current** table: each **order_id** has only one row representing current status.
- **order_events** table: one **order_id** validly has multiple events; the distinguishing key may be **event_id** or the pair **order_id + event_version**.
- **payments** table: one order can have multiple payments; using **order_id** as a unique key would wrongly delete valid records.

In a current-state table, a simple measurement over non-NULL keys is:

> Uniqueness rate = distinct keys / records with keys × 100%.

Excess duplicate records = records with keys − distinct keys. NULL keys must be measured separately under completeness/validity, because ignoring NULLs hides a failure class.

### 2.6. Timeliness: Distinguishing Latency and Freshness

Two metrics are frequently confused:

- **Arrival latency:** time data is ingested at the destination minus time the event occurred at the source. Example: 09:07 − 09:00 = 7 minutes.
- **Freshness:** current observation time minus timestamp of latest available data or published watermark.

If no new transactions occur for an hour, an old last-ingested timestamp **does not necessarily** mean the pipeline failed; the source may simply not have emitted events. Conversely, a pipeline reporting “healthy” might only be reprocessing old data. Monitor **source heartbeats, event watermarks, receipt times, processing completion times, and expected update schedules**.

When comparing timestamps, standardize time zones, machine clocks, and **event time** vs. **processing time** semantics. Cases where ingestion time precedes occurrence time may indicate clock skew or future-dated data and must be flagged.

## 3. How Do the Dimensions Relate to Each Other?

The six dimensions are not strictly independent: one root cause can produce multiple symptoms, and fixing one dimension can alter another.

| Situation | Cross-Dimension Impact | Recommended Handling |
|---|---|---|
| Replacing all missing values with 0 to hit “100% completeness” | Apparent completeness rises; accuracy and business validity can drop. | Distinguish **absent, unknown, not applicable, and true zero**; use NULLs and quality flags appropriately. |
| Dropping all late-arriving events | Displayed data looks timely; historical completeness and aggregate accuracy can drop. | Accept late events within an allowed window, support result updates, and track latency. |
| Deleting rows with the same order_id without understanding grain | Uniqueness rises; valid updates or payments may be lost, reducing completeness/accuracy. | Define business keys, versions, and record selection rules before deduplicating. |
| Updating order status before receiving payment transaction | Consistency drops temporarily even though each individual message is valid. | Allow bounded convergence delay, use watermarks, and re-check after all events arrive. |
| Strict rule blocking an unregistered new status | Validity of accepted data rises; completeness and timeliness at target drop. | Manage schema versions, alert on unknown values, quarantine, and allow controlled data contract updates. |
| Two reports reading from the same faulty source | They may be consistent with each other yet both inaccurate. | Verify independently against an authoritative source or verified samples. |

These relationships across a pipeline can be visualized as:

~~~mermaid
flowchart LR
    A["Event source"] --> B["Ingestion / schema check"]
    B --> C["Raw data storage"]
    C --> D["Cleaning / business checks"]
    D --> E["Analytics serving table"]
    E --> F["Reports / decisions"]

    B -. "Completeness, validity, timeliness" .-> Q1["Ingestion metrics"]
    D -. "Validity, consistency, uniqueness" .-> Q2["Record metrics"]
    E -. "Accuracy, consistency, completeness" .-> Q3["Reconciliation & monitoring"]
~~~

The diagram illustrates different **checkpoints**, rather than dictating that a dimension can only be measured at one layer. For instance, timeliness must be tracked from when the source emits an event until the report is actually ready.

### Two Easily Misunderstood Distinctions

**Validity differs from accuracy.** A postal code with exactly 5 digits might still not belong to the customer's address. Domain checks verify **validity**; comparing against a verified address supports concluding **accuracy**.

**Consistency differs from uniqueness.** Two identical duplicate rows may violate no cross-field constraint, yet still violate **uniqueness**. Two non-duplicate rows whose summary and detail figures disagree violate **consistency**.

## 4. Numerical Example: Same Dataset, Multiple Measures

Suppose **orders_current** stores one row per order. To illustrate errors, an ingested batch has the following 6 rows; **minutes late** is the time from order creation to ingestion, and **reconciled** is the ledger value treated as trustworthy in this exercise.

| Row | order_id | customer_id | amount_vnd | status | Reconciled Amount (VND) | Minutes Late |
|---|---|---|---:|---|---:|---:|
| 1 | O-001 | C-01 | 100,000 | PAID | 100,000 | 2 |
| 2 | O-002 | *NULL* | 200,000 | PAID | 200,000 | 4 |
| 3 | O-003 | C-03 | -50,000 | PENDING | — | 3 |
| 4 | O-004 | C-04 | 300,000 | PAID | 350,000 | 8 |
| 5 | O-004 | C-04 | 300,000 | PAID | 350,000 | 8 |
| 6 | O-005 | C-05 | 90,000 | PENDING | — | 70 |

Assume **customer_id** is mandatory, **amount_vnd** cannot be negative in this table, the unique key is **order_id**, the ingestion SLA is at most 15 minutes, and only PAID orders are amount-reconciled. Then:

| Measurement | Result | Calculation |
|---|---:|---|
| customer_id completeness | **83.33%** | 5/6 rows have a customer ID. |
| amount_vnd validity | **83.33%** | 5/6 values are non-negative. |
| order_id uniqueness | **83.33%** | 5 distinct keys across 6 rows with keys. |
| Timeliness per 15-minute SLA | **83.33%** | 5/6 rows ingested on time. |
| Verified PAID order amount accuracy | **66.67%** | After proper deduplication, 2/3 **distinct PAID orders** match the ledger. |

Results all equaling 83.33% **do not mean the same error**: respectively, they reflect one missing customer ID, one negative amount, one excess row, and one late event. For accuracy, **distinct orders must be resolved before reconciling**; counting O-004 twice skews the estimate. Consistency for the rule PAID ⇒ payment timestamp present cannot yet be computed because this illustrative set has no **paid_at** column.

This also explains why all dimensions should not be compressed into a single composite score without stating sampling, denominators, weights, and intended use.

## 5. Data Profiling and Rule Setup with SQL

The following examples use **PostgreSQL** syntax. Assume:

- **orders** has columns **order_id, customer_id, amount_vnd, status, ordered_at, ingested_at, paid_at, shipment_id**.
- **payments** has **order_id, paid_amount_vnd, transaction_status**; each order can have multiple transactions.
- **ordered_at, ingested_at, paid_at** are timezone-aware timestamps; monetary values are all in VND with the same reconciliation amount definition.

### 5.1. Profiling Within an Event Window

Before setting thresholds, measure baseline distributions: total rows, NULL counts, min/max values, unknown status rates, distinct keys, and latency distributions. The example below produces separate metrics with explicit denominators:

~~~sql
WITH scoped AS (
    SELECT *
    FROM orders
    WHERE ordered_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND ordered_at <  TIMESTAMPTZ '2026-12-02 00:00:00+07'
),
stats AS (
    SELECT
        COUNT(*) AS rows_total,
        COUNT(*) FILTER (
            WHERE customer_id IS NOT NULL AND BTRIM(customer_id) <> ''
        ) AS customer_present,
        COUNT(*) FILTER (WHERE amount_vnd IS NOT NULL) AS amount_present,
        COUNT(*) FILTER (WHERE amount_vnd >= 0) AS amount_nonnegative,
        COUNT(*) FILTER (WHERE status IS NOT NULL) AS status_present,
        COUNT(*) FILTER (
            WHERE status IN ('PENDING', 'PAID', 'SHIPPED', 'CANCELLED')
        ) AS status_allowed,
        COUNT(*) FILTER (WHERE order_id IS NOT NULL) AS order_keys_present,
        COUNT(DISTINCT order_id) AS distinct_order_keys,
        COUNT(*) FILTER (
            WHERE ordered_at IS NOT NULL AND ingested_at IS NOT NULL
        ) AS timestamps_present,
        COUNT(*) FILTER (
            WHERE ingested_at >= ordered_at
              AND ingested_at <= ordered_at + INTERVAL '15 minutes'
        ) AS on_time
    FROM scoped
)
SELECT
    rows_total,
    ROUND(100.0 * customer_present / NULLIF(rows_total, 0), 2)
        AS customer_complete_pct,
    ROUND(100.0 * amount_nonnegative / NULLIF(amount_present, 0), 2)
        AS amount_valid_pct,
    ROUND(100.0 * status_allowed / NULLIF(status_present, 0), 2)
        AS status_valid_pct,
    ROUND(100.0 * distinct_order_keys / NULLIF(order_keys_present, 0), 2)
        AS order_key_unique_pct,
    ROUND(100.0 * on_time / NULLIF(timestamps_present, 0), 2)
        AS on_time_pct
FROM stats;
~~~

**Denominator explanations:**

- Customer completeness: **all in-scope rows**.
- Amount/status validity: **present values**; NULLs must be reported separately.
- Key uniqueness: **rows with order_id**; NULL keys must be checked separately.
- On-time rate: **rows with both timestamps**; missing timestamps are completeness errors, while negative latency is not counted as on-time.
- **NULLIF(..., 0)** prevents division by zero; a NULL result when no eligible observations exist means **no basis for computation**, not 0% or 100% quality.

Filtering by **ordered_at** alone will not detect events that never reached the destination. To measure **source-to-target coverage**, reconcile event_id lists or expected counts per source partition/window.

### 5.2. Finding Duplicate Orders and Consistency Violations

~~~sql
-- Current-state table: order_id must be unique.
SELECT order_id, COUNT(*) AS row_count
FROM orders
WHERE order_id IS NOT NULL
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY row_count DESC, order_id;

-- Check agreed cross-field workflow rules.
SELECT order_id, status, paid_at, shipment_id
FROM orders
WHERE (status = 'PAID' AND paid_at IS NULL)
   OR (status = 'SHIPPED'
       AND (shipment_id IS NULL OR BTRIM(shipment_id) = ''));
~~~

These conditions are **business rule examples**: if the workflow allows status PAID to appear up to 5 minutes before **paid_at** is updated, flag violations only after that grace period. Also, do not treat multiple events with the same **order_id** in a history table as duplicates if they represent valid versions.

### 5.3. Verifying Accuracy via Reconciliation

~~~sql
WITH paid_total AS (
    SELECT
        order_id,
        SUM(paid_amount_vnd) AS confirmed_paid_vnd
    FROM payments
    WHERE transaction_status = 'SUCCEEDED'
    GROUP BY order_id
)
SELECT o.order_id, o.amount_vnd, p.confirmed_paid_vnd
FROM orders AS o
JOIN paid_total AS p ON p.order_id = o.order_id
WHERE o.status = 'PAID'
  AND o.amount_vnd IS NOT NULL
  AND o.amount_vnd <> p.confirmed_paid_vnd;
~~~

Before using this, ensure **orders** already has a single current record per order and that succeeded payment amounts share the same semantics as **amount_vnd**. If partial payments, refunds, fees, or pending-sync events exist, adjust the formula and reconciliation window. If no sufficiently trustworthy authoritative source exists, record only **discrepancy requiring investigation** without concluding which record is wrong.

### 5.4. Monitoring Data Freshness

~~~sql
SELECT
    MAX(ingested_at) AS last_ingested_at,
    NOW() - MAX(ingested_at) AS freshness_lag
FROM orders;
~~~

This measures **ingestion-timestamp freshness** of the dataset. To reliably detect stalled pipelines, add **source watermarks, heartbeats, expected generation schedules, batch completion times, and latency percentiles (p50/p95/p99)**; a single MAX value does not reveal how many records arrived late.

## 6. Record-Level Checks in Java

In an ingestion service, Java can evaluate single-record rules and return an **observable list of errors**, rather than breaking or silently altering data. The example below uses Java 17:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public final class OrderQualityRules {
    private static final Set<String> VALID_STATUSES =
            Set.of("PENDING", "PAID", "SHIPPED", "CANCELLED");

    public record Order(
            String orderId,
            String customerId,
            BigDecimal amountVnd,
            String status,
            Instant orderedAt,
            Instant ingestedAt,
            Instant paidAt,
            String shipmentId
    ) {}

    public static List<String> validate(Order order) {
        List<String> issues = new ArrayList<>();

        if (order.orderId() == null || order.orderId().isBlank()) {
            issues.add("COMPLETENESS: missing order_id");
        }
        if (order.customerId() == null || order.customerId().isBlank()) {
            issues.add("COMPLETENESS: missing customer_id");
        }
        if (order.amountVnd() == null) {
            issues.add("COMPLETENESS: missing amount_vnd");
        } else if (order.amountVnd().signum() < 0) {
            issues.add("VALIDITY: negative amount_vnd");
        }
        if (order.status() == null || !VALID_STATUSES.contains(order.status())) {
            issues.add("VALIDITY: unknown status");
        }
        if ("PAID".equals(order.status()) && order.paidAt() == null) {
            issues.add("CONSISTENCY: PAID without paid_at");
        }
        if ("SHIPPED".equals(order.status()) &&
                (order.shipmentId() == null || order.shipmentId().isBlank())) {
            issues.add("CONSISTENCY: SHIPPED without shipment_id");
        }
        if (order.orderedAt() == null || order.ingestedAt() == null) {
            issues.add("COMPLETENESS: missing event/ingest timestamp");
        } else {
            Duration delay = Duration.between(order.orderedAt(), order.ingestedAt());
            if (delay.isNegative() || delay.compareTo(Duration.ofMinutes(15)) > 0) {
                issues.add("TIMELINESS: ingest delay outside SLA");
            }
        }
        return List.copyOf(issues);
    }
}
~~~

Each issue includes **dimension name and cause** for easy breakdown by category. In production systems, return a structured object such as **rule_id, dimension, field, severity, observed_value, event_id, event_time** instead of plain strings. For sensitive data, limit logging raw values.

This Java snippet only checks properties **within a single record**. Checking **uniqueness** requires stored state or known keys in the warehouse; checking **accuracy** requires a verification source; **dataset-level completeness** and **pipeline-wide freshness** require monitoring beyond single-event scope.

## 7. Operationalizing Quality Dimensions in a Pipeline

A verifiable quality control should include:

| Component | Configuration Question | Example |
|---|---|---|
| **Rule and dimension** | Which condition, belonging to which dimension? | DQ-ORD-01: order_id must be present and unique in orders_current. |
| **Scope / grain** | Applies to which table, entities, and timeframe? | Current version per order_id, per 15-minute batch. |
| **Denominator / unit** | Computed over rows, keys, events, or verified orders? | Duplicate keys over total non-NULL keys. |
| **Threshold and severity** | Which errors halt data, and which only warn? | Duplicate current order key: zero tolerance in payment-serving tables. |
| **Owner and action** | Who responds, and where is data handled? | Data owner fixes root cause; pipeline quarantines violating rows. |
| **Monitoring and evidence** | Are severity, trends, and impact visible? | Dashboard by batch, rule_id, failing record counts, watermark, SLA. |

### 7.1. Recommended Process

1. **Define consumer needs:** financial reports require reconciled amounts and statuses; operational dashboards may prioritize low latency and tolerate provisional data.
2. **Profile raw data:** observe NULL rates, domain distributions, duplicate keys, volume anomalies, and latency before setting thresholds.
3. **Register versioned rules:** specify dimension, owner, grain, authoritative source, window, denominator, severity, and remediation path.
4. **Check at multiple stages:** at ingest check schema and source; during transformation check business logic, duplicates, and relationships; before publishing check reconciliation, SLAs, and batch completeness.
5. **Route outcomes:** preserve raw data with lineage; send critical failures to quarantine, flag temporarily acceptable errors; never fabricate “correct” values without evidence.
6. **Monitor and fix root causes:** trend charts by rule_id, p95 latency, error counts, source/target discrepancies; route alerts to owners, fix data, and support idempotent replay.
7. **Post-fix verification:** confirm errors drop without breaking other dimensions or causing unintended shifts in published reports.

### 7.2. Prioritizing by Data-Usage Risk

No single threshold fits all data. For example:

- **Payments and ledgers:** prioritize accuracy, reconcilability, and transaction uniqueness; unverified figures may not be published as final numbers.
- **Minute-by-minute operational dashboards:** prioritize timeliness while displaying watermarks and **preliminary** flags, updating later when late events arrive.
- **Customer management:** prioritize completeness of mandatory contact fields, format validity, and deduplication by agreed identifiers; avoid merging two people solely because they share a phone number.

For each case, keep **per-dimension metrics** and—if truly needed—an overall score with documented weights. A high composite quality score must never mask critical failures in essential fields.

## 8. Self-Check Exercise

**Scenario.** A pipeline has 10,000 orders from source events. The target system receives 9,800 orders; among those 9,800 orders, 196 lack **customer_id**, 98 rows have negative amounts, and 49 rows are excess duplicates due to duplicate **order_id**. Additionally, 490 rows arrive after the 15-minute SLA. Tentatively assume error groups do not overlap, **amount_vnd** and both timestamps are present, and all arrived rows belong to the same date range.

1. What is the **event receipt completeness rate** against the source? How does it differ from **customer_id** completeness at the target?
2. What is the **amount validity rate** among received records?
3. What is the **order_id uniqueness rate** over rows with keys (assuming all have keys)?
4. What is the **on-time rate** among received rows? Does this figure confirm the pipeline meets all reporting needs?
5. From the numbers above alone, can we conclude **accuracy** and **consistency** rates?

<details>
<summary>Hints and Answers</summary>

1. Event receipt completeness = 9,800 / 10,000 = **98%**. Customer_id presence at target = (9,800 − 196) / 9,800 = **98%**. Both yield 98% yet differ in **scope and denominator**; events that never arrived cannot have their customer_id checked at the target.
2. Amount validity = (9,800 − 98) / 9,800 = **99%**, under the non-negative rule in this exercise.
3. Key uniqueness = (9,800 − 49) / 9,800 = **99.5%**, provided 49 is indeed the number of excess rows after grouping by key.
4. On-time rate on received data = (9,800 − 490) / 9,800 = **95%**. Another 200 events were never ingested and there is no evidence of report freshness, so this rate alone cannot prove end-to-end SLA compliance.
5. **Cannot be concluded yet.** Accuracy requires a source of truth or independent verification; consistency requires a suite of cross-field, cross-table, and cross-system constraints.

</details>

## Key Takeaways

- **Completeness** asks whether required data is present; **validity** asks whether it follows rules; **accuracy** asks whether it matches reality.
- **Consistency** asks whether parts agree with each other; **uniqueness** asks whether an entity is double-counted; **timeliness** asks whether it is ready on time.
- Quality must be measured with explicit **intended use, grain, time scope, denominators, and thresholds**.
- Data can pass one dimension while failing another. When fixing errors, examine cross-dimension effects and preserve evidence for reconciliation.
- SQL supports profiling and dataset checks; Java supports record-processing controls; accuracy and end-to-end SLAs typically require additional reference sources and pipeline monitoring.
