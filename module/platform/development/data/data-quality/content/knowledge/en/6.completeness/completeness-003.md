# Defining Conditionally Required Fields by Business Rules

> **Chapter:** Completeness  
> **Module:** DATA_QUALITY  
> **Objective:** Determine when a data field must have a value based on **entity type, status, processing channel, timing, and business policy**; design conditional completeness rules, calculate rates with the right denominator, handle failing records, and implement checks in SQL/Java.

## 1. Why Is `NOT NULL` Not Enough?

Suppose an orders table has `customer_id`:

- Orders from registered customers **must have** `customer_id`.
- Orders from customers buying without an account (**guest customers**) may **omit** `customer_id`.
- Orders whose customer type is unclassified must wait for enrichment before deciding whether `customer_id` is required.

If you enforce `customer_id IS NOT NULL` across the entire table, valid guest orders are falsely flagged. If you allow empty `customer_id` everywhere, failures on registered customers go undetected.

The issue here is **conditional completeness**. A field is not required **in every situation**, yet becomes mandatory **when a condition holds**.

| Record | `customer_type` | `customer_id` | Customer ID Rule Outcome |
| --- | --- | --- | --- |
| O101 | `REGISTERED` | `C001` | **Pass:** required field has a value. |
| O102 | `REGISTERED` | `NULL` | **Fail:** missing required field. |
| O103 | `GUEST` | `NULL` | **Not applicable:** policy permits missing ID. |
| O104 | `NULL` | `NULL` | **Insufficient data:** customer type is unknown. |

Key takeaway: **a missing value is an observation; a completeness violation is a conclusion based on rules and context**.

## 2. Types of Completeness Requirements

| Requirement Type | Definition | Example |
| --- | --- | --- |
| **Unconditionally required** | Must have a value in every record within the defined table/scope. | `order_id` required for all published orders. |
| **Conditionally required** | Required only when a business predicate holds true. | `customer_id` required if `customer_type = 'REGISTERED'`. |
| **State-dependent required** | Required only after a workflow reaches a specific state. | `shipped_at` required when `order_status = 'SHIPPED'`. |
| **Channel/transaction-type required** | Depends on execution method. | `gateway_transaction_id` required for gateway payments after capture and sync completion. |
| **Jurisdiction/unit/effective-period required** | Applies by entity group, region, or policy version. | `tax_id` may be required for a business customer group under approved policy. |
| **At least one of several fields required** (*at least one*) | At least one field in a group must carry a value. | For direct contact channels, provide `email` **or** `phone`. |
| **Co-required** (*all-or-none*) | If one component is present, the remaining components must also be present per contract. | When providing a shipping address, `country_code` and `postal_code` may be co-required by regional policy. |
| **Time-bound required** | May be temporarily absent during enrichment, but must appear before a committed deadline. | Payment confirmation code may arrive late; only count as a rule violation after SLA expiration. |

These requirement types can be combined. For instance, `tracking_number` is required only when `delivery_method = 'SHIPPING'`, `order_status = 'SHIPPED'`, **and** the carrier is contracted to require a tracking code.

**Do not infer mandatory status from column names.** Names like `customer_id`, `transaction_id`, or `completed_at` only suggest business intent; owners must confirm definitions, states, and exceptions.

### 2.1. Differences Between `NULL`, Empty Strings, and Business Values

In SQL, `NULL` means no value is stored. For text columns, `''` and `'   '` usually also count as **missing** when evaluating identifiers. However:

- `0` is **a present value**, not automatically missing. For example, a zero amount can be valid under a promotion policy.
- `false` in a boolean column is **a defined value**, distinct from `NULL`.
- Strings `'UNKNOWN'`, `'N/A'`, or `'-'` may be **missing-data placeholders** in a source, but should be treated as missing only after agreeing on a value dictionary and normalization rules.
- A populated identifier can still be **invalid** or **inaccurate**. Completeness `PASS` does not prove validity or accuracy.

Retain both the **raw value** and traceable normalized output; avoid arbitrarily inserting fake codes to make missingness rates look lower.

## 3. Modeling Context-Aware Rules

A conditional completeness rule can be expressed as:

```text
If applicability condition C(record, context) = TRUE
then field F(record) must be PRESENT.
```

In logic notation:

\[
C(r) \Rightarrow \operatorname{present}(F(r))
\]

However, in real data, `C(r)` is sometimes **undetermined** due to missing context. In that case, do not treat `C = UNKNOWN` as `FALSE` to automatically exempt the record.

A rule specification should include:

| Component | Role | Example |
| --- | --- | --- |
| `rule_id`, `rule_version` | Identifier and version for reproducibility | `REGISTERED_CUSTOMER_ID`, `1.0` |
| `dataset`, `grain`, `scope` | Which dataset and what each record represents | One row for current state of each order |
| `applicability_condition` | Condition requiring the field | `customer_type = 'REGISTERED'` |
| `required_field` | Field that must hold a value | `customer_id` |
| `presence_policy` | What counts as having a value | Non-`NULL`, non-empty after `TRIM` |
| `effective_from` and `exceptions` | Policy timeframe and exemptions | Guest customers out of scope |
| `required_evidence` | Source needed to determine applicability | `customer_type` from customer system |
| `grace_period`, `watermark` | When data is ready for final verdict | Wait for enrichment within agreed SLA |
| `owner`, `severity`, `action` | Responsibility and response on failure | Customer data team; quarantine or alert |

### 3.1. Do Not Mix Conditional Rules with Prerequisite Rules

Suppose `customer_type` is empty:

- Rule **`CUSTOMER_TYPE_REQUIRED`** may `FAIL` when customer type is required at publication time.
- Rule **`REGISTERED_CUSTOMER_ID`** is `INSUFFICIENT_DATA`, because it is unknown whether it applies to this order.

One record can **simultaneously** produce `FAIL` on a prerequisite rule and `INSUFFICIENT_DATA` on a dependent rule. This is not a contradiction: they answer two different questions.

If enriching `customer_type` has an SLA, the prerequisite status may be **insufficient data** while within the window and **SLA breach** once expired. Missing the deadline still does not reveal which customer type the order belongs to.

### 3.2. Lock Scope Before Writing `CASE`

For example, `tax_id` is required only for business customers **in markets covered by current policy**. The condition `customer_kind = 'COMPANY'` alone may be too broad. You must confirm market, contract type, effective date, and exemptions.

Do not guess rules from a field name; exact conditions must come from business/legal owners or data contracts with versions and lookup sources. While conditions remain unsettled, record **undetermined** rather than turning guesses into data-blocking rules.

## 4. Practical Cases: Common Conditional Requirements

Assume `orders_snapshot` holds the latest state of orders; one `order_id` corresponds to one order in the reconciled source.

| Illustrative Rule | Applicability Condition | Required Field | Exceptions / Unresolved Cases |
| --- | --- | --- | --- |
| `ORDER_ID_REQUIRED` | All received orders | `order_id` | No exemptions once in scope. |
| `REGISTERED_CUSTOMER_ID` | `customer_type = 'REGISTERED'` | `customer_id` | `GUEST`: out of scope; unknown `customer_type`: wait. |
| `PAID_CARD_TRANSACTION_ID` | `payment_method = 'CARD'` and `payment_status = 'PAID'`, gateway source synced | `gateway_transaction_id` | Cash/bank transfer: out of scope; missing watermark: wait. |
| `SHIPPED_AT_REQUIRED` | `order_status = 'SHIPPED'` | `shipped_at` | Not yet handed to carrier: not yet required. |
| `TRACKING_REQUIRED` | `delivery_method = 'SHIPPING'`, `order_status = 'SHIPPED'`, `carrier_tracking_required = true` | `tracking_number` | Store pickup: out of scope; unclear carrier flag: wait. |
| `CONTACT_CHANNEL_PRESENT` | Customer selected direct contact per policy | At least one of `email`, `phone` | Other contact channels allowed by contract may exist. |

**The rules in this table are illustrative for the lesson**, not universal enterprise standards. Specifically, `PAID` must have clear semantics (*captured* vs. merely *authorized*); you cannot conclude a transaction ID is missing while reference tables have not finished syncing.

### 4.1. `AND` and `OR` Condition Branches

For `TRACKING_REQUIRED`, applicability is the **conjunction** (`AND`) of three conditions. If one branch is definitely false (e.g. `delivery_method = 'PICKUP'`), the rule is not applicable. If a branch needed to decide scope is unknown, the outcome is undetermined unless another branch suffices to prove the rule does not apply.

For `CONTACT_CHANNEL_PRESENT`, **field sufficiency** is a **disjunction** (`OR`):

```text
has_email OR has_phone
```

That is an "at least one" rule, **not** "both required". If policy requires **exactly one** channel, a different rule (exclusive-or) is needed, documenting why having both is disallowed.

### 4.2. Evaluation Outcomes

| Outcome | When Recorded? | Typical Action |
| --- | --- | --- |
| **`PASS`** | Confirmed rule applies and required field holds a value per presence policy. | Log result and evidence. |
| **`FAIL`** | Confirmed rule applies, any waiting periods elapsed, yet field remains missing. | Log failed record, classify severity, fix source/quarantine/reprocess. |
| **`NOT_APPLICABLE`** | Sufficient evidence confirms rule does not apply. | Exclude from rule denominator; continue checking independent rules. |
| **`INSUFFICIENT_DATA`** | Missing information to determine applicability or conclude at the current time. | Log reason, missing source, owner, and recheck deadline. |

Technical outcomes like `RULE_EXECUTION_ERROR` (SQL timeout or lost connection) should be stored in a **separate `execution_status`**; do not treat them as data-quality `FAIL`. When a rule fails to execute, the corresponding quality conclusion generally lacks evidence.

## 5. Conditional Decision Flow

```mermaid
flowchart TD
    A["Read rule + record + context"] --> B{"Enough evidence to determine scope?"}
    B -->|No| C["INSUFFICIENT_DATA: request additional evidence"]
    B -->|Yes| D{"Does rule apply?"}
    D -->|No| E["NOT_APPLICABLE"]
    D -->|Yes| F{"Does required field have a value?"}
    F -->|Yes| G["PASS"]
    F -->|No| H{"Has policy waiting window elapsed?"}
    H -->|Not yet| C
    H -->|Elapsed or no grace period| I["FAIL: log violation and reason"]
    C --> J["Monitor watermark / recheck / SLA"]
```

Structure evaluation in steps:

1. **Confirm definitions:** which field, grain, policy version, and authoritative source?
2. **Determine applicability scope:** is the record definitely required to have the field or definitely exempt? If not, record **insufficient data**.
3. **Check field presence:** normalize `NULL`, empty strings, whitespace, and placeholders per contract.
4. **Check enrichment timing/events:** is the field required at ingest or only once the order reaches a status/SLA boundary?
5. **Conclude per rule:** persist `PASS/FAIL/NOT_APPLICABLE/INSUFFICIENT_DATA` along with `reason_code` and data lineage.
6. **Track unresolved cases:** re-evaluate when reference data updates, watermark advances, or commitments expire; never leave data waiting indefinitely.

An applicability branch proven false can rule out the rule even when another branch is missing. For example, `delivery_method = 'PICKUP'` makes shipping tracking non-applicable even if `carrier_tracking_required` is `NULL`, provided policy confirms pickup does not use shipping.

## 6. PostgreSQL SQL: Checking Required Fields by Customer Type

Assume table `stg_orders` has `order_id text`, `customer_type text`, `customer_id text`, `batch_id text`. The data is a staging snapshot before dropping invalid rows. Per contract, `customer_type` accepts only `REGISTERED` or `GUEST`; other/missing values need a separate domain-validity rule.

### 6.1. Record-Level Classification

```sql
SELECT
    batch_id,
    order_id,
    customer_type,
    customer_id,
    CASE
        WHEN customer_type = 'GUEST' THEN 'NOT_APPLICABLE'
        WHEN customer_type = 'REGISTERED'
             AND NULLIF(BTRIM(customer_id), '') IS NULL
            THEN 'FAIL'
        WHEN customer_type = 'REGISTERED' THEN 'PASS'
        ELSE 'INSUFFICIENT_DATA'
    END AS assessment,
    CASE
        WHEN customer_type = 'GUEST' THEN 'GUEST_EXEMPT'
        WHEN customer_type = 'REGISTERED'
             AND NULLIF(BTRIM(customer_id), '') IS NULL
            THEN 'REGISTERED_CUSTOMER_ID_MISSING'
        WHEN customer_type = 'REGISTERED'
            THEN 'REGISTERED_CUSTOMER_ID_PRESENT'
        ELSE 'CUSTOMER_TYPE_UNRESOLVED'
    END AS reason_code
FROM stg_orders
WHERE batch_id = :batch_id;
```

Parameters like `:batch_id` are supplied by the database driver or query tool, **not auto-generated PostgreSQL variables**. When running directly, use application bindings or proper parameterized values.

Because `NULL = 'REGISTERED'` evaluates to SQL `UNKNOWN`, `CASE` falls through to `ELSE`. Thus records missing `customer_type` are never misclassified as guests. If the source sends `'OTHER'`, this rule cannot determine applicability; a **separate domain rule `CUSTOMER_TYPE_ALLOWED`** must record `FAIL` for unsupported codes.

`BTRIM` handles leading/trailing spaces, but does not automatically catch every Unicode space or placeholder like `'N/A'`. Additional normalization rules must be approved, versioned, and applied consistently across SQL and Java.

### 6.2. Measuring Results with Clear Denominators

```sql
WITH evaluated AS (
    SELECT CASE
        WHEN customer_type = 'GUEST' THEN 'NOT_APPLICABLE'
        WHEN customer_type = 'REGISTERED'
             AND NULLIF(BTRIM(customer_id), '') IS NULL
            THEN 'FAIL'
        WHEN customer_type = 'REGISTERED' THEN 'PASS'
        ELSE 'INSUFFICIENT_DATA'
    END AS outcome
    FROM stg_orders
    WHERE batch_id = :batch_id
),
counts AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (WHERE outcome = 'PASS') AS pass_rows,
        COUNT(*) FILTER (WHERE outcome = 'FAIL') AS fail_rows,
        COUNT(*) FILTER (
            WHERE outcome = 'INSUFFICIENT_DATA'
        ) AS insufficient_rows,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_APPLICABLE'
        ) AS not_applicable_rows
    FROM evaluated
)
SELECT
    total_rows,
    pass_rows, fail_rows, insufficient_rows, not_applicable_rows,
    pass_rows + fail_rows AS decided_rows,
    pass_rows + fail_rows + insufficient_rows AS candidate_rows,
    ROUND(
        pass_rows::numeric /
        NULLIF(pass_rows + fail_rows, 0), 4
    ) AS completeness_among_decided,
    ROUND(
        fail_rows::numeric /
        NULLIF(pass_rows + fail_rows + insufficient_rows, 0), 4
    ) AS confirmed_missing_share_on_candidates,
    ROUND(
        (pass_rows + fail_rows)::numeric /
        NULLIF(pass_rows + fail_rows + insufficient_rows, 0), 4
    ) AS decision_coverage,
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

The aggregation above uses a **zero-tolerance** policy: a single confirmed violation sets the batch rule status to `FAIL`; if no violations exist yet pending cases remain, it returns `INSUFFICIENT_DATA`. Systems allowing an error threshold need a different, explicitly published decision policy.

**Denominator distinctions:**

- `total_rows = P + F + U + A`: all received rows; `A` is not-applicable rows.
- `decided_rows = P + F`: applicability confirmed and concluded.
- `candidate_rows = P + F + U`: rows not yet confirmed out of scope, which may contain records later resolving to `NOT_APPLICABLE`.
- `completeness_among_decided = P/(P+F)`: field completeness rate **among rows confirmed applicable**, not to be labeled completeness of the entire source.
- `decision_coverage = (P+F)/(P+F+U)`: share of candidate set with a firm verdict; does not replace **source ingestion coverage**.

If `total_rows = 0` while the manifest expects orders, that is a **batch-level completeness** issue; never report 100% completeness simply because zero rows violated the rule.

### 6.3. Check Prerequisites Independently

```sql
SELECT
    COUNT(*) AS rows_in_batch,
    COUNT(*) FILTER (
        WHERE order_id IS NULL OR BTRIM(order_id) = ''
    ) AS missing_order_id,
    COUNT(*) FILTER (
        WHERE customer_type IS NULL
           OR customer_type NOT IN ('REGISTERED', 'GUEST')
    ) AS invalid_customer_type,
    COUNT(*) FILTER (
        WHERE customer_type = 'REGISTERED'
          AND NULLIF(BTRIM(customer_id), '') IS NULL
    ) AS missing_registered_customer_id
FROM stg_orders
WHERE batch_id = :batch_id;
```

By separating `invalid_customer_type`, we know how many records could not be checked by the customer ID rule because the **condition was missing or out of domain**. In pipelines carrying historical data, `customer_type` values and policies may evolve over time, so apply only the domain matching the source version.

### 6.4. Distinguish "At Least One Required" from "Per-Field Required"

Suppose an order requires a contact method where either `email` or `phone` is acceptable. Then:

```sql
SELECT
    order_id,
    CASE
        WHEN NULLIF(BTRIM(email), '') IS NOT NULL
          OR NULLIF(BTRIM(phone), '') IS NOT NULL
            THEN 'PASS'
        ELSE 'FAIL'
    END AS contact_completeness
FROM stg_orders
WHERE contact_required IS TRUE;
```

This checks only **presence of at least one value**; it does not confirm valid email/phone formatting, opt-in permission, or reachability. Those belong to validity/accuracy and data-usage policies. Records with `contact_required IS NULL` must route to `INSUFFICIENT_DATA` or a separate prerequisite rule rather than becoming "not applicable" because `WHERE` filtered them out.

## 7. Multi-Layer Conditional Rules and Enrichment Latency

Example: a payment gateway transaction ID is required when:

1. `payment_method = 'CARD'`.
2. `payment_status = 'PAID'`, where `PAID` is confirmed to mean captured.
3. The reference system has enough data to verify transaction IDs up to the transaction's **reconciliation deadline**.

If `gateway_transaction_id` is absent within the allowed sync window, record **`INSUFFICIENT_DATA`** temporarily. Once the gateway source has sufficient evidence and the ID is still missing, conclude **`FAIL`**.

### 7.1. Decision Table

| `payment_method` | `payment_status` | Transaction ID | Source Watermark Sufficient? | Outcome |
| --- | --- | --- | --- | --- |
| `BANK_TRANSFER` | `PAID` | Empty | Any | `NOT_APPLICABLE` if bank transfers are outside the card-gateway rule. |
| `CARD` | `PENDING` | Empty | Any | `NOT_APPLICABLE` for the "captured" rule. |
| `CARD` | `PAID` | Present | Enough evidence ID matches source | `PASS` for presence. |
| `CARD` | `PAID` | Empty | Not yet | `INSUFFICIENT_DATA`, continue monitoring reconciliation. |
| `CARD` | `PAID` | Empty | Yes | `FAIL` missing ID after source fully synced. |
| Unknown | `PAID` | Empty | Unclear | `INSUFFICIENT_DATA` on applicability scope. |

**Watermark** must represent the timestamp up to which the reconciliation source actually supplied/closed data, not merely the last job run time. A job succeeding without reading new events does not prove source data is complete.

### 7.2. PostgreSQL SQL with a Fixed Evaluation Cutoff

Assume table `order_payment_check` is normalized to one row per payment order with `payment_method`, `payment_status`, `gateway_transaction_id`, `paid_at timestamptz`. Table `dq_run_context` has exactly one row per `run_id`, containing `evaluated_at` and `gateway_watermark`.

```sql
SELECT
    o.order_id,
    CASE
        WHEN o.payment_method IS NOT NULL
         AND o.payment_method <> 'CARD'
            THEN 'NOT_APPLICABLE'
        WHEN o.payment_status IS NOT NULL
         AND o.payment_status <> 'PAID'
            THEN 'NOT_APPLICABLE'
        WHEN o.payment_method IS NULL
          OR o.payment_status IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN NULLIF(BTRIM(o.gateway_transaction_id), '') IS NOT NULL
            THEN 'PASS'
        WHEN o.paid_at IS NULL
          OR c.gateway_watermark IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN c.gateway_watermark <
             o.paid_at + INTERVAL '10 minutes'
            THEN 'INSUFFICIENT_DATA'
        ELSE 'FAIL'
    END AS result_code
FROM order_payment_check AS o
CROSS JOIN dq_run_context AS c
WHERE c.run_id = :run_id
  AND o.batch_id = :batch_id;
```

**Critical assumptions:** the 10-minute grace period is illustrative, `PAID` means *captured*, and `gateway_watermark` reliably confirms source transaction completeness up to that mark. `evaluated_at` should be persisted with the run for reproducibility, while waiting relies on the source watermark. If **`dq_run_context` has zero rows** due to a system failure, `CROSS JOIN` causes the query to return zero rows: orchestration must record `RULE_EXECUTION_ERROR/INSUFFICIENT_DATA` for the entire run, **never** treat it as all passing.

Missing `paid_at` may be a **`FAIL` on an independent required-timestamp rule**; the `INSUFFICIENT_DATA` outcome on the transaction ID rule should still be saved. Check timestamps must share the same timezone and semantics across sources.

## 8. Java 17: Executing and Persisting Per-Rule Results

This Java 17 example implements two rules: required customer ID for registered orders and card transaction ID when evidence is sufficient. Do not hardcode exceptions unapproved by business owners.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class ConditionalCompleteness {
    enum Outcome { PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE }

    record Evaluation(String ruleId, Outcome outcome, String reasonCode) {}

    record Order(
        String orderId,
        String customerType,
        String customerId,
        String paymentMethod,
        String paymentStatus,
        String gatewayTransactionId,
        Instant paidAt
    ) {}

    static Evaluation checkCustomerId(Order order) {
        Objects.requireNonNull(order, "order");
        if ("GUEST".equals(order.customerType())) {
            return new Evaluation(
                "REGISTERED_CUSTOMER_ID", Outcome.NOT_APPLICABLE,
                "GUEST_EXEMPT");
        }
        if (!"REGISTERED".equals(order.customerType())) {
            return new Evaluation(
                "REGISTERED_CUSTOMER_ID", Outcome.INSUFFICIENT_DATA,
                "CUSTOMER_TYPE_UNRESOLVED");
        }
        if (isBlank(order.customerId())) {
            return new Evaluation(
                "REGISTERED_CUSTOMER_ID", Outcome.FAIL,
                "REGISTERED_CUSTOMER_ID_MISSING");
        }
        return new Evaluation(
            "REGISTERED_CUSTOMER_ID", Outcome.PASS,
            "REGISTERED_CUSTOMER_ID_PRESENT");
    }

    static Evaluation checkCardTransactionId(
        Order order, Instant gatewayWatermark
    ) {
        Objects.requireNonNull(order, "order");
        String method = order.paymentMethod();
        String status = order.paymentStatus();

        if (method != null && !"CARD".equals(method)
                || status != null && !"PAID".equals(status)) {
            return new Evaluation(
                "PAID_CARD_TRANSACTION_ID", Outcome.NOT_APPLICABLE,
                "OUT_OF_CARD_PAID_SCOPE");
        }
        if (method == null || status == null) {
            return new Evaluation(
                "PAID_CARD_TRANSACTION_ID", Outcome.INSUFFICIENT_DATA,
                "PAYMENT_SCOPE_UNRESOLVED");
        }
        if (!isBlank(order.gatewayTransactionId())) {
            return new Evaluation(
                "PAID_CARD_TRANSACTION_ID", Outcome.PASS,
                "GATEWAY_ID_PRESENT");
        }
        if (order.paidAt() == null || gatewayWatermark == null) {
            return new Evaluation(
                "PAID_CARD_TRANSACTION_ID", Outcome.INSUFFICIENT_DATA,
                "PAYMENT_REFERENCE_NOT_READY");
        }
        Instant due = order.paidAt().plus(Duration.ofMinutes(10));
        if (gatewayWatermark.isBefore(due)) {
            return new Evaluation(
                "PAID_CARD_TRANSACTION_ID", Outcome.INSUFFICIENT_DATA,
                "WAITING_FOR_GATEWAY_WATERMARK");
        }
        return new Evaluation(
            "PAID_CARD_TRANSACTION_ID", Outcome.FAIL,
            "GATEWAY_TRANSACTION_ID_MISSING_AFTER_SLA");
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
```

For production use, include `rule_version`, `run_id`, `dataset_version`, `evaluation_time`, `scope`, `evidence_version`, and `recheck_at` in the result model. Domain checks on `customer_type` and `payment_method` need separate validity rules; an uncontracted value like `'OTHER'` does not automatically become a valid exemption.

This Java code cannot detect **missing entire batches**, cross-batch duplicate keys, or end-to-end pipeline latency; dataset-level SQL, manifests, and ingestion monitoring are required. Java's `isBlank` handles Unicode whitespace differently from PostgreSQL's `BTRIM`: maintain a **unified test suite** and shared normalization policy if exact parity is required.

## 9. Thresholds, Rates, and Monitoring Tables

Suppose a batch has 8 rows for the customer ID rule with results:

| Outcome | Record Count |
| --- | ---: |
| `PASS` | 2 |
| `FAIL` | 2 |
| `INSUFFICIENT_DATA` | 2 |
| `NOT_APPLICABLE` | 2 |

Total is 8, yet **rows with confirmed rule applicability** is only `2 + 2 = 4`. Therefore:

```text
completeness_among_decided = 2 / 4 = 50%
decision_coverage          = 4 / 6 ≈ 66.67%
confirmed_missing_share    = 2 / 6 ≈ 33.33%
not_applicable_share       = 2 / 8 = 25%
```

Never claim "50% of all source orders have complete customer IDs": the metric only states **50% of records confirmed within the rule's scope**. The two unresolved records could turn out to be registered or guest; missing entire batches are also absent from this denominator.

### 9.1. Lower and Upper Bounds on Failure Rate

On the candidate set `N = P + F + U`, you can report conservative bounds:

```text
lower_confirmed_failure_bound = F / N
upper_possible_failure_bound  = (F + U) / N
```

With `P=2, F=2, U=2`: the interval is `33.33%–66.67%`. This is a **scenario range for unresolved outcomes**, not a statistical confidence interval. If some `U` records later resolve to `NOT_APPLICABLE`, the final applicable denominator must be recalculated.

### 9.2. Choosing Thresholds by Intended Use

| Rule | Illustrative Threshold | Action on Breach |
| --- | --- | --- |
| `ORDER_ID_REQUIRED` | Zero tolerance for missing key | Block target load / quarantine rows per policy. |
| `REGISTERED_CUSTOMER_ID` | Max missing rate approved by business; always report `U` | File source ticket, re-enrich; block if impact exceeds threshold. |
| `PAID_CARD_TRANSACTION_ID` | Agreed deadline for gateway evidence | Wait for watermark; confirmed post-deadline failures must be remediated. |
| `CONTACT_CHANNEL_PRESENT` | May vary by order type, market, and channel | Business review before blocking records. |

Thresholds in this table are **illustrative guidelines**—there is no universal threshold across systems. Even a low error rate can be unacceptable when impacting key identification, compliance, or money. Always report **absolute error counts**, **denominators**, **unevaluated counts**, and **severity**, not just a single percentage.

### 9.3. Separating Field, Record, and Dataset Completeness

| Measurement Level | Example | Risk of Viewing Only One Level |
| --- | --- | --- |
| **Conditional field** | Among registered customers, `customer_id` is non-empty | Fails to catch un-ingested orders. |
| **Record** | All currently required fields on an order are present | Combining rules can hide how many rules are unresolved. |
| **Dataset** | All order keys per source manifest arrived | Same row count can still miss IDs if one ID loaded twice. |
| **Pipeline over time** | Orders/batches arrive on schedule, watermark advances | Old data has full fields yet is stale. |

To measure source-level dataset completeness, independent expectations are required: key manifests, emitted event counts, upstream metrics, or well-defined watermarks. Without a denominator, there is **insufficient evidence to assert full-dataset completeness**, even if every field on arrived rows passes.

## 10. Handling Conditionally Missing Records in Pipelines

```mermaid
flowchart LR
    A["Business source and data contract"] --> B["Ingest, check types and unconditional fields"]
    B --> C["Enrich customer type / status / watermark"]
    C --> D["Evaluate conditional SQL / Java rules"]
    D --> E{"Outcome"}
    E -->|PASS / N/A| F["Continue to remaining rules"]
    E -->|INSUFFICIENT| G["Log reason, recheck, and owner"]
    E -->|FAIL| H["Quarantine / fix source / reprocess"]
    G --> C
    H --> D
    F --> I["Aggregate completeness and monitor"]
```

**For `FAIL`**: retain `record_key`, `rule_id`, version, raw record/value, violation reason, and data timestamp. Choose blocking, quarantine, source remediation, or rerun based on impact. Ensure fixes are **idempotent** so replays do not introduce duplicate keys.

**For `INSUFFICIENT_DATA`**: record the missing source, `recheck_at`, and maximum deadline; rerun when reference data updates. Expiration does not turn an unknown condition into `false`; it only establishes grounds for an **enrichment SLA breach** under a separate rule.

**For `NOT_APPLICABLE`**: store the exemption reason; a guest order exempt from customer ID is **not** exempt from order key, amount, status, or freshness rules.

**Do not self-heal with synthetic data.** Filling `customer_id = 'UNKNOWN'`, picking an arbitrary `gateway_transaction_id`, or inventing a `tracking_number` masks failures and harms accuracy. If business has a legitimate fallback, document the policy and evidence source before implementation.

### 10.1. Sample Result Record

```yaml
run_id: "dq-20261210-1000"
dataset: "sales.orders_snapshot"
record_key: "O104"
rule_id: "REGISTERED_CUSTOMER_ID"
rule_version: "1.0"
outcome: "INSUFFICIENT_DATA"
reason_code: "CUSTOMER_TYPE_UNRESOLVED"
evidence:
  customer_type: null
  customer_id: null
source_watermark: "2026-12-10T09:55:00+07:00"
evaluated_at: "2026-12-10T10:00:00+07:00"
recheck_at: "2026-12-10T10:15:00+07:00"
owner: "customer-data-pipeline"
```

This is an **illustrative format**. Operational systems should separate run metadata, rule definitions, and personal data; store only the minimal evidence needed for lineage under proper access control. Include `execution_status` so you know whether the rule succeeded, rather than treating every record without an outcome as `PASS`.

### 10.2. Reducing False Positives and False Negatives

| Issue | Cause | Fix |
| --- | --- | --- |
| **False positive:** guest order missing ID marked `FAIL` | Overly broad unconditional rule | Add confirmed customer-type condition. |
| **False positive:** missing `transaction_id` before source arrives | Ignored latency/watermark | Add `INSUFFICIENT_DATA` status and reconciliation SLA. |
| **False negative:** registered customer missing ID gets published | Rule allowed empty across entire column | Enforce check on `REGISTERED` branch. |
| **False negative:** entire batch missing yet null rate = 0 | Checked only arrived data | Reconcile manifests, watermarks, expected key lists. |
| **False negative:** `'UNKNOWN'` placeholder counted as present | Inconsistent presence policy | Normalize against an approved value dictionary. |
| **Non-reproducible evaluation** | Used wall-clock time or unpersisted dynamic source | Pin `run_id`, dataset version, cutoff, and watermark. |

## 11. Practice Exercises

### Exercise 1 — Conditional Classification

Suppose the rule is "registered customers must have `customer_id`"; `GUEST` may omit the ID. Classify:

| Record | `customer_type` | `customer_id` | Outcome |
| --- | --- | --- | --- |
| A | `REGISTERED` | `C09` | `PASS` |
| B | `REGISTERED` | `'   '` | `FAIL` |
| C | `GUEST` | `NULL` | `NOT_APPLICABLE` |
| D | `NULL` | `NULL` | `INSUFFICIENT_DATA` |
| E | `NULL` | `C10` | `INSUFFICIENT_DATA` on **scope**, even though ID is present |
| F | `GUEST` | `C11` | `NOT_APPLICABLE` for this rule, though customer semantics should be reviewed |

**Question:** Can E pass an unconditional rule "`customer_id` is present"? **Yes**, yet you cannot use that result to automatically declare E a registered customer; the two rules have different scopes.

### Exercise 2 — Compute Denominators

In a batch of 500 orders, the customer ID rule returns `PASS=300`, `FAIL=20`, `INSUFFICIENT_DATA=30`, `NOT_APPLICABLE=150`. Compute:

- Decided rows and candidate rows.
- Completeness among decided rows.
- Confirmed missing share on candidate set.
- Decision coverage and not-applicable share.

**Answer:**

```text
decided_rows       = 300 + 20 = 320
candidate_rows     = 300 + 20 + 30 = 350
completeness_among_decided = 300 / 320 = 93.75%
confirmed_missing_share    = 20 / 350 ≈ 5.71%
decision_coverage           = 320 / 350 ≈ 91.43%
not_applicable_share        = 150 / 500 = 30%
```

Never report the missing rate as `20/500 = 4%` and call it "the missing ID rate of registered customers", because 150 guest orders are outside the rule and 30 cases remain unresolved. If the rule has a threshold, evaluate the unresolved group before declaring pass.

### Exercise 3 — Distinguish Condition and Timing

Order X pays by `CARD`, status `PAID`, `gateway_transaction_id = NULL`. Examine two contexts:

1. Source watermark currently covers only before `paid_at + 10 minutes`.
2. Source watermark has passed `paid_at + 10 minutes`, full reconciliation ran, and transaction ID is still absent.

**Answer:** (1) `INSUFFICIENT_DATA`, keep reason waiting for reconciliation source. (2) `FAIL` on conditionally required field past deadline. If `paid_at` is missing, a separate completeness rule for the timestamp is needed—never automatically assume the customer has not paid.

### Exercise 4 — Write SQL/Java

Using `stg_orders`:

1. Add rule `SHIPPED_AT_REQUIRED` when `order_status = 'SHIPPED'`.
2. Write rule `TRACKING_REQUIRED` applying only when `delivery_method='SHIPPING'` and `carrier_tracking_required = true`; check `order_status='SHIPPED'`.
3. Check `contact_required`: if `true`, at least one of `email` or `phone` must be present. If `NULL`, record `INSUFFICIENT_DATA`.
4. Write test cases covering `NULL`, `''`, whitespace-only strings, `false`, `0`, and policy placeholders.
5. Aggregate `PASS/FAIL/U/N/A` by `run_id`; run on an empty batch and explain why it cannot automatically report 100% completeness.

### Exercise 5 — Evaluate Statements

| Statement | True/False | Reason |
| --- | --- | --- |
| "`customer_id` is a foreign key so it must be `NOT NULL` for every order." | **False** | Guest orders may be allowed by business; foreign key and mandatory are separate concepts. |
| "A `NULL` field is always a completeness error." | **False** | Must check whether the rule applies and whether enrichment is still pending. |
| "`customer_type = NULL` can be treated as `GUEST` to skip checks." | **False** | Insufficient evidence to take the exemption branch. |
| "Having a `customer_id` proves the customer is accurate." | **False** | Completeness only checks presence; accuracy requires matching the actual person. |
| "Store `NOT_APPLICABLE` and `INSUFFICIENT_DATA` alongside `PASS/FAIL`." | **True** | Keeps denominators accurate and enables re-evaluation. |
| "An empty batch has 0 missing rows, so source completeness is 100%." | **False** | Expected counts or key sets from source are needed; 0/0 proves nothing. |
| "One record can `FAIL` a prerequisite rule while returning `INSUFFICIENT_DATA` on a dependent rule." | **True** | The two rules evaluate different requirements. |

## 12. Takeaways

- **Required fields must tie to business conditions**: customer type, state, processing channel, timing, version, and evidenced exceptions.
- **`NULL`/blank is a symptom**, whereas `FAIL` depends on applicability scope and timing. Never treat `UNKNOWN` in a condition as `FALSE` to skip checks.
- **`PASS`, `FAIL`, `NOT_APPLICABLE`, `INSUFFICIENT_DATA`** must be persisted per rule; job execution outcomes are tracked separately.
- **Completeness rates** need **accurate denominators**, unresolved counts, and source coverage. Never ignore missing full batches, empty strings, or invalid placeholders.
- Operationalize rules with **SQL/Java, profiling, thresholds, evidence, failed-record handling, reconciliation, and pipeline monitoring**; mark quality complete only when both data and semantics have sufficient backing.
