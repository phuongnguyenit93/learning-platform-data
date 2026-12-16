# Intra-Record Field Consistency

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **intra-record consistency**: fields within a single record must jointly satisfy defined business constraints and logical relationships.
2. Distinguish consistency checks from **completeness, validity, accuracy, uniqueness, and timeliness**; recognize that a record can have all fields properly formatted yet still be self-contradictory.
3. Design rules for **conditional dependencies**, **state combinations**, **timestamp ordering**, **arithmetic constraints**, and **unit/currency alignment**.
4. Properly handle `NULL`, fields not yet due to be populated, non-applicable fields, and rules with insufficient evidence; never treat `UNKNOWN` as `PASS` or `FAIL` arbitrarily.
5. Implement measurements and evidence in **PostgreSQL**, model results in **Java 17+**, and avoid monetary precision errors and traceability errors when data is versioned.
6. Define error rates, denominators, impact levels, and a detect–quarantine–remediate–re-evaluate workflow in the pipeline.

**Context:** This lesson belongs to the **Consistency** chapter of the **DATA_QUALITY** module. The module focuses on assessing data quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, combining data profiling, metric/rule design, erroneous record handling, and pipeline monitoring with SQL/Java. In this lesson, the primary scope is **a single logical record**: asking not only whether each field is "individually valid," but also whether **those fields can be simultaneously true according to business rules**.

## 1. A Record Can Be Valid Per Field Yet Self-Contradictory

Consider an illustrative order record:

```json
{
  "order_id": "O-203",
  "order_status": "DELIVERED",
  "fulfillment_method": "SHIP",
  "paid_at": "2026-12-09T10:00:00+07:00",
  "shipped_at": "2026-12-09T15:00:00+07:00",
  "delivered_at": "2026-12-09T13:00:00+07:00",
  "item_subtotal_vnd": 300000,
  "discount_vnd": 20000,
  "shipping_fee_vnd": 15000,
  "tax_vnd": 0,
  "payable_total_vnd": 300000
}
```

Every timestamp has valid syntax. All monetary amounts are non-negative numbers. The status value `DELIVERED` belongs to the allowed catalog. Yet the record has at least **two contradictions**:

- `delivered_at` is 13:00, which is **earlier than `shipped_at` at 15:00**. If the contract requires goods to be handed over to the carrier before delivery completion is recorded, this is a chronology error.
- According to the approved pricing formula in the example, the payable total is `300000 - 20000 + 15000 + 0 = 295000` VND, which **differs from** `payable_total_vnd=300000`.

This is an **intra-record consistency** issue: two or more fields co-occur yet fail to satisfy a logical relationship. Having all values be `NOT NULL` or parseable does not mean the record is trustworthy.

Conversely, if an order is delivered through a special workflow that does not require a `SHIPPED` state, or `payable_total_vnd` includes an unmodeled fee, the conclusion above **depends on the business contract**. You must not invent invariants on your own and declare data erroneous when actual processes do not follow those assumptions.

### 1.1. What Is a Logical Record?

A row in an order snapshot table may represent the **current state of an order**. A row in an event log may represent **a single state-change event**. The two cases are different:

| Model | Grain | Reasonable Rule | Error-Prone Rule |
| --- | --- | --- | --- |
| `orders_current` | One current row / order | `status=DELIVERED` requires `delivered_at` to be valid and not before `shipped_at`, if that is the contract | Counting two events for the same order as duplicate records |
| `order_events` | One row / event | `event_type=SHIPPED` needs `occurred_at` and appropriate shipping information | Requiring every event to have `delivered_at` |
| `order_line` | One row / order item | `line_total` must be consistent with `quantity × unit_price` after defined adjustments | Comparing each individual `line_total` against the entire order total |

To check **consistency across fields within the same record**, you must fix the exact **grain, object type, and record version**. If you cross multiple tables or multiple event rows to reconcile, that becomes an inter-record/cross-source consistency problem and requires a separate contract.

## 2. Distinguishing Consistency from Other Quality Dimensions

| Dimension | Question | Example |
| --- | --- | --- |
| **Completeness** | Do required fields have values? | `shipped_at` is missing when the order is already delivered |
| **Validity** | Does each individual value belong to its valid domain? | `order_status='DELIVERD'` not in catalog; February 31 does not exist |
| **Consistency** | Are the fields logically compatible with each other? | `delivered_at < shipped_at`; total amount differs from formula |
| **Accuracy** | Do the values match real-world evidence? | Does the amount match the reconciled payment ledger? |
| **Uniqueness** | Are there multiple records with the same key where duplicates are disallowed? | Two current rows with the same `order_id` |
| **Timeliness** | Is the data available within SLA? | Order delivered at 09:00 but data warehouse updated at 15:00 |

A single condition can involve **multiple dimensions**. For example, "if delivered then `delivered_at` must be present" is both **conditional completeness** and a prerequisite for fields to be consistent. Governance teams need to decide how to assign primary `dimension` and secondary labels without **double-counting the same defect** as two separate defective records in aggregate metrics.

**Consistency does not prove accuracy.** If `payable_total=295000` matches the formula computed from the monetary fields in the same record, all five fields could still be wrong together due to an incorrect input price list. To verify accuracy, you need independent authoritative documents or sources.

## 3. Categories of Intra-Record Constraints

| Check Category | Illustrative Invariant | Issue Detected |
| --- | --- | --- |
| **Conditional dependency** | If `fulfillment_method=SHIP` and `status=READY_TO_SHIP` then `shipping_address` must be present | Status already requires shipping, but shipping attributes are missing |
| **State combination** | `status=CANCELLED` cannot coexist with `delivered_at` in workflows that forbid completion after cancellation | Two mutually exclusive lifecycle states |
| **Timestamp chronology** | When both are meaningful, `created_at <= paid_at <= shipped_at <= delivered_at` in a standard delivery flow | Out-of-order events, wrong time zone, or manual entry errors |
| **Arithmetic sum** | `total = subtotal - discount + shipping + tax` | Wrong total, missing adjustment item, wrong rounding rule |
| **Related domain constraint** | If `currency=VND` then monetary amounts are stored in integer VND units | One field governs the meaning of another field |
| **Dependent value range** | `0 <= discount <= item_subtotal` under direct item discount policy | Discount exceeds allowed amount |
| **Exclusive choice** | If `fulfillment_method=PICKUP` then `pickup_location_id` must be present; if `SHIP` then delivery address is required at the appropriate milestone | Object lacks data supporting the chosen branch |
| **Flag and value** | `refund_applied=true` requires `refund_amount>0`, if the business defines an actual refund occurrence | Flag does not match the related value |

The invariants above are **only examples requiring business sign-off**. For example:

- A delivered order can still be **refunded after delivery**; do not impose a rule "`REFUNDED` ⇒ `delivered_at IS NULL`" if reality allows it.
- An order **with partial payment** can have `paid_amount < payable_total`. The rule "`paid_amount=payable_total`" only applies if the payment status defines **full collection** and all refunds/adjustments are processed in the same period.
- A **store pickup** order does not require a shipping address; if a record contains an address copied from the customer profile, that is not automatically a contradiction.
- Actual completion date can be earlier than the **estimated date**, which is usually good news rather than a chronology error.

Every rule must clearly state **when it applies**, not just its logical expression.

## 4. Writing Rules with Applicability, Prerequisites, and Assertions

A reliable rule typically has the form:

\[
\text{Applicability}(r) \;\Rightarrow\; \text{Invariant}(r).
\]

For example:

> For a record in the current order snapshot, if `fulfillment_method=SHIP` and `order_status=DELIVERED`, then both `shipped_at` and `delivered_at` must be present, and `delivered_at >= shipped_at`.

This condition has four components:

1. **Scope:** current-state table, one row per order, fixed snapshot/version.
2. **Applicability condition:** a delivery order in `DELIVERED` status.
3. **Evaluation prerequisites:** both timestamps are present for comparison; if missing, a separate completeness failure or an unevaluable status is needed.
4. **Assertion:** the delivery timestamp must not precede the carrier handover timestamp.

Explicitly define the distinction between:

- `PASS`: applicability condition is clearly known and the invariant holds.
- `FAIL`: evaluated with sufficient evidence and the invariant is violated.
- `SKIPPED`: rule does not apply per contract, e.g., `PICKUP` orders in a shipping chronology rule.
- `INDETERMINATE`: missing required context/timestamp or insufficient rule version to conclude.
- `ERROR`: engine failed to compute due to technical error, not because data was proven wrong.

For rules that **require dependent fields**, a separate `FAIL` result can be emitted for **conditional completeness**. You should not both mark a chronology `FAIL` and coerce `NULL` to zero to fabricate a timestamp; a chronology rule only has grounds when both timestamps are valid.

### 4.1. Expressing Implication Under Three-Valued Logic

In SQL, `NULL` expressions cause many comparisons to evaluate to **`UNKNOWN`** rather than `FALSE`. For example:

```sql
-- SQL three-valued logic: both comparisons can return UNKNOWN if one side is NULL.
SELECT
    NULL::timestamptz
      <= TIMESTAMPTZ '2026-12-10 12:00:00+07' AS is_before,
    (NULL::numeric = 100::numeric) AS amount_matches;
```

If you write:

```sql
-- Insufficient: NULL rows do not appear because WHERE only selects TRUE.
SELECT *
FROM orders_current
WHERE NOT (delivered_at >= shipped_at);
```

Rows with missing timestamps are excluded by `WHERE` because `NOT UNKNOWN` is still `UNKNOWN`. That does not prove the record satisfies the rule. You must **explicitly classify prerequisites and outcomes**, for example using `CASE` with explicit `IS NULL` branches.

### 4.2. Distinguishing Not-Yet-Due Missing Fields from Required Missing Fields

`created_at` should exist as soon as the order is created; `delivered_at` can be empty while in `PAID` or `SHIPPED` status. If a rule requires all timestamps to be non-null at every stage, the failure rate will be artificially inflated. Use a **state machine** or versioned lifecycle catalog to know when a field must be present.

Example of an allowed delivery order flow:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAID
    PAID --> READY_TO_SHIP
    READY_TO_SHIP --> SHIPPED
    SHIPPED --> DELIVERED
    CREATED --> CANCELLED
    PAID --> CANCELLED
    READY_TO_SHIP --> CANCELLED
```

This is **a minimal illustrative model**. Real systems may have `PARTIALLY_PAID`, `PAYMENT_FAILED`, `RETURNED`, `REFUNDED`, redelivery, or post-delivery cancellation. Do not apply this state machine to every order/system without verifying the actual process.

## 5. Designing Monetary Rules: Arithmetic Constraints and Rounding

Suppose the pricing team defines:

\[
\text{payable\_total\_vnd}
=\text{item\_subtotal\_vnd}
-\text{discount\_vnd}
+\text{shipping\_fee\_vnd}
+\text{tax\_vnd}.
\]

Necessary conditions:

- The four components and total are all in the **same VND unit**, share the same **tax-inclusive/exclusive** definition, same snapshot, and same grain.
- `discount_vnd` is a direct discount in the model, **not** representing a post-delivery refund entry.
- Values are rounded according to the approved policy. For integer VND, use `NUMERIC(18,0)` or `BigDecimal`; never use `double` to check transactional amounts.
- If `shipping_fee_vnd` is already included in `item_subtotal_vnd`, the formula above **does not apply**; a different definition must be used.

With the example:

```text
item_subtotal_vnd = 300000
discount_vnd      = 20000
shipping_fee_vnd  = 15000
tax_vnd           = 0
payable_total_vnd = 300000
expected_total    = 295000
difference        = 5000
```

Under this contract, the total-amount invariant **FAILs**, but that alone is insufficient to determine **which field is wrong**: the total may be wrong, discount may not be updated, shipping fee may be wrong, or the formula structure may not reflect a new adjustment. The result must report **all components and the formula version**, and never overwrite `payable_total_vnd` with the recomputed number without justification.

### 5.1. Is Tolerance Acceptable?

When data is integer VND and the contract requires exact match, use:

```text
ABS(payable_total_vnd - expected_total_vnd) = 0
```

If the real system allows discrepancies due to tax/loyalty-point allocation rules, **the tolerance threshold must have an approved source**, be part of `rule_version`, and match the unit. Never arbitrarily set `±1000 VND` just to lower failure counts. It may be necessary to compare individual components before comparing the total to pinpoint the exact type of discrepancy.

### 5.2. Arithmetic Match Does Not Prove Actual Collected Money

Intra-record addition measures **consistency** among components. If all components come from an erroneous price table, the sum still PASSes. To confirm actual collected money, you must check **accuracy** against trustworthy, timely documents/ledgers; to confirm there are no duplicate transaction rows, you need **uniqueness** at the transaction grain.

## 6. Timestamp Consistency

Temporal rules must compare **instants normalized to the same reference frame**. Do not compare timestamp strings because two strings with different offsets can still represent **the exact same absolute instant**.

For example:

```text
2026-12-09T10:00:00+07:00
2026-12-09T03:00:00Z
```

Both values are the same instant. Querying `TIMESTAMPTZ` in PostgreSQL and `Instant` in Java compares accurately along the timeline; whereas `TIMESTAMP WITHOUT TIME ZONE` is local date-time and needs zone/offset context before inferring absolute ordering.

Illustrative constraints:

- `paid_at >= created_at` if `paid_at` truly marks payment completion and the workflow forbids paying before order creation.
- `delivered_at >= shipped_at` if both exist and "delivered" is defined as occurring after "carrier handover."
- `cancelled_at >= created_at` if cancellation time is recorded after order creation; do not require cancelled orders to have never been paid.
- `received_at >= event_at` **is not always strictly true** if the source has clock skew or the event timestamp is generated after receipt; a **clock skew** rule is needed, and this usually relates more to timeliness/temporal validity than an intra-record state error.

**Asynchronous context:** Denormalized data may update `order_status` to `DELIVERED` before `delivered_at` finishes syncing. At an intermediate snapshot, a missing relationship does not by itself prove the source event is wrong. You must distinguish:

1. **Transient/immature data state**: wait for the grace window and re-evaluate.
2. **Persistent contradiction**: after the sync deadline, the invariant still fails.
3. **Definition mismatch**: status and timestamp represent different events or the contract is outdated.

These must be reflected in the measurement: `snapshot_id`, `as_of`, completeness level, and rerun history.

## 7. Designing Rule IDs and Result Contracts

Organizations should use stable, versioned rule IDs:

| Illustrative Rule ID | Applicability Condition | Check | Failure Type |
| --- | --- | --- | --- |
| `DQ.ORDER.DELIVERY_CHRONOLOGY` | `SHIP`, `DELIVERED`, both timestamps present | `delivered_at >= shipped_at` | `DELIVERY_BEFORE_SHIPPING` |
| `DQ.ORDER.PAYABLE_COMPONENT_SUM` | Orders using approved pricing formula, all components present | Total matches formula | `PAYABLE_TOTAL_MISMATCH` |
| `DQ.ORDER.DISCOUNT_WITHIN_SUBTOTAL` | Orders applying direct item discount | `0 <= discount <= subtotal` | `DISCOUNT_OUT_OF_BOUND` |
| `DQ.ORDER.READY_SHIP_ADDRESS_REQUIRED` | `SHIP`, `READY_TO_SHIP` | Shipping address has sufficient value per contract | `REQUIRED_ADDRESS_MISSING` |
| `DQ.ORDER.CANCEL_NOT_DELIVERED` | Standard order workflow disallowing post-delivery cancel | `CANCELLED` does not co-occur with `delivered_at` | `CANCELLED_WITH_DELIVERY_TIMESTAMP` |
| `DQ.ORDER.FULFILLMENT_STATE_COMBINATION` | Fulfillment method and status present | Combination exists in allowed state table | `INVALID_STATE_COMBINATION` |

A result should minimally contain:

```json
{
  "result_id": "run-20261210-01:O-203:DQ.ORDER.DELIVERY_CHRONOLOGY",
  "run_id": "run-20261210-01",
  "rule_id": "DQ.ORDER.DELIVERY_CHRONOLOGY",
  "rule_version": "1.0.0",
  "dimension": "CONSISTENCY",
  "dataset": "orders_current",
  "snapshot_id": "orders-20261210-1200",
  "scope_type": "ROW",
  "scope_key": {
    "source_system": "checkout",
    "order_id": "O-203"
  },
  "outcome": "FAIL",
  "reason_code": "DELIVERY_BEFORE_SHIPPING",
  "observed": {
    "shipped_at": "2026-12-09T08:00:00Z",
    "delivered_at": "2026-12-09T06:00:00Z"
  },
  "expected_condition": "delivered_at >= shipped_at",
  "as_of": "2026-12-10T05:00:00Z",
  "evaluated_at": "2026-12-10T05:01:00Z",
  "severity": "HIGH"
}
```

`shipped_at=08:00Z` corresponds to 15:00 +07; `delivered_at=06:00Z` corresponds to 13:00 +07. Evidence preserves both timestamps clearly; do not guess which field must be fixed.

In environments with personal or financial data, avoid logging raw `shipping_address`, card numbers, or customer details in error logs. Prefer storing **null flags, record IDs, numeric deltas, rule metadata, and an `evidence_ref`** pointing to access-controlled evidence.

### 7.1. Separating Rule Outcome from Remediation State

`outcome=FAIL` is the verdict on the current snapshot. `remediation_state=WAITING_FOR_SOURCE` merely indicates waiting for source verification. Once fixed, a new run may `PASS`, while the old `FAIL` result must be retained for auditing. Never delete history or silently alter prior-period numbers.

## 8. Data Profiling for Intra-Record Relationships

Before locking invariants, profile **existing combinations**:

- Count the distribution of `order_status × fulfillment_method` and ratios by source/app version.
- Count rows having both `shipped_at` and `delivered_at` to understand coverage of chronology checks; separately count rows missing each timestamp.
- Inspect the distribution of `payable_total - expected_total`, common discrepancy buckets, median, and extreme outliers; do not auto-correct everything to the modal value.
- Analyze the `cancelled_at IS NOT NULL` flag by status and time window.
- Test rules by **partition, source_system, product/fulfillment type**, as different valid workflows may exist.
- Identify older **schema or rule versions** in historical snapshots to avoid mislabeling data from workflows that did not yet use new fields.

A single signal is not enough to conclude: if 99.9% of `DELIVERED` orders have `shipped_at`, there could still be 0.1% internal delivery flows that intentionally omit `shipped_at` by design. Consult the business owner before turning observed patterns into mandatory rules.

**Recommended baseline storage:** applicable count, `PASS`, `FAIL`, `SKIPPED`, `INDETERMINATE` counts, distinct failed records, and snapshot/version per period. Error rates are only meaningful under the same rule definition and denominator.

## 9. PostgreSQL: Generating Row-Level Cross-Field Check Results

Suppose the system has an immutable snapshot table `orders_current`, with one row per order:

```text
orders_current(
    order_row_id         BIGINT PRIMARY KEY,
    snapshot_id          TEXT,
    source_system        TEXT,
    order_id             TEXT,
    order_status         TEXT,
    fulfillment_method   TEXT,
    shipping_address     TEXT,
    created_at           TIMESTAMPTZ,
    paid_at              TIMESTAMPTZ,
    shipped_at           TIMESTAMPTZ,
    delivered_at         TIMESTAMPTZ,
    cancelled_at         TIMESTAMPTZ,
    currency             TEXT,
    item_subtotal_vnd    NUMERIC(18,0),
    discount_vnd         NUMERIC(18,0),
    shipping_fee_vnd     NUMERIC(18,0),
    tax_vnd              NUMERIC(18,0),
    payable_total_vnd    NUMERIC(18,0),
    available_at         TIMESTAMPTZ
)
```

In this lab, this table **has already been deduplicated per order** at an upstream layer; `ROW`-level results do not by themselves guarantee business key uniqueness. `snapshot_id` points to **a reproducible version**. Assumed status codes are `CREATED`, `PAID`, `READY_TO_SHIP`, `SHIPPED`, `DELIVERED`, and `CANCELLED`; fulfillment methods are `SHIP` or `PICKUP`. Replace these values with the actual contract when deploying.

### 9.1. Classifying PASS/FAIL/SKIPPED/INDETERMINATE

Measure three row-level rules:

1. `DELIVERY_CHRONOLOGY`: in the `SHIP` flow, `DELIVERED` orders must have both timestamps and `delivered_at >= shipped_at`.
2. `PAYABLE_COMPONENT_SUM`: for orders using VND and the approved formula, `payable_total` must equal the component sum.
3. `DISCOUNT_WITHIN_SUBTOTAL`: for orders with both amounts present, discount must be between 0 and item subtotal.

```sql
-- PostgreSQL. Classification at grain one order / one snapshot.
WITH scoped AS (
    SELECT *
    FROM orders_current
    WHERE snapshot_id = 'orders-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
),
evaluated AS (
    SELECT o.*,
        CASE
            WHEN order_status IS NULL OR fulfillment_method IS NULL
                THEN 'INDETERMINATE'
            WHEN order_status NOT IN (
                'CREATED', 'PAID', 'READY_TO_SHIP',
                'SHIPPED', 'DELIVERED', 'CANCELLED'
            ) OR fulfillment_method NOT IN ('SHIP', 'PICKUP')
                THEN 'INDETERMINATE'
            WHEN order_status <> 'DELIVERED'
              OR fulfillment_method <> 'SHIP'
                THEN 'SKIPPED'
            WHEN shipped_at IS NULL OR delivered_at IS NULL
                THEN 'INDETERMINATE'
            WHEN delivered_at < shipped_at
                THEN 'FAIL'
            ELSE 'PASS'
        END AS chronology_outcome,
        CASE
            WHEN currency IS NULL
                THEN 'INDETERMINATE'
            WHEN currency <> 'VND'
                THEN 'SKIPPED'
            WHEN item_subtotal_vnd IS NULL
              OR discount_vnd IS NULL
              OR shipping_fee_vnd IS NULL
              OR tax_vnd IS NULL
              OR payable_total_vnd IS NULL
                THEN 'INDETERMINATE'
            WHEN payable_total_vnd <> (
                item_subtotal_vnd - discount_vnd
                + shipping_fee_vnd + tax_vnd
            )
                THEN 'FAIL'
            ELSE 'PASS'
        END AS amount_outcome,
        CASE
            WHEN currency IS NULL
                THEN 'INDETERMINATE'
            WHEN currency <> 'VND'
                THEN 'SKIPPED'
            WHEN item_subtotal_vnd IS NULL OR discount_vnd IS NULL
                THEN 'INDETERMINATE'
            WHEN discount_vnd < 0
              OR item_subtotal_vnd < 0
              OR discount_vnd > item_subtotal_vnd
                THEN 'FAIL'
            ELSE 'PASS'
        END AS discount_outcome
    FROM scoped AS o
),
rule_results AS (
    SELECT
        e.snapshot_id,
        e.order_row_id,
        e.source_system,
        e.order_id,
        x.rule_id,
        x.rule_version,
        x.outcome,
        x.evidence,
        CASE
            WHEN x.outcome = 'FAIL'
                THEN x.failure_reason
            WHEN x.outcome = 'SKIPPED'
                THEN 'RULE_NOT_APPLICABLE'
            WHEN x.outcome = 'INDETERMINATE'
                THEN 'INSUFFICIENT_OR_INVALID_PREREQUISITE'
            ELSE 'CONDITION_SATISFIED'
        END AS reason_code
    FROM evaluated AS e
    CROSS JOIN LATERAL (
        VALUES
        (
            'DQ.ORDER.DELIVERY_CHRONOLOGY'::text,
            '1.0.0'::text,
            e.chronology_outcome,
            'DELIVERY_BEFORE_SHIPPING'::text,
            jsonb_build_object(
                'order_status', e.order_status,
                'fulfillment_method', e.fulfillment_method,
                'shipped_at', e.shipped_at,
                'delivered_at', e.delivered_at
            )
        ),
        (
            'DQ.ORDER.PAYABLE_COMPONENT_SUM'::text,
            '1.0.0'::text,
            e.amount_outcome,
            'PAYABLE_TOTAL_MISMATCH'::text,
            jsonb_build_object(
                'currency', e.currency,
                'subtotal', e.item_subtotal_vnd,
                'discount', e.discount_vnd,
                'shipping_fee', e.shipping_fee_vnd,
                'tax', e.tax_vnd,
                'payable_total', e.payable_total_vnd,
                'expected_total',
                    e.item_subtotal_vnd - e.discount_vnd
                    + e.shipping_fee_vnd + e.tax_vnd
            )
        ),
        (
            'DQ.ORDER.DISCOUNT_WITHIN_SUBTOTAL'::text,
            '1.0.0'::text,
            e.discount_outcome,
            'DISCOUNT_OUT_OF_BOUND'::text,
            jsonb_build_object(
                'currency', e.currency,
                'subtotal', e.item_subtotal_vnd,
                'discount', e.discount_vnd
            )
        )
    ) AS x(
        rule_id, rule_version, outcome, failure_reason, evidence
    )
)
SELECT
    snapshot_id, order_row_id, source_system, order_id,
    rule_id, rule_version, outcome, reason_code, evidence
FROM rule_results
ORDER BY order_row_id, rule_id;
```

**Explanation of results:**

1. `scoped` selects a fixed snapshot and cutoff. Using `available_at` **does not automatically reproduce old values** if the table is updated in place; the snapshot must genuinely retain history or be frozen.
2. The chronology rule only **evaluates when `status=DELIVERED` and `method=SHIP`**, avoiding flagging missing `delivered_at` on undelivered orders. If either timestamp is missing, it returns `INDETERMINATE`; a separate conditional completeness rule should handle missing timestamps.
3. The monetary rule only applies when `currency=VND`. For other currencies, it returns `SKIPPED` since a corresponding rule/formula is required; when `currency` is missing, whether the VND formula applies is unknown, so it returns `INDETERMINATE`.
4. The discount rule and sum rule are **two distinct assertions**. An order with `discount<0` whose total matches the formula can `PASS` the sum rule and `FAIL` the discount-bound rule; both must be investigated.
5. `CROSS JOIN LATERAL VALUES` produces **one result per rule per row** and retains relevant evidence. Do not embed raw `shipping_address` into `evidence` to prevent leaking personal data.
6. The `reason_code` for indeterminate outcomes here is generic; operational systems can split out specific codes such as `MISSING_STATUS`, `MISSING_SHIPPED_AT`, `MISSING_AMOUNT_COMPONENT`, `UNMAPPED_FULFILLMENT` to route to the right owner.

**Note on invalid states:** When `order_status` is outside the domain, the chronology rule does not place it in `SKIPPED`. The outcome is `INDETERMINATE` because the preconditions for rule applicability are unmet; a separate **validity** rule must report the out-of-catalog status.

### 9.2. Computing Denominators and Failure Rates per Rule

Suppose results are stored in `dq_consistency_results`, where each `(run_id, snapshot_id, rule_id, rule_version, order_row_id)` has **exactly one effective result**:

```text
dq_consistency_results(
    run_id TEXT,
    snapshot_id TEXT,
    rule_id TEXT,
    rule_version TEXT,
    order_row_id BIGINT,
    outcome TEXT,
    reason_code TEXT
)
```

```sql
SELECT
    rule_id,
    rule_version,
    COUNT(*) AS target_rows,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (WHERE outcome = 'SKIPPED') AS skipped,
    COUNT(*) FILTER (
        WHERE outcome = 'INDETERMINATE'
    ) AS indeterminate,
    COUNT(*) FILTER (WHERE outcome = 'ERROR') AS execution_errors,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'FAIL')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS', 'FAIL')), 0
        ), 2
    ) AS failure_pct_evaluated
FROM dq_consistency_results
WHERE run_id = 'dq-run-20261210-01'
  AND snapshot_id = 'orders-20261210-1200'
GROUP BY rule_id, rule_version
ORDER BY rule_id, rule_version;
```

The `failure_pct_evaluated` rate uses **`PASS + FAIL`** as the denominator, excluding `SKIPPED`, `INDETERMINATE`, and `ERROR`. This is the rate over **evaluable targets**, and must not be labeled "error rate across all orders" if a large fraction of orders are out of scope or lack prerequisites.

To measure **evaluation coverage** over the set actually **eligible for the rule**, track `eligible_count` separately. You cannot blindly use `target_rows` because it includes validly `SKIPPED` `PICKUP` orders. In addition, `UNKNOWN_APPLICABILITY` buckets must be published and investigated.

### 9.3. Counting Distinct Failed Records Across Multiple Rules

```sql
SELECT
    COUNT(*) AS failed_rule_results,
    COUNT(DISTINCT order_row_id) AS distinct_failed_order_rows
FROM dq_consistency_results
WHERE run_id = 'dq-run-20261210-01'
  AND snapshot_id = 'orders-20261210-1200'
  AND outcome = 'FAIL';
```

One order failing three rules yields **3 failed results** but is still only **1 distinct affected order row**. If `order_row_id` is only unique within each `source_system`, include the source in the counting key, or use a genuinely unique technical key. When comparing across runs, fix the snapshot so you do not recount the same order across multiple timestamps.

## 10. PostgreSQL: How Do In-Table Constraints Differ from Quality Controls?

Some invariants can be expressed as **`CHECK` constraints** or write-time conditions:

```sql
-- Illustrative narrow table constraint, NOT auto-executed.
ALTER TABLE orders_current
ADD CONSTRAINT chk_discount_range_example
CHECK (
    discount_vnd IS NULL
    OR item_subtotal_vnd IS NULL
    OR (
        item_subtotal_vnd >= 0
        AND discount_vnd >= 0
        AND discount_vnd <= item_subtotal_vnd
    )
);
```

This `CHECK` example **intentionally permits NULLs**, meaning it **does not check completeness**; it only blocks pairs of present numbers with an invalid relationship. A plain SQL `CHECK (discount_vnd <= item_subtotal_vnd)` **does not reject rows where the expression evaluates to `UNKNOWN`** due to `NULL`. If the business requires both fields to always be present, you also need `NOT NULL` or conditional completeness checks.

Distinguish between:

- **Write-time constraints:** prevent invariant-violating records from entering the table where feasible; useful for simple, stable conditions.
- **DQ checks on existing data:** detect source defects, historical versions, legacy systems, late-arriving records, and complex business rules.
- **Workflow rules:** can adapt by business state/version, blocking risky steps rather than merely rejecting every record.

An intra-table `CHECK` cannot prove two systems are mutually accurate or match actual collected amounts. Such reconciliations require authoritative sources and separate context.

## 11. Java 17+: Simple Rule Engine for a Single Order

The Java example below enforces two invariants: **shipping chronology** and **VND total sum**. Results return an outcome and reason code rather than a boolean. The code is suited for exercises or single-record processing; production requires rule/version configuration, source policies, auditable result persistence, and data protection.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public class RowConsistencyChecks {
    enum Outcome { PASS, FAIL, SKIPPED, INDETERMINATE }

    record Order(
        String orderId,
        String status,
        String fulfillmentMethod,
        Instant shippedAt,
        Instant deliveredAt,
        String currency,
        BigDecimal subtotal,
        BigDecimal discount,
        BigDecimal shippingFee,
        BigDecimal tax,
        BigDecimal payableTotal
    ) {}

    record Result(
        String ruleId,
        String ruleVersion,
        Outcome outcome,
        String reasonCode,
        String evidenceSummary
    ) {}

    static Result chronology(Order order) {
        String rule = "DQ.ORDER.DELIVERY_CHRONOLOGY";
        if (order.status() == null || order.fulfillmentMethod() == null) {
            return new Result(
                rule, "1.0.0", Outcome.INDETERMINATE,
                "MISSING_APPLICABILITY_CONTEXT", "status/method missing"
            );
        }
        if (!List.of(
                "CREATED", "PAID", "READY_TO_SHIP",
                "SHIPPED", "DELIVERED", "CANCELLED"
            ).contains(order.status())
                || !List.of("SHIP", "PICKUP")
                    .contains(order.fulfillmentMethod())) {
            return new Result(
                rule, "1.0.0", Outcome.INDETERMINATE,
                "UNMAPPED_BUSINESS_STATE", "state/method needs mapping"
            );
        }
        if (!"DELIVERED".equals(order.status())
                || !"SHIP".equals(order.fulfillmentMethod())) {
            return new Result(
                rule, "1.0.0", Outcome.SKIPPED,
                "RULE_NOT_APPLICABLE", "not a shipped delivery completion"
            );
        }
        if (order.shippedAt() == null || order.deliveredAt() == null) {
            return new Result(
                rule, "1.0.0", Outcome.INDETERMINATE,
                "MISSING_CHRONOLOGY_TIMESTAMP", "required timestamp missing"
            );
        }
        boolean ordered =
            !order.deliveredAt().isBefore(order.shippedAt());
        return new Result(
            rule, "1.0.0", ordered ? Outcome.PASS : Outcome.FAIL,
            ordered ? "CONDITION_SATISFIED" : "DELIVERY_BEFORE_SHIPPING",
            "shipped=" + order.shippedAt()
                + "; delivered=" + order.deliveredAt()
        );
    }

    static Result payableSum(Order order) {
        String rule = "DQ.ORDER.PAYABLE_COMPONENT_SUM";
        if (order.currency() == null) {
            return new Result(
                rule, "1.0.0", Outcome.INDETERMINATE,
                "MISSING_CURRENCY", "currency missing"
            );
        }
        if (!"VND".equals(order.currency())) {
            return new Result(
                rule, "1.0.0", Outcome.SKIPPED,
                "NON_VND_FORMULA", "different currency policy required"
            );
        }
        if (order.subtotal() == null
                || order.discount() == null
                || order.shippingFee() == null
                || order.tax() == null
                || order.payableTotal() == null) {
            return new Result(
                rule, "1.0.0", Outcome.INDETERMINATE,
                "MISSING_MONETARY_COMPONENT", "amount component missing"
            );
        }
        BigDecimal expected = order.subtotal()
            .subtract(order.discount())
            .add(order.shippingFee())
            .add(order.tax());
        BigDecimal difference = order.payableTotal().subtract(expected);
        boolean matches = difference.compareTo(BigDecimal.ZERO) == 0;
        return new Result(
            rule, "1.0.0", matches ? Outcome.PASS : Outcome.FAIL,
            matches ? "CONDITION_SATISFIED" : "PAYABLE_TOTAL_MISMATCH",
            "expected=" + expected
                + "; observed=" + order.payableTotal()
                + "; difference=" + difference
        );
    }

    static List<Result> evaluate(Order order) {
        Objects.requireNonNull(order);
        return List.of(chronology(order), payableSum(order));
    }

    public static void main(String[] args) {
        Order order = new Order(
            "O-203", "DELIVERED", "SHIP",
            Instant.parse("2026-12-09T08:00:00Z"),
            Instant.parse("2026-12-09T06:00:00Z"),
            "VND",
            new BigDecimal("300000"),
            new BigDecimal("20000"),
            new BigDecimal("15000"),
            BigDecimal.ZERO,
            new BigDecimal("300000")
        );
        for (Result r : evaluate(order)) {
            System.out.println(r.ruleId() + " -> " + r.outcome()
                + " (" + r.reasonCode() + ") " + r.evidenceSummary());
        }
        // DELIVERY_CHRONOLOGY -> FAIL (DELIVERY_BEFORE_SHIPPING)
        // PAYABLE_COMPONENT_SUM -> FAIL (PAYABLE_TOTAL_MISMATCH)
    }
}
```

**Explanation of choices:**

- `Instant` compares absolute points in time without manual time-zone arithmetic. For local date-time strings lacking an offset, validate zone/DST before constructing `Instant`.
- `BigDecimal` avoids floating-point errors when summing monetary values. `compareTo` checks **numeric value**, while scale/format checks belong to a separate rule. For example, requiring integer VND should include scale control and reject fractional amounts as real money.
- `List.of` yields an immutable list, and `Result` does not contain `shippingAddress`. If evidence containing sensitive data must be stored, move it to an access-controlled store and use a reference ID.
- When timestamps are missing, `chronology` returns `INDETERMINATE` rather than inferring `PASS`. If the contract also requires `DELIVERED` to have both timestamps, run a **conditional completeness rule** to flag the missing fields.
- An arithmetic match does not mean `discount_vnd` is valid; separate rules for discount bounds and accuracy against an authoritative source are still needed.

### 11.1. Maintaining Equivalence Between SQL and Java

If PostgreSQL uses `NUMERIC(18,0)` while Java receives amounts with fractional digits, the two engines may produce different results due to rounding and scale handling. If SQL treats `BTRIM` as empty while Java uses `String.isBlank()`, the set of Unicode whitespace characters recognized by the two engines may also differ. A safe strategy:

1. Centrally define **schema, units, timezone, valid states, and null handling**.
2. Tag both implementations with `rule_version` and the normalization version.
3. Test edge-case datasets: nulls, negative numbers, duplicate states, exact boundary timestamps, timestamps with different offsets, very large amounts, and rounding.
4. Store **dual-run results** on the same snapshot to detect discrepancies between engines, without arbitrarily trusting one engine when they disagree.

## 12. From Intra-Record Checks to Pipeline Handling and Monitoring

```mermaid
flowchart TD
    A["Input snapshot / batch"] --> B["Data profiling: field combination distribution"]
    B --> C["Check domain and applicability conditions"]
    C --> D["Run intra-record invariants"]
    D --> E["Record rule_id + scope + outcome + evidence"]
    E --> F["Metrics by rule / source / partition"]
    E --> G{"Impact level and certainty?"}
    G -->|"Critical FAIL"| H["Quarantine / hold risky step"]
    G -->|"INDETERMINATE"| I["Enrich context / verification source"]
    G -->|"Low-severity FAIL"| J["Flag / remediate per SLA"]
    H --> K["Investigate and fix appropriate source"]
    I --> K
    J --> K
    K --> L["Re-evaluate on new snapshot"]
    L --> E
```

### 12.1. Appropriate Quarantine Without Deleting Evidence

A `DELIVERED` order with `delivered_at < shipped_at` should not be automatically fixed by swapping the two timestamps. The root cause could be a wrong timezone, out-of-order event ingestion, manual typo, or a special delivery flow. The system can:

- Temporarily block **delivery SLA reporting** for records with chronology errors if the report does not tolerate uncertainty.
- Preserve the raw record and forward **timestamp evidence** to the shipping owner for verification.
- Once the verification source returns an approved timestamp, create an audited version/correction and recompute affected metrics.
- For non-critical data, allow downstream flow **with flags** rather than deleting; this decision depends on risk and data consumers.

Do not equate **error handling** with **making erroneous rows vanish from measurement**. If all failed rows are quarantined and dashboards only measure remaining rows, the FAIL rate can drop to 0% while input data still contains many contradictions. Two separate metrics are needed: **overall input quality** and **rate of data eligible for downstream consumption**.

### 12.2. When Data Changes After a Snapshot

Systems commonly experience:

- Status updating first, timestamp arriving later.
- Late-arriving events, retries, or ETL reruns.
- Retroactive corrections after business confirmation.
- Version changes in pricing formulas, tax rules, or state machines.

To avoid false alerts, measure with explicit **`as_of`, `snapshot_id`, grace period, and completeness state**. When closing a period, store a `FINALIZED` dataset per policy; if history changes, publish `REVISED` with reason, data/rule version, and downstream impact. Never overwrite prior results without a trace.

### 12.3. Monitoring Metrics to Track

| Metric | Definition | Notes |
| --- | --- | --- |
| `evaluated_rows` | Count of `PASS + FAIL` results by rule and snapshot | Excludes `SKIPPED`/`INDETERMINATE` |
| `failure_rate_evaluated` | `FAIL / (PASS + FAIL)` | Measures only the conclusive set |
| `indeterminate_count` | Count missing prerequisites or unclear applicability | Must be investigated, never treated as PASS |
| `distinct_failed_rows` | Distinct rows with at least one FAIL rule | Avoids double-counting across multiple rules |
| `max_abs_amount_difference` | Largest absolute monetary discrepancy in sum rule | Strictly in VND, do not mix currencies |
| `chronology_failure_count` | Orders with out-of-order timestamps per contract | Break down by source, app, period |
| `unmapped_state_count` | Undefined state/method combinations | May indicate domain error or new business version |
| `quarantine_backlog` | Rows pending verification and resolution | Include age and impact |
| `revision_count` | Number of times finalized results were revised | Signal of weak control over late data/rule changes |

An alert should include **rule, version, source, window, snapshot, row count, denominator, discrepancy magnitude, impact, and owner**. Example: "Source checkout, snapshot 12:00, rule PAYABLE_COMPONENT_SUM: 36/5,200 evaluated orders failed total match; max absolute gap 250,000 VND; verify fees and formula before generating accounting report." This is **an illustrative scenario**, not a universal threshold.

## 13. Common Design Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Checking only per-field `NOT NULL` / regex | Fails to detect cross-field contradictions | Design context-aware invariants |
| Applying one rule to every status | False positives on drafts, pickups, or special workflows | Add applicability conditions and state machine/versioning |
| Using `WHERE NOT(expression)` with `NULL` | Rows lacking prerequisites are skipped as if passing | Use `CASE` classifying `INDETERMINATE` and separate completeness rules |
| Treating `SKIPPED` as `PASS` | Artificially inflated pass rate | Report non-applicable states separately |
| Summing money with `double` | Floating-point drift, hard reconciliation | Use `NUMERIC` / `BigDecimal` and rounding policy |
| Undefined gross/net, tax, and promo terms | Wrong formula causes false errors | Measurement contract and versioning |
| Comparing timestamp strings directly | Different offsets can represent the same instant | Normalize/compare `TIMESTAMPTZ` or `Instant` |
| Requiring `paid_at <= shipped_at` for all workflows | False errors on COD or valid post-delivery payment | Scope constraints by payment type/workflow |
| Assuming `CANCELLED` orders are never delivered | False errors in flows allowing post-delivery cancel/return | Verify valid state transitions |
| Evaluating new status against unsynced timestamps | Turns transient inconsistency into permanent error | Snapshot/grace/watermark and re-evaluation |
| Summing `FAIL` across all rules as failed order count | Double-counts orders violating multiple rules | `COUNT(DISTINCT order_row_id)` at proper grain |
| Auto-editing money/timestamps to satisfy invariants | Preserves internal consistency while falsifying reality | Verify evidence, audited corrections |
| Using formula match as proof of collected cash | Misses upstream source errors | Check accuracy against authoritative ledger |
| Omitting `rule_version` and snapshot | Cannot explain trend shifts when rules change | Versioning + lineage + result history |

## 14. Practice Exercises

A pipeline has an `orders_current` snapshot with the following records. Assumed rules: `SHIP` orders with `status=DELIVERED` must have `shipped_at`/`delivered_at` and `delivered_at >= shipped_at`; VND amounts must satisfy `total = subtotal - discount + shipping + tax`; `discount` is in `[0, subtotal]`.

| Order | Status | Fulfillment | Shipped at | Delivered at | Subtotal | Discount | Shipping | Tax | Payable |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| O-1 | `DELIVERED` | `SHIP` | 09/12 10:00 | 09/12 13:00 | 100000 | 10000 | 10000 | 0 | 100000 |
| O-2 | `DELIVERED` | `SHIP` | 09/12 15:00 | 09/12 13:00 | 200000 | 20000 | 15000 | 0 | 200000 |
| O-3 | `PAID` | `SHIP` | `NULL` | `NULL` | 50000 | 0 | 5000 | 0 | 55000 |
| O-4 | `DELIVERED` | `SHIP` | `NULL` | 09/12 17:00 | 120000 | 10000 | 10000 | 0 | 120000 |
| O-5 | `DELIVERED` | `PICKUP` | `NULL` | `NULL` | 100000 | 0 | 0 | 0 | 100000 |
| O-6 | `SHIPPED` | `SHIP` | 09/12 09:00 | `NULL` | 100000 | 120000 | 10000 | 0 | -10000 |

*For readability, timestamps use the same assumed timezone and are already parsed as instants. Real problems must fully specify date, zone/cutoff, VND currency, and snapshot.*

**Tasks:**

1. For rule `DELIVERY_CHRONOLOGY`, classify each order as `PASS`, `FAIL`, `SKIPPED`, or `INDETERMINATE`. State the denominator for the FAIL rate on the evaluated set.
2. For rule `PAYABLE_COMPONENT_SUM`, compute the expected total for each order. Which order fails to match? Why can we not yet conclude which attribute is wrong?
3. For rule `DISCOUNT_WITHIN_SUBTOTAL`, which order violates it? Distinguish between an arithmetic formula match and a discount lying within its allowed domain.
4. Add a rule `READY_SHIP_ADDRESS_REQUIRED` for `SHIP`, `READY_TO_SHIP` orders; explain why `SHIPPED` or `DELIVERED` may require a different completeness rule while not applying to `PICKUP`.
5. If `O-4` receives `shipped_at` after the cutoff due to late synchronization, should you overwrite the old snapshot's `INDETERMINATE` result with `PASS`? Describe how to store the new evaluation version.
6. If both `O-2` and `O-6` have two `FAIL` rules, why must you not sum rule failures as the number of failed orders?
7. Pick one rule where **accuracy** cannot be concluded solely from two fields being consistent; propose a suitable independent reconciliation source.
8. Write a PostgreSQL query using `CASE` to mark `UNKNOWN` for chronology when `shipped_at IS NULL`; contrast with the behavior of `WHERE NOT(delivered_at >= shipped_at)`.

### Guided Answers

- **Chronology:** `O-1 PASS`; `O-2 FAIL` (delivered before shipped); `O-3 SKIPPED` (not yet delivered); `O-4 INDETERMINATE` (missing `shipped_at`); `O-5 SKIPPED` (pickup does not follow `SHIP` rule); `O-6 SKIPPED` (not yet delivered). The evaluated set has 2 orders, FAIL rate = **1/2 = 50%**; additionally publish 1 indeterminate case and 3 skipped cases.
- **Total amount:** `O-1` expected 100000, matches; `O-2` expected **195000** but recorded 200000, FAIL; `O-3` expected 55000, matches; `O-4` expected 120000, matches; `O-5` expected 100000, matches; `O-6` expected **-10000**, arithmetically matches. **O-6 still has discount exceeding subtotal**; a negative total may also violate another validity rule. This shows **correct addition does not prove component logic is valid**.
- If `O-4` gets new evidence, record a new snapshot or run and re-evaluate. The `INDETERMINATE` result on the old snapshot retains historical value.
- Authoritative ledger/reconciliation documents can verify **accuracy of actual collected money**, provided semantic meaning and timing match rather than assuming order total equals paid cash without a contract.

## 15. Checklist for Designing Intra-Record Invariants

- [ ] Identify grain, record type, schema version, and snapshot.
- [ ] Write cross-field assertions as applicability condition + testable invariant.
- [ ] Confirm the actual business process, state machine, and valid exceptions.
- [ ] Separate rules for completeness, validity, consistency, accuracy, and timeliness even when related.
- [ ] Clearly classify `PASS`, `FAIL`, `SKIPPED`, `INDETERMINATE`, and `ERROR`.
- [ ] Never use boolean expressions containing `NULL` to infer a passing record.
- [ ] Define monetary formulas, units, rounding, tax, discounts, and adjustments properly.
- [ ] Compare timestamps as instants, with timezone checks and rule applicability.
- [ ] Include test data for status branches, nulls, boundaries, negative numbers, rollbacks, and late records.
- [ ] Return results with `rule_id`/`rule_version`, record key, reason code, evidence, and cutoff.
- [ ] Count failed rule results and distinct failed records separately.
- [ ] Publish denominators, coverage, snapshot, source, and completeness level when comparing trends.
- [ ] Quarantine at the appropriate business step, preserving raw data and failure history.
- [ ] Re-evaluate with versioning when data/rules change, without manually tweaking data to "match."

## Key Takeaways

**Intra-record field consistency** means fields **can be simultaneously true** under **the same business contract, grain, and data snapshot**. It encompasses state–attribute relationships, timestamp ordering, arithmetic sums, dependent value domains, and allowed combinations. A sound check requires **applicability conditions**, transparent handling of **`NULL`/insufficient-evidence states**, and recording **rule ID, version, failure scope, evidence, and snapshot**. In **DATA_QUALITY**, SQL and Java automate these invariants, while trustworthy outcomes depend on not confusing **internal consistency** with **external truth**, not double-counting defective records, and not hiding issues by deleting or arbitrarily altering unsupported values.
