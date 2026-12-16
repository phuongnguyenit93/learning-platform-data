# Turning Business Criteria into Testable Quality Rules

## 1. From business expectations to evaluable conditions

A business team often expresses expectations in natural language:

> “Revenue reports must use orders that are complete, have accurate amounts, have no duplicates, and are updated on time.”

This statement describes the **goal** but is not sufficient for implementation as validation code. Data engineers still need to know which fields constitute “complete,” which source to reconcile against for “accurate amounts,” which key and time window define “no duplicates,” how many minutes count as “on time,” and whether a failure should stop the pipeline or merely raise an alert.

A **Data Quality Rule** is a check with an explicit definition, scope, and handling behavior that can answer a specific question with reproducible evidence. In the **DATA_QUALITY** module, rules must reflect all six dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Checking data types or regex patterns is part of validity rules, but data with valid types can still have wrong amounts, duplicates, or late arrival.

For example, instead of “orders must have customer information,” one can write:

**“For REGISTERED orders in the reporting-day snapshot, `customer_id` after trimming leading and trailing whitespace must be non-empty; any violation is quarantined and must carry error code `DQ-ORD-003`.”**

The second statement specifies the **subject, applicability condition, evaluation expression, and failure response**, so it can be implemented consistently in SQL or Java.

### Learning objectives

After this lesson, learners can:

1. Break a vague business criterion into small, testable quality rules.
2. Identify the grain, business key, reference source, exception cases, and denominator for each rule.
3. Define `PASS`, `FAIL`, `NOT_APPLICABLE`, and `NOT_EVALUATED` outcomes.
4. Build a versioned rule catalog with owners, thresholds, severities, and failure actions.
5. Write SQL/Java to execute rules, aggregate metrics, and wire them into a pipeline quality gate.
6. Design a test suite covering nulls, boundaries, duplicate records, late arrivals, and cases lacking reconciliation data.

## 2. Process for converting criteria into rules

A practical implementation workflow consists of the following steps:

```mermaid
flowchart TD
    A["Business criterion: which data drives which decision?"] --> B["Identify dataset, grain, population, SLA"]
    B --> C["Clarify definitions, exceptions, reference sources"]
    C --> D["Split into atomic rules"]
    D --> E["Define PASS / FAIL / N/A / not evaluated"]
    E --> F["Choose metrics, thresholds, and severity"]
    F --> G["Choose actions: alert / quarantine / block publish"]
    G --> H["Implement SQL / Java, test, and version"]
    H --> I["Monitor, investigate, feed back to source"]
    I -. "Refine rules based on evidence" .-> C
```

| Step | Questions to lock down | Concrete output |
|---|---|---|
| **1. Intended use** | Which reports, APIs, or decisions depend on the data? | Consumers, criticality, and acceptable tolerance. |
| **2. Scope** | Is each row an order, an order line, or an event version? When is it checked? | Dataset, grain, population, batch/window. |
| **3. Semantics** | Which fields are mandatory? Which values are valid? Reconciled against what? | Data contract, keys, units, dictionaries, and exceptions. |
| **4. Condition** | Which expression determines pass/fail outcomes? | Rule ID, condition, reference data. |
| **5. Measurement** | Are failures counted by row or by check? What is the denominator? | Metric, coverage, threshold, SLA/SLO. |
| **6. Response** | Which failures block and which alert? Who fixes them? | Severity, owner, quarantine/gate, runbook. |
| **7. Operations** | Can results be reproduced and compared across runs? | Rule version, tests, result logs, dashboard. |

A rule is considered implementable when two independent people, using the same data and the same rule version, can obtain **equivalent results**. This requires avoiding vague phrases such as “fresh enough,” “reasonable value,” or “unusual duplicates” unless quantitative criteria or verification procedures exist.

## 3. Running example: order data

Suppose an organization receives sales orders from `WEB`, `POS`, and `PARTNER`. The end-of-day revenue report uses the snapshot table `staging_orders`. For ease of learning, each row of this table represents **one order recorded in a batch**. Illustrative columns:

| Column | Meaning | Notes |
|---|---|---|
| `batch_id` | Ingestion batch ID. | Used to define measurement scope and replay. |
| `ingest_row_id` | Technical ID unique to each ingested row. | Two duplicate order records still have two distinct IDs. |
| `source_system` | Originating system of the order. | Standardized against the source catalog. |
| `order_id` | Order ID in the source system. | Composite business key together with `source_system`. |
| `order_type` | `REGISTERED` or `GUEST`. | Determines whether `customer_id` is mandatory. |
| `customer_id` | Registered customer ID. | Mandatory for `REGISTERED`, not applicable to `GUEST`. |
| `total_amount` | Order total per the agreed accounting rule. | Examples use `numeric`; never use floating-point numbers for money. |
| `currency` | Currency code. | This example assumes only `VND` is allowed. |
| `items_amount` | Pre-discount sum of included line items. | Must ensure upstream aggregation does not silently drop lines. |
| `discount_amount` | Total discount. | Cannot be negative per the example contract. |
| `tax_amount` | Total tax. | Clarify whether already included in `total_amount` or not. |
| `shipping_fee` | Shipping fee. | Added to the total under the example assumptions. |
| `source_updated_at` | Timestamp when the source updated the order. | Used to measure ingestion lag; normalize time zones. |
| `ingested_at` | Timestamp when the pipeline ingested the row. | Recorded by ingestion, not taken from user client clocks. |

**Business assumptions for this lesson:** data consists of regular sales orders, excluding refunds; `total_amount` is non-negative; the total formula is `items_amount − discount_amount + tax_amount + shipping_fee`; `REGISTERED` orders must have a `customer_id`. The ingestion time limit is **30 minutes**; allowed monetary difference is **at most 0.01 units** due to agreed rounding. These assumptions are for illustration only and must be replaced with actual contracts before running in production.

### Keys and uniqueness scope

Within **a single batch snapshot**, the pair `(source_system, order_id)` must be unique. Therefore, both rows sharing the same key pair in the same `batch_id` must be flagged as violations, even if other fields differ. Do not use `ingest_row_id` as the business key for duplicate checks: it is inherently distinct for every ingested row.

If the source system sends multiple valid CDC events for the same order, the uniqueness rule must change **grain**: for example, unique by `(source_system, order_id, event_version)` or selecting the current record before checking. Applying a snapshot rule to the full event history produces false failures.

## 4. Turning the six quality dimensions into atomic rules

A single requirement can produce **multiple rules** to pinpoint the exact root cause of an error:

| Business requirement | DQ dimension | Executable rule | Measurement level / reference source |
|---|---|---|---|
| Every order must have an order ID. | Completeness | `DQ-ORD-001`: `order_id` is not null/blank. | Every input row. |
| Customer ID is mandatory for registered-account orders. | Completeness | `DQ-ORD-002`: only for `REGISTERED`, `customer_id` is non-empty. | Every row in the applicable population. |
| Order type must belong to the allowed catalog. | Validity | `DQ-ORD-003`: `order_type IN ('REGISTERED','GUEST')`. | Every row; invalid order types must be logged explicitly. |
| Sales amount is valid. | Validity | `DQ-ORD-004`: `total_amount >= 0` and `currency = 'VND'`. | Every sales row per contract. |
| Revenue must not be double-counted for the same order. | Uniqueness | `DQ-ORD-005`: `(source_system, order_id)` has no duplicates in the snapshot. | Batch set before flagging individual rows. |
| Total amount matches components. | Consistency | `DQ-ORD-006`: difference from the total formula does not exceed 0.01. | Every order with all components; does not prove the amount matches real-world truth. |
| Orders arrive fast enough for the dashboard. | Timeliness | `DQ-ORD-007`: `0 <= ingested_at − source_updated_at <= 30 minutes`. | Every order change; add a dataset-level publish freshness rule. |
| Amounts match verified documents. | Accuracy | `DQ-ORD-008`: amount matches an authoritative reference document. | Only orders with documents to reconcile; measure coverage separately. |
| Source must send all expected daily batches. | Completeness / operations | `DQ-BATCH-001`: expected batch received per schedule or manifest. | **Batch level**, not order-row level. |

**Distinguishing consistency from accuracy:** the formula `total_amount = items − discount + tax + shipping` only confirms that components within the system agree with each other. If both the total and the line details are wrong compared to the invoice, the consistency rule can still `PASS`. Measuring accuracy requires an **independent verification source or confirmed document**, with matching units, timestamps, and amount definitions.

**The unit of measurement is part of the rule.** A rule checking each ingested row must not be arbitrarily merged with a rule running once per batch. Record error rate and check failure rate metrics also have different denominators.

## 5. Writing a rule specification complete enough for others to implement

A rule should be stored in a versioned catalog rather than living only as an uncontextualized SQL expression. Example **illustrative specification**, not an automatically applied configuration:

```yaml
rule_id: DQ-ORD-002
version: "1.0.0"
name: "Customer ID required for registered-account orders"
dataset: staging_orders
scope: record
grain: "one order in a batch snapshot"
applicable_when: "order_type = 'REGISTERED'"
preconditions:
  - "order_type is in the REGISTERED/GUEST catalog"
assertion: "customer_id IS NOT NULL AND BTRIM(customer_id) <> ''"
quality_dimension: completeness
severity: critical
metric:
  name: registered_customer_completeness_pct
  numerator: "number of REGISTERED orders passing assertion"
  denominator: "number of evaluated REGISTERED orders"
threshold: "100%"
on_failure: quarantine_row
on_not_evaluated: block_quality_certification
owner: "Customer Business Team"
technical_owner: "Order Pipeline Operations Team"
evidence: ["batch_id", "ingest_row_id", "rule_id", "version", "reason_code"]
```

Important fields that are often omitted:

- **`rule_id` and `version`:** stable for traceability; when logic changes, bump the version rather than overwriting history without a record.
- **`scope`, `grain`, and `population`:** an order row, an event, or a snapshot; which sources, transaction types, and time ranges are included.
- **`applicable_when` and `preconditions`:** when the rule truly applies; distinct from a mandatory value being missing.
- **`assertion`:** evaluation expression with explicit `NULL` handling, units, precision, and time zones.
- **`metric`, `threshold`:** numerator, denominator, and rounding rules. Raw counts should be stored for accurate aggregation.
- **`severity` and `on_failure`:** business impact, row/batch-level actions, and the owner receiving incidents.
- **`evidence`:** references to raw data and error codes; protect personal data from unauthorized logs or alerts.

Not every rule needs a 100% threshold. A field used for financial reconciliation may require 100%, whereas a 95% freshness threshold may be an acceptable business SLO. **Threshold is the condition for evaluating a dataset or quality gate; assertion is the condition for an individual subject.** Do not conflate the two concepts.

## 6. Explicitly defining PASS, FAIL, and the two unevaluated states

Not all outcomes are equivalent:

| Status | Interpretation | How check metrics are computed |
|---|---|---|
| `PASS` | Rule applies, data satisfies assertion. | Included in evaluated checks denominator. |
| `FAIL` | Rule applies, data violates assertion. | Included in failure numerator and evaluated checks denominator. |
| `NOT_APPLICABLE` | Rule does not apply per documented business condition. | Not counted as `PASS`; excluded from the applicable rule denominator. |
| `NOT_EVALUATED` | Rule should run but has no reliable result, e.g., reference error or timeout. | Not treated as passing data; must reduce coverage and trigger handling. |

Examples:

- `order_type = GUEST` → mandatory `customer_id` rule is `NOT_APPLICABLE`.
- `order_type = REGISTERED` and `customer_id` is null → `FAIL`.
- `order_type = UNKNOWN` → **valid order type** rule is `FAIL`; rules depending on order type can be `NOT_EVALUATED` until classification succeeds. Record the reason; never silently turn it into `PASS`.
- Accuracy rule requires an invoice, but the invoice service is unreachable → can be `NOT_EVALUATED`. If the invoice source does not cover that order under audit policy, track a separate eligibility/missing-reference status and monitor coverage.

**SQL uses three-valued logic**: comparisons with `NULL` generally yield `UNKNOWN`. Writing `WHERE total_amount >= 0` and counting remaining rows **ignores** null rows. For mandatory fields, use `CASE WHEN total_amount IS NOT NULL AND total_amount >= 0 THEN 'PASS' ELSE 'FAIL' END` so nulls are explicitly counted as violations.

## 7. PostgreSQL SQL: executing the rule set on a batch

The example below uses `staging_orders` with the columns from Section 3; amounts are `numeric`, timestamps are `timestamptz`. `:batch_id` is a job parameter, not a fixed PostgreSQL client syntax. Rule `DQ-ORD-006` only illustrates consistency under the agreed formula.

```sql
WITH scoped AS (
    SELECT *
    FROM staging_orders
    WHERE batch_id = :batch_id
),
keyed AS (
    SELECT
        s.*,
        COUNT(*) OVER (
            PARTITION BY batch_id, source_system, order_id
        ) AS key_occurrences
    FROM scoped AS s
),
evaluated AS (
    SELECT
        batch_id, ingest_row_id, source_system, order_id,
        CASE
            WHEN order_id IS NOT NULL AND BTRIM(order_id) <> ''
            THEN 'PASS' ELSE 'FAIL'
        END AS id_status,
        CASE
            WHEN order_type IN ('REGISTERED', 'GUEST')
            THEN 'PASS' ELSE 'FAIL'
        END AS order_type_status,
        CASE
            WHEN order_type = 'GUEST' THEN 'NOT_APPLICABLE'
            WHEN order_type = 'REGISTERED' THEN
                CASE
                    WHEN customer_id IS NOT NULL
                     AND BTRIM(customer_id) <> ''
                    THEN 'PASS' ELSE 'FAIL'
                END
            ELSE 'NOT_EVALUATED'
        END AS customer_status,
        CASE
            WHEN total_amount IS NOT NULL
             AND total_amount >= 0
             AND currency = 'VND'
            THEN 'PASS' ELSE 'FAIL'
        END AS amount_status,
        CASE
            WHEN source_system IS NOT NULL
             AND BTRIM(source_system) <> ''
             AND order_id IS NOT NULL
             AND BTRIM(order_id) <> ''
             AND key_occurrences = 1
            THEN 'PASS' ELSE 'FAIL'
        END AS uniqueness_status,
        CASE
            WHEN total_amount IS NOT NULL
             AND items_amount IS NOT NULL
             AND discount_amount IS NOT NULL
             AND tax_amount IS NOT NULL
             AND shipping_fee IS NOT NULL
             AND ABS(
                 total_amount
                 - (items_amount - discount_amount
                    + tax_amount + shipping_fee)
             ) <= 0.01
            THEN 'PASS' ELSE 'FAIL'
        END AS consistency_status,
        CASE
            WHEN source_updated_at IS NOT NULL
             AND ingested_at IS NOT NULL
             AND ingested_at >= source_updated_at
             AND ingested_at - source_updated_at <= INTERVAL '30 minutes'
            THEN 'PASS' ELSE 'FAIL'
        END AS timeliness_status
    FROM keyed
)
SELECT
    e.batch_id, e.ingest_row_id, e.source_system, e.order_id,
    x.rule_id, '1.0.0' AS rule_version, x.outcome
FROM evaluated AS e
CROSS JOIN LATERAL (
    VALUES
        ('DQ-ORD-001', e.id_status),
        ('DQ-ORD-002', e.customer_status),
        ('DQ-ORD-003', e.order_type_status),
        ('DQ-ORD-004', e.amount_status),
        ('DQ-ORD-005', e.uniqueness_status),
        ('DQ-ORD-006', e.consistency_status),
        ('DQ-ORD-007', e.timeliness_status)
) AS x(rule_id, outcome)
ORDER BY e.ingest_row_id, x.rule_id;
```

**Why design it this way?**

1. `keyed` counts duplicates across **the entire batch before separating failure groups**; both rows sharing `source_system/order_id` receive `FAIL` on uniqueness. When using multiple CDC versions, change the logic to match the approved grain.
2. `CROSS JOIN LATERAL VALUES` unpivots result columns into multiple `(ingest_row_id, rule_id, outcome)` rows. A single row can carry multiple errors so operators can address root causes.
3. The `customer_id` check applies only to `REGISTERED`; unknown order-type codes are caught by the order-type rule and must not be inferred as “guest.”
4. Amount checks use `numeric`; the 0.01 tolerance only makes sense once units, rounding rules, and monetary representations per source are agreed upon. The formula checks **internal consistency**, not real-world accuracy.
5. The 30-minute limit measures **ingestion lag**. BI-serving tables can still be stale due to publish job failures even when ingestion is on time; a separate dataset-level freshness rule is required.

### 7.1. Storing results and aggregating denominators

In production, results from the query above can be written to `dq_rule_results` with unique grain `(run_id, ingest_row_id, rule_id, rule_version)`, keeping `batch_id` and source metadata. `dq_run_rows` lists **all input rows** per `run_id`, one row per `ingest_row_id`. Example SQL aggregation:

```sql
WITH population AS (
    SELECT ingest_row_id
    FROM dq_run_rows
    WHERE run_id = :run_id
),
final_results AS (
    SELECT ingest_row_id, rule_id, outcome
    FROM dq_rule_results
    WHERE run_id = :run_id
      AND rule_version = :rule_version
),
by_row AS (
    SELECT
        p.ingest_row_id,
        COUNT(r.rule_id) FILTER (
            WHERE r.outcome IN ('PASS', 'FAIL')
        ) AS checks_evaluated,
        COUNT(r.rule_id) FILTER (
            WHERE r.outcome = 'FAIL'
        ) AS checks_failed
    FROM population AS p
    LEFT JOIN final_results AS r
      ON r.ingest_row_id = p.ingest_row_id
    GROUP BY p.ingest_row_id
)
SELECT
    COUNT(*) AS input_rows,
    COUNT(*) FILTER (WHERE checks_failed > 0) AS rows_with_errors,
    COALESCE(SUM(checks_evaluated), 0) AS evaluated_checks,
    COALESCE(SUM(checks_failed), 0) AS failed_checks,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE checks_failed > 0)
        / NULLIF(COUNT(*), 0), 2
    ) AS record_error_pct,
    ROUND(
        100.0 * SUM(checks_failed)
        / NULLIF(SUM(checks_evaluated), 0), 2
    ) AS check_failure_pct
FROM by_row;
```

**Two different rates:** `record_error_pct` counts each affected row once; `check_failure_pct` counts all `FAIL` evaluations. Do not sum failures across rules and divide by row count to call it a record error rate. The query assumes retries have been deduplicated to **one final result** per row–rule–version pair; missing or duplicate result keys skew metrics.

You must also measure **check coverage** by comparing the list of rules **expected to run** against `PASS`/`FAIL` outcomes. A row never checked still sits in the input-row denominator, yet has no observed `FAIL`. Do not call it a “clean” row. Empty batches should report `N/A` for rates lacking a denominator and check schedules/manifests separately.

## 8. Two rules requiring independent reference design

### 8.1. Accuracy: comparing against verified documents

Suppose `verified_invoices` stores one approved document per `(source_system, order_id)` with `invoice_amount`, `currency`, and effective time. Reconcile only when a matching document exists. Example discrepancy query:

```sql
SELECT
    s.batch_id, s.ingest_row_id, s.source_system, s.order_id,
    s.total_amount, v.invoice_amount
FROM staging_orders AS s
JOIN verified_invoices AS v
  ON v.source_system = s.source_system
 AND v.order_id = s.order_id
 AND v.is_approved = TRUE
 AND v.currency = s.currency
WHERE s.batch_id = :batch_id
  AND s.total_amount IS NOT NULL
  AND v.invoice_amount IS NOT NULL
  AND ABS(s.total_amount - v.invoice_amount) > 0.01;
```

**Conditions for a meaningful reconciliation:** `verified_invoices` must have at most one matching document per key at reconciliation time, or define a clear rule for selecting the current record. The order source must also be duplicate-free at the corresponding grain; otherwise, the join can multiply rows and distort results. Agree on amount semantics (taxes, fees, refunds included?), units, and effective timestamps.

Measure **audit coverage**: eligible orders that have documents and were reconciled / total orders requiring reconciliation. The accuracy rate on **reconciled orders** cannot automatically be treated as the accuracy rate for all orders; the sample may be biased. If the invoice service is unavailable, mark the rule `NOT_EVALUATED` and alert on coverage rather than `PASS`.

### 8.2. Freshness of published data

`DQ-ORD-007` measures `ingested_at − source_updated_at`, i.e., **ingestion lag**. End-of-day reporting requires a different dataset-level rule: “Day `D` revenue table is published before time `T` and contains all expected batches/partitions.” Check `published_at`, latest partition, source data watermark, and manifest. Do not rely solely on `MAX(ingested_at)` because a few recent rows might arrive while most data is still missing.

The two rule types differ in scope: **row level** (did an event arrive late?) and **dataset level** (is the published table complete and fresh within SLA?). They should have separate IDs, denominators, and quality gates.

## 9. Java 17: implementing checks aligned with pipeline operations

Java is useful in ingestion APIs or message consumers when errors need detection before writing to canonical tables. The example below evaluates a collection of orders; duplicate checks are computed **across the entire snapshot set**, then a list of results with rule IDs is returned. To keep the example concise, Java illustrates five rules; consistency and accuracy can run at the reconciliation step on standardized data.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class OrderRuleEngine {
    enum Outcome { PASS, FAIL, NOT_APPLICABLE, NOT_EVALUATED }

    record Order(
        String rowKey,
        String sourceSystem,
        String orderId,
        String orderType,
        String customerId,
        BigDecimal totalAmount,
        String currency,
        Instant sourceUpdatedAt,
        Instant ingestedAt
    ) {}

    record BusinessKey(String sourceSystem, String orderId) {}
    record Result(String rowKey, String ruleId, Outcome outcome) {}

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    private static void add(
        List<Result> results, Order order, String ruleId, Outcome outcome
    ) {
        results.add(new Result(order.rowKey(), ruleId, outcome));
    }

    public static List<Result> evaluateSnapshot(List<Order> orders) {
        Objects.requireNonNull(orders);
        Map<BusinessKey, Integer> occurrences = new HashMap<>();

        // Compute uniqueness across the entire snapshot before row-level evaluation.
        for (Order order : orders) {
            Objects.requireNonNull(order);
            BusinessKey key = new BusinessKey(
                order.sourceSystem(), order.orderId());
            occurrences.merge(key, 1, Integer::sum);
        }

        List<Result> results = new ArrayList<>();
        for (Order order : orders) {
            add(results, order, "DQ-ORD-001",
                present(order.orderId()) ? Outcome.PASS : Outcome.FAIL);

            boolean validType =
                "REGISTERED".equals(order.orderType())
                || "GUEST".equals(order.orderType());
            add(results, order, "DQ-ORD-003",
                validType ? Outcome.PASS : Outcome.FAIL);

            Outcome customerOutcome;
            if ("GUEST".equals(order.orderType())) {
                customerOutcome = Outcome.NOT_APPLICABLE;
            } else if ("REGISTERED".equals(order.orderType())) {
                customerOutcome = present(order.customerId())
                    ? Outcome.PASS : Outcome.FAIL;
            } else {
                customerOutcome = Outcome.NOT_EVALUATED;
            }
            add(results, order, "DQ-ORD-002", customerOutcome);

            boolean validAmount = order.totalAmount() != null
                && order.totalAmount().signum() >= 0
                && "VND".equals(order.currency());
            add(results, order, "DQ-ORD-004",
                validAmount ? Outcome.PASS : Outcome.FAIL);

            BusinessKey key = new BusinessKey(
                order.sourceSystem(), order.orderId());
            boolean unique = present(order.sourceSystem())
                && present(order.orderId())
                && occurrences.get(key) == 1;
            add(results, order, "DQ-ORD-005",
                unique ? Outcome.PASS : Outcome.FAIL);

            boolean timely = false;
            if (order.sourceUpdatedAt() != null
                    && order.ingestedAt() != null) {
                Duration lag = Duration.between(
                    order.sourceUpdatedAt(), order.ingestedAt());
                timely = !lag.isNegative()
                    && lag.compareTo(Duration.ofMinutes(30)) <= 0;
            }
            add(results, order, "DQ-ORD-007",
                timely ? Outcome.PASS : Outcome.FAIL);
        }
        return List.copyOf(results);
    }
}
```

For `REGISTERED` with `customerId = null`, the customer rule returns `FAIL`; for `GUEST`, it returns `NOT_APPLICABLE`. Duplicate key pairs are counted across all rows before attaching outcomes. Like the SQL version, the timeliness rule checks not only that the lag is ≤ 30 minutes but also that ingestion time is **not earlier than** source update time.

The Java snippet assumes data has already been parsed into `BigDecimal` and `Instant`. If an amount or timestamp string fails to parse, ingestion must record a parse/validity error before constructing `Order` or emit a failure state per contract; **never silently turn invalid strings into 0 or the current timestamp**. For money, use `BigDecimal` with agreed scale/rounding rules; avoid `double`.

In production, include `run_id`, `batch_id`, `rule_version`, `reason_code`, and configuration parameters; avoid hardcoding divergent rule logic between SQL and Java. Large-set checks should run in the optimal engine (SQL/stream processor) rather than holding the entire dataset in memory just to count duplicates.

## 10. From rules to metrics and quality gates

A rule answers “does an individual subject pass?”; a **metric** shows “how many subjects pass within the chosen scope”; a **quality gate** decides whether data qualifies to proceed to serving.

\[
\text{Rule Pass Rate}(\%)=
100\times\frac{\text{number of PASS checks for the rule}}
{\text{number of PASS + FAIL checks for the rule}}
\]

\[
\text{Record Error Rate}(\%)=
100\times\frac{\text{number of rows with at least one FAIL}}
{\text{total input rows in population}}
\]

Do not divide `FAIL` check count by record count and call it a record error rate: one row can fail multiple rules. An incomplete evaluation run may observe very few failures while having **poor coverage**; always publish expected checks, evaluated checks, unevaluated checks, and the `NOT_APPLICABLE` set.

Example decision configuration for a revenue dashboard (illustrative only):

| Rule / signal | Threshold | Recommended response |
|---|---|---|
| `DQ-ORD-001` missing order key | Zero rows without keys accepted into serving data. | Quarantine row, log evidence, and request source fix. |
| `DQ-ORD-004` invalid amount | Bad rows must not be summed into revenue. | Quarantine; alert if failure rate exceeds data-owner-approved threshold. |
| `DQ-ORD-005` duplicate key | Do not publish snapshots with unresolved duplicates. | Block affected partition, inspect replay and CDC. |
| `DQ-ORD-006` total reconciliation | Ensure threshold met on the applicable set. | Investigate formula, tax/fees, and rounding rules. |
| `DQ-ORD-007` timely ingestion | ≥ 95% of changes arrive within 30 minutes. | Alert source and queue; check publish freshness separately. |
| `DQ-ORD-008` document reconciliation | Accuracy and coverage thresholds approved by data owner. | Alert on missing documents; may block critical financial reports. |
| `DQ-BATCH-001` missing batch | Batch arrives on schedule, complete per manifest. | Do not certify data when a batch is absent. |

Choose actions based on **impact**: a missing transaction ID may block the row, while a formatting glitch in an optional description field may only warn. Quarantining failing rows requires storing the raw payload under access control along with root-cause details; never silently drop data and report “100% pass.”

```mermaid
flowchart LR
    A["Ingest + raw lineage"] --> B["Evaluate fixed rule version"]
    B --> C{"Rules applicable and fully run?"}
    C -->|Incomplete| D["Coverage alert / await evaluation"]
    C -->|Complete| E{"Quality gate passed?"}
    E -->|Passed| F["Publish certified data"]
    E -->|Failed| G["Quarantine / block affected scope / alert"]
    G --> H["Owner fixes source / mapping / contract"]
    H --> I["Idempotent replay and re-check"]
    I --> B
    F --> J["Monitor freshness, distribution, and consumer feedback"]
    J -. "New issue detected" .-> B
```

## 11. Testing rules with business cases

Rather than running only a few “happy-path” rows, design a **reference test suite** for each rule. This tests rule behavior, not merely SQL/Java syntax.

| Case | Data/condition | Expected outcome |
|---|---|---|
| **Basic valid** | `REGISTERED`, customer ID present, positive amount, unique key, received in 10 minutes. | Corresponding rules `PASS`. |
| **Missing key** | `order_id = NULL` or whitespace only. | `DQ-ORD-001 = FAIL`; uniqueness must not be treated as passing merely because the key is missing. |
| **Guest customer** | `order_type = GUEST`, `customer_id = NULL`. | `DQ-ORD-002 = NOT_APPLICABLE`. |
| **Missing registered customer** | `order_type = REGISTERED`, `customer_id = ''`. | `DQ-ORD-002 = FAIL`. |
| **Unknown order type** | `order_type = OTHER`. | `DQ-ORD-003 = FAIL`; order-type-dependent rules `NOT_EVALUATED`. |
| **Negative amount** | `total_amount = -1`. | `DQ-ORD-004 = FAIL` per sales-order contract. |
| **Duplicate rows** | Two distinct `ingest_row_id` sharing `source_system, order_id` in the batch. | Both rows `DQ-ORD-005 = FAIL`. |
| **Time boundary** | Exactly 30 minutes; 30 minutes 1 second; ingestion timestamp earlier than source. | Respectively `PASS`, `FAIL`, `FAIL` for timeliness. |
| **Missing amount component** | `discount_amount = NULL`. | `DQ-ORD-006 = FAIL` if all components are mandatory. |
| **No reconciliation invoice** | Cannot find document due to service outage. | Do not auto-`PASS` accuracy; record unevaluated/coverage. |
| **Empty batch** | Zero rows received in an expected batch. | Batch-level alert; row rates lack denominator, return `N/A`. |

**Three verification principles:**

1. **Boundary tests:** test right at length, monetary, and SLA thresholds, not just mid-range values.
2. **Null/unknown tests:** test null, empty strings, whitespace, Unicode characters, invalid dates/timestamps, and unmapped catalog codes.
3. **Integration tests:** when joining documents, test multiple documents per key, missing documents, mapping version changes, and replaying the same batch; avoid row multiplication or double-counting errors.

For critical datasets, each rule change should include before/after samples, approval rationale, affected data segments, and backtest results on historical data.

## 12. Practice exercise: turning a vague requirement into a rule catalog

Sales says: **“Partner orders must be complete, must not miscalculate revenue, and must appear on the report before 08:00 AM the next morning.”**

Suppose there is a sales-order snapshot batch for day `D` with `source_system`, `order_id`, `customer_id`, `order_type`, `total_amount`, `items_amount`, `discount_amount`, `tax_amount`, `shipping_fee`, `source_updated_at`, and `ingested_at`; publish metadata includes `published_at` and the source manifest.

**Tasks:**

1. Split the statement into at least **four atomic rules**; distinguish row-level rules from batch/dataset-level rules.
2. For each rule, specify `rule_id`, quality dimension, population, assertion, metric denominator, severity, owner, and action.
3. Write SQL to detect missing or blank `order_id`, negative `total_amount`, and duplicate `(source_system, order_id)` keys in the snapshot.
4. For guest orders without `customer_id`, explain when it is `NOT_APPLICABLE` and when it is `FAIL`.
5. Suppose there are **100 orders**, 6 missing order IDs and 4 with invalid amounts; among them, **2 orders both lack an ID and have invalid amounts**. Compute the record error rate from these two rules and the total number of `FAIL` checks.
6. The batch arrives on time, but the publish job fails before 08:00: which rule must catch this? Should quality be marked “passed” because ingestion was on time?
7. Write boundary tests for timeliness, duplicate-key snapshot checks, and a same-batch replay scenario without inflating revenue.

### Suggested answers

- Minimum rules: `DQ-PARTNER-001` mandatory order ID; `DQ-PARTNER-002` valid amount and currency; `DQ-PARTNER-003` unique order key; `DQ-PARTNER-004` total amount matches formula; `DQ-PARTNER-BATCH-001` complete batch received per manifest; `DQ-PARTNER-PUBLISH-001` published before 08:00 with expected partitions. Invoice reconciliation accuracy can be added.
- The `customer_id` rule must depend on a business-confirmed order type. For `GUEST` under a contract allowing guests, the customer ID check is `NOT_APPLICABLE`; for `REGISTERED`, a missing customer ID is `FAIL`. If `order_type` is invalid, a separate rule must catch it.
- Distinct affected rows: `6 + 4 − 2 = 8`. **Record error rate = 8/100 = 8%**. Two rules produce **10 `FAIL` evaluations**, even though only 8 rows failed. If both rules apply and ran on all 100 orders, `check failure rate = 10/(100 × 2) = 5%`.
- If the batch arrived on time but was not published before 08:00, the **dataset-level freshness/publish SLA fails**. The row-level ingestion lag rule may still pass; do not substitute it for publish status.
- For replay, establish business keys and idempotent upsert/merge mechanisms; retain `batch_id`, event version, correction history, raw data, and versioned rule outcomes.

## 13. Pitfalls to avoid

| Pitfall | Consequence | Proper design |
|---|---|---|
| “Data must be accurate” with no reference source. | Turns format checks into false claims of accuracy. | Identify authoritative source, effective timestamps, and audit coverage. |
| Failing to specify grain and keys. | Flags CDC updates as duplicates or misses repeated rows. | Explicitly document snapshot/event/version and business keys. |
| Letting `NULL` slip past `WHERE` conditions. | Missing values disappear from violation counts. | Use explicit null checks and `CASE` outcomes. |
| Applying one rule uniformly to every transaction type. | Refunds or guest orders are falsely flagged as errors. | Define `applicable_when` and exception conditions. |
| Confusing consistency with accuracy. | Internal formula balances while amounts still disagree with documents. | Separate formula rules from independent reconciliation rules. |
| Treating partially executed rules as passing. | Dataset is published without evidence. | Measure expected checks and coverage; preserve `NOT_EVALUATED`. |
| Updating a rule without bumping its version. | Quality trends lose comparability. | Store rule set/version, rollout timestamp, and change rationale. |
| Halting the entire pipeline on every error. | Blocks good data over minor errors. | Assign severity, quarantine, and gate by impact. |
| Filtering bad rows before measuring source quality. | Artificially inflates pass rates and hides ingestion defects. | Keep raw row counts, numerators/denominators, and excluded row counts. |
| Missing owner or traceability details. | Alerts exist with no one able to fix them. | Record `rule_id`, `reason_code`, `run_id`, owner, and runbook. |

## 14. Data quality rule implementation checklist

1. **Meaning:** which business decision does the criterion serve; how are “accurate,” “complete,” and “fresh” defined?
2. **Scope:** dataset, grain, keys, snapshot time, source, population, and applicability conditions are clear.
3. **Assertion:** condition can be evaluated automatically, handles nulls and boundaries transparently, and never silently alters values.
4. **Evidence:** authoritative source identified for accuracy, formula for consistency, manifest for completeness, and watermark for freshness.
5. **Outcomes:** distinguish `PASS`, `FAIL`, `NOT_APPLICABLE`, `NOT_EVALUATED`; detect expected checks that produced no outcome.
6. **Metrics:** publish numerators/denominators, per-rule rates, record error rate, check coverage, and batch presence.
7. **Operations:** rules have versions, severities, thresholds, owners, quality gates, quarantine, alerts, and idempotent replay.
8. **Verification:** test valid, invalid, missing, boundary, duplicate-key, failing-reference, and contract-change scenarios.

**A business criterion only becomes an actionable quality rule when everyone shares the same understanding of the dataset, pass conditions, calculations, exceptions, and handling actions.** Clear, testable, evidence-backed rules form the foundation for monitoring data quality with SQL/Java, detecting anomalies, and controlling data from collection to consumption.
