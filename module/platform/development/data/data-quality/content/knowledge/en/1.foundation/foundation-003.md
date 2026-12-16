# The Quality Lifecycle from Data Collection to Consumption

## 1. Why Must Data Quality Be Managed Across the Entire Lifecycle?

In a data system, records travel from applications, services, or source files through multiple stages: **collection → raw storage → validation → transformation → publishing → consumption**. Errors can arise at any stage. A `total_amount` field typed as `DECIMAL` can still hold negative values; a properly formatted order ID can still be sent twice; a structurally valid table can still update hours late and make a report miss its window.

**Data Quality** is the degree to which data satisfies defined requirements for use. Therefore, quality assessment does not stop at format or schema checks, but must examine at least six dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Dimensions may vary in priority across transactional data, analytical data, and API-serving data.

Running example throughout this lesson: a business receives orders from a sales system, syncs them to a data warehouse, and feeds a revenue dashboard. An order missing `customer_id` can skew customer analytics; `total_amount` mismatching line-item details distorts revenue; duplicated orders artificially inflate order volume; late orders cause the dashboard to display stale figures.

### Six Quality Dimensions and How to Recognize Them

| Quality Dimension | Question to Answer | Rule / Measurement Example |
|---|---|---|
| **Completeness** | Are required values present? | Percentage of orders with `order_id`, `customer_id`; days missing an expected file. |
| **Validity** | Do values match types, domains, and business rules? | `total_amount >= 0`; `currency` in supported set; `ordered_at` not too far in the future. |
| **Accuracy** | Do values reflect reality or a trusted reference source? | Total matches invoice/receipt; address verified against validated data. |
| **Consistency** | Do representations of the same fact align? | Order status in sales system and data warehouse map consistently; order total matches sum of details per agreed formula. |
| **Uniqueness** | Are there duplicate records representing the same entity/event? | No two active orders share the same business key `(source_system, order_id)` in a snapshot. |
| **Timeliness** | Does data arrive and get published on time for use? | 95% of order changes ingested within 30 minutes; reporting table refreshed before 08:00. |

A **valid** value is not necessarily **accurate**: `total_amount = 500000` is domain-valid, but wrong if the confirmed invoice is `450000`. A **complete** value is not necessarily meaningful either: the string `N/A` is a present value but cannot count as a valid customer ID. Exceptions must be clearly defined before measuring.

## 2. Data Quality Lifecycle Diagram

```mermaid
flowchart LR
    A[Source systems] --> B[Collection and contract check]
    B --> C[Immutable Raw / Landing]
    C --> D[Profiling and rule evaluation]
    D -->|Meets threshold| E[Standardization, transformation, reconciliation]
    D -->|Violates| Q[Quarantine: store errors and assign handling]
    Q -->|Fix source / fix rule / replay| D
    E --> F[Curated / Data Product]
    F --> G[BI, APIs, models, and consumers]
    G -. Quality feedback .-> A
    D -. Metrics and alerts .-> M[DQ monitoring and lineage]
    F -. Metrics and alerts .-> M
    M -. Investigate, tune thresholds .-> B
```

Checkpoints can run in streams, in batches, on table writes, and periodically after publishing. **Not every error should halt the pipeline**: a violation on a mandatory order key is usually far more severe than a missing optional description field. Blocking, quarantining, or merely alerting must be based on business impact.

| Stage | Activities and Controls | Evidence to Retain |
|---|---|---|
| **1. Source and data contract** | Agree on field definitions, keys, allowed latency, owners, and schema changes. | Data contract, data dictionary, rule versions, SLA/SLO. |
| **2. Collection (ingestion)** | Check file/batch arrival completeness, schema compatibility, source keys, timestamps, record counts, and delivery errors. | `batch_id`, `source_system`, receipt time, manifest, row count, checksum if available. |
| **3. Raw / landing** | Keep original copy for investigation and replay; partition by source and time; record lineage metadata. | Source payload, storage path, schema version, input trace. |
| **4. Profiling and rule checks** | Measure null rates, distributions, ranges, outliers, duplicate keys, period-over-period variance. | Batch-level metrics, violations tagged with `rule_id`, controlled error samples. |
| **5. Cleaning and transformation** | Standardize units/time/status codes; consolidate keys; verify correctness of joins and aggregations. | Mapping rules, lookup tables, pre/post-transform deltas. |
| **6. Publishing (serving)** | Enforce minimum quality before exposing curated tables to BI/APIs; confirm freshness and reconciliation figures. | Quality gate results, data version, publish timestamp. |
| **7. Consumption and feedback** | Track wrong-report incidents, anomalous analytics results; trace back to source and refine rules. | Incident, impact, resolution time, preventive actions. |

**Note:** immutable raw storage means preserving evidence and reprocessing capability; it does not mean retaining sensitive data indefinitely. Access controls, sensitive-data masking, and system retention/deletion policies still apply.

## 3. Starting from Intended Use and Data Contracts

Before writing SQL or Java, the producer and consumer teams agree on a **data contract**: what each field means, when nulls are allowed, what units apply, what the business key is, when data is considered up to date, and what the system must do upon violation.

Example contract for an order staging table (PostgreSQL):

| Field | Meaning and Convention | Suggested Rule |
|---|---|---|
| `batch_id` | Collection batch; used for tracing and replay. | Required, non-empty. |
| `source_system` | Originating order system. | Required, belongs to approved source catalog. |
| `order_id` | Order key in the source system. | Non-null/non-whitespace; unique within defined key scope. |
| `customer_id` | Customer key. | Required for registered orders; guest orders need a separate convention. |
| `ordered_at` | Order placement timestamp. | Valid timestamp, standardized time zone; check correlation with ingestion time. |
| `total_amount` | Total amount per business definition. | Exact decimal, `>= 0`; reconcile against tax/discount/fee rules. |
| `currency` | Currency code. | In supported list; never implicitly convert currencies. |
| `source_updated_at` | Latest update time at source. | Required to measure change latency. |
| `ingested_at` | Time target system received the record. | Recorded at ingestion; standardized to UTC. |

Suppose `staging_orders` stores **one snapshot per batch** with the fields above. In this example, `(source_system, order_id)` must be unique **within the same batch**. For CDC (Change Data Capture) systems containing multiple versions of an order, the grain must change to `(source_system, order_id, source_version)` or the current active record must be selected before evaluating duplicates; valid updates must not be flagged as errors.

The contract must also designate **owners**: the source team is responsible for fixing generated data; the platform team is responsible for ingesting, storing, and running rules; the data owner/analyst confirms business meaning and reporting impact. The thresholds below are illustrative examples and must be calibrated to actual SLAs.

## 4. Data Profiling: Knowing What Data Looks Like Before Setting Thresholds

**Profiling** explores the actual structure and distribution of data. It identifies null values, error patterns, outliers, status frequencies, time ranges, amount distributions, key duplication, and batch-to-batch fluctuations. Rules easily trigger false alarms if built purely on assumptions without inspecting source data.

Concise workflow for a batch:

1. Identify **grain** (each row is an order, event, or change version), time range, and evaluated population.
2. Check incoming row count, null/whitespace rates, code distributions, and boundary values; compare against equivalent historical baselines.
3. Check duplicates by **business key**, not entire row content.
4. Record results with `batch_id`, rule version, and execution time for longitudinal comparison.

Basic SQL profiling example:

```sql
-- PostgreSQL; :batch_id is a parameter passed by the job.
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE order_id IS NULL OR BTRIM(order_id) = ''
    ) AS missing_order_id,
    COUNT(*) FILTER (WHERE total_amount IS NULL) AS missing_amount,
    COUNT(*) FILTER (WHERE total_amount < 0) AS negative_amount,
    MIN(ordered_at) AS min_ordered_at,
    MAX(ordered_at) AS max_ordered_at,
    MIN(total_amount) AS min_amount,
    MAX(total_amount) AS max_amount
FROM staging_orders
WHERE batch_id = :batch_id;

-- Keys appearing multiple times in the same snapshot.
SELECT source_system, order_id, COUNT(*) AS occurrences
FROM staging_orders
WHERE batch_id = :batch_id
  AND order_id IS NOT NULL
  AND BTRIM(order_id) <> ''
GROUP BY source_system, order_id
HAVING COUNT(*) > 1;
```

When encountering abnormally large values, do not immediately assume they are errors: they may be valid enterprise orders. **Anomaly detection** provides an investigation signal, whereas concluding **accuracy** requires reconciling against receipts or an independent source. Also never compute rates on already-filtered clean data to prove inputs have high quality; always retain the input denominator.

## 5. Defining Rules, Metrics, and Quality Gates

A **DQ rule** needs at least: a stable rule ID, quality dimension, applicable record set, check expression, severity, remediation action, owner, threshold, and version. A **DQ metric** aggregates results across multiple records—for example, percentage of orders with valid keys or on-time arrival rate.

Common formulas:

\[
\text{Completeness(\%)} = 100\times\frac{\text{records with valid presence of required value}}{\text{records required to have that value}}
\]

\[
\text{Error rate(\%)} = 100\times\frac{\text{records with at least one in-scope error}}{\text{total input records in scope}}
\]

For uniqueness, clearly state whether you are measuring **percentage of rows belonging to unique keys** or **percentage of duplicated keys**; the two metrics have different denominators. Accuracy usually requires reconciliation evidence and cannot be inferred from schema-compliance rates.

Measure a batch directly with SQL (using `CASE` so null values count as failed):

```sql
WITH scoped AS (
    SELECT
        o.*,
        COUNT(*) OVER (
            PARTITION BY source_system, order_id
        ) AS key_occurrences
    FROM staging_orders AS o
    WHERE batch_id = :batch_id
), checks AS (
    SELECT
        order_id IS NOT NULL AND BTRIM(order_id) <> '' AS has_order_id,
        customer_id IS NOT NULL AND BTRIM(customer_id) <> '' AS has_customer,
        total_amount IS NOT NULL AND total_amount >= 0
            AND currency IN ('VND', 'USD') AS valid_amount_currency,
        order_id IS NOT NULL AND BTRIM(order_id) <> ''
            AND key_occurrences = 1 AS unique_order_key,
        source_updated_at IS NOT NULL
            AND ingested_at >= source_updated_at
            AND ingested_at - source_updated_at <= INTERVAL '30 minutes'
            AS ingested_on_time
    FROM scoped
)
SELECT
    COUNT(*) AS total_rows,
    ROUND(100.0 * AVG(CASE WHEN has_order_id THEN 1 ELSE 0 END), 2)
        AS order_id_completeness_pct,
    ROUND(100.0 * AVG(CASE WHEN has_customer THEN 1 ELSE 0 END), 2)
        AS customer_completeness_pct,
    ROUND(100.0 * AVG(CASE WHEN valid_amount_currency THEN 1 ELSE 0 END), 2)
        AS validity_pct,
    ROUND(100.0 * AVG(CASE WHEN unique_order_key THEN 1 ELSE 0 END), 2)
        AS unique_key_row_pct,
    ROUND(100.0 * AVG(CASE WHEN ingested_on_time THEN 1 ELSE 0 END), 2)
        AS timeliness_pct
FROM checks;
```

The query returns **one row with `total_rows = 0` and `NULL` percentages** if the batch has no data. This is a distinct signal of **missing batch / missing data**—never coerce `NULL` rates to 100%. `ingested_on_time` measures **lag from source update to ingestion**, not dashboard latency; source and target clocks must be synchronized and a clock-skew handling policy must exist.

Example threshold set for a near-real-time revenue dashboard:

| Rule ID | Condition, Measurement | Example Threshold | On Violation |
|---|---|---|---|
| `DQ-001` | `order_id` present on applicable orders | 100% | Block erroneous records, request source fix. |
| `DQ-002` | `total_amount >= 0` and currency supported | >= 99.9% | Quarantine invalid records, alert by rate. |
| `DQ-003` | Order key unique within snapshot | 100% | Block publishing if duplicates cannot be resolved. |
| `DQ-004` | Ingestion time minus source update time <= 30 minutes | >= 95% | Alert on latency, inspect ingestion. |
| `DQ-005` | Variance between order total and details (per standard definition) | <= 0.01 currency units per order | Block unreconciled orders. |
| `DQ-006` | Batch arrives on schedule with expected volume | Per manifest and source schedule | Block certifying refreshed table as complete. |

A single row can violate multiple rules. Therefore **per-rule error rates do not sum to the overall erroneous-record rate**; distinct records must be counted when calculating the aggregate rate. For currency data, tolerance thresholds should follow each currency's precision or agreed rounding rules.

## 6. Checks During Transformation: Consistency and Accuracy

During joins, aggregations, and unit conversions, data can drift even when every source record is valid. Essential checks include **pre/post-join row counts**, unmatched keys, status distributions after mapping, pre/post totals, and parent–child referential integrity.

Example reconciling order `total_amount` against `order_lines`. **Business assumption for this example only**: order total equals the sum of `(quantity × unit_price − discount_amount)` across lines, excluding taxes and shipping fees:

```sql
SELECT
    o.source_system,
    o.order_id,
    o.total_amount,
    SUM(l.quantity * l.unit_price - COALESCE(l.discount_amount, 0))
        AS calculated_amount
FROM curated_orders AS o
JOIN order_lines AS l
  ON l.source_system = o.source_system
 AND l.order_id = o.order_id
GROUP BY o.source_system, o.order_id, o.total_amount
HAVING ABS(
    o.total_amount
    - SUM(l.quantity * l.unit_price - COALESCE(l.discount_amount, 0))
) > 0.01;
```

The query returns orders with significant total discrepancies. However, you must **separately check orders without line items**, `NULL` values, negative quantities/unit prices, and multi-version detail records; `INNER JOIN` silently excludes orders with no matching lines. This reconciliation proves **consistency under the chosen formula**; proving **real-world accuracy** requires an additional trustworthy source such as issued invoices or reconciled payment transactions.

For continuously updated pipelines, distinguish **late** records from **wrong** records. An order placed at 09:00 arriving at 09:45 may be completely accurate in content yet violate a 30-minute SLA. Windowing, watermarks, and late-data wait rules must align across batch, streaming, and dashboards.

## 7. Quality Controls at the Application Layer with Java

SQL suits large-set checks and multi-table reconciliation; Java is useful when validating immediately upon message/API arrival or during record-by-record processing. The Java 17 example below returns a list of **error codes** so the pipeline can route records appropriately. This is a record-level check; **uniqueness** still requires checking against stored state/keys or the dataset, and **accuracy** requires a reconciliation source.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public class OrderQualityRules {
    public record Order(
        String orderId,
        BigDecimal totalAmount,
        String currency,
        Instant sourceUpdatedAt,
        Instant ingestedAt
    ) {}

    public static List<String> validate(Order order) {
        List<String> errors = new ArrayList<>();

        if (order.orderId() == null || order.orderId().isBlank()) {
            errors.add("DQ-001:MISSING_ORDER_ID");
        }
        if (order.totalAmount() == null
                || order.totalAmount().signum() < 0
                || order.currency() == null
                || !Set.of("VND", "USD").contains(order.currency())) {
            errors.add("DQ-002:INVALID_AMOUNT_OR_CURRENCY");
        }

        if (order.sourceUpdatedAt() == null || order.ingestedAt() == null
                || order.ingestedAt().isBefore(order.sourceUpdatedAt())
                || Duration.between(order.sourceUpdatedAt(), order.ingestedAt())
                    .compareTo(Duration.ofMinutes(30)) > 0) {
            errors.add("DQ-004:LATE_OR_INVALID_TIMESTAMP");
        }
        return errors;
    }
}
```

When integrating, the service should pass metadata `batch_id`, `source_system`, `rule_version`, record key, and trace ID; log structured errors rather than free-text strings. **Do not use `double` for monetary reconciliation**: `BigDecimal` with agreed scale/rounding rules is appropriate. Checking `currency == null` before set lookup safely handles missing values as well.

## 8. Anomaly Detection and Pipeline Quality Monitoring

Alongside static rules, the system needs to detect **anomalies over time**: sudden drops in order volume, rising null rates, unusual transaction amounts, prolonged latency, or spikes in duplicate orders after a release. You can start with simple thresholds or statistical baselines, then apply advanced techniques once sufficient history exists.

For example, hourly order volume normally hovers around 1,000 but suddenly drops to 50: this is an investigation signal. However, it could be due to a holiday, off-hours, or scheduled maintenance. Baselines should separate **day of week, hour of day, source, and seasonality**; never automatically fix or delete orders just because a data point looks unusual.

A minimal monitoring metric set:

- **Volume:** records received/accepted/quarantined compared against manifests and expected arrival schedules.
- **Quality:** missing-required-field rates, duplicate keys, violation rates per `rule_id`, monetary reconciliation errors.
- **Freshness:** `max(source_updated_at)`, `max(ingested_at)`, latest publish timestamp, and percentile latencies (e.g., p95) rather than averages alone.
- **Pipeline health:** runtime, retry counts, failed batches, queue lag, schema/contract errors.
- **Consumer impact:** which period dashboards are currently serving, affected reports/APIs, volume of incorrect or missing responses.

Results should be stored by `(dataset, source_system, batch_id, rule_id, rule_version, checked_at)` along with **numerator, denominator, and threshold**. Monitoring dashboards show trends and break down severities. Alerts need **links to the batch, rule, owner, and runbook**, helping responders find the root cause rather than just receiving a “DQ failed” message.

**Two distinct freshness controls:**

1. *Ingestion lag* = `ingested_at − source_updated_at`: how long source changes take to reach the destination.
2. *Serving freshness* = age of the newest published data relative to the expected data cutoff: whether the table updated on schedule.

The two values can diverge: source data is ingested on time, yet the publishing job fails, leaving the dashboard stuck on yesterday's data. Therefore, both ends of the path must be measured.

## 9. Erroneous Record Handling, Reprocessing, and Feedback to Source

A quality handling workflow must avoid two extremes: silently dropping bad data and breaking all valid data over a minor non-critical field. Routing can be tiered by severity:

| Situation | Appropriate Handling | Pipeline Re-entry Condition |
|---|---|---|
| Missing order key, unresolvable duplicates, monetary reconciliation mismatch | Quarantine record or block affected publication. | Source confirms and fixes, or an approved remediation rule exists. |
| Unsupported currency code that can be officially mapped | Quarantine first, update tested mapping. | Replay using new `rule_version`/mapping version and verify. |
| Empty optional description field with no impact on intended use | Log warning; proceed per contract. | Monitor rate and ask owner to adjust if threshold exceeded. |
| Late batch with valid record content | Flag freshness breach; consider publishing with staleness warning. | Refresh job runs, check watermarks, rerun dependents. |

A minimal **quarantine record** includes `source_system`, `batch_id`, record key, reference to raw payload, `rule_id`, `rule_version`, detection timestamp, severity, reason, owner, resolution status, and replay count. Avoid embedding personal data directly in logs/alerts; enforce access control on raw payloads.

Typical resolution workflow: **detect → isolate and record evidence → assess impact → assign owner → fix at source or in controlled transformation → idempotent replay → re-verify → close incident**. If an error stems from a source schema change, fix it in the right place and bump the contract version; never “band-aid” by arbitrarily bypassing rules.

**Idempotency** is critical: replaying the same batch must never create extra duplicate orders or double-count revenue. Use business keys, event versions, upsert/merge mechanisms, and tracking of processed batches. Retain immutable raw data and histories of fixes/evaluations so you can explain why a report's numbers changed.

## 10. Integrated Practice Scenario with SQL and Java

Suppose batch `B-2026-12-09` has **six rows** in the snapshot: two rows share key `(POS, A1001)`; order `A1002` has a negative total; order `A1003` lacks `customer_id`; order `A1004` was ingested 45 minutes after source update time; order `A1005` passes all checks above. Assuming remaining fields are valid, expected results are:

| Metric | Illustrative Result | Interpretation |
|---|---:|---|
| Total input rows | 6 | Denominator for row-level rates. |
| `order_id` present | 6/6 = 100% | Despite two duplicate rows, order IDs are present. |
| `customer_id` present | 5/6 ≈ 83.33% | Only `A1003` is missing. |
| Valid `total_amount` and `currency` | 5/6 ≈ 83.33% | `A1002` has a negative amount. |
| Rows with unique key in snapshot | 4/6 ≈ 66.67% | Both `A1001` rows violate uniqueness. |
| Ingested within 30 minutes | 5/6 ≈ 83.33% | `A1004` is 45 minutes late. |

**Exercises:**

1. Write SQL outputting `batch_id`, `source_system`, `order_id`, `rule_id` for violations `DQ-001` through `DQ-004` and insert them into an error-management table, ensuring one order can hold multiple error codes.
2. Build a quality gate: do not publish orders missing keys, having negative amounts, or unresolvable duplicates; late orders must appear in freshness alerts. Identify which rules are **row-level** and which are **batch-level**.
3. Write a Java function taking a parsed record and returning a list of violations; test three cases: blank `orderId`, `totalAmount = -1`, and `ingestedAt` 31 minutes late.
4. Suppose the next day's batch has `total_rows = 0`. Explain why you cannot conclude 100% quality and propose a **missing batch** alert.
5. Describe how to recover the two `A1001` records: you must check whether it is a duplicate-send bug or two valid CDC versions before applying a merge strategy.

**Completion criteria:** state grain and denominators explicitly, identify all seeded errors accurately, do not merge late-arrival issues with content errors, log full evidence for each check, and ensure no new duplicates appear after replay.

## 11. Common Pitfalls and Operational Principles

- **Checking only schema:** type-valid data can still be wrong in business logic, real-world value, and timing.
- **Auto-fixing without audit trail:** replacing `NULL` with 0 or arbitrarily dropping duplicates loses information and hides root causes.
- **Wrong denominators:** computing rates only over “clean” rows creates artificially rosy metrics; absent batches must be detected separately.
- **Confusing latency with accuracy:** late data does not imply wrong content; on-time data can still be inaccurate.
- **Measuring uniqueness at the wrong grain:** multiple update events for the same order are valid if the data contract defines event/version grain.
- **Putting all errors under one threshold:** transaction-key errors, optional-attribute errors, and statistical anomalies require different responses.
- **No owner or feedback loop:** dashboards alerting endlessly without a resolving team will never improve source quality.

For stable operations, each critical dataset should have a contract, versioned rule catalog, profiling baseline, quality gate, error/quarantine table, monitoring metrics, owner, and runbook. When discrepancies appear at consumption, trace **lineage** back to transforms, batches, and source systems; use findings to add checks at the earliest point where errors can be caught. That is how a **closed-loop quality lifecycle** is built: quality is measured, controlled, remediated, and continuously improved from data creation to decision-making.
