# Core Terminology and Learning Sequence for Data Quality

## 1. Objectives and Context

**Data Quality** is the degree to which data is fit for use for a specific purpose. A table can have valid data types and execute queries without errors yet still drive wrong decisions: revenue doubled by duplicate orders, customers lacking identifiers, or reports updated too late.

In the **DATA_QUALITY** module, learners evaluate quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; then practice **data profiling**, rule and metric design, anomaly detection, erroneous-record handling, pipeline monitoring, and implementing controls in **SQL/Java**. This foundational lesson provides a shared vocabulary and a learning sequence from understanding data to operating quality controls.

After this lesson, you will be able to:

- Distinguish commonly conflated concepts: *schema validation*, *data profiling*, *data quality rule*, *metric*, *threshold*, *anomaly*, and *incident*.
- Explain the six quality dimensions, select measurement methods, and point out what a check **does not** prove.
- Recognize operational concepts such as *data lineage*, *freshness*, *data contract*, *quarantine*, and *SLA/SLO*.
- Order work properly: understand needs → profile data → define rules → measure → handle errors → monitor and improve.

Running example: a sales system logs orders into `stg_orders`, then a pipeline aggregates revenue hourly. The table has columns `order_id`, `customer_id`, `total_amount`, `status`, `created_at`, `paid_at`, and `ingested_at`. Some checks need only the table itself; others must reconcile against source systems or business rules.

## 2. Essential Terminology

### 2.1. Data and Business Context

| Term | Meaning | Order Data Example |
|---|---|---|
| **Dataset / data table** | A collection of records managed or processed together. | `stg_orders` holds order data loaded into the data warehouse. |
| **Record / row** | One unit of observation; must define what each row represents. | Does one row represent **one order**, or one order status update? |
| **Field / column** | An attribute of a record. | `total_amount` is the order's monetary total. |
| **Schema** | Column names, data types, and structural constraints. | `total_amount` of type `DECIMAL`, `created_at` of timestamp type. |
| **Grain** | The level of detail that **one record** represents. | One row per `order_id`, distinct from one row per `(order_id, status_change_time)`. |
| **Business key** | Field or set of fields identifying an entity by business convention. | `order_id` may be unique in one system; multi-system setups may need `(source_system, order_id)`. |
| **Null / missing / blank** | `NULL` is an absent value in SQL; empty string `''` or whitespace-only strings may also count as missing depending on the field. | `customer_id = NULL` and `customer_id = '  '` can both violate a required rule. |
| **Reference data** | Authoritative catalog used for validation or lookup. | Allowed status list: `NEW`, `PAID`, `CANCELLED`. |
| **Source of truth** | The system an organization agrees is authoritative on conflicts, per **attribute and purpose**. | Payment system is the source of truth to confirm actual collected amounts. |
| **Metadata / data lineage** | Metadata describes data; lineage records where data came from and which steps transformed it. | `payment_events` → aggregation processing → `stg_orders` → revenue report table. |

The most important starting point is **grain**. If `stg_orders` holds multiple status events for the same order, seeing `order_id` appear repeatedly does not automatically prove duplicate data. Define grain before choosing unique keys or summing revenue.

### 2.2. Checking, Measuring, and Operations

| Term | Meaning | Question to Answer |
|---|---|---|
| **Data profiling** | Exploring distributions, counts, null rates, distinct values, numeric ranges, string lengths, and update frequencies to understand actual data. | What patterns and anomalies currently exist in the data? |
| **Data quality dimension** | A facet used to assess data, such as completeness or uniqueness. | Which aspect of quality are we measuring? |
| **Data quality rule** | A testable condition derived from data semantics or business requirements. | Does `status = 'PAID'` require `paid_at` to be non-null? |
| **Validation / check** | Execution of a rule over a record, dataset, or across multiple systems. | Is the rule satisfied in this run? |
| **Metric / KPI** | A quantitative measure summarizing check results. | What percentage of orders have a valid `customer_id`? |
| **Threshold** | An agreed acceptance or alerting level. | Below 99.5% completeness, do we warn or halt the pipeline? |
| **Baseline** | Distribution/behavior observed under conditions considered normal; used for longitudinal comparison. | What range does hourly record volume normally fall within? |
| **Anomaly** | Pattern deviating from expectations or baseline; an investigation signal, not necessarily an error. | Is an 80% drop in hourly orders due to a holiday? |
| **Severity** | Impact level of a violation on systems or business operations. | Does a missing order ID distort revenue or reconciliation? |
| **Quarantine** | Holding area for records failing checks for investigation, correction, or reprocessing, along with reasons. | Where are negative-amount orders held so they don't enter reports? |
| **Incident / root cause** | Quality incident affecting outputs; root cause is the mechanism creating the error, not just the symptom. | Did the error come from bad source input or a pipeline transformation? |
| **Data contract** | Agreement between data producer and consumer on schema, semantics, quality, and delivery expectations. | Who commits that `order_id` is present and data arrives by what time? |
| **SLA / SLO** | SLA is a service commitment; SLO is a measurable objective, such as update latency. Scope and application are defined by the organization. | 99% of loads completing within 15 minutes is which type of objective? |
| **Observability** | Ability to monitor pipeline health via logs, metrics, lineage, alerts, and trends over time. | Which step started the error, and which tables are affected? |

**Distinguish three levels:** a rule is what *must hold*; a check is how you *test* the rule; a metric is how you *measure outcomes* over time. Example:

> Rule: “Every order counted toward revenue must have an `order_id`.” Check: `order_id IS NOT NULL AND TRIM(order_id) <> ''`. Metric: percentage of records passing the check among orders included in reporting. Threshold: at least 99.9% per data owner's decision.

The 99.9% threshold above is illustrative only; no single threshold fits every table. Fields serving billing may require stricter demands than fields serving product recommendations.

## 3. The Six Core Dimensions of Data Quality

| Dimension | Main Question | Rule Example | Measurement / Caveat |
|---|---|---|---|
| **Completeness** | Are **contextually required** values present? | Paid orders must have `paid_at`; shippable orders must have a shipping address. | Percentage of records with required fields over **applicable records**. Do not count optional fields as errors. |
| **Validity** | Does data follow published types, domains, formats, and constraints? | `status` in allowed set; `total_amount >= 0`. | Percentage of records passing each constraint. Valid format does not guarantee real-world accuracy. |
| **Accuracy** | Do values reflect real-world events/entities? | Order total must match trusted reconciliation from payment source. | Compare with authoritative source, receipts, or verified samples; cannot be proven by regex or data types alone. |
| **Consistency** | Do related values align within a table, across tables, or across systems? | `status = 'PAID'` means `paid_at` has a value; sum of line items matches order total per rounding rules. | Percentage of relationships/reconciliations passing; requires aligned definitions and snapshot timestamps. |
| **Uniqueness** | How many entities are recorded multiple times contrary to grain and business key? | At grain “one row per order,” `order_id` appears exactly once. | Percentage of rows whose key appears once; do not treat every repetition as an error before defining grain. |
| **Timeliness** | Is data ready when needed, with acceptable latency? | Transactions must appear in reports at most 15 minutes after source confirmation. | Measure lag from event/source until data is ready; distinguish table freshness from per-record latency. |

Dimensions can overlap, yet **do not replace one another**. `total_amount = 100000` is non-negative (valid) yet may differ from the actual paid amount (inaccurate). A table with zero `NULL`s (apparently complete) can still contain duplicate or late orders.

Some frameworks add **referential integrity** (for example, `customer_id` must exist in the customer table) or **reliability** as separate dimensions. In this lesson, referential integrity can be expressed as a cross-table consistency rule; category labels matter less than measurable conditions and remediation ownership.

### 3.1. Quality Rates Need Explicit Denominators

Let \(E_r\) be the set of rows to which rule \(r\) **applies**, and \(P_r\) be the subset of those rows passing the rule:

\[
\operatorname{pass\_rate}(r)=\frac{|P_r|}{|E_r|}\times 100\%.
\]

If zero rows belong to \(E_r\), the outcome is **not evaluable** (*N/A*), never defaulted to 100%. Always store numerator, denominator, run timestamp, rule version, and evaluated dataset together.

Example across 10 in-scope records:

- 8 records have required `customer_id` → completeness of this field is **80%**.
- 9 records have non-null, non-negative `total_amount` → amount validity is **90%**.
- One pair of rows shares the same `order_id` at grain “one order one row” → 8 rows have a key appearing once, so row-level uniqueness pass rate is **80%**.

Do not multiply these three rates to create an “overall quality score” without a formal definition: a single row can violate multiple rules, measurements use different denominators, and risk levels differ. If an aggregate score is needed, the data owner must explicitly decide weights, formula, and intended use.

## 4. Data Profiling: Surveying Before Setting Thresholds

*Data profiling* uncovers actual data structure and distributions so rules are grounded in evidence. For `stg_orders`, inspect at least:

1. **Scale and history:** total row count, rows by day/hour, days with zero data.
2. **Missingness:** `NULL` rates, empty strings, suspicious default values (`'UNKNOWN'`, `'N/A'`, `0` depending on context).
3. **Distributions and domains:** top values of `status`, min/max/percentiles of `total_amount`, code lengths.
4. **Keys and relationships:** distinct value counts, duplicate key groups, orphan foreign keys.
5. **Timing:** event dates, ingestion dates, ingestion lag; inspect time zones and late-arriving records.
6. **Trends:** compare against historical data by hour, day of week, seasonality, and promotions.

The SQL examples below use **PostgreSQL**. Functions like `FILTER`, `TRIM`, `EXTRACT`, or timestamp arithmetic may need adjustments on other database engines.

```sql
-- Profile per field and status while keeping source rows intact.
SELECT
    COUNT(*) AS row_count,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL OR TRIM(customer_id) = ''
    ) AS missing_customer_count,
    COUNT(*) FILTER (
        WHERE total_amount IS NULL OR total_amount < 0
    ) AS invalid_amount_count,
    COUNT(*) FILTER (
        WHERE status IS NULL
           OR status NOT IN ('NEW', 'PAID', 'CANCELLED')
    ) AS invalid_status_count,
    MIN(created_at) AS earliest_created_at,
    MAX(created_at) AS latest_created_at,
    MAX(ingested_at) AS latest_ingested_at
FROM stg_orders;

-- Status distribution, including NULL if present.
SELECT status, COUNT(*) AS row_count
FROM stg_orders
GROUP BY status
ORDER BY row_count DESC;

-- Duplicate key groups: classified as ERRORS only when grain is one row/order_id.
SELECT order_id, COUNT(*) AS occurrences
FROM stg_orders
WHERE order_id IS NOT NULL
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY occurrences DESC, order_id;
```

Profiling results **do not automatically decide** that a rare value is wrong. A very high-value order may be completely legitimate; a new `status` may be an approved product change. Cross-check business definitions and producer updates before concluding.

## 5. From Business Expectations to Executable Rules

A quality rule should be described with at least these components:

| Component | Example |
|---|---|
| **Rule ID and version** | `DQ_ORD_001`, version 1.0 |
| **Objective / dimension** | Completeness of customer ID on orders requiring identification |
| **Applicable scope** | Rows where `status IN ('NEW', 'PAID')` in sales channels requiring accounts |
| **Pass condition** | `customer_id IS NOT NULL AND TRIM(customer_id) <> ''` |
| **Metric, denominator** | Passing rows / in-scope rows |
| **Threshold and response** | E.g., warn below 99.5%; halt report publishing below 98% per approved policy |
| **Owner and error output** | Orders data team; emit `order_id`, reason, timestamp, rule version |

**Note:** a check at ingestion time may differ from a check before report publishing. A real-time pipeline may tolerate records temporarily missing `paid_at` while payment is processing; once status transitions to `PAID`, missing `paid_at` becomes a violation. Scope and timing determine what results mean.

### 5.1. Illustrative SQL Check

The following query combines passing row counts and pass rates over the **entire** table for several simple rules. The unique `order_id` condition assumes grain “one row per order.”

```sql
WITH checked AS (
    SELECT
        order_id,
        customer_id,
        total_amount,
        status,
        paid_at,
        COUNT(*) OVER (PARTITION BY order_id) AS key_occurrences
    FROM stg_orders
)
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE customer_id IS NOT NULL AND TRIM(customer_id) <> ''
    ) AS customer_present_rows,
    COUNT(*) FILTER (
        WHERE total_amount IS NOT NULL AND total_amount >= 0
    ) AS valid_amount_rows,
    COUNT(*) FILTER (
        WHERE order_id IS NOT NULL AND key_occurrences = 1
    ) AS unique_order_rows,
    COUNT(*) FILTER (
        WHERE status = 'PAID' AND paid_at IS NULL
    ) AS paid_without_paid_at_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE customer_id IS NOT NULL AND TRIM(customer_id) <> ''
        ) / NULLIF(COUNT(*), 0), 2
    ) AS customer_completeness_pct
FROM checked;
```

If the table is empty, `NULLIF(COUNT(*), 0)` avoids division by zero and returns a `NULL` rate; monitoring should display **N/A** and have a separate check for abnormally empty tables. To verify accuracy of `total_amount`, this query **is not enough**: reconcile against amounts from an authoritative source, with rules for refunds, discounts, taxes, and timing cutoffs.

### 5.2. Illustrative Java Check

At the ingestion layer, Java can validate each record before persisting or passing it to transformation steps. Java 17 example:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

record OrderInput(String orderId, String customerId,
                  BigDecimal totalAmount, String status) {}

public class OrderQuality {
    private static final Set<String> ALLOWED_STATUSES =
            Set.of("NEW", "PAID", "CANCELLED");

    static List<String> violations(OrderInput order) {
        List<String> errors = new ArrayList<>();
        if (order.orderId() == null || order.orderId().isBlank()) {
            errors.add("DQ_ORD_ID_REQUIRED");
        }
        if (order.totalAmount() == null ||
                order.totalAmount().compareTo(BigDecimal.ZERO) < 0) {
            errors.add("DQ_ORD_AMOUNT_NON_NEGATIVE");
        }
        if (order.status() == null ||
                !ALLOWED_STATUSES.contains(order.status())) {
            errors.add("DQ_ORD_STATUS_ALLOWED");
        }
        return errors;
    }
}
```

The method returns a **list of violation codes**, allowing callers to log, quarantine, or send feedback to the source. **Dataset-wide** uniqueness cannot be properly verified by this method alone because it does not see other records; it requires a database, proper keys/constraints, or stream-processing state. An in-process `Set` is also insufficient if processing is distributed across instances or restarted for replay.

Distinguish **fail-fast** (stopping on critical errors) from **collect-errors** (gathering all errors for batch handling). Which to choose depends on business impact and latency needs; always preserve traceability of record, rule, and check version.

## 6. Freshness, Timeliness, and Anomaly Detection

**Freshness** describes how recent data is, usually measured by the latest update timestamp. **Timeliness** evaluates whether data arrives by the deadline needed for use. A recently updated (*fresh*) table can still contain events delayed by many hours; conversely, a table unchanged during the day may be normal if the source runs daily.

Two common measures:

- **Age of latest load:** `current_time - max(ingested_at)`, useful to spot stalled ingestion pipelines.
- **Per-event latency:** `ingested_at - created_at` (or a reliable source timestamp), useful to measure the percentage of records arriving within SLA. Time zones, clock skew, late windows, and the definition of `created_at` must be aligned.

```sql
-- PostgreSQL: minutes since the most recently ingested record.
SELECT
    EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MAX(ingested_at))) / 60.0
        AS minutes_since_last_ingest
FROM stg_orders;

-- Count of transactions ingested within 15 minutes, counting only rows with both timestamps.
SELECT
    COUNT(*) AS eligible_rows,
    COUNT(*) FILTER (
        WHERE ingested_at >= created_at
          AND ingested_at <= created_at + INTERVAL '15 minutes'
    ) AS on_time_rows
FROM stg_orders
WHERE created_at IS NOT NULL AND ingested_at IS NOT NULL;
```

The second query returns **counts** to compute rates over denominator `eligible_rows`; rows missing timestamps must have a **separate completeness rule**, avoiding excluding them from latency metrics and accidentally hiding errors. “15 minutes” is only an illustrative SLA to be set by real requirements.

Anomaly detection should include context: hourly row counts, null rates, error rates, duplicate key rates, status distributions, and latency. Compare against matching hour-of-day/day-of-week baselines or business events to minimize false alarms. **An anomaly is an investigation signal; a rule violation is the outcome of failing a defined condition.**

## 7. Error Handling and Monitoring in Pipelines

For a violating record, a practical workflow is:

1. **Detect and record evidence:** record ID, source, ingest time, `rule_id`, relevant values, and check outcome; avoid placing sensitive data into logs unnecessarily.
2. **Classify impact:** *blocking* errors impacting reporting/payments vs. temporarily tolerable errors with warnings; decisions rest with data owners.
3. **Quarantine / flag:** retain the original record and violation reason in an appropriate zone; never silently drop data to boost pass rates.
4. **Verify source and root cause:** bugs may stem from input data, type casts, row-multiplying joins, status handling, or schema changes.
5. **Fix at the right point:** fix source or transformation; reprocess (*replay/backfill*) **idempotently** to avoid duplicating data.
6. **Re-measure and prevent:** reconcile before/after, update regression checks, log incident, owner, and preventive actions.

For instance, doubled revenue reports can originate from a `JOIN` between orders and multiple line items. Simply adding `DISTINCT` to the report may superficially improve numbers while hiding a grain bug and dropping valid cases. Check keys, one-to-many relationships, and aggregations at the proper grain.

Overall control diagram:

```mermaid
flowchart LR
    A[Source systems] --> B[Raw data ingestion]
    B --> C[Profiling and rule checks]
    C --> D{Meets publishing criteria?}
    D -- Yes --> E[Validated table]
    D -- No --> F[Quarantine and log errors]
    F --> G[Investigate, fix, reprocess]
    G --> C
    E --> H[Reports or services]
    C --> I[Metrics, logs, alerts]
    I --> J[Monitor trends and SLA]
```

Real pipelines may allow **publishing with warnings** for minor errors. When doing so, disclose error rates, excluded record scope, and result confidence so users understand data limitations.

## 8. Recommended Learning and Practice Sequence

Do not start by writing dozens of SQL conditions before knowing what the data represents. The roadmap below moves from business meaning to operations, each stage producing verifiable deliverables:

| Stage | What to Learn and Do | Required Deliverables |
|---|---|---|
| **1. Understand context and grain** | Intended use, data sources, pipeline flow, owners, critical fields, and business keys. | Source → target diagram; grain description and risks causing bad decisions. |
| **2. Profile with SQL** | Row counts, null/blank rates, distributions, out-of-domain values, duplicate keys, time distributions. | Profiling report with queries, figures, time ranges, and initial observations. |
| **3. Choose dimensions and define rules** | Map six dimensions to business; specify applicability scope, numerator/denominator, authoritative source, thresholds, severity. | Rule catalog with `rule_id`, owner, measurement method, and response policy. |
| **4. Implement SQL/Java checks** | Check at ingestion, during transformation, and before publishing; organize results per record and per run. | Reproducible programs/queries with traceable error data. |
| **5. Handle errors and confirm root cause** | Classify, quarantine, fix at source, re-verify, safely backfill. | Incident log, error list, remediation decision, and before/after figures. |
| **6. Monitor pipelines** | Persist metrics over time, freshness, volume, drift, alerts by threshold/SLO. | Operational dashboard or report showing violations, trends, owners, and resolution time. |
| **7. Continuous improvement** | Review false positives, data contract changes, historical tests, update rules when business evolves. | Versioned rule suite and periodic review cycle. |

**Dependency order:** step 1 determines how errors are interpreted; step 2 supplies evidence; step 3 defines what must hold; step 4 enforces; steps 5 and 6 make operations controllable; step 7 keeps rules from going stale. In practice, profiling and rule tuning may iterate through multiple cycles.

### 8.1. Integrated Practice Exercise

Suppose each row of `stg_orders` corresponds to a final order; published revenue comes from `PAID` orders. Complete these tasks:

1. Write a one-sentence definition of grain and business key. Name a situation where this assumption breaks (for example, status change history).
2. Run the three profiling queries in Section 4. Identify missing values, unknown statuses, duplicate `order_id` groups, and latest update timestamp.
3. Design at least six rules, one per quality dimension. For **accuracy**, specify the real source used to reconcile amounts rather than substituting a non-negative check.
4. Pick two rules checked in SQL and one record-level rule in Java. For each rule, specify denominator, pass condition, `rule_id`, and how error records are emitted.
5. Describe handling a `PAID` record missing `paid_at`: which step detects it, impact severity, who fixes it, whether data is published, and how reprocessing works.
6. Propose at least three operational metrics: e.g., missing `customer_id` rate, duplicate key group count, age since latest load; pick illustrative thresholds and explain why.

**Completion criteria:** someone else can re-run the checks on the same data, understand why a record was flagged, know who owns remediation, and distinguish verified errors from anomalies needing investigation. A dashboard showing only green/red percentages without data or root-cause traceability does not meet this goal.

## 9. Misconceptions to Avoid

| Misconception | Correct Understanding |
|---|---|
| “Valid schema means good quality.” | Schema validation covers only part of validity; it does not prove accuracy, completeness, uniqueness, or timeliness. |
| “No `NULL`s means complete.” | Empty strings, dummy defaults, and status-conditional required fields must also be checked. |
| “Valid format means accurate in reality.” | A pattern-valid phone number can still belong to the wrong person; accuracy demands a trusted reference source. |
| “Duplicate `order_id` is always an error.” | You must know grain: an event table validly has multiple rows for the same order. |
| “Delete anomalies immediately.” | Anomalies require verification; deleting raw data can destroy evidence or skew results. |
| “A high pass rate is enough.” | You need denominators, severity, absolute error counts, trends, user impact, and time to resolve. |
| “Fixing bad records completes the job.” | Root causes must be fixed, pipelines re-verified, and reruns guaranteed not to introduce new errors. |

**Takeaway:** Data Quality is a measurable, explainable, and operational chain of work. Start from intended use and data grain; use profiling to understand reality; turn expectations into rules with denominators, authoritative sources, and owners; enforce with SQL/Java; then monitor, remediate, and improve across every pipeline run.
