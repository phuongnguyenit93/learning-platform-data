# How Poor Data Quality Affects Business and Systems

## Learning Objectives

After this lesson, learners will be able to:

- Explain why **well-formatted** data can still cause business damage.
- Analyze the impact of missing, invalid, inaccurate, inconsistent, duplicate, or late data on operational processes, reporting, and software systems.
- Trace the propagation path of a data error from its origin to downstream services, data warehouses, and data-driven decisions.
- Estimate the direct cost of data errors using clear assumptions and measurement units.
- Propose measurements, control points, and error-handling strategies aligned with business impact severity.

**Context:** In the **DATA_QUALITY** module, data quality is evaluated across six dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Syntax or data type checks are only a small part. Data profiling techniques, business rules, SQL/Java checks, erroneous-record handling, and pipeline monitoring must serve the ultimate goal: data-driven decisions and operations must be trustworthy.

## 1. When Does Data Become a Business Problem?

Data has good quality when it is **fit for its defined intended use**. A value can be technically valid yet wrong from a business standpoint:

- `amount_vnd = 50000000` is a positive number of type `NUMERIC`, yet it is wrong if the actual transaction was only `500000` VND.
- `status = 'PAID'` is in the allowed status list, yet inaccurate if the payment gateway recorded a failed transaction.
- `shipping_address = NULL` may be acceptable for in-store pickup orders; for home-delivery orders, it halts the shipping workflow.
- Two rows sharing the same `customer_id` may be two valid purchase events; two *current-state* records sharing the same `order_id` in a table requiring one row per order may be a duplication bug.
- A complete and accurate sales record that appears on a dashboard only after the inventory cutoff can still cause a wrong decision.

Therefore, quality cannot be concluded merely from a successful `INSERT`, valid JSON parsing, or matching data types. You must know **which entity or event** the data describes, **which decision or process** it serves, and what level of deviation actually carries consequences.

A common impact chain looks like this:

> Error at source → error passes through processing or data joins → wrong result in consuming system → wrong or delayed business action → increased cost, risk, and loss of trust.

Not all errors cause equal damage. A whitespace typo in an internal description field is usually less severe than a wrong refund account; a five-minute inventory discrepancy may be acceptable for monthly reporting but unsuitable for a pre-checkout stock check service.

## 2. Six Quality Dimensions and Typical Consequences

| Dimension | Symptom | Business Impact | System Impact |
| --- | --- | --- | --- |
| **Completeness** | Paid order is missing a mandatory shipping address | Staff must manually follow up, delayed delivery, more support tickets | Record fails shipping label creation; exception queue grows |
| **Validity** | `amount_vnd = -50000` in an order type requiring positive amounts; status outside allowed set | Reconciliation, fee calculation, or invoicing cannot execute | Data constraints violated, jobs fail, API returns errors, or records get dropped |
| **Accuracy** | Stored total is 5 million instead of 500 thousand despite being a valid positive number | Accounting, refunds, promotions, and revenue reports are wrong | Automated systems process based on wrong values; verification needs an independent authoritative source |
| **Consistency** | Order service shows `PAID`, transaction ledger moved to `REFUNDED`, but report has not updated | Finance and operations see two conflicting pictures | Cross-system sync, state rules, and `JOIN` operations yield contradictory results |
| **Uniqueness** | Same order appears twice in a table constrained to one row per `order_id` | Overcounted orders or revenue; possible duplicate shipment if anti-duplication is missing | `JOIN` multiplies rows, aggregations inflate, compute resources increase |
| **Timeliness** | Payment event reaches the data warehouse after 3 hours while business needs 15-minute updates | Inventory allocation, customer care, or campaign management acts on stale info | Pipeline lags, computation windows miss events, results must be adjusted or recomputed |

Dimensions can be violated simultaneously. An order that is missing `customer_id`, arrives late, and is recorded twice should not receive just a single “dirty data” label. **Separate error codes** must be retained to identify root causes and remediation paths. Conversely, the sum of errors per rule may exceed the number of erroneous records because one record can violate multiple rules.

### Distinguishing Easily Confused Concepts

**Validity does not imply accuracy.** A regex can verify that a phone number has enough digits, but cannot prove it belongs to the customer. `amount_vnd > 0` does not prove the amount equals the actual transaction; verification requires cross-checking receipts, the payment gateway, or an authoritative source.

**Completeness depends on context.** Not all `NULL` values should be treated as errors. The rule “address must be present” should apply only when `delivery_method = 'SHIP'` and the order is in a shippable state. Completeness must be calculated over **the group of records required to have that field**, not all records regardless of business context.

**Uniqueness must align with the business key and data *grain*.** In an event table, multiple rows for one `order_id` may represent status transitions. In a snapshot table specifying one row per order, those same multiple rows may be errors. Duplication rules must therefore explicitly define *what a single row represents*.

**Timeliness differs from wall-clock recency.** An old record can be completely valid in a historical table. What must be measured is the lag between when the event occurred, when data became available to users, and **the business deadline**. Do not automatically flag every order created yesterday as “stale data.”

## 3. How Do Data Errors Propagate?

Consider the following illustrative order-processing flow:

```mermaid
flowchart LR
    A["Order application"] --> B["Source event / data"]
    B --> C{"Quality gate"}
    C -->|Passes rules| D["Standardized data"]
    C -->|Fails| Q["Quarantine + error codes"]
    D --> E["Shipping service"]
    D --> F["Data warehouse & dashboard"]
    D --> G["Payment reconciliation"]
    Q --> H["Verify / fix / replay"]
    H --> C
```

If bad data slips past the quality gate, a single initial error can surface across multiple systems:

1. **Source:** A user enters an invalid address; the application saves it because the field was not validated against the delivery method.
2. **Ingestion:** The event is received with valid JSON; the system logs “ingestion success,” even though the address is unusable.
3. **Transformation:** The standardization job only checks data types and writes the order into a shared table.
4. **Consumption:** The shipping service fails to generate a waybill. Reports still count the order as “ready to ship,” distorting the fulfillment completion rate.
5. **Remediation:** Staff contact the customer, update the record, and replay the data; if replay lacks *idempotency*, a new duplicate-order error can emerge.

The impact here depends not only on the input record. It also depends on **the number of consuming systems**, **degree of automation**, and **time to detection**. The later an error is detected, the wider the scope of results requiring inspection and repair.

### Why Can a “Green” System Still Produce Bad Data?

Technical statuses like HTTP `200`, job `SUCCESS`, or zero exceptions only indicate that the corresponding operation completed under technical conditions. They do not confirm that:

- The number of received records equals the number of expected records.
- The data accurately reflects real-world transactions.
- Records were not duplicated across retries or table joins.
- Data was updated before the decision cutoff.
- Systems use the same metric definitions and the same state version.

Therefore, pipeline availability monitoring and **output quality** monitoring are complementary controls.

## 4. Direct Business Impacts

### 4.1. Operations and Customer Experience

Missing customer IDs, unusable shipping addresses, or mismatched product SKUs can stall automated workflows. This creates exception-handling queues, manual re-entry, verification calls, and delayed deliveries. The same error can force users to re-enter information repeatedly and erode trust in the service.

A worse scenario occurs when the system **does not stop** and continues acting on bad data: shipping to the wrong address, sending notifications to the wrong recipient, or allocating inventory beyond actual stock.

### 4.2. Finance and Controls

Errors in amounts, currencies, transaction statuses, or duplicate records can distort revenue, receivables, tax calculations, refunds, and reconciliation. A report summing `amount_vnd` from a table with duplicate records will be wrong even if the `SUM` query executes cleanly.

For example, if 10 orders worth 300,000 VND each get an extra duplicate row in the reporting table and the aggregation query does not deduplicate, displayed revenue will be inflated by **3,000,000 VND**. However, one cannot automatically infer that actual cash received or the accounting ledger is also wrong: that depends on whether the payment and accounting systems consume the same duplicated dataset.

### 4.3. Decision-Making and Analytics

Bad data can alter the denominator of conversion rates, hide refunded revenue, or create the illusion that a sales region is performing better than reality. Late data causes “shifting truth over time”: the 9:00 AM dashboard and end-of-day report show different numbers even when built from the same source.

If viewers do not know the update timestamp, completeness level, and calculation rules, they may make restocking, budget allocation, or staff evaluation decisions on skewed figures. Over time, teams build their own shadow spreadsheets to reconcile, creating multiple conflicting “sources of truth.”

### 4.4. Risk, Compliance, and Reputation

Inaccurate identity details or misclassified customers can hinder audits, dispute resolution, fulfilling data-subject rights, or proving data lineage. Mislinking customers and transactions also risks exposing information to the wrong recipient. Impact severity depends on data classification, applicable regulations, and how the system uses the data; not every data bug is automatically a legal violation.

## 5. Architecture and System Operation Impacts

| Component | Error Mechanism | Observable Consequences |
| --- | --- | --- |
| **APIs and transactional services** | Missing or rule-violating values arrive at late processing steps | 4xx/5xx errors, retries, stuck transactions, wrong actions if defaults are silently applied |
| **Transactional databases** | Missing unique keys, foreign keys, or check constraints | Orphan records, duplicate data, invalid state transitions |
| **ETL/ELT and message consumers** | Unparseable records, schema changes, late or replayed events | Job failures, rising quarantine volume, reprocessing, watermark skew |
| **Data warehouse / BI** | Joining tables at mismatched grains, duplicate keys, differing KPI definitions | `JOIN` row multiplication, overcounting, teams' reports mismatching |
| **Search, recommendations, ML models** | Missing/wrong attributes, inaccurate labels, training data distribution drift | Unreliable search results, segmentation, and forecasts; dataset quality investigation needed |
| **Monitoring and operations** | Uptime metrics only, no data quality checks | Silent incidents persist while jobs keep reporting success |

A mechanism requiring special attention is **row multiplication during table joins**. Suppose order `O-7` has 3 line items and 2 payment events. Joining both detail tables directly on `order_id` can yield `3 × 2 = 6` rows. Summing `order_amount` at the order level then inflates revenue. The fix is to clarify the *grain*, aggregate each dataset to the same level before joining, or select the active valid record according to agreed rules.

Another mechanism is **non-idempotent retries**: the same event is reprocessed after a timeout and creates duplicate records or business actions. Protection requires event/business keys and appropriate upsert or idempotency-recording strategies. Seeing two identical events in logs is not enough by itself to conclude two real transactions occurred.

## 6. Quantifying Impact with a Concrete Scenario

Suppose a business has **10,000 shippable orders per month**. Through profiling, the data team finds **2% of orders lack a mandatory address**. Each order requires an average of **15 minutes** of manual handling. Converted labor cost is **60,000 VND/hour**.

| Calculation Step | Formula | Result |
| --- | --- | --- |
| Orders requiring handling | `10,000 × 2%` | **200 orders/month** |
| Rework time | `200 × 15 minutes` | **3,000 minutes = 50 hours/month** |
| Direct labor cost | `50 hours × 60,000 VND/hour` | **3,000,000 VND/month** |

This is an **illustrative estimate**, assuming all 200 orders must be fixed and that average time and unit labor cost hold as stated. It excludes re-delivery fees, customer support costs, returns, or lost revenue; those should not be added blindly without measured data.

To measure real impact, **data errors** must be linked to **business outcomes** for the same entities and time period—for example: what is the late-delivery rate for orders missing addresses, how long are they delayed, and how is rework cost logged. Correlation alone does not prove causality; confounding factors such as carrier, region, peak days, and process changes should also be checked.

A simple model to categorize cost is:

\[
\text{Estimated Cost} = \text{Number of Affected Cases} \times \text{Incremental Handling Cost per Case}
\]

For impacts hard to monetize directly (reporting delays, eroded trust, compliance risk), direct operational metrics can be used, such as outage hours, number of re-issued reports, on-time delivery rate, or reconciliation mismatch counts.

## 7. Measuring Data Quality in SQL and Linking to Impact

The following example assumes a PostgreSQL table `staging_orders` receiving **one status snapshot per order**. The table has columns:

```text
order_id TEXT, customer_id TEXT, status TEXT,
amount_vnd NUMERIC, shipping_address TEXT,
event_at TIMESTAMPTZ, ingested_at TIMESTAMPTZ
```

In this example, every `PAID` order requires home delivery; `amount_vnd` must be greater than 0; valid statuses are `PAID`, `CANCELLED`, `REFUNDED`; data is expected to be ready within **15 minutes** of event time, allowing up to **5 minutes** of early source-clock skew. These are **hypothetical rules for the example system**, not universal thresholds for every product.

```sql
-- PostgreSQL: profiling rows ingested in the last 24 hours.
WITH batch AS (
    SELECT order_id, customer_id, status, amount_vnd,
           shipping_address, event_at, ingested_at
    FROM staging_orders
    WHERE ingested_at >= NOW() - INTERVAL '24 hours'
),
duplicate_ids AS (
    SELECT order_id
    FROM batch
    WHERE order_id IS NOT NULL
    GROUP BY order_id
    HAVING COUNT(*) > 1
),
flags AS (
    SELECT b.*,
           (order_id IS NULL OR BTRIM(order_id) = '')
               AS missing_order_id,
           (status = 'PAID' AND
                (shipping_address IS NULL OR BTRIM(shipping_address) = ''))
               AS paid_missing_address,
           (amount_vnd IS NULL OR amount_vnd <= 0)
               AS invalid_amount,
           (status IS NULL OR
                status NOT IN ('PAID', 'CANCELLED', 'REFUNDED'))
               AS invalid_status,
           (event_at IS NULL OR
                ingested_at < event_at - INTERVAL '5 minutes' OR
                ingested_at - event_at > INTERVAL '15 minutes')
               AS event_latency_issue
    FROM batch b
)
SELECT COUNT(*) AS total_rows,
       COUNT(*) FILTER (WHERE missing_order_id)
           AS rows_missing_order_id,
       COUNT(*) FILTER (WHERE paid_missing_address)
           AS paid_rows_missing_address,
       ROUND(
           100.0 * COUNT(*) FILTER (WHERE paid_missing_address)
           / NULLIF(COUNT(*) FILTER (WHERE status = 'PAID'), 0), 2
       ) AS paid_missing_address_pct,
       COUNT(*) FILTER (WHERE invalid_amount)
           AS rows_invalid_amount,
       COUNT(*) FILTER (WHERE invalid_status)
           AS rows_invalid_status,
       COUNT(*) FILTER (
           WHERE order_id IN (SELECT order_id FROM duplicate_ids)
       ) AS rows_with_duplicate_id,
       COUNT(*) FILTER (WHERE event_latency_issue)
           AS rows_outside_latency_rule
FROM flags;
```

**How to interpret the results and their limitations:**

- `paid_missing_address_pct` uses `PAID` rows as its denominator because address is only mandatory in that group. When the table has duplicate records, duplicate impact must be resolved or reported separately before interpreting rates per **unique order**.
- `rows_with_duplicate_id` counts **rows belonging to duplicate-key groups** in the batch, not excess rows or orders shipped twice. This rule is valid only because the example table's *grain* is one row per order; an event log table requires a different rule design.
- `rows_outside_latency_rule` measures ingestion lag between `event_at` and `ingested_at`, and does not prove the entire dashboard updated on time. To check when data actually became usable, you also need the timestamp of successful processing/commit at the target system.
- The batch filters on `ingested_at` over 24 hours; rows never ingested **will not appear in the query**. To detect **missing events**, you must reconcile counts or identifiers against the source, shipping logs, or authoritative transaction ledger.
- A `NULL` percentage result can mean **there were no `PAID` orders in the batch**, not that the error rate is 0.

To monitor freshness of the whole stream, you can measure time since the last ingestion:

```sql
SELECT EXTRACT(EPOCH FROM (NOW() - MAX(ingested_at))) / 60.0
           AS minutes_since_latest_ingestion
FROM staging_orders;
```

This metric is meaningful when the source **is expected to keep generating data** on a known schedule. A nightly batch source should not trigger an alert just because no events arrived in the last 15 minutes.

### Distinguishing Quality Metrics from Consequence Metrics

| Quality Metric | Companion Business Consequence Metric |
| --- | --- |
| Percentage of delivery orders missing address | Orders needing follow-up contact, waybill creation time, on-time delivery rate |
| Number of duplicate order-key records | Order count and revenue variance against the authoritative transaction source |
| Amount mismatch rate in reconciliation | Discrepant transactions, book-closing time, financial adjustment amount |
| p95 latency from event to usable data | Decisions or reports missing their update deadlines |
| Order–customer links missing reference key | Orders unable to be supported/routed automatically |

Do not collapse the six dimensions into a single “quality score” and ignore context. A system with 99.9% valid records can still fail the business if the remaining 0.1% consists of high-value payment transactions or data needed for real-time decisions.

## 8. Early Control in Java: Structured Error Reporting

SQL suits profiling a dataset; checking right at ingestion also prevents errors from propagating far. The Java 17+ example below collects **multiple errors per record** and returns error codes rather than just throwing a generic exception:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public class OrderQuality {
    record Order(String orderId, String status,
                 BigDecimal amountVnd, String shippingAddress) {}

    static List<String> validate(Order order) {
        List<String> errors = new ArrayList<>();

        if (order.orderId() == null || order.orderId().isBlank()) {
            errors.add("MISSING_ORDER_ID");
        }
        if (order.amountVnd() == null || order.amountVnd().signum() <= 0) {
            errors.add("INVALID_AMOUNT");
        }
        if (order.status() == null ||
                !Set.of("PAID", "CANCELLED", "REFUNDED")
                    .contains(order.status())) {
            errors.add("INVALID_STATUS");
        }
        if ("PAID".equals(order.status()) &&
                (order.shippingAddress() == null ||
                 order.shippingAddress().isBlank())) {
            errors.add("MISSING_SHIPPING_ADDRESS");
        }

        return List.copyOf(errors);
    }
}
```

The ingestion layer can store failed records in **quarantine** along with error codes, timestamp, source, and rule version; emit appropriate alerts; and only pass compliant records to the main flow. In production, protect personal data in logs/quarantine and manage retention policies. The Java example above **does not** verify amount accuracy against the payment gateway or detect cross-record key duplicates; those checks require an authoritative source or stateful storage and proper constraints.

Not every error should block transactions. For example, a critical payment record missing `order_id` may need immediate quarantine; a typo in an optional description field might be accepted, flagged, and fixed later. Over-blocking can also cause service availability incidents, so severity must match concrete consequences.

## 9. Prioritizing Fixes and Preventing Recurrence

A practical process can follow these steps:

1. **Identify symptoms and impact.** Record violated rules, affected row/entity counts, customer segments, consuming systems, start time, and potentially flawed decisions.
2. **Contain propagation.** Quarantine broken data, block risky actions, or temporarily flag untrusted reports according to system operational requirements. Do not delete raw data by default.
3. **Trace root cause via lineage and source reconciliation.** Inspect initial payloads, transformation history, rule source code, retries, join keys, event/ingestion/processing timestamps, and the responsible authoritative system.
4. **Recover in a verifiable way.** Fix at the source or per approved rules, recording change history; replay/backfill using idempotent mechanisms to avoid creating duplicates.
5. **Re-measure outputs and impact.** Run profiling, reconcile totals/identifiers, and verify that dashboards, shipping services, or accounting ledgers are genuinely consistent after the fix.
6. **Prevent recurrence.** Add API/database constraints, contract tests, SQL checks in pipelines, threshold alerts, and rule ownership.

To prioritize, ask: can this error cause an **irreversible action** (such as an erroneous refund), how many transactions are currently affected, how long did detection take, can it be fixed automatically or does it require verification, and which systems has it reached? A small error rate does not mean low priority if the impact is severe.

### Continuous Monitoring

An effective monitoring suite typically combines:

- **Rule-based quality:** conditional completeness rates, domain violation rates, duplicate key records, authoritative source reconciliation, orphan reference keys.
- **Stream health:** rows in/out, quarantine rate, event-to-availability latency, retry/backfill counts, and last successful commit timestamp.
- **Business outcomes:** on-time delivery rate, mismatched reconciliation transactions, exception-handling time, re-issued reports.

Alert thresholds must stem from **business SLAs/SLOs and data distribution characteristics**. For example, an hourly updated source cannot use the same freshness threshold as a real-time stream. Distinguish incidents requiring immediate paging from degradation trends meant for periodic reports; also store rule versions to explain why a record is flagged differently today than yesterday.

## 10. Integrated Practice Scenario

Operations reports: “The revenue dashboard is higher than reconciled figures, while some paid orders still haven't generated shipping waybills.” Engineering sees that both ingest and transform jobs are `SUCCESS`.

Instead of checking only formats, clarify three investigation tracks:

| Question | Appropriate Check | What Can Be Concluded |
| --- | --- | --- |
| Are orders duplicated in the table used for revenue calculation? | Profile `order_id` by *grain*; inspect retry/upsert history; reconcile against authoritative orders | Locate and count duplicate records, then calculate overcounted revenue |
| Do unshippable `PAID` orders lack mandatory fields? | Missing-address rate **within the shippable group**; cross-check waybill creation errors | Categorize blocked orders and rework volume |
| Are payment or order statuses arriving late or inconsistently? | Compare event time, ingestion time, data availability time, and status at authoritative source | Detect lag/status drift and identify which reports must be recomputed |

Only with reconciliation results should you decide whether to fix event-emitting code, add deduplication keys, adjust input validation rules, change table joins, or backfill affected partitions. **Job success is an operational signal; data quality and decision correctness require separate evidence.**

## Key Takeaways

Data quality is both a **business and technical** problem. The same error can delay order fulfillment, raise support costs, skew KPIs, cause inconsistencies across services, and prolong recovery when pipelines must rerun. To assess impact accurately, always establish **intended use, business rules, table grain, authoritative source, data deadlines, and consuming systems**. Use SQL/Java to measure and block errors, but consider remediation complete only after business outcomes and downstream data have been verified.
