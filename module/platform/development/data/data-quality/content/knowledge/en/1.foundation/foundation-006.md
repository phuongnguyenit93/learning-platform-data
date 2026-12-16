# Distinguishing Data Quality, Data Semantics, and Data Contracts

> **Chapter:** Foundation  
> **Module:** DATA_QUALITY  
> **Focus:** Distinguish three problem layers often lumped together: whether data is trustworthy for use, whether data carries the right business meaning, and what the producer and consumer have committed to regarding the data.

## 1. Why Distinguish These Three Concepts?

A column named `total_amount` contains only positive integers, has no `NULL`s, no duplicate keys, and updates on schedule. On the surface, the table looks spotless. Yet if the sales team interprets it as **amount the customer pays after discount** while finance interprets it as **gross item value before discount**, two reports can still disagree even without any formatting errors.

Another case: the data producer renames `total_amount` to `order_amount` without notice. Business meaning and values may remain completely unchanged, yet the consuming application can crash because the data interface changed.

To address the right root cause, separate three questions:

| Concept | Core Question | Desired Output |
| --- | --- | --- |
| **Data quality** | Is actual data complete, valid, accurate, consistent, unique, and timely **for its intended use**? | Metrics, validation rules, error records, alerts, and remediation evidence. |
| **Data semantics** | What does each field, record, and metric **mean** in business terms? | Unified definitions of measurement units, timing, scope, statuses, granularity, and calculation logic. |
| **Data contract** | What do producer and consumer **agree upon** regarding structure, meaning, quality, delivery cadence, and changes? | Owned, versioned specification with verification mechanisms at publish/ingestion time. |

The three layers are **closely related yet distinct**. Semantics defines what a correct value means; contracts record the expectations agreed upon by parties; quality controls measure whether operational data satisfies those expectations. A rule can serve as both a quality check and a contract clause, yet the two concepts retain distinct roles.

## 2. Running Scenario: Order Data

Suppose an e-commerce system feeds data into staging table `stg_orders_snapshot`. On each sync, the system sends **the latest status of each order**; the staging table may contain errors before standardization into the analytics table `orders_snapshot`.

| Field | Expected Type | Business Meaning |
| --- | --- | --- |
| `order_id` | String | Order identifier, unique within the order source in scope. |
| `customer_id` | String, conditionally nullable | Customer identifier; may be null if `is_guest = true`. |
| `is_guest` | Boolean | Order placed via guest checkout without an account. |
| `status` | String | Current status: `CREATED`, `PAID`, `CANCELED`. |
| `total_amount_minor` | 64-bit integer | Total after discount, **including tax, excluding shipping fee**, expressed in the currency's minor unit. |
| `currency_code` | String | Currency code, such as `VND` or `USD`. |
| `updated_at` | Timezone-aware timestamp | Time the record was updated in the source system. |
| `ingested_at` | Timezone-aware timestamp | Time the record was recorded by the receiving data system. |

**Data grain** is “one row representing the current state of one `order_id`”, not “one row per status change.” The uniqueness rule on `order_id` is only valid after confirming this grain. If the source is an event log, the same `order_id` appearing multiple times can be completely valid and requires a different event key.

Assumptions in this example: some orders have a value of 0 due to 100% promotional discounts, so the amount validity condition is **non-negative**, not “strictly greater than 0.” Change this assumption only with an explicit business decision.

### The Same Field Through Three Lenses

For `total_amount_minor`:

- **Semantics:** Total after discount, including tax, excluding shipping; `VND` is represented in dong, `USD` in cents. Never sum different currencies directly.
- **Contract:** Required field, type `int64`, non-negative; currency code required; changing the definition of tax or shipping inclusion requires impact assessment and version management.
- **Quality:** Monitor `NULL` rate, negative values, invalid currency codes, distribution anomalies, and agreement with the reference system after converting under the same formula.

For example, `50000` with `currency_code = 'VND'` may satisfy data type and non-negative constraints. If the producer actually wrote the amount **before** discount, the primary issue is semantic mismatch; when that definition is written into the contract, it simultaneously becomes a contract violation and produces inaccurate data for its intended use.

## 3. Data Quality: Measuring Actual State

Checking only data types and `NOT NULL` is insufficient. Quality is tied to **fitness for use** and must be described via dimensions, executable rules, appropriate denominators, thresholds, and accountable owners.

| Quality Dimension | Check Question | Order Data Example |
| --- | --- | --- |
| **Completeness** | Are required records/fields missing? | `order_id` non-empty; `customer_id` mandatory when `is_guest = false`. |
| **Validity** | Do values belong to allowed domains and follow rules? | `status` in allowed set; `total_amount_minor >= 0`; currency code matches agreed standard. |
| **Accuracy** | Do values reflect reality or an authoritative source? | Reconcile amounts and payment status against a trusted source; cannot be concluded from regex alone. |
| **Consistency** | Do fields, tables, and systems align with shared logic? | Registered orders have `customer_id`; `PAID` orders in order table align with payment table per cutoff policy. |
| **Uniqueness** | Are there duplicate records beyond expected grain? | One `order_id` has only one record in the standardized snapshot. |
| **Timeliness / Freshness** | Does data arrive early enough for the job? | Latency `ingested_at - updated_at` and latest data age relative to delivery commitment. |

### Defining Metrics Without Fooling Yourself

Some illustrative metrics for a measurement dashboard:

| Metric | Calculation | Interpretation |
| --- | --- | --- |
| `order_id` completeness rate | Rows with `order_id` / total rows | Dropping whole rows skews the denominator; empty tables must be handled separately. |
| Valid `customer_id` rate | **Non-guest** orders with `customer_id` / non-guest orders | Do not force guest orders to have a customer ID. |
| Duplicate key rate | **Excess** rows beyond one row/key / rows with keys | Establish grain and key scope beforehand. |
| Invalid status rate | Rows with `status` outside allowed set or empty / total rows | Status set must be governed alongside business versions. |
| Late arrival rate | Rows with ingestion lag exceeding threshold / rows with both timestamps | Cannot be checked if timestamps are missing or source clocks are skewed. |
| Stream freshness | Measurement time minus `MAX(ingested_at)` | Cross-check against run schedule and whether new orders occurred; never use alone to conclude data loss. |

For every rate, store **error count, denominator, measurement time, data scope, rule name, and rule version**. For instance, `2/10` and `2/10,000,000` represent very different impact levels even though both have two erroneous rows. Targets such as “no duplicate keys” or “latency under 30 minutes” must align with use-case needs; thresholds in this lesson are examples, not defaults for every project.

### Profiling and Checking in SQL

The SQL below uses **PostgreSQL** syntax, running on staging before filtering out erroneous records. Timestamp values assume `timestamptz` with standardized time zones.

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE order_id IS NULL OR TRIM(order_id) = '')
        AS missing_order_id,
    COUNT(*) FILTER (
        WHERE status IS NULL
           OR status NOT IN ('CREATED', 'PAID', 'CANCELED')
    ) AS invalid_status,
    COUNT(*) FILTER (
        WHERE total_amount_minor IS NULL OR total_amount_minor < 0
    ) AS invalid_amount,
    COUNT(*) FILTER (
        WHERE is_guest IS NULL
           OR (is_guest = FALSE AND customer_id IS NULL)
    ) AS invalid_customer_policy,
    COUNT(*) FILTER (
        WHERE updated_at IS NULL
           OR ingested_at IS NULL
           OR updated_at > ingested_at + INTERVAL '2 minutes'
    ) AS invalid_timestamps,
    COUNT(*) FILTER (
        WHERE updated_at IS NOT NULL AND ingested_at IS NOT NULL
          AND ingested_at - updated_at > INTERVAL '10 minutes'
    ) AS late_rows,
    MAX(ingested_at) AS latest_ingested_at
FROM stg_orders_snapshot;
```

The two-minute tolerance in the timestamp comparison above is merely an assumption to reduce false alarms from clock skew; it must be agreed upon. Cases where `customer_id = ''` also need normalizing to empty/null per contract before checking if the source uses empty strings instead of `NULL`.

Check excess rows by `order_id` and inspect duplicated keys:

```sql
SELECT order_id, COUNT(*) AS occurrences
FROM stg_orders_snapshot
WHERE order_id IS NOT NULL AND TRIM(order_id) <> ''
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY occurrences DESC, order_id;
```

Count duplicates only after confirming the table is a **snapshot** and not an event collection. If staging contains re-publications of the same order, you need an `upsert` policy or latest-version selection by `updated_at` with clear tie-breaking rules, then enforce uniqueness on the target table.

Calculate invalid rate and stream freshness:

```sql
SELECT
    COUNT(*) AS total_rows,
    ROUND(
        COUNT(*) FILTER (
            WHERE status IS NULL
               OR status NOT IN ('CREATED', 'PAID', 'CANCELED')
        )::numeric / NULLIF(COUNT(*), 0), 4
    ) AS invalid_status_rate,
    NOW() - MAX(ingested_at) AS feed_age
FROM stg_orders_snapshot;
```

If the table is empty, the rate returns `NULL` rather than concluding 0% errors; the pipeline must separately check for missing data arrival. Beyond `feed_age`, monitor per-batch row counts, source watermarks, percentile latencies (e.g., P95), run schedules, and latest successful run to avoid missing silent transfer stalls.

**Limits of internal SQL:** A `total_amount_minor` column with positive values and a stable distribution can still be wrong because promo codes were miscalculated. Checking **accuracy** requires reconciling against receipts/authoritative systems or an independent verification process, after clarifying timing, status, currency, refunds, and components included in the total.

### Validation at Ingestion Time in Java

The Java 17 example below demonstrates validating **a single record**; error outcomes can be written to a quarantine table rather than letting bad data flow straight into reports.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

record OrderRow(
    String orderId, String customerId, Boolean isGuest, String status,
    Long totalAmountMinor, String currencyCode,
    Instant updatedAt, Instant ingestedAt
) {}

public class OrderQualityValidator {
    private static final Set<String> STATUSES =
        Set.of("CREATED", "PAID", "CANCELED");
    private static final Set<String> CURRENCIES = Set.of("VND", "USD");

    public static List<String> validate(OrderRow row) {
        List<String> errors = new ArrayList<>();
        if (row.orderId() == null || row.orderId().isBlank()) {
            errors.add("order_id_required");
        }
        if (row.isGuest() == null) {
            errors.add("is_guest_required");
        } else if (!row.isGuest() &&
                   (row.customerId() == null || row.customerId().isBlank())) {
            errors.add("registered_customer_id_required");
        }
        if (row.status() == null || !STATUSES.contains(row.status())) {
            errors.add("invalid_status");
        }
        if (row.totalAmountMinor() == null || row.totalAmountMinor() < 0) {
            errors.add("invalid_total_amount");
        }
        if (row.currencyCode() == null ||
            !CURRENCIES.contains(row.currencyCode())) {
            errors.add("unsupported_currency");
        }
        if (row.updatedAt() == null || row.ingestedAt() == null) {
            errors.add("missing_timestamps");
        } else if (row.updatedAt().isAfter(
                row.ingestedAt().plus(Duration.ofMinutes(2)))) {
            errors.add("source_timestamp_ahead_of_ingestion");
        }
        return errors;
    }
}
```

The `CURRENCIES` list is only an assumed supported scope and must come from actual contracts and configuration. Single-record Java checks **cannot** detect dataset-wide duplicate keys, completely missing orders, revenue mismatches against an authoritative system, or pipeline-wide SLA breaches; dataset checks and schedule monitoring are also needed.

## 4. Data Semantics: Aligning Meaning Before Validating

Semantics goes beyond field-name descriptions. The following layers must be defined:

1. **Entity and grain:** Does one row represent an order, line item, payment event, or current status? Is seeing `order_id` multiple times an error or normal?
2. **Metric definitions:** `gross_sales`, `net_sales`, recognized revenue, and order value differ in discounts, taxes, shipping fees, refunds, accounting periods, and status filters.
3. **Units and normalization:** Money in minor units or major currency units; rates stored as `0.15` or `15`; timestamps in UTC or local time.
4. **Scope and timing:** Does “orders paid today” use creation date, payment timestamp, or ingestion time? Can a late event update a past day's report?
5. **Business codes and statuses:** Does `PAID` mean bank-authorized or funds-captured? Does `CANCELED` include refunded orders?
6. **Source of truth and conflict resolution:** When order, payment gateway, and ledger disagree, which source takes precedence for each metric and at which cutoff?

### Example: Same Data, Different Calculations

Suppose order A has list price 1,000,000 VND, discount 100,000 VND, tax already included in the discounted price, and shipping fee 30,000 VND:

| Term | Illustrative Value | Interpretation Condition |
| --- | ---: | --- |
| Gross price before discount | 1,000,000 VND | Before promotional discount. |
| `total_amount_minor` per this lesson's semantics | 900,000 VND | After discount, tax included, shipping excluded. |
| Customer payment if no other adjustments | 930,000 VND | Includes 30,000 VND shipping fee. |

If a dashboard sums `total_amount_minor` and labels it “net revenue,” the result **is not necessarily right**: order snapshot data alone does not fully describe refunds, adjustments, net cash collected, or revenue recognition rules. You must agree on formulas with the business, include appropriate detail sources, and only then write SQL tests.

Useful outputs of semantic governance include a **business glossary**, metric definitions, grain descriptions, term owners, source-to-analytical-model mappings, and edge-case examples. Writing descriptions without tying them to actual ETL/SQL logic fails to control divergence.

### When to Suspect a Semantic Issue?

- Two teams share the same column name yet interpret units, filter conditions, or recognition periods differently.
- Every record passes type checks, yet business reports still diverge systematically.
- One team changes the definition of `PAID` or `net_sales` without changing the schema.
- A dashboard mixes current order state with event history and double-counts revenue.

Remediation must start from **definition decisions** and business owners, then update mappings and recompute. Forcing two reports to match with an ad-hoc SQL expression before knowing which number is right can mask bugs.

## 5. Data Contracts: Commitments Between Producer and Consumer

A **data contract** is a documented specification that producers and consumers can inspect, approve, test, and govern through changes. There is no single universal YAML format across all platforms; the example below is an **illustrative specification** to be adapted to your actual tooling structure when implemented.

```yaml
data_product: sales.orders_snapshot
version: 1.0.0
producer: orders-platform
consumers: [analytics, customer-support]
grain: "One record for the latest status of each order_id"
primary_key: [order_id]
schema:
  order_id: {type: string, required: true}
  customer_id: {type: string, required: false}
  is_guest: {type: boolean, required: true}
  status:
    type: string
    required: true
    allowed: [CREATED, PAID, CANCELED]
  total_amount_minor: {type: int64, required: true, min: 0}
  currency_code: {type: string, required: true}
  updated_at: {type: timestamptz, required: true}
  ingested_at: {type: timestamptz, required: true}
semantics:
  total_amount_minor: "After discount; includes tax; excludes shipping"
  currency_code: "Currency code matching the minor unit of the amount"
  customer_id: "Required when is_guest=false"
quality_objectives:
  duplicate_order_id_rate_max: 0.0
  invalid_status_rate_max: 0.0
  feed_freshness_minutes_max: 30
change_policy:
  breaking_change: "Assess impact with consumers; bump major version"
```

The `schema` section defines **structure and value domains**; `semantics` defines **meaning**; `quality_objectives` states **expected quality targets**. A useful contract also includes contact channels/owners, delivery schedules or mechanisms, versioning policies, change notification processes, incident handling, security constraints, and compatibility evaluation rules. These may live in the specification or linked governance systems.

### Distinguishing Contracts from Schemas and Test Suites

| Artifact | What It Accomplishes | What It Cannot Guarantee Alone |
| --- | --- | --- |
| DB Schema / Avro / JSON Schema | Defines names, types, required fields, and structural constraints. | Revenue formulas, freshness commitments, or notice processes for semantic changes. |
| SQL or Java tests | Detects violations on tested datasets or at ingestion time. | Tests alone do not prove both sides agreed on definitions or violation handling. |
| Business glossary | Explains terms and definitions. | Whether actual data meets quality thresholds or systems remain compatible. |
| Data contract | Documents expectations, responsibilities, and change processes between parties. | Does not enforce itself automatically; requires validators, CI/CD, alerting, and reconciliation. |

### Compatible vs. Breaking Changes

- **Adding an optional column** is often compatible with consumers that ignore unknown fields, though every real interface must still be verified.
- **Removing/renaming fields, changing data types, or altering keys or grain** risks breaking parsers, data models, and existing metrics.
- **Keeping the schema unchanged while changing meaning** (e.g., `PAID` shifting from “funds captured” to “authorized”) can also be a severe breaking change. Schema checks will miss this completely.
- **Changing delivery cadence** from 5 minutes to daily can break consumer SLAs even when every value is valid.

Typical change workflow: producer proposes change → identify active consumers → evaluate schema, semantics, and quality/SLA impacts → test with sample data and compatibility checks → lock version and migration timeline → release, monitor, and maintain rollback options. `major.minor.patch` versioning is one option; the core principle is classifying real impact.

## 6. Identifying the Right Incident Category

| Symptom | Analysis Focus | Appropriate Action |
| --- | --- | --- |
| `status = 'DONE'` appears when agreed value set has only three statuses | **Quality:** invalid; **contract:** domain violation if committed. | Quarantine failing rows, inspect source, fix mapping, or approve contract update. |
| Duplicate `order_id` in target snapshot | **Quality:** non-unique; potential contract key violation. | Check grain, `upsert` logic, idempotency, and version ordering. |
| All rows valid yet finance report exceeds ledger because refunds were omitted | **Semantics:** metric definition; **quality:** inaccurate for reporting purpose. | Align definitions, incorporate refund source, and reconcile. |
| Producer switches `total_amount_minor` to major currency units while keeping old name/type | **Semantics** and **contract** broken; values may still pass type tests. | Block release, re-align units, bump version, and run regression tests. |
| Source data accurate yet pipeline delayed two hours | **Quality:** untimely; **contract:** breach if SLA exists. | Check run schedule, watermarks, queue lag, retries, alerts, and backfill. |
| Producer renames column while keeping meaning unchanged | **Interface contract:** compatibility risk. | Check contract in CI, notify consumers, support dual fields during transition. |
| `customer_id` null on guest orders | **Not necessarily an error** if semantics permits it. | Validate conditionally on agreed `is_guest`, avoid forcing fake placeholder values. |

An incident may span multiple layers. Categorizing accurately helps pick the right **fix point**, preventing a business misunderstanding from turning into thousands of falsely rejected records.

## 7. Integrating All Three Layers into a Data Pipeline

```mermaid
flowchart LR
    A["Producer and business definitions"] --> B["Versioned data contract"]
    B --> C["Schema and validity checks at ingest"]
    C --> D["Staging + profiling / dataset checks"]
    D --> E{"Meets quality policy?"}
    E -->|Yes| F["Standardized data / semantic model"]
    E -->|No| G["Quarantine, alert, fix, and reprocess"]
    G --> D
    F --> H["Consumers: reports, APIs, analytics"]
    H --> I["Monitor SLOs and business reconciliation"]
    I --> A
```

A practical implementation flow:

1. **Lock intended use and owners.** Identify reports/decisions needing data, which source is authoritative, impact if wrong, and who can approve definitions.
2. **Define semantics before writing rules.** Document grain, units, status sets, timing, and metric formulas; cover edge cases like 0-value orders, guest orders, refunds, and late records.
3. **Profile real data.** Measure null rates, distributions, domains, duplicate keys, latency, and drift, and compare across sources. Separate pre-existing issues from newly proposed constraints.
4. **Agree on contract and targets.** Record schema, semantics, owners, thresholds, cadence, versioning policy, and violation handling; coordinate with consumers before breaking changes.
5. **Implement layered checks.** Use Java/schema validators for per-record ingestion checks, SQL for multi-row rules and reconciliation, CI checks for contract changes, and runtime monitoring per run.
6. **Handle errors with traceability.** Record `rule_id`, `contract_version`, `dataset`, `run_id`, timestamp, row key, and failure reason. Quarantine, retry, backfill, or fix at source depending on root cause; reprocess idempotently to avoid creating duplicates.
7. **Monitor and improve.** Report error rate trends, affected record counts, P95 latency, latest version, time to detect, and time to resolve. When semantics or contracts change, update both tests and monitoring baselines.

**Do not auto-patch data just to “pass tests”** by turning `NULL` into `0`, assigning fake customers, arbitrarily deleting duplicate rows, or rewriting unknown statuses to `CREATED`. Such edits reduce measured error rates while masking data loss or distorting meaning. Fixes must have business rules, audit trails, and reconcilability.

### Boundary Between Blocking the Pipeline and Warning Only

For violations corrupting keys, monetary values, or breaking contracts, policy may block publishing affected slices, quarantine records, or reject an entire batch depending on risk. For distribution anomalies lacking sufficient proof, alerting and investigating first may be preferable. Choosing the response level depends on consumers, error scale, and recoverability; no single blocking threshold fits all tables.

## 8. Self-Check Practice

The data team receives the following cases for `stg_orders_snapshot`. Identify (a) which measurable quality defect applies, (b) which semantic point needs confirmation, and (c) which contract clause is affected:

1. The target analytics table has two rows with `order_id = 'O-101'`, both carrying the latest status.
2. A guest order has `customer_id = NULL`, `is_guest = true`.
3. 3% of records have `status = 'PAID'`, yet the payment gateway has only authorized the transactions without capturing funds.
4. Producer switches `total_amount_minor` from minor units (dong/cents) to major currency units without renaming the column.
5. A valid batch arrives 90 minutes after the committed delivery schedule.

**Reference Guide:**

| Case | Target Assessment |
| --- | --- |
| 1 | **Uniqueness** defect if grain is truly one row per order; inspect primary-key rules and contract upsert behavior. |
| 2 | **Valid** per stated semantic rule; do not count as missing mandatory data. |
| 3 | Check `PAID` definition; if the contract promised “funds captured,” this is semantic drift, potentially harming accuracy and violating the contract. |
| 4 | **Breaking semantic/unit change** even with unchanged schema; check versioning, normalize, and contact consumers. |
| 5 | **Timeliness** failure; check delivery schedule/SLA in contract and pipeline lag metrics. |

When turning this exercise into SQL/Java, write at least one unique-key test, one conditional check on `is_guest`, one latency metric, and one reconciliation against the payment source under aligned semantics. Also test an empty batch to ensure the system does not falsely report “0% errors.”

## 9. Takeaways for Designing Data Quality Systems

- **Quality** describes the **measurable** state of data against intended use and clear criteria; accuracy cannot be inferred merely from valid schemas.
- **Semantics** answers **what the data means**; without shared semantics, a check can be syntactically valid yet wrong in business terms.
- **Contracts** answer **what parties committed to** and **how changes happen**; enforcement and monitoring are required to turn commitments into real controls.
- A trustworthy system requires all three: agreed business definitions, owned commitments, and real data continuously profiled, validated, reconciled, monitored, and remediated with full traceability.
