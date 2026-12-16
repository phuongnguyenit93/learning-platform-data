# Detecting, Preventing, and Remediating Data Errors

## Lesson Objectives

In the **DATA_QUALITY** module, data quality is evaluated across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. A column with the right data type can still hold wrong values; a pipeline that succeeds technically can still deliver untrustworthy data to reports and applications.

After this lesson, learners will be able to:

1. Distinguish real errors, statistical anomalies, and valid business changes.
2. Use **data profiling** and measurable rules to detect errors across the six quality dimensions.
3. Place controls at source, within the pipeline, and at consumption to reduce recurring errors.
4. Quarantine, fix, replay, and reconcile erroneous data while preserving processing audit trails.
5. Implement illustrative checks in **PostgreSQL** and **Java**, while tracking error rates and latency.

## 1. Understanding Data Errors Properly

Suppose an e-commerce system moves orders from a transactional service to a data warehouse. Records contain fields: order ID, customer ID, amount, currency unit, status, order creation time, and pipeline ingestion time.

Some common scenarios:

- Empty customer ID prevents aggregating revenue by customer.
- Negative amount or status outside the allowed catalog causes the record to violate business rules.
- Order ID appears twice in the same load batch, risking double-counted total revenue.
- Order amount is 70,000 VND while payment system confirms 75,000 VND: both values are validly formatted yet at least one source does not reflect the actual transaction.
- Event created at 06:30 is processed only at 09:50: late-arriving data impacts near-real-time reports.

A **data error** is a violation of a clearly defined requirement on structure, value domain, relationship, semantics, or timing. An **anomaly** is a deviation from normal patterns requiring investigation before concluding it is an error. For example, tripled sales may result from a legitimate promotional campaign.

There is no single universal quality rule for all data. You must determine what the data is used for, who owns it, and specific acceptance criteria. `customer_id` may be mandatory for paid orders yet allowed to be null for guest shopping carts. Validation conditions must match the corresponding business state.

## 2. Six Quality Dimensions and How to Measure Them

| Dimension | Question to Answer | Rule Example | Suggested Metric |
| --- | --- | --- | --- |
| **Completeness** | Are required fields or records present? | Paid orders must have `order_id` and `customer_id`. | Percentage of records missing mandatory fields; missing partitions/days. |
| **Validity** | Do values obey domains and rules? | `amount > 0`, `status` in allowed catalog. | Percentage of records violating each rule. |
| **Accuracy** | Do values reflect reality or a verified source? | Paid amount matches transaction ledger after reconciliation. | Rate/amount variance against authoritative source. |
| **Consistency** | Do related data share one meaning without contradictions? | Currency code, status, and balances align across tables/systems at the same cutoff. | Cross-table mismatch rate, relationship violation count. |
| **Uniqueness** | Is an entity unintentionally counted as multiple records? | One `order_id` has only one current record in standardized orders table. | Duplicate key count; percentage of rows in duplicate groups. |
| **Timeliness** | Does data arrive and update early enough for use? | 99% of order events ingested within 30 minutes. | Event → ingest latency (p95/p99); table freshness; late batch count. |

Two easily confused points:

- **Valid differs from accurate**: `amount = 70000` is a valid positive number yet still wrong if the actual transaction was 75,000.
- **Field completeness differs from dataset completeness**: 0% `NULL` values does not prove all 10,000 expected orders arrived. You must compare counts by source, partition, time window, or key list.

Quality thresholds must reflect **impact severity**. A transaction missing an order ID may be a critical error blocking ingestion, while an event arriving a few minutes late may only need an alert. Never pick thresholds out of habit; base them on data-usage requirements and the cost of handling mistakes.

## 3. Detecting Errors via Data Profiling and Rule Checks

### 3.1. Start with Data Profiling

Before writing checks, observe actual data by **source, batch, time partition, and schema version**:

- **Structure:** column types, required columns, format variations, empty/`NULL` values.
- **Distribution:** min/max values, frequent values, skew, shifts relative to history.
- **Keys and relationships:** distinct keys, duplicate groups, foreign keys missing referenced objects.
- **Volume:** received record count vs. source-reported count; hourly/daily shortfalls.
- **Timing:** min/max event timestamps, latest ingest timestamp, ingest lag, update lag.

Measuring per batch prevents masking incidents: a 0.1% monthly error rate can hide a 50%-broken batch today.

### 3.2. Practice Dataset

The example below uses **PostgreSQL**. Timestamps are all in **UTC** to avoid timezone confusion; in production use `timestamptz` and document time zones, data cutoffs, and SLAs explicitly.

~~~sql
CREATE TEMP TABLE raw_orders (
    ingest_row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id      text NOT NULL,
    order_id      text,
    customer_id   text,
    amount        numeric(14, 2),
    currency      text,
    status        text,
    created_at    timestamptz,
    ingested_at   timestamptz
);

INSERT INTO raw_orders
    (batch_id, order_id, customer_id, amount, currency, status,
     created_at, ingested_at)
VALUES
    ('b001', 'ORD-001', 'CUS-01', 120000, 'VND', 'PAID',
     '2026-12-10T08:00:00Z', '2026-12-10T08:05:00Z'),
    ('b001', 'ORD-002', 'CUS-02', -50000, 'VND', 'PAID',
     '2026-12-10T08:10:00Z', '2026-12-10T08:11:00Z'),
    ('b001', 'ORD-003', 'CUS-03', 80000, 'VND', 'UNKNOWN',
     '2026-12-10T08:12:00Z', '2026-12-10T08:14:00Z'),
    ('b001', 'ORD-001', 'CUS-01', 120000, 'VND', 'PAID',
     '2026-12-10T08:00:00Z', '2026-12-10T08:05:00Z'),
    ('b001', 'ORD-004', '', 300000, 'VND', 'PAID',
     '2026-12-10T08:20:00Z', '2026-12-10T08:21:00Z'),
    ('b001', 'ORD-005', 'CUS-05', 100000, 'VND', 'PAID',
     '2026-12-10T06:30:00Z', '2026-12-10T09:50:00Z'),
    ('b001', 'ORD-006', 'CUS-06', 200000, 'VND', 'PAID',
     '2026-12-10T11:00:00Z', '2026-12-10T09:55:00Z'),
    ('b001', NULL, 'CUS-07', 90000, 'VND', 'PAID',
     '2026-12-10T09:00:00Z', '2026-12-10T09:02:00Z'),
    ('b001', 'ORD-007', 'CUS-08', 70000, 'VND', 'PAID',
     '2026-12-10T09:30:00Z', '2026-12-10T09:35:00Z');
~~~

From the raw source table, run profiling to observe missingness, value domains, and key coverage:

~~~sql
SELECT
    batch_id,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(order_id), '') IS NULL
    ) AS missing_order_id,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(customer_id), '') IS NULL
    ) AS missing_customer_id,
    COUNT(*) FILTER (
        WHERE amount IS NULL OR amount <= 0
    ) AS invalid_amount,
    COUNT(DISTINCT NULLIF(UPPER(BTRIM(order_id)), ''))
        AS distinct_nonblank_order_ids,
    MIN(created_at) AS oldest_event_time,
    MAX(ingested_at) AS latest_ingest_time
FROM raw_orders
GROUP BY batch_id;
~~~

Profiling output is a **signal** for designing rules, not an automatic verdict. For example, fewer distinct keys than total rows might reflect CDC (*change data capture*) order updates rather than duplicate bugs. You must define the *grain*: does one row represent **one current order**, **one order version**, or **one change event**?

### 3.3. Building a Check Suite with Explicit Error Codes

For this lab exercise, we stipulate each `order_id` appears **only once in batch b001**; valid statuses are `NEW`, `PAID`, `CANCELLED`; records arriving more than 30 minutes after event time are late; event timestamps more than 5 minutes ahead of the cutoff indicate clock anomalies.

~~~sql
CREATE TEMP VIEW order_violations AS
WITH tagged AS (
    SELECT
        r.*,
        COUNT(*) OVER (
            PARTITION BY batch_id, NULLIF(UPPER(BTRIM(order_id)), '')
        ) AS copies_in_batch
    FROM raw_orders r
)
SELECT ingest_row_id, batch_id, order_id, 'MISSING_ORDER_ID' AS rule_code
FROM tagged
WHERE NULLIF(BTRIM(order_id), '') IS NULL

UNION ALL
SELECT ingest_row_id, batch_id, order_id, 'MISSING_CUSTOMER_ID'
FROM tagged
WHERE NULLIF(BTRIM(customer_id), '') IS NULL

UNION ALL
SELECT ingest_row_id, batch_id, order_id, 'INVALID_AMOUNT'
FROM tagged
WHERE amount IS NULL OR amount <= 0

UNION ALL
SELECT ingest_row_id, batch_id, order_id, 'INVALID_STATUS'
FROM tagged
WHERE status IS NULL OR status NOT IN ('NEW', 'PAID', 'CANCELLED')

UNION ALL
SELECT ingest_row_id, batch_id, order_id, 'DUPLICATE_ORDER_ID'
FROM tagged
WHERE NULLIF(BTRIM(order_id), '') IS NOT NULL
  AND copies_in_batch > 1

UNION ALL
SELECT ingest_row_id, batch_id, order_id, 'MISSING_EVENT_TIME'
FROM tagged
WHERE created_at IS NULL OR ingested_at IS NULL

UNION ALL
SELECT ingest_row_id, batch_id, order_id, 'EVENT_IN_FUTURE'
FROM tagged
WHERE created_at > TIMESTAMPTZ '2026-12-10 10:05:00+00'

UNION ALL
SELECT ingest_row_id, batch_id, order_id, 'LATE_ARRIVAL'
FROM tagged
WHERE ingested_at - created_at > INTERVAL '30 minutes';
~~~

One row can violate multiple rules, so **violation count** and **bad row count** are two distinct quantities. Count both:

~~~sql
SELECT rule_code, COUNT(*) AS violations
FROM order_violations
GROUP BY rule_code
ORDER BY violations DESC, rule_code;

WITH total AS (
    SELECT COUNT(*) AS row_count FROM raw_orders
),
bad AS (
    SELECT COUNT(DISTINCT ingest_row_id) AS bad_row_count
    FROM order_violations
)
SELECT
    total.row_count,
    bad.bad_row_count,
    ROUND(100.0 * bad.bad_row_count / NULLIF(total.row_count, 0), 2)
        AS bad_row_percent
FROM total CROSS JOIN bad;
~~~

In the sample data, the duplicate-key rule flags **2 rows**, while six rules—`MISSING_ORDER_ID`, `MISSING_CUSTOMER_ID`, `INVALID_AMOUNT`, `INVALID_STATUS`, `EVENT_IN_FUTURE`, and `LATE_ARRIVAL`—flag **1 row** each. In total, **8/9 rows** have at least one error under the view's rules. `MISSING_EVENT_TIME` catches zero errors in this batch.

A temporal anomaly can stem from clock skew, re-emitted events, or retroactive entries. Especially in streaming data, late events do not mean discarding data: you may need to allow update windows and recompute results.

### 3.4. Reconciling to Detect Accuracy Errors

**Accuracy** cannot be verified with `NOT NULL`, regex, or numeric ranges alone. It requires an independent authoritative source reconciled on matching **business keys, timing, currency, units, and status**.

Suppose the payment ledger confirmed two payment amounts:

~~~sql
WITH payment_ledger(order_id, verified_paid_amount, currency) AS (
    VALUES
        ('ORD-001', 120000::numeric, 'VND'),
        ('ORD-007', 75000::numeric, 'VND')
)
SELECT
    r.ingest_row_id,
    r.order_id,
    r.amount AS order_amount,
    l.verified_paid_amount
FROM raw_orders AS r
JOIN payment_ledger AS l
  ON r.order_id = l.order_id
WHERE r.status = 'PAID'
  AND r.currency = l.currency
  AND r.amount IS DISTINCT FROM l.verified_paid_amount;
~~~

The query returns `ORD-007` because the order table records 70,000 VND while the ledger confirms 75,000 VND. This illustrates **inaccuracy**, even though the record passed type and domain checks.

In practice, confirm that the payment ledger is authoritative at the reconciliation cutoff. An `INNER JOIN` compares only matching keys; you must have **separate checks for transactions without a reconciliation match** (typically via `LEFT JOIN`/`FULL OUTER JOIN`) and handle differences caused by refunds, fees, partial payments, or sync lag.

## 4. Preventing Errors Before They Reach Consumers

Effective prevention requires layered controls, with rules **defined once and enforced appropriately at each checkpoint**.

| Checkpoint | Practice | Purpose |
| --- | --- | --- |
| **Point of origin** | Validate input, schema, domains; enforce DB keys and constraints. | Block bad data right at creation. |
| **Connectors / ingest** | Verify schema/version, required fields, timestamp formats; store source and batch metadata. | Detect contract changes and transport incidents. |
| **Raw / staging** | Store traceable original data, run profiling and rules; log errors by `rule_code`. | Preserve evidence and classify errors before transforming. |
| **Transform / curated** | Standardize units, keys, time zones; check references; deduplicate per business policy. | Produce trustworthy data for consumption. |
| **Pre-publishing** | Quality gates by severity; reconcile counts, amounts, partition completeness. | Prevent publishing broken results. |
| **Post-publishing** | Monitor freshness, distributions, violation rates; alerting and resolution workflows. | Catch late-emerging defects or checks that slipped through. |

In the standardized table, certain invariants can be locked with constraints. Example table storing **exactly one row per current order**:

~~~sql
CREATE TABLE clean_orders (
    order_id    text PRIMARY KEY,
    customer_id text NOT NULL CHECK (BTRIM(customer_id) <> ''),
    amount      numeric(14, 2) NOT NULL CHECK (amount > 0),
    currency    text NOT NULL CHECK (currency = 'VND'),
    status      text NOT NULL
                CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    created_at  timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL
);
~~~

These constraints belong on the **standardized example table**, not applied verbatim to raw: raw must retain failing rows for investigation. `PRIMARY KEY` prevents duplicates at the target, yet inputs still must be deduplicated before writing (especially if a single upsert batch carries multiple versions of one key).

Recommended preventive practices:

1. **Versioned data contracts:** define names, types, nullability, value sets, unit semantics, business keys, owners, and notice workflows for schema changes.
2. **Missing-data policy:** decide which fields can be derived, which are nullable, and which require source correction. Never fabricate dummy values to inflate completeness rates.
3. **Safe idempotent loads:** attach `event_id` or source key + version; handle retries without creating duplicate orders. For CDC, identify the latest version by event order and delete/update rules rather than blindly deleting duplicate keys.
4. **Controlled standardization:** trim whitespace, normalize currency codes, time zones, and identifiers per rules while retaining original values for reconciliation.
5. **Severity-based quality gates:** block publishing on critical failures, warn on minor deviations within approved thresholds, and track trends even when runs proceed.

Example policy for this system, to be calibrated to real SLAs:

| Rule / Rule Group | Illustrative Threshold | Action |
| --- | --- | --- |
| Missing `order_id` or `amount <= 0` on paid orders | **0 error rows** | Quarantine records, block loading into trusted revenue table. |
| Duplicate order keys outside valid versioning model | **0 duplicate keys** | Block calculations risking double-counting, investigate root cause. |
| Events arriving after 30 minutes | **< 1%** per monitoring window | Alert, re-measure lag; decide whether reports need recomputation. |
| Freshness of published data | **≤ 10 minutes** during operating hours | Alert on stalled/slow pipeline or missing new data. |

Pass rate can be calculated as `1 - distinct error rows / total checked rows`. When configuring gates, distinguish blocking errors, warnings, and issues needing investigation; avoid collapsing everything into a single quality score that discards information.

## 5. Early Validation in Java Inside the Pipeline

Records can be validated in a Java layer before writing to curated storage, using stable error codes to emit uniform quality events to monitoring.

The example below runs on **Java 17+** using only the standard library. Input timestamps are `Instant` (UTC); rules live in pure functions, making them convenient to re-run during replays:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public class OrderQualityRules {
    record Order(
        String orderId,
        String customerId,
        BigDecimal amount,
        String status,
        Instant createdAt,
        Instant ingestedAt
    ) {}

    record Issue(String code, String explanation) {}

    private static final Set<String> ALLOWED_STATUS =
        Set.of("NEW", "PAID", "CANCELLED");

    static List<Issue> validate(Order order, Instant checkedAt) {
        List<Issue> issues = new ArrayList<>();

        if (order.orderId() == null || order.orderId().isBlank()) {
            issues.add(new Issue("MISSING_ORDER_ID", "Missing order ID"));
        }
        if (order.customerId() == null || order.customerId().isBlank()) {
            issues.add(new Issue("MISSING_CUSTOMER_ID", "Missing customer ID"));
        }
        if (order.amount() == null
                || order.amount().compareTo(BigDecimal.ZERO) <= 0) {
            issues.add(new Issue("INVALID_AMOUNT", "Amount must be greater than 0"));
        }
        if (order.status() == null
                || !ALLOWED_STATUS.contains(order.status())) {
            issues.add(new Issue("INVALID_STATUS", "Invalid status"));
        }
        if (order.createdAt() == null || order.ingestedAt() == null) {
            issues.add(new Issue("MISSING_EVENT_TIME", "Missing timestamp"));
        } else {
            if (order.createdAt().isAfter(
                    checkedAt.plus(Duration.ofMinutes(5)))) {
                issues.add(new Issue("EVENT_IN_FUTURE", "Abnormal event timestamp"));
            }
            if (Duration.between(order.createdAt(), order.ingestedAt())
                    .compareTo(Duration.ofMinutes(30)) > 0) {
                issues.add(new Issue("LATE_ARRIVAL", "Late-arriving event"));
            }
        }
        return List.copyOf(issues);
    }

    public static void main(String[] args) {
        Order sample = new Order(
            "ORD-002", "CUS-02", new BigDecimal("-50000"), "PAID",
            Instant.parse("2026-12-10T08:10:00Z"),
            Instant.parse("2026-12-10T08:11:00Z")
        );
        System.out.println(validate(
            sample, Instant.parse("2026-12-10T10:00:00Z")
        ));
    }
}
~~~

The output contains one `Issue` with code `INVALID_AMOUNT`. In production, **set-based checks** are required to detect duplicate keys and **cross-source reconciliation** to detect amount discrepancies; single-record validation functions cannot perform those two tasks.

Do not rely on human-readable messages for automated handling: use **rule codes**, **rule versions**, **record keys**, **batch/run IDs**, and **evidence**. Data flows must programmatically decide which records pass, which go to quarantine, and which only raise warnings.

## 6. Remediating Errors Without Losing Audit Trails

When bad data is found, deleting or editing records directly in analytical tables hides root causes and causes future discrepancies. An auditable remediation workflow includes these steps:

1. **Classify and assess impact.** Identify violated rules, originating source, batch, affected tables/reports, severity, and responsible *data owner/steward*.
2. **Traceable quarantine.** Store a reference or immutable copy of the raw payload alongside `source_system`, `ingest_row_id`, `batch_id`, `rule_code`, detection time, and rule version. Never silently discard records.
3. **Confirm root cause.** Inspect source, contracts, transformations, retries, clock skew, schema changes, and run histories. Distinguish input bugs, processing bugs, business changes, and transient sync lag.
4. **Choose remediation action.** Prefer fixing at the authoritative source and re-ingesting. Automate normalization only when deterministic and approved; route unverified amounts or identities to accountable personnel.
5. **Safe replay.** Replay from raw/quarantine by affected batch or partition; load idempotently, apply the matching rule version, and prevent double-counting.
6. **Post-fix reconciliation.** Re-verify error rates, row counts per source, monetary totals, related keys, and downstream reports. Log who changed what, why, and before/after results.
7. **Prevent recurrence.** Add constraints, data contracts, tests, or alerts targeting the root cause; monitor across subsequent runs.

Case-by-case handling examples:

| Finding | Appropriate Action | Action to Avoid |
| --- | --- | --- |
| `ORD-002` has a negative amount without being a refund | Quarantine; verify transaction type and ask source to re-emit correct type/amount. | Force negative to positive using `ABS`. |
| `ORD-001` appears twice | Check retries/CDC, keys, and versions; drop true duplicates via documented evidence-backed rule before curated load. | Arbitrarily delete one row without knowing the data model. |
| `ORD-005` arrives late | Retain record, investigate backlog; recompute report windows if delay exceeds allowed watermark. | Drop data simply because it passed the time threshold. |
| `ORD-007` mismatches payment ledger | Confirm same transaction, currency, and cutoff; fix at authoritative source, replay, and re-reconcile. | Pick either number arbitrarily or silently overwrite. |

You can track error record lifecycles via states **DETECTED → QUARANTINED → INVESTIGATING → CORRECTED → REPROCESSED → VERIFIED**; some cases end in **ACCEPTED_EXCEPTION** with time-bounded approval. Keep transition history, owners, and evidence in one place for auditing.

## 7. Pipeline Quality Monitoring

One successful batch does not guarantee tomorrow's data will remain healthy. Monitoring should record **consistent metric names and formulas** per source, dataset, batch, partition, and timestamp:

- **Volume:** source row counts, received/published counts, and variance. Alert when the pipeline receives zero records even though the source is expected to emit data.
- **Rule failures:** error counts per `rule_code`, distinct failing rows, error rates, and severity. Retain controlled record samples for investigation.
- **Freshness:** latest update/ingest timestamp relative to check time. This measures **dataset** freshness.
- **Latency:** difference between `created_at` and `ingested_at` for **individual events**; track p50/p95/p99 rather than averages alone.
- **Completeness by period:** expected hours/days/partitions or keys that have not arrived; row counts per interval.
- **Drift and reconciliation:** abnormal shifts in null rates, distributions, categorical values, monetary totals, and cross-system referential match counts.

Example calculating freshness in minutes at an assumed cutoff of 10:00 UTC:

~~~sql
SELECT
    EXTRACT(EPOCH FROM (
        TIMESTAMPTZ '2026-12-10 10:00:00+00' - MAX(ingested_at)
    )) / 60.0 AS freshness_minutes
FROM raw_orders;
~~~

The sample batch's latest record arrived at 09:55 UTC, yielding a freshness of **5 minutes**. Yet it still contains an event delayed over 3 hours. **Good freshness does not mean every event had good latency.** If the table has zero rows, `MAX` returns `NULL`: alerting logic must handle empty-data states explicitly.

A useful monitoring workflow:

1. At batch start, record `run_id`, source, expected time window, and source-reported row count.
2. After ingestion and before publishing, run the versioned rule set; save volume, per-rule violation, and reconciliation reports.
3. Gate based on dataset severity and thresholds; record **PASS / WARN / BLOCK** decisions with rationale.
4. Send alerts containing the accountable owner, affected run/batch, and evidence link. Deduplicate alerts and prioritize incidents affecting published data.
5. Track root causes, time to resolve, and recurrence rates; add tests/contracts after each significant incident.

Never put customer IDs, personal payloads, or high-cardinality values into metric labels: that blows up cardinality and risks leaking data. Keep detailed keys inside access-controlled evidence stores; dashboards only need aggregated counts by source, rule, severity, and batch.

## 8. Practice Exercises and Completion Criteria

Using `raw_orders` and view `order_violations` from Section 3:

1. Run profiling and list each rule alongside its violation count; explain why two rows are flagged for duplicate `ORD-001`.
2. Compute the **distinct error row** rate and explain how it differs from **total violations**.
3. Run the reconciliation query to find orders whose amounts mismatch the payment ledger. Explain why `amount > 0` failed to catch this defect.
4. Propose a quality gate for paid orders and decide whether batch `b001` should **PASS, WARN, or BLOCK**; state conditions, rationale, and figures.
5. For `ORD-005`, explain handling when reports use a 30-minute watermark; state which tables/partitions need recomputing if policy permits late events.
6. Try replacing one row's `created_at` with `NULL` and inspect SQL/Java rules. Then propose how to add a **source row-count completeness** check to detect losing an entire partition.

**Reference Outcomes:** before amount reconciliation, there are **9 source rows**, **8 rows flagged by at least one rule in the view**, including **2 rows in the duplicate `ORD-001` group**. Independent reconciliation uncovers an additional amount mismatch on `ORD-007`. Under a zero-tolerance policy for critical key/amount errors, this batch **must not be published as-is** to the trusted revenue table.

To complete the lesson, learners must distinguish **valid values from accurate values**, measure **both row-level and dataset-level quality**, prescribe **severity-based actions**, and describe **quarantine → source fix → replay → reconciliation → monitoring**.

## Key Takeaways

Data quality is not a one-time format check. It is a continuous loop: **define expectations → profile → test and measure → block errors from targets → remediate with audit trails → monitor and improve**. Good rules align with business semantics, are measurable, have accountable owners, and trigger concrete actions on violation.
