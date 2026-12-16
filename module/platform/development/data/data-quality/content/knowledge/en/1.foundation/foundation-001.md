# What Is Data Quality and Why Fitness for Use Matters

**Chapter:** Foundation  
**Module:** `DATA_QUALITY`

A dataset can have the right data types, zero syntax errors, and still lead to wrong decisions. For example, an order recorded 10 minutes after a transaction occurs may be good enough for aggregating next-day revenue, yet far too slow to detect fraud at checkout time. Therefore, the core question of data quality is not only **“Does the data contain errors?”** but also **“Is the data trustworthy enough for the specific job using it?”**

## Learning Objectives

After this lesson, learners will be able to:

1. Explain *data quality* from the perspective of **fitness for use**.
2. Distinguish the six quality dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.
3. Translate business requirements into validation rules, measurement metrics, acceptance thresholds, and violation actions.
4. Read SQL data profiling examples, perform record-level checks in Java, and propose how to handle erroneous data in a pipeline.

## 1. What Is Data Quality?

**Data quality** is the degree to which data satisfies defined requirements to serve a specific intended use. Those requirements may come from business operations, data consumers, processing systems, regulations, or operational commitments. High-quality data enables users to interpret reality accurately, compute reliably, and make timely decisions.

Three levels of checks that are often conflated should be separated:

| Check Level | Question | Example |
| --- | --- | --- |
| **Syntax and structure** | Is the record readable and compliant with the schema and data types? | `total_amount` is numeric; `ordered_at` is a valid timestamp. |
| **Semantics and business rules** | Are the values reasonable, and do cross-field relationships hold? | A paid order must have a payment timestamp; the currency code is in the supported list. |
| **Fitness for use** | Is the data accurate, complete, and timely enough to accomplish the task? | Payment events reach the fraud detection system within 2 minutes. |

Format checks only prove that data *has the expected shape*. They do not prove that an address actually exists, that an amount matches the original transaction, or that a record arrives when the user needs it.

Quality is also not a universal “pass/fail” property across all situations. A dataset must be evaluated **by data field, business rule, record scope, time window, and the needs of each consumer group**.

## 2. Why Does “Fitness for Use” Determine What Is Good Enough?

Suppose an e-commerce platform records orders with `order_id`, `customer_id`, `total_amount`, `currency`, `status`, `ordered_at`, and `ingested_at`. The same order table can serve three different tasks:

| Purpose | Most Important Factor | Illustrative Requirement Example |
| --- | --- | --- |
| **Daily revenue reporting** | No missing or double-counted recorded transactions; consistent currency conversion. | Complete reconciliation before the next-day report cutoff. |
| **Checkout fraud detection** | Events arrive in near real time, with accurate order and amount identification. | At least 99% of events must arrive within 2 minutes. |
| **Customer support** | Correctly link each order to the customer and latest processing status. | Displayed orders must belong to the right customer and status must not contradict the source system. |

The deadlines and percentages above are **design examples**, not universal standards for every business. Actual thresholds must be agreed upon based on risk, cost of errors, user needs, and system capabilities.

An order event occurring at **09:00** but ingested into the system at **09:10** clearly illustrates context dependence:

- If used for reporting after next-day reconciliation, a 10-minute delay may be acceptable.
- If used to block suspicious transactions within 2 minutes, that same event **fails the timeliness requirement**.
- If `order_id` is mislinked to another customer, low latency still cannot save the quality of the customer support outcome.

Therefore, you should not compute a single composite quality score and conclude the data is good for every need. Severe errors in critical fields can be masked by a high average score.

### From Purpose to Verifiable Criteria

A practical workflow should move from business decisions to measurements:

```mermaid
flowchart LR
    A[Decision / task to support] --> B[Key entities and data fields]
    B --> C[Quality dimensions and rules]
    C --> D[Metrics, thresholds, measurement timing]
    D --> E[Action on violation]
    E --> F[Monitoring and improvement]
```

For example: “Do not re-send a payment request for an already paid order” leads to requirements for accurate `order_id` identification, consistent payment status, no duplicate payment records, and sufficiently fresh status data. These are testable quality requirements, rather than a vague statement like “the data must be clean.”

## 3. The Six Core Data Quality Dimensions

| Dimension | Meaning | Rule Example | Metric Example |
| --- | --- | --- | --- |
| **Completeness** | Is all required data present within the scope of use? | A paid order must have `order_id` and `total_amount`; non-applicable items are excluded from the denominator if specified. | Percentage of records with a valid presence of `order_id`. |
| **Validity** | Do values conform to defined domains, formats, and rules? | `currency` is in the supported list; `total_amount >= 0` for regular sales orders. | Percentage of records satisfying the validity rule set. |
| **Accuracy** | Does data reflect reality or an authoritative reference source? | Payment amount matches confirmed data from the payment gateway/ledger. | Percentage of transactions matching reconciliation within allowed tolerance. |
| **Consistency** | Do representations of the same fact not contradict each other within or between systems? | `status = 'PAID'` must align with the confirmed payment transaction status. | Percentage of records without cross-source contradictions. |
| **Uniqueness** | Is an entity or event not unintentionally recorded multiple times? | For a table with one row per order, `order_id` is unique; for a line-item table, key `(order_id, line_id)` must be used. | Percentage of duplicate rows beyond the first record per key. |
| **Timeliness** | Is data available and updated on time relative to the task? | Event stream reaches the fraud check system within 2 minutes of `ordered_at`. | Percentage of events arriving within SLA; p95/p99 latency. |

### Distinguishing Easily Confused Dimensions

**Valid does not mean accurate.** `total_amount = 500000` is a positive number and may be completely valid, yet if the buyer only paid `50000`, the data is still wrong. Assessing accuracy usually requires a trustworthy reference source, such as confirmed source transaction data. If no reference source exists, explicitly state “accuracy not yet assessable” instead of claiming “100% accurate.”

**Complete does not mean filling every cell.** `paid_at` may be null when an order is unpaid, but is required once the order is paid. Missing-value rules must consider business conditions; some `NULL` values are valid by design. Also distinguish empty values, whitespace-only strings, placeholder codes like `UNKNOWN`, and non-applicable fields.

**Consistent does not mean unique.** Two records with duplicate `order_id` values but different `status` values cause both uniqueness and consistency problems. Deduplication only solves part of it; you still need to determine which status is correct based on source and update time.

**Timeliness is not just “recent” data.** Two timestamps must be defined for measurement: when the event occurred, when the source updated, when it was ingested, or when it became available to consumers. Different types of latency can yield different conclusions; time zones and system clocks must be standardized.

## 4. Measuring Quality: Units, Denominators, and Thresholds

Quality evaluation can occur at the **field/cell**, **record**, **dataset**, and **pipeline** levels. A metric is only meaningful when its scope, conditions, and formula are clearly stated.

For example, with 10,000 orders selected in a measurement period:

- 100 rows are missing `order_id` under the mandatory rule: **`order_id` completeness rate = (10,000 − 100) / 10,000 = 99%**.
- 30 extra duplicate rows beyond the first row per order key: **duplicate row rate = 30 / 10,000 = 0.3%**.
- 200 events arrived later than the 2-minute threshold or had invalid timestamps per measurement convention: **timeliness rate = (10,000 − 200) / 10,000 = 98%**.

These three rates describe **three different issues**. You cannot sum the failing row counts to deduce the total number of defective rows without knowing whether a single row violated multiple rules.

A good metric specification should clearly state:

| Component | Example |
| --- | --- |
| **Target, denominator** | New orders within the check scope in a 15-minute window, including erroneous records. |
| **Pass criteria** | `order_id` is not `NULL` and not a whitespace-only string. |
| **Measurement method** | Passing rows / total rows in scope × 100%. |
| **Threshold and priority** | 100% for the order key in the payment collection flow; thresholds must be approved by the consumer side. |
| **Timing and owner** | Measured after staging ingestion; the pipeline team owns alerting. |
| **Failure handling** | Quarantine rows missing keys, block writes to the billing table, raise an investigation alert. |

**There is no universal threshold** such as “98% is good data.” For a payment process, 0.1% of records having wrong amounts may be unacceptable; for a non-critical trend report, partially missing data that is clearly disclosed may still be usable. Metrics must drive concrete decisions: proceed, proceed with warning, partially quarantine, or halt publishing.

## 5. Data Profiling and Rule Definition Examples in SQL

Suppose the PostgreSQL table `staging_orders` has the following columns:

```text
order_id TEXT
customer_id TEXT
total_amount NUMERIC(12,2)
currency TEXT
status TEXT
ordered_at TIMESTAMPTZ
ingested_at TIMESTAMPTZ
```

First, use **data profiling** to measure the current state. The example below evaluates key presence, amount/currency validity, on-time arrival rate against the **2-minute fraud stream threshold**, and duplicate rows by `order_id`:

```sql
WITH profile AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (
            WHERE order_id IS NULL OR BTRIM(order_id) = ''
        ) AS missing_id_rows,
        COUNT(*) FILTER (
            WHERE total_amount IS NULL
               OR total_amount < 0
               OR currency IS NULL
               OR currency NOT IN ('VND', 'USD')
        ) AS invalid_value_rows,
        COUNT(*) FILTER (
            WHERE ordered_at IS NULL
               OR ingested_at IS NULL
               OR ingested_at < ordered_at
               OR ingested_at > ordered_at + INTERVAL '2 minutes'
        ) AS late_or_bad_time_rows
    FROM staging_orders
), duplicates AS (
    SELECT COALESCE(SUM(group_count - 1), 0) AS extra_duplicate_rows
    FROM (
        SELECT COUNT(*) AS group_count
        FROM staging_orders
        WHERE order_id IS NOT NULL AND BTRIM(order_id) <> ''
        GROUP BY order_id
        HAVING COUNT(*) > 1
    ) groups_with_duplicates
)
SELECT
    p.total_rows,
    p.missing_id_rows,
    p.invalid_value_rows,
    p.late_or_bad_time_rows,
    d.extra_duplicate_rows,
    ROUND(100.0 * (p.total_rows - p.missing_id_rows)
          / NULLIF(p.total_rows, 0), 2) AS order_id_completeness_pct,
    ROUND(100.0 * (p.total_rows - p.late_or_bad_time_rows)
          / NULLIF(p.total_rows, 0), 2) AS timeliness_pct
FROM profile p
CROSS JOIN duplicates d;
```

**How to interpret the results and their limitations:**

- `missing_id_rows` identifies completeness issues; `invalid_value_rows` measures a **selected set of validity rules** and does not cover all business logic.
- `extra_duplicate_rows` counts excess rows after keeping one row per identical key group. The key must be chosen based on the data model; rows with empty `order_id` are counted under completeness rather than treated as duplicates of each other.
- `timeliness_pct` treats missing timestamps, abnormal time ordering, and delays over 2 minutes as failures. A `NULL` value when there are no records (`total_rows = 0`) means **insufficient data to compute**, not 100% pass.
- This SQL **does not verify accuracy**: `total_amount` and payment status must be reconciled against an authoritative source system. The non-negative amount rule also needs adjustment if the system represents refunds as negative numbers.

Data profiling typically precedes threshold setting: measuring `NULL` rates, top frequent values, amount distributions, record age, and duplicate rates by source or time slot. Only then are expected levels established according to business needs and monitored over time. A sudden anomaly rate, even before crossing a hard threshold, can still signal an issue in the pipeline or data source.

## 6. Record-Level Validation in Java and Handling Erroneous Data

At ingestion or event processing, Java can apply the same defined rules. The simple example below returns a **list of error codes** so you know why a record needs review:

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

record Order(String orderId, BigDecimal totalAmount,
             Instant orderedAt, Instant ingestedAt) {}

class OrderQualityRules {
    static List<String> checkFraudStream(Order order) {
        List<String> errors = new ArrayList<>();

        if (order.orderId() == null || order.orderId().isBlank()) {
            errors.add("MISSING_ORDER_ID");
        }
        if (order.totalAmount() == null
                || order.totalAmount().signum() < 0) {
            errors.add("INVALID_TOTAL_AMOUNT");
        }
        if (order.orderedAt() == null || order.ingestedAt() == null) {
            errors.add("MISSING_TIMESTAMP");
        } else {
            Duration delay = Duration.between(
                    order.orderedAt(), order.ingestedAt());
            if (delay.isNegative() || delay.compareTo(Duration.ofMinutes(2)) > 0) {
                errors.add("TIMELINESS_VIOLATION");
            }
        }
        return errors;
    }
}
```

This is a **single-record** check. Detecting duplicate orders requires shared state such as a database unique key or a store of processed keys; checking accuracy requires comparing against source documents/transactions. Do not infer all six quality dimensions from a single `validate` function.

When a record violates rules, handling depends on the purpose:

1. **Classification:** tag the rule code, severity, source, and detection time; retain the raw record for traceability.
2. **Action decision:** block dangerous rows, route to *quarantine*, request source correction, or let it pass with a warning flag if approved by the business.
3. **Remediation and replay:** investigate the root cause, fix at the source when possible, re-validate, and *reprocess/backfill* without creating duplicate records.
4. **Monitoring:** store received/passed/failed row counts, rule failure rates, latency over time, originating source, and rule version; alert on threshold breaches or abnormal fluctuations.

Do not automatically replace erroneous values with `0`, silently drop broken records, or assign a default status to “beautify” metrics: those practices mask errors and distort decisions. Data quality must be managed end-to-end across the pipeline, from ingestion all the way to the datasets users actually query.

## 7. Case Study Exercise

In a check window there are **1,000 orders**. Profiling results show:

- 12 rows are missing `order_id` under the mandatory rule.
- 8 extra rows due to duplicate order keys, with key-missing rows already excluded from the duplicate check.
- 90 rows have ingestion timestamps later than 2 minutes or invalid timestamps.

**Questions:**

1. Calculate the `order_id` completeness rate, duplicate row rate, and timeliness rate for the fraud detection stream.
2. Can we conclude there are exactly `12 + 8 + 90 = 110` distinct erroneous rows? Why?
3. If the same dataset is used for next-day revenue reporting, can we automatically treat the 90 “late” rows as failed?

**Suggested Answers:**

1. `order_id` completeness = `(1,000 − 12) / 1,000 = 98.8%`; duplicate row rate = `8 / 1,000 = 0.8%`; timeliness = `(1,000 − 90) / 1,000 = 91%` under the 2-minute rule.
2. **No.** A single row can have both a duplicate key and a late arrival; without information on the overlap between error groups, you cannot compute the number of distinct erroneous rows by summing.
3. **No.** Revenue reporting has its own data cutoff deadline, valid-transaction rules, and reconciliation checks. The 2-minute threshold was set for fraud detection and does not automatically carry over to another use case.

## Key Takeaways

- Data quality means **trustworthy enough for a defined purpose**, not merely well-formatted.
- The six dimensions—**completeness, validity, accuracy, consistency, uniqueness, timeliness**—examine different failure modes; one check does not prove all of them.
- Every rule needs a **target, denominator, measurement method, threshold, owner, and violation action**.
- SQL supports profiling and metric measurement; Java supports in-stream record checks; reconciliation against an authoritative source is required to draw conclusions about accuracy.
- Quality monitoring and handling of erroneous records must be tied to business decisions, pipeline latency, and data traceability and remediation capabilities.
