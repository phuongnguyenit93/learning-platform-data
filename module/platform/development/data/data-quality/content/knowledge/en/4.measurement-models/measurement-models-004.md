# Representing Pass, Fail, and Insufficient Data Outcomes

> **Chapter:** Measurement Models  
> **Module:** DATA_QUALITY  
> **Objective:** Design how to record data quality control results using three core outcomes—**pass** (`PASS`), **fail** (`FAIL`), and **insufficient data to evaluate** (`INSUFFICIENT_DATA`); distinguish statuses at record, rule, metric, and pipeline levels; and practice representing them in SQL/Java.

## 1. The Problem: Zero Observed Errors Does Not Mean Passing

A pipeline ingests order data and executes three checks:

- `order_id` must have a value.
- `total_amount_minor` must not be negative.
- `status = 'PAID'` must match the captured payment status in the payment system once the reconciliation source is fully updated.

During a run, the system finds no blank order IDs and no negative amounts, yet **cannot read the payment table**. Can we say all data `PASS`ed?

**No.** The first two checks may pass, while the third reconciliation check **lacks sufficient evidence to conclude**. Labeling all three `PASS` artificially inflates quality rates; labeling an unexecuted reconciliation check `FAIL` creates noise because payment data has not been proven wrong.

Another situation: the query `COUNT(*) WHERE invalid_condition` returns 0 because **the data table is empty**. If the pipeline was supposed to receive 10,000 orders, `0` invalid records definitely does not prove that 10,000 records are valid. A measurement model must record **outcome**, **scope and denominator**, **sufficiency of evidence**, and **reason**.

## 2. Three Core Conclusion Statuses

| Status | Meaning | Conditions to Conclude | Example |
| --- | --- | --- | --- |
| **`PASS`** | Sufficient evidence confirms the requirement **is satisfied** within the chosen scope and point in time. | Rule applies; required inputs are present and trustworthy; check executed successfully; no violation found against criteria. | `total_amount_minor = 120000` for the "non-negative" rule, once data type/currency unit is confirmed. |
| **`FAIL`** | Sufficient evidence confirms a **violation** of the applicable rule. | Rule and required data are sufficient to prove a counterexample or threshold breach. | `total_amount_minor = -100` in an order total table disallowing negative values. |
| **`INSUFFICIENT_DATA`** | Insufficient basis to confirm pass or fail. | Missing preconditions, reference source, observation scope, timestamps, or required denominator. | A `PAID` order cannot yet be reconciled because the payment gateway watermark does not yet cover the transaction time. |

These three statuses are **evaluation outcomes of individual checks**—not synonymous with order business status, job execution status, or whether a column is `NULL`.

**Two principles to uphold:**

1. `PASS` is an **evidence-backed conclusion**, not a default label when a check could not run.
2. `FAIL` is a **proven violation**, not a catch-all label for any anomaly or late-arriving data.

### 2.1. When Is `NOT_APPLICABLE` Needed?

The three conclusions above still do not represent cases where a rule **does not apply**. For example, "registered customers must have a `customer_id`" does not apply to guest checkouts if policy permits them.

Use the auxiliary status **`NOT_APPLICABLE`** (*out of scope for the rule*) at the check level. This is an **applicability scope** label, not a fourth quality outcome type:

| Situation | Outcome of Rule "Registered Customers Must Have Customer ID" |
| --- | --- |
| `is_guest = false`, `customer_id = 'C001'` | `PASS` |
| `is_guest = false`, `customer_id = NULL` | `FAIL` |
| `is_guest = true`, `customer_id = NULL`, guest policy confirmed | `NOT_APPLICABLE` |
| `is_guest = NULL`, customer classification not yet available from authoritative source | `INSUFFICIENT_DATA` |

If a model supports only three outcomes, still store an **applicability flag** (`applicable = true/false/unknown`) separately from `PASS/FAIL/INSUFFICIENT_DATA`, and aggregate outcomes only for eligible rows. Never silently merge `NOT_APPLICABLE` into `PASS`, as that inflates the passing denominator.

Similarly, operational statuses such as `CHECK_ERROR` (SQL error, missing permissions, execution engine timeout) or `SKIPPED` (rule intentionally not run) should be **recorded in a separate execution field**. After impact assessment, they typically cause the corresponding quality outcome to be `INSUFFICIENT_DATA`, but they cannot replace technical error codes and operational alerting.

## 3. Separating Four Layers of Information Before Aggregating

A useful measurement result must answer four distinct questions:

| Information Layer | What Must Be Recorded | Example |
| --- | --- | --- |
| **Scope** | Which population the rule applies to, grain, time range, tenant/source, exclusions | Registered orders in the Dec 10 snapshot; guest checkouts excluded from customer ID rule. |
| **Evidence** | Data read, freshness/watermark, authoritative source, data version, denominator | 998 records have customer classification; 2 records not yet enriched. |
| **Conclusion** | `PASS`, `FAIL`, `INSUFFICIENT_DATA`, or `NOT_APPLICABLE` per rule | One registered record missing customer ID is `FAIL`. |
| **Operations** | Did the job succeed, retries, owner, verification deadline, alerts | Payment reconciliation stream timed out; must rerun before reporting deadline. |

Separating layers prevents two confusions: **technical execution succeeded while data is bad**, and **data may be valid while the check lacked conditions to conclude**.

For example, a record with `customer_id = NULL` can be:

- `FAIL` in a **completeness** rule if the contract confirms the ID is mandatory for registered orders.
- `NOT_APPLICABLE` in the registered-customer ID rule if the order is an exempt guest checkout.
- `INSUFFICIENT_DATA` in a conditional rule if the `is_guest` flag has not been enriched yet.

Therefore, store **one result per record/rule/evaluation run** instead of storing only a single generic `is_valid` flag for all data.

## 4. End-to-End Example: Customer ID Rule by Order Type

Suppose the source table is `stg_orders`:

| Column | Expected Type | Meaning |
| --- | --- | --- |
| `order_id` | text | Order ID, mandatory under an independent rule. |
| `is_guest` | boolean, nullable during enrichment | `true`: guest customer; `false`: registered customer; `NULL`: customer type unknown. |
| `customer_id` | text | Customer account ID; mandatory if `is_guest = false`. |
| `ingested_at` | timestamptz | Record ingestion time, used to track enrichment deadlines. |

**Rule `REGISTERED_CUSTOMER_ID_V1`:** if an order is confirmed to be a registered customer, `customer_id` must not be empty or whitespace-only. If `is_guest = true`, the rule does not apply; if `is_guest` is missing, scope cannot yet be determined.

Sample dataset to calculate by hand:

| `order_id` | `is_guest` | `customer_id` | Rule Outcome | Reason |
| --- | --- | --- | --- | --- |
| O101 | `false` | C01 | `PASS` | Applicable entity, ID present. |
| O102 | `false` | `NULL` | `FAIL` | Mandatory ID missing. |
| O103 | `true` | `NULL` | `NOT_APPLICABLE` | Guest checkout. |
| O104 | `NULL` | `NULL` | `INSUFFICIENT_DATA` | Customer type unknown. |
| O105 | `false` | C05 | `PASS` | Applicable entity, ID present. |
| O106 | `true` | C06 | `NOT_APPLICABLE` | Presence or absence of ID does not make this rule apply. |
| O107 | `NULL` | C07 | `INSUFFICIENT_DATA` | Customer type undetermined; applicability cannot be assigned. |
| O108 | `false` | Empty string | `FAIL` | Empty string does not count as an ID. |

Across the **eight** records above, the outcomes are 2 `PASS`, 2 `FAIL`, 2 `INSUFFICIENT_DATA`, and 2 `NOT_APPLICABLE`.

Note O107: since `customer_id` is present, the record would satisfy the requirement **if** it is a registered customer, yet the rule still cannot determine whether it applies. This is a **conservative and consistent** modeling choice that avoids guessing the classification flag. If the contract instead defines the goal as "any non-guest or unclassified order with a customer ID passes," write a different rule with different scope and logic.

At the same time, a missing `is_guest` can be flagged `FAIL` in an **independent completeness rule** once the enrichment deadline expires. A `FAIL` on the SLA rule does not itself prove whether the order is registered or guest.

## 5. How to Design a Three-State Check

A rule can be specified by the following components:

| Component | Question | Illustrative Value |
| --- | --- | --- |
| `rule_id`, `rule_version` | Which check, which definition? | `REGISTERED_CUSTOMER_ID`, `1.0` |
| `scope` | When does the rule apply? | `is_guest IS FALSE` |
| `required_evidence` | What is needed to determine scope and outcome? | `is_guest` and `customer_id` in the target snapshot |
| `predicate` | Pass condition once evidence is sufficient? | `NULLIF(BTRIM(customer_id), '') IS NOT NULL` |
| `evaluation_time` | As of what timestamp is it evaluated? | Reproducible batch closing timestamp |
| `outcome_policy` | How are missing evidence, exclusions, or violations handled? | Wait for enrichment; record `INSUFFICIENT_DATA` if `is_guest` is undetermined |
| `owner` and `action` | Who fixes or verifies? | Customer data team, per enrichment schedule |

Decision flow for **a single rule**:

```mermaid
flowchart TD
    A["Receive record, rule, and evaluation timestamp"] --> B{"Is applicability scope determined?"}
    B -->|Definitely not applicable| C["NOT_APPLICABLE"]
    B -->|Missing preconditions| D["INSUFFICIENT_DATA"]
    B -->|Applicable| E{"Sufficient evidence to check predicate?"}
    E -->|No| D
    E -->|Yes| F{"Condition satisfied?"}
    F -->|Yes| G["PASS"]
    F -->|No| H["FAIL"]
    D --> I["Record reason, owner, recheck_at"]
```

**The order is intentional:** first clarify whether the rule **applies**, next verify whether **evidence is sufficient**, and finally conclude **pass or fail**. Another rule—such as mandatory `order_id`—runs independently and can still return `FAIL` on the same record.

### 5.1. `NULL` Does Not Default to `INSUFFICIENT_DATA`

Distinguish two rules that both read `total_amount_minor`:

| Rule | Value `total_amount_minor = NULL` | Reason |
| --- | --- | --- |
| `AMOUNT_REQUIRED`: amount **must be present** | **`FAIL`** | Missing the field itself is the known violation condition. |
| `AMOUNT_NON_NEGATIVE`: present amount **must be non-negative** | **`INSUFFICIENT_DATA`** | No number exists to decide whether it is negative. |
| `AMOUNT_NON_NEGATIVE`: amount = `0` | **`PASS`** | 0 is non-negative, unless the rule forbids zero. |
| `AMOUNT_NON_NEGATIVE`: amount = `-1` | **`FAIL`** | Confirmed counterexample. |

A single record can simultaneously be `FAIL` on `AMOUNT_REQUIRED` and `INSUFFICIENT_DATA` on `AMOUNT_NON_NEGATIVE`. This is more accurate than lumping everything into "every `NULL` fails everything" or "every `NULL` waits."

### 5.2. Three-Valued SQL Logic Does Not Automatically Produce Three-State Quality Outcomes

SQL supports logical values `TRUE`, `FALSE`, and `UNKNOWN` when comparing against `NULL`. However, a SQL expression's `UNKNOWN` **is not business-equivalent** to `INSUFFICIENT_DATA`.

```sql
-- When total_amount_minor IS NULL:
SELECT total_amount_minor >= 0 AS non_negative
FROM stg_orders;
-- The expression may return NULL (SQL UNKNOWN).

-- Counting violations with this filter skips NULL rows:
SELECT COUNT(*)
FROM stg_orders
WHERE total_amount_minor < 0;
```

`WHERE` keeps only rows where the condition evaluates to `TRUE`; both `FALSE` and `UNKNOWN` are dropped. Therefore, `COUNT(*) WHERE amount < 0 = 0` proves only that **no negative values exist among comparable values**, not that all rows are valid or complete.

To represent auditable outcomes, write an explicit **`CASE` matching the rule definition**, storing outcome codes and separate reason codes.

## 6. PostgreSQL Practice: Returning Explicit Outcomes

The examples below use **PostgreSQL** and the `stg_orders` table described above. When adapting to another engine, adjust string functions, timestamps, and parameter binding accordingly.

### 6.1. Classifying Each Record for a Single Rule

```sql
SELECT
    order_id,
    is_guest,
    customer_id,
    CASE
        WHEN is_guest IS TRUE THEN 'NOT_APPLICABLE'
        WHEN is_guest IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN NULLIF(BTRIM(customer_id), '') IS NULL THEN 'FAIL'
        ELSE 'PASS'
    END AS assessment,
    CASE
        WHEN is_guest IS TRUE THEN 'GUEST_EXEMPT'
        WHEN is_guest IS NULL THEN 'GUEST_CLASSIFICATION_MISSING'
        WHEN NULLIF(BTRIM(customer_id), '') IS NULL
            THEN 'REGISTERED_CUSTOMER_ID_MISSING'
        ELSE 'REGISTERED_CUSTOMER_ID_PRESENT'
    END AS reason_code
FROM stg_orders;
```

In this sample, `BTRIM` normalizes whitespace-only strings to empty strings; additional ID normalization may be needed per the **data contract**. Do not force case conversion if customer IDs are case-sensitive.

This is a **conditional rule**. It does not check `order_id`, enrichment deadline, `currency_code`, or uniqueness. Other rules must run independently, each with its own status and reason code.

### 6.2. Counting All Statuses and Denominators

```sql
WITH evaluated AS (
    SELECT CASE
        WHEN is_guest IS TRUE THEN 'NOT_APPLICABLE'
        WHEN is_guest IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN NULLIF(BTRIM(customer_id), '') IS NULL THEN 'FAIL'
        ELSE 'PASS'
    END AS result_code
    FROM stg_orders
),
counts AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (WHERE result_code = 'PASS') AS pass_rows,
        COUNT(*) FILTER (WHERE result_code = 'FAIL') AS fail_rows,
        COUNT(*) FILTER (
            WHERE result_code = 'INSUFFICIENT_DATA'
        ) AS insufficient_rows,
        COUNT(*) FILTER (
            WHERE result_code = 'NOT_APPLICABLE'
        ) AS not_applicable_rows
    FROM evaluated
)
SELECT
    total_rows,
    pass_rows, fail_rows, insufficient_rows, not_applicable_rows,
    pass_rows + fail_rows + insufficient_rows AS candidate_rows,
    pass_rows + fail_rows AS decided_rows,
    ROUND(
        100.0 * (pass_rows + fail_rows) /
        NULLIF(pass_rows + fail_rows + insufficient_rows, 0), 2
    ) AS decision_coverage_pct,
    ROUND(
        100.0 * fail_rows /
        NULLIF(pass_rows + fail_rows + insufficient_rows, 0), 2
    ) AS confirmed_fail_lower_bound_pct,
    CASE
        WHEN total_rows = 0 THEN 'INSUFFICIENT_DATA'
        WHEN pass_rows + fail_rows + insufficient_rows = 0
            THEN 'NOT_APPLICABLE'
        WHEN fail_rows > 0 THEN 'FAIL'
        WHEN insufficient_rows > 0 THEN 'INSUFFICIENT_DATA'
        ELSE 'PASS'
    END AS zero_tolerance_rule_status
FROM counts;
```

The query above adopts a **zero-tolerance policy** at the dataset level: a single confirmed violation yields `FAIL`; if no violation exists but some records cannot yet be evaluated, `INSUFFICIENT_DATA`; only when all applicable records are concluded as passing does it return `PASS`.

When all rows are guest checkouts, the outcome of the **registered customer ID rule alone** is `NOT_APPLICABLE`. When the table is completely empty, the outcome is `INSUFFICIENT_DATA` with reason `NO_ROWS_TO_EVALUATE`, unless separate business evidence confirms **an empty dataset is expected**. Even then, an empty table should trigger an independent completeness/freshness check.

For the eight sample records:

| Metric | Result |
| --- | ---: |
| `total_rows` | 8 |
| `pass_rows` | 2 |
| `fail_rows` | 2 |
| `insufficient_rows` | 2 |
| `not_applicable_rows` | 2 |
| `candidate_rows` | 6 |
| `decided_rows` | 4 |
| `decision_coverage_pct` | 66.67% |
| `confirmed_fail_lower_bound_pct` | 33.33% |
| `zero_tolerance_rule_status` | `FAIL` |

**Do not say "50% passed" merely because `2 / 4` concluded rows passed.** That is the pass rate **among decided rows**, while the 2 undecided rows must still be reported. Nor can you take `2 / 8` and call 25% the pass rate among **registered customers**, because 2 guest rows were excluded from scope.

### 6.3. Independent Completeness and Validity Checks

```sql
SELECT
    order_id,
    CASE
        WHEN total_amount_minor IS NULL THEN 'FAIL'
        ELSE 'PASS'
    END AS amount_required_result,
    CASE
        WHEN total_amount_minor IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN total_amount_minor < 0 THEN 'FAIL'
        ELSE 'PASS'
    END AS amount_non_negative_result
FROM stg_orders;
```

The difference between the two result columns demonstrates that **status does not reside inside the input value alone**; it depends on each rule's definition and required evidence.

### 6.4. Receiving No Data Is a Separate Measurement

A common pipeline monitoring mistake:

```sql
-- Returning 0 does not prove the dataset is complete:
SELECT COUNT(*) AS invalid_rows
FROM stg_orders
WHERE total_amount_minor < 0;
```

Combine this with volume checks, delivery schedules, source watermarks, and ingestion statuses. For example, for a batch contractually expected to contain data:

```sql
SELECT
    COUNT(*) AS observed_rows,
    MAX(ingested_at) AS latest_ingested_at,
    CASE
        WHEN COUNT(*) = 0 THEN 'INSUFFICIENT_DATA'
        ELSE 'DATA_PRESENT'
    END AS observation_status
FROM stg_orders;
```

`DATA_PRESENT` in the query above **is not yet a `PASS` for freshness**. You also need expected run schedules, source watermarks, allowed latency, and a comparison timestamp. For sources that legitimately have days with zero events, `COUNT(*) = 0` can be valid; use **source context** to distinguish `NOT_APPLICABLE` or `PASS` from `INSUFFICIENT_DATA` or a delivery-SLA `FAIL`.

## 7. Designing Metrics When Inconclusive Data Remains

Suppose a rule identifies the set under review as:

- `P`: count of `PASS` records.
- `F`: count of `FAIL` records.
- `U`: count of `INSUFFICIENT_DATA` records.
- `A`: count of `NOT_APPLICABLE` records.

For a complete classification where each row enters exactly one status, total input rows is `T = P + F + U + A`. Let `N = P + F + U` be the **candidate set not excluded from scope**, and `D = P + F` be the **decided** records. If `N = 0`, rates using `N` as the denominator cannot be computed.

| Metric | Formula When Denominator Is Valid | Usage |
| --- | --- | --- |
| **Decision coverage** | `D / N` | How many candidate records have been definitively classified? |
| **Insufficient-data rate** | `U / N` | Unresolved portion requiring tracking, investigation, and re-evaluation. |
| **Confirmed failure rate on candidates** | `F / N` | Conservative lower bound on failure rate when `U` cases are still unresolved. |
| **Failure rate among decided** | `F / D` | Reflects only data with sufficient evidence; does not reliably represent all candidates. |
| **Not-applicable rate over total input** | `A / T` | Shows how much of the actual data the rule covers. |

With inconclusive candidates, the final error rate lies within a **conservative** interval:

```text
lower_bound = F / N
upper_bound = (F + U) / N
```

This interval assumes each unresolved case could become pass, fail, or not applicable; thus it is an **interval bounding plausible outcomes**, not a statistical confidence interval. Do not treat unresolved records as true failures just to compute the upper bound, nor as passing to compute the lower bound.

**Example:** out of 1,000 candidate records, `P = 970`, `F = 8`, `U = 22`. The error rate could lie in `0.8%–3.0%`. Reporting "0.8% errors" without mentioning the 22 unresolved cases can mislead consumers into thinking a 1% quality threshold has definitely been met.

### 7.1. Threshold Decision-Making, Not Just Counting Errors

Suppose the measurement objective is **final error rate at most 1%** and **decision coverage at least 99%**. With the `P/F/U` counts above, consider three scenarios:

| Scenario | `P` | `F` | `U` | Conservative Error Interval | Coverage | Conclusion |
| --- | ---: | ---: | ---: | --- | ---: | --- |
| A | 970 | 8 | 22 | 0.8%–3.0% | 97.8% | **`INSUFFICIENT_DATA`**: might breach threshold, coverage too low. |
| B | 966 | 12 | 22 | 1.2%–3.4% | 97.8% | **`FAIL`**: even the lower bound exceeds the threshold. |
| C | 995 | 2 | 3 | 0.2%–0.5% | 99.7% | **`PASS` at rate-objective level**: even upper bound is within threshold and coverage meets goal. |

In scenario C, **three `INSUFFICIENT_DATA` rows** still exist at the record level. `PASS` here means **the dataset error-rate objective is guaranteed to be met**, not that every individual record has been concluded as passing. If the contract also requires **100% of critical records to have a conclusion**, scenario C **has not met the evidence threshold** for that contract. Each objective needs its own decision rule.

A conservative algorithm:

```text
if N == 0:
    result = INSUFFICIENT_DATA  # Or NOT_APPLICABLE if evidence confirms out-of-scope
elif F / N > max_error_rate:
    result = FAIL
elif (F + U) / N <= max_error_rate
     and (P + F) / N >= min_decision_coverage:
    result = PASS
else:
    result = INSUFFICIENT_DATA
```

Record **threshold**, **policy version**, **denominator**, **lower/upper bounds**, and **insufficient-data count** alongside the measurement result. Storing only a `quality_passed` flag leaves investigators unable to tell whether the metric passed because data was genuinely good or because unevaluated records were dropped from the calculation.

### 7.2. Special Denominator Cases to Handle

- **No input records (`T = 0`):** verify whether the source was expected to emit data; never default 0% errors to 100% quality.
- **All records not applicable (`A = T`, `T > 0`):** that specific rule is `NOT_APPLICABLE`, not `PASS`. Other rules may still apply to this set.
- **No decided records (`D = 0`, `U > 0`):** `F / D` is undefined; do not replace `NULL` with 0 to report 0% errors.
- **Entire batch missing outside ingested set:** `T` of the observed table excludes records that never arrived; all rates above may be overly optimistic. Stream-level completeness/freshness metrics reconciled against watermarks/source expectations are required.
- **Random or convenience samples:** rates reflect only the sampled scope; generalizing to the full set requires proper sampling design and statistical uncertainty interpretation.

## 8. Aggregating from Record to Rule, Dataset, and Pipeline

A conclusion at one level **does not automatically** become the conclusion at the next level. For instance, a record can `FAIL` a uniqueness rule while `PASS`ing an amount validity rule. A pipeline can succeed technically while a critical quality rule `FAIL`s.

```mermaid
flowchart LR
    A["Record × rule outcomes"] --> B["Rule metrics per batch"]
    B --> C["Goal / threshold status"]
    C --> D["Dataset outcome per policy"]
    D --> E["Release decision / pipeline alert"]
    F["Run status, watermark, completeness"] --> D
    F --> E
```

Example aggregation policy for **mandatory rules and zero-tolerance thresholds**:

| Mandatory Rule Outcomes | Aggregated Status | Reason |
| --- | --- | --- |
| All `PASS` | `PASS` | Sufficient evidence for all mandatory requirements. |
| At least one `FAIL` | `FAIL` | Confirmed violation exists, even if other rules lack data. |
| No `FAIL`, some `INSUFFICIENT_DATA` | `INSUFFICIENT_DATA` | Cannot yet confirm all requirements pass. |
| Some `NOT_APPLICABLE`, remainder `PASS` | `PASS` if non-applicable rules are properly excluded by policy | Do not treat `NOT_APPLICABLE` as a passing check. |
| All rules `NOT_APPLICABLE` | Needs separate scope status | No rule proves quality for this slice of data. |
| A rule did not run due to job failure | Related quality outcome is `INSUFFICIENT_DATA`; record `CHECK_ERROR` for execution | Do not turn test execution failure into evidence of bad data. |

Real-world policies may distinguish **critical/warning** levels, allow tolerable error rates, and include exception workflows. For instance, a `WARNING` rule `FAIL` might permit release with a warning, while a `CRITICAL` business-key rule `FAIL` blocks release. Therefore, store **`quality_result`** separately from **`release_decision`**: data can still `FAIL` a criterion even when the policy-driven release decision is `ALLOW_WITH_WARNING`.

### 8.1. Avoid Masking Multiple Violations on the Same Record

When evaluated independently:

- `AMOUNT_REQUIRED = FAIL` because amount is missing.
- `AMOUNT_NON_NEGATIVE = INSUFFICIENT_DATA` because no number exists to compare.
- `ORDER_ID_REQUIRED = PASS` because order ID is present.

Do not store only `overall_status = FAIL` and discard the individual findings. You can aggregate `overall_status = FAIL` for orchestration, while retaining full **per-rule findings**, evidence, root-cause codes, and incomplete rules.

## 9. Java 17: Strongly Typed Result Modeling

In Java, use an `enum` for statuses and a `record` for evaluation outcomes to avoid passing around inconsistent strings like `"ok"`, `"error"`, or `"unknown"`.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class OrderQualityRules {
    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public record OrderRow(
        String orderId,
        Boolean isGuest,
        String customerId,
        Long totalAmountMinor
    ) {}

    public record Evaluation(
        String ruleId,
        String ruleVersion,
        String recordKey,
        Outcome outcome,
        String reasonCode,
        Instant evaluatedAt
    ) {}

    public static List<Evaluation> evaluate(
        OrderRow row, Instant evaluationTime
    ) {
        Objects.requireNonNull(row, "row");
        Objects.requireNonNull(evaluationTime, "evaluationTime");
        List<Evaluation> results = new ArrayList<>();

        String key = row.orderId(); // May be null; logs need an independent ingest ID.

        results.add(new Evaluation(
            "ORDER_ID_REQUIRED", "1.0", key,
            isBlank(key) ? Outcome.FAIL : Outcome.PASS,
            isBlank(key) ? "ORDER_ID_MISSING" : "ORDER_ID_PRESENT",
            evaluationTime
        ));

        Outcome customerOutcome;
        String customerReason;
        if (Boolean.TRUE.equals(row.isGuest())) {
            customerOutcome = Outcome.NOT_APPLICABLE;
            customerReason = "GUEST_EXEMPT";
        } else if (row.isGuest() == null) {
            customerOutcome = Outcome.INSUFFICIENT_DATA;
            customerReason = "GUEST_CLASSIFICATION_MISSING";
        } else if (isBlank(row.customerId())) {
            customerOutcome = Outcome.FAIL;
            customerReason = "REGISTERED_CUSTOMER_ID_MISSING";
        } else {
            customerOutcome = Outcome.PASS;
            customerReason = "REGISTERED_CUSTOMER_ID_PRESENT";
        }
        results.add(new Evaluation(
            "REGISTERED_CUSTOMER_ID", "1.0", key,
            customerOutcome, customerReason, evaluationTime
        ));

        Outcome requiredAmount = row.totalAmountMinor() == null
            ? Outcome.FAIL : Outcome.PASS;
        results.add(new Evaluation(
            "AMOUNT_REQUIRED", "1.0", key, requiredAmount,
            requiredAmount == Outcome.FAIL
                ? "AMOUNT_MISSING" : "AMOUNT_PRESENT",
            evaluationTime
        ));

        Outcome nonNegative = row.totalAmountMinor() == null
            ? Outcome.INSUFFICIENT_DATA
            : row.totalAmountMinor() < 0
                ? Outcome.FAIL : Outcome.PASS;
        results.add(new Evaluation(
            "AMOUNT_NON_NEGATIVE", "1.0", key, nonNegative,
            nonNegative == Outcome.INSUFFICIENT_DATA
                ? "AMOUNT_NOT_AVAILABLE"
                : nonNegative == Outcome.FAIL
                    ? "AMOUNT_NEGATIVE" : "AMOUNT_NON_NEGATIVE",
            evaluationTime
        ));
        return List.copyOf(results);
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
```

This snippet illustrates **per-record evaluation** only. In production, use a technical `record_key` assigned at ingestion so even rows missing `order_id` can be traced without using `null` as a log key. Duplicate-key checks, freshness, cross-table consistency, and accuracy reconciliation also require dataset-wide operations or reference services.

With results in `List<Evaluation>`, you can aggregate at the rule level per batch by grouping on `ruleId + ruleVersion + runId`, counting each `Outcome`, and applying threshold policies. Never write "if no `FAIL` is seen then `PASS`" because that drops `INSUFFICIENT_DATA`.

### 9.1. Result Storage Model for Reproducible Evaluations

Illustrative result record:

```yaml
run_id: "dq-20261210-1000"
dataset: "sales.orders_snapshot"
dataset_version: "snapshot-20261210-0955"
rule_id: "REGISTERED_CUSTOMER_ID"
rule_version: "1.0"
record_key: "O104"
outcome: "INSUFFICIENT_DATA"
reason_code: "GUEST_CLASSIFICATION_MISSING"
execution_status: "SUCCEEDED"
evaluated_at: "2026-12-10T10:00:00+07:00"
source_watermark: "2026-12-10T09:55:00+07:00"
evidence:
  is_guest: null
  customer_id: null
owner: "customer-data"
recheck_at: "2026-12-10T10:10:00+07:00"
```

This is an **example format**, not a mandatory standard YAML specification. `recheck_at` should be computed from source SLAs and ingestion time; here the operations team schedules a re-evaluation 10 minutes later. Avoid logging sensitive personal data directly; store only the evidence genuinely needed for investigation under appropriate access controls.

A per-rule summary should also include `total_rows`, `candidate_rows`, `decided_rows`, `pass_count`, `fail_count`, `insufficient_count`, `not_applicable_count`, `threshold`, `decision_coverage`, `result`, `error_reason`, and evaluation timestamp. Storing the **denominator** description helps compare across runs without conflating measurements with different scopes.

## 10. Measurement Model Across the Six Quality Dimensions

| Quality Dimension | `PASS` Example | `FAIL` Example | `INSUFFICIENT_DATA` Example |
| --- | --- | --- | --- |
| **Completeness** | Required field has a value on an in-scope record. | Mandatory `order_id` is empty. | Expected batch record set not fully received to measure batch-level completeness; source denominator missing. |
| **Validity** | `amount >= 0` on a known value. | `amount = -1` when order amounts must be non-negative. | `amount = NULL` for the non-negative rule alone; completeness rule evaluates it differently. |
| **Accuracy** | Reconciled against authoritative source with matching definition, unit, and time. | Discrepancy confirmed via authoritative source. | Authoritative source not yet updated or calculation definition not yet aligned. |
| **Consistency** | Order status and payment event match after watermark closes. | Two systems contradict each other after synchronization and exception checks. | One system has not yet delivered data up to the comparison timestamp. |
| **Uniqueness** | Entire finalized in-scope snapshot has no duplicate keys. | Duplicate key pair in normalized snapshot. | Only part of the data inspected or grain/key not yet confirmed. |
| **Timeliness** | Batch arrives within SLA, with known schedule and occurrence time. | Batch confirmed to arrive later than SLA. | No source watermark/schedule yet to determine whether the batch is late. |

Results must be interpreted by **intended use**. For example, an order total of 0 may be valid; you cannot assume 0 is an error by default. Conversely, a column of all positive numbers can still be wrong due to a miscalculated discount; `PASS` on validity does not prove `PASS` on accuracy.

## 11. Operating and Monitoring Insufficient-Data Statuses

`INSUFFICIENT_DATA` must trigger a **follow-up action**; otherwise it becomes a label that hides unchecked data:

1. **Record a specific reason:** `SOURCE_NOT_READY`, `MISSING_SCOPE_FLAG`, `NO_ROWS_TO_EVALUATE`, `UNKNOWN_DENOMINATOR`, `REFERENCE_WATERMARK_BEHIND`, `RULE_EXECUTION_FAILED`, etc. Reason codes describe the issue without replacing the outcome.
2. **Assign an owner:** producer team, reference data team, ingestion pipeline, semantic approver, or rule execution platform.
3. **Record recheck time** based on data arrival schedules, update events, or service deadlines; apply retry limits and overdue alerts.
4. **Preserve history:** every run must record data/version, prior reason, new outcome, and state transition timestamps. Never overwrite away evidence of source issues.
5. **Escalate appropriately upon expiration:** a source missing after SLA may become a `FAIL` on a **timeliness rule**, while the accuracy rule remains `INSUFFICIENT_DATA` because reconciliation data is still absent.

### 11.1. What Should Dashboards Display?

| Metric Group | Interpretation |
| --- | --- |
| `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` by `rule_id` | Charts or tables of counts and rates **with explicit denominators** by run, source, and time. |
| Decision coverage | `(P + F) / (P + F + U)`, never hiding the undetermined group. |
| Age of `INSUFFICIENT_DATA` state | Elapsed time from initial detection to present; overdue count and causes. |
| Post-recheck transition rate | How many conclusions later become `PASS`, `FAIL`, `NOT_APPLICABLE`; measure resolution time. |
| Check execution health | Count of rules succeeded, timed out, skipped; never mix job errors with quality violations. |
| Observation completeness | Expected vs. received rows, watermark, latest ingest, and data age. |
| Threshold trends | Versioned thresholds, lower/upper error-rate bounds, and coverage rates. |

A run with zero error rows and zero input rows should appear explicitly as **`NO_DATA` or `INSUFFICIENT_DATA`** alongside pipeline status; never plot it as a 100% pass point.

### 11.2. Choosing Actions Based on Conclusions

| Conclusion | Recommended Action |
| --- | --- |
| `PASS` | Record evidence and metrics; allow downstream steps to proceed per release policy. |
| `FAIL` | Log rule, affected records/segments, impact, owner; block/quarantine/alert by severity; fix source or reprocess. |
| `INSUFFICIENT_DATA` | Identify what is missing, wait/reconcile/collect data, schedule recheck; do not treat as passing before evidence exists. |
| `NOT_APPLICABLE` | Record exclusion condition and policy version; exclude from evaluated denominator. |

Note that a valid business exception does not exempt a record from all rules. Guest checkouts may be `NOT_APPLICABLE` to the account ID rule while still needing to `PASS` rules for keys, amounts, and timestamps—or `FAIL` if they violate them.

## 12. Practice Exercises

### Exercise 1 — Classify Outcomes by Rule

For the four situations below, write `PASS`, `FAIL`, `INSUFFICIENT_DATA`, or `NOT_APPLICABLE` strictly according to **the stated rule**:

1. `total_amount_minor = NULL`; rule checks `amount >= 0`.
2. `total_amount_minor = NULL`; rule requires `amount` to be present.
3. `is_guest = true`, `customer_id = NULL`; customer ID rule applies **only to registered users**.
4. `status = PAID`; payment source has not reached the reconciliation cutoff; rule requires confirming `CAPTURED` in the authoritative source.

**Answers:** (1) `INSUFFICIENT_DATA`, (2) `FAIL`, (3) `NOT_APPLICABLE`, (4) `INSUFFICIENT_DATA`. The status changes because of the **rule's definition and scope**, not merely because of the `NULL` value.

### Exercise 2 — Compute Rates with Proper Denominators

A run has 500 records, of which `PASS = 400`, `FAIL = 20`, `INSUFFICIENT_DATA = 30`, `NOT_APPLICABLE = 50`. Compute:

- Candidate record count and decided record count.
- Decision coverage.
- Confirmed failure rate on candidates and failure rate among decided records.
- Conservative upper bound of the failure rate.
- Conclusion under a zero-tolerance policy.

**Answers:** `N = 450`, `D = 420`; coverage `420/450 ≈ 93.33%`; confirmed failure rate on candidates `20/450 ≈ 4.44%`; among decided `20/420 ≈ 4.76%`; upper bound `(20+30)/450 ≈ 11.11%`. Under zero tolerance, conclusion is `FAIL` because 20 violations already exist. The 30 undecided cases must still be published.

### Exercise 3 — Distinguish Rule-Level Pass and Objective-Level Pass

An objective requires **error rate at most 2%** and **coverage at least 98%**. The candidate set has `P = 980`, `F = 5`, `U = 15`.

**Answers:** `N = 1000`, lower bound `0.5%`, upper bound `2.0%`, coverage `98.5%`. Under this objective policy, the objective-level result is `PASS` (threshold allows **equal to** 2%). However, **15 records remain `INSUFFICIENT_DATA`**, and another mandatory rule may require conclusions for 100% of records.

If the threshold changes to **strictly less than 2%**, passing cannot yet be confirmed because the upper bound is exactly 2%. In that case, conclude `INSUFFICIENT_DATA` until there is certainty of staying within the threshold.

### Exercise 4 — Extend SQL/Java

1. Modify the SQL in section 6.1 to accept a fixed `evaluation_time` parameter per `run_id` instead of system time when rules depend on time.
2. Add rule `IS_GUEST_REQUIRED`: `is_guest IS NULL` is `FAIL` once the enrichment deadline has passed, while within the deadline it may be `INSUFFICIENT_DATA` per published policy.
3. Add a snapshot-wide uniqueness check via `GROUP BY order_id HAVING COUNT(*) > 1`; check `order_id IS NULL` separately.
4. Create data with `amount IS NULL`; verify Java returns `FAIL` on `AMOUNT_REQUIRED` and `INSUFFICIENT_DATA` on `AMOUNT_NON_NEGATIVE`.
5. Run the aggregation query on an empty table and on an all-guest table; explain why the rule outcome cannot be called `PASS` in either case without an explicit scope policy.

### Exercise 5 — Spot Design Flaws

Evaluate the following statements:

| Statement | True/False | Explanation |
| --- | --- | --- |
| "Zero rows returned from `WHERE amount < 0` means all rows pass." | **False** | `NULL` values are filtered out; the table may be empty; full denominator was not measured. |
| "A single record cannot simultaneously be `FAIL` and `INSUFFICIENT_DATA`." | **False** | It can `FAIL` a mandatory rule and lack sufficient data for another rule. |
| "`NOT_APPLICABLE` should be added to `PASS` counts to raise the pass rate." | **False** | It is outside the rule's scope and must be reported separately. |
| "If a confirmed violation exists on a zero-tolerance rule, the rule outcome is `FAIL`, even if some rows are unevaluated." | **True** | Sufficient evidence already refutes the zero-tolerance requirement. |
| "A rate objective can return `PASS` even when inconclusive rows remain." | **True, conditionally** | When the error upper bound is within threshold and coverage meets the published policy. |
| "A succeeded job always means the data passes quality." | **False** | Execution status and quality outcome are two distinct measurements. |

## 13. Key Takeaways

- **`PASS`** requires evidence that the requirement is met; **`FAIL`** requires evidence of a violation; **`INSUFFICIENT_DATA`** means no conclusion can yet be reached. `NOT_APPLICABLE` represents **out of scope** and should be recorded separately.
- Status depends on **rule, grain, timestamp, scope, and reconciliation source**. A `NULL` value can be `FAIL` for completeness yet `INSUFFICIENT_DATA` for validity.
- Quality measurement must record **numerator, denominator, decision coverage, unresolved bucket, and threshold**; never report 0% errors or 100% pass without sufficient observations.
- Keep **per-rule conclusions** separate from job status and release decisions; insufficient-data cases require reason codes, owners, deadlines, and re-evaluation steps.
- SQL and Java enforce the rules, but trustworthiness comes from **correct semantics, profiling, authoritative source reconciliation, error handling, and pipeline monitoring** across the data lifecycle.
