# Validating Cross-Field Conditional Rules Within a Record

## 1. When Individual Fields Are Valid Yet the Record Fails

An order may have `payment_method = 'CARD'` (valid catalog value), `card_token = NULL` (valid nullable type), and `order_status = 'PAID'` (valid catalog value). However, if card payment workflows **require a card token** and `PAID` status **requires a payment timestamp**, that record cannot be considered valid merely because each column individually satisfies the schema.

In the **DATA_QUALITY** module, *cross-field conditional validation* defines rules stating **if one or more fields satisfy condition A, other fields must satisfy condition B**. This is a key category within **validity**, sometimes overlapping with **consistency**.

Common examples:

- **Conditional requirement:** if `payment_method = 'CARD'`, `card_token` must be populated.
- **Conditional exclusion:** if `fulfillment_method = 'PICKUP'`, `pickup_store_id` must be present and `shipping_address_id` must be empty.
- **Temporal relationship:** if `order_status = 'PAID'`, `paid_at` must not precede `ordered_at`.
- **Arithmetic relationship:** `0 ≤ discount_amount ≤ gross_amount` and `net_amount = gross_amount − discount_amount` per contract.
- **Status and evidence:** if `order_status = 'CANCELLED'`, both `cancelled_at` and `cancellation_reason` must be present.

Intra-record relational rules **do not prove** factual accuracy against reality. For example, `net_amount` equaling `gross_amount − discount_amount` proves **internal consistency**, not that amounts match the confirmed invoice. Beyond validity/consistency, a DATA_QUALITY system must also measure **completeness**, **accuracy**, **uniqueness**, and **timeliness** at appropriate levels.

### Learning Objectives

After this lesson, learners can:

1. Translate "if … then …" requirements into validation rules with explicit applicability conditions.
2. Distinguish **not applicable**, **required but missing**, and **insufficient evidence to evaluate**.
3. Design **required-if**, **forbidden-if**, **exactly-one-of**, **state-dependent**, and **cross-field range** constraints.
4. Write PostgreSQL and Java 17 implementations executing these rules on the same dataset.
5. Measure violation rates and coverage with exact denominators, detect shifts, record evidence, and integrate results into quality gates.

## 2. Defining the Unit of Evaluation and Business Contract

The running example uses table `staging_orders`. Each row is **one order in a batch snapshot**, with `ingest_row_id` as the unique technical key per received row. Each record contains:

| Column | Illustrative PostgreSQL Type | Meaning |
|---|---|---|
| `batch_id`, `ingest_row_id` | `text` | Intake batch and technical ID for row-level lineage. |
| `payment_method` | `text` | `CARD`, `BANK_TRANSFER`, or `COD`. |
| `card_token` | `text` | Card payment token; raw card numbers are never stored in this lesson. |
| `transfer_reference` | `text` | Bank transfer reference code. |
| `fulfillment_method` | `text` | `DELIVERY` or `PICKUP`. |
| `shipping_address_id` | `text` | Reference to delivery address. |
| `pickup_store_id` | `text` | Pickup store identifier. |
| `order_status` | `text` | `NEW`, `PAID`, `FULFILLED`, or `CANCELLED`. |
| `ordered_at` | `timestamptz` | Order placement timestamp. |
| `paid_at` | `timestamptz` | Payment confirmation timestamp. |
| `cancelled_at` | `timestamptz` | Cancellation timestamp. |
| `cancellation_reason` | `text` | Reason for cancellation. |
| `gross_amount`, `discount_amount`, `net_amount` | `numeric` | Pre-discount total, discount, and net payable amount. |

**Exercise-only assumptions:** Card payments require a token; bank transfers require a transfer reference; `COD` requires neither. Delivery requires *only* a shipping address; store pickup requires *only* a pickup store ID. `PAID` orders require a payment timestamp not earlier than order placement; `CANCELLED` orders require cancellation timestamp and reason. Monetary values represent standard sales (excluding refunds, taxes, or shipping fees in this example formula); `net_amount = gross_amount − discount_amount`. This is a **hypothetical contract**, not a default policy for every business.

Crucially, **never infer business conditions from column names alone**. `card_token` might represent a payment attempt rather than settled capture; `order_status` might represent fulfillment state in another system. Only data owners confirm which rules apply to which dataset, time window, and exceptions.

## 3. Five Common Conditional Patterns

### 3.1. Required-if: If A, Then B Must Be Present

**Rule:** `payment_method = CARD ⇒ card_token is populated`.

| Row | payment_method | card_token | Card Token Rule Verdict |
|---|---|---|---|
| 1 | `CARD` | `tok_abc` | `PASS` |
| 2 | `CARD` | `NULL` | `FAIL` |
| 3 | `COD` | `NULL` | `NOT_APPLICABLE` |
| 4 | `UNKNOWN` | `tok_abc` | `NOT_EVALUATED`; simultaneously payment-method domain rule `FAIL`s |

Never write "`card_token IS NOT NULL`" for every order, because `COD` does not require a token. Nor should `COD` be marked as **passing the card rule**: accurately, that rule **does not apply**.

### 3.2. Forbidden-if and Exactly-One-Of

**Rule:** If `fulfillment_method = DELIVERY`, `shipping_address_id` must be present and `pickup_store_id` **must be absent**; if `PICKUP`, the inverse applies.

This expresses two requirements:

- **Mandatory:** at least the locator matching the fulfillment method must be present.
- **Mutual exclusion:** never populate both locators when the contract permits only **one** active fulfillment mode.

Having both columns blank or both populated causes the record to **FAIL** under the sample contract. However, if business workflows allow switching "from delivery to store pickup" while keeping the old address for audit history, separate **current locator** from **change history** before enforcing this rule.

### 3.3. State-Dependent: Status Determines Required Fields

**Rule:** When `order_status = PAID`, `paid_at` must be populated and `paid_at ≥ ordered_at`. For `NEW`, `FULFILLED`, or `CANCELLED`, the **PAID-only rule** is `NOT_APPLICABLE`; that does not imply those statuses automatically pass payment validation.

If `order_status` contains an out-of-catalog value, an **`order_status` domain rule** must return `FAIL`. The state-dependent rule should return `NOT_EVALUATED` because the condition branch cannot be established. If required `ordered_at` is missing, a separate completeness rule should catch it; `paid_at ≥ ordered_at` cannot be reliably evaluated and becomes `NOT_EVALUATED`.

### 3.4. Multi-Field Implication: Multiple Postconditions

**Rule:** When `order_status = CANCELLED`, `cancelled_at`, `cancellation_reason`, and `cancelled_at ≥ ordered_at` must all hold. This is a **conjunction** of conditions, not merely checking for a cancellation reason.

Separate sub-reason codes: `MISSING_CANCELLED_AT`, `MISSING_CANCEL_REASON`, `CANCELLATION_BEFORE_ORDER`. You can retain one `rule_id` with multiple `reason_code`s, or split into multiple rules if separate thresholds or owners are needed. When computing check failure rates, enforce **one final outcome per `(row, rule)`**; three reason codes do not automatically become three check failures if evaluated under one rule.

### 3.5. Cross-Field Arithmetic Relationships

**Rule:** `gross_amount ≥ 0`, `0 ≤ discount_amount ≤ gross_amount`, and `net_amount = gross_amount − discount_amount`.

Split into:

1. `DQ-AMOUNT-RANGE`: discount lies within gross amount, and gross is non-negative.
2. `DQ-AMOUNT-CONS`: net amount matches the formula.

These check **business domain and internal consistency**, not accuracy. If `gross_amount` is missing, a separate completeness rule tracks missingness; numeric comparisons should emit **not evaluated** when required inputs are missing rather than letting SQL `NULL` silently evaluate as passing.

## 4. Conditional Logic Is Not Data Filtering

In propositional logic, `A ⇒ B` is often written `NOT A OR B`. Yet a data quality system must distinguish **why** a row did not fail.

| Premise A | Postcondition B | Outcome to Record |
|---|---|---|
| Confirmed true | Satisfied | `PASS` |
| Confirmed true | Violated or required field missing | `FAIL` |
| Confirmed false (valid alternative branch) | B need not be checked | `NOT_APPLICABLE` |
| Indeterminate because A is missing/out-of-domain | Insufficient basis to pick branch | `NOT_EVALUATED`; discriminator domain/completeness rule flags its own error |
| A true, but another measurement input missing (e.g., `ordered_at`) | Relation cannot be evaluated | `NOT_EVALUATED`; prerequisite field completeness flags its own error |

**Crucial distinction:**

- `NOT_APPLICABLE`: rule is **not required** for this entity per contract.
- `NOT_EVALUATED`: rule **lacks a reliable verdict** because the branch cannot be resolved or required inputs/infrastructure failed.
- `FAIL`: rule **truly applies and evidence proves a violation**, including when a conditionally required field is `NULL` or blank.

In PostgreSQL, `NULL = 'CARD'` evaluates to **UNKNOWN**, not false. Filtering `WHERE payment_method = 'CARD'` drops `NULL` rows; measuring only remaining rows hides errors on the **branch-discriminator field**. Similarly, SQL `CHECK` constraints let **UNKNOWN** pass; add `NOT NULL`/atomic `CHECK`s or cover `NULL` explicitly. Never assume `CHECK(payment_method <> 'CARD' OR card_token IS NOT NULL)` covers everything if `payment_method` itself is nullable.

## 5. Normalization and NULL Handling

Every field involved in a rule needs an explicit definition of "populated." For the text IDs in this example, `NULL`, `''`, or ASCII spaces only count as missing, checked via:

```sql
NULLIF(BTRIM(card_token), '') IS NOT NULL
```

PostgreSQL's default `BTRIM` strips mainly `U+0020` ASCII spaces at both ends; never assume it strips tabs, NBSP, or all Unicode whitespace. Java's `String.isBlank()` follows Unicode whitespace rules. To align SQL and Java, choose an explicit **normalization policy** (ASCII-only vs. defined Unicode) and test both on a shared reference set.

**Never treat `'0'`, `false`, or `'N/A'` as missing automatically** unless specified by the field's contract. Fields like `cancellation_reason` might use `'N/A'` as a placeholder; `card_token` requires security controls and raw payment credentials must never be stored. Presence checks never substitute for verifying that a token is genuinely valid with the payment processor.

## 6. Designing a Rule Catalog with Applicability Conditions

An implementable specification needs **scope, applicability, preconditions, postconditions, non-applicable outcome, severity, and action**:

| Rule ID | Applicable When | Postcondition | Illustrative Severity and Action |
|---|---|---|---|
| `DQ-PAY-DOMAIN` | Every order | `payment_method IN (CARD, BANK_TRANSFER, COD)` | `critical`; quarantine unrecognized payment methods. |
| `DQ-PAY-CARD` | `payment_method = CARD` | `card_token` populated. | `critical`; withhold publishing orders missing payment evidence per contract. |
| `DQ-PAY-TRANSFER` | `payment_method = BANK_TRANSFER` | `transfer_reference` populated. | `critical`; route to reconciliation queue. |
| `DQ-FULFILL-DOMAIN` | Every order | `fulfillment_method IN (DELIVERY, PICKUP)` | `high`; report invalid fulfillment type. |
| `DQ-FULFILL-LOCATOR` | Valid fulfillment method | Exactly the current locator for the active branch is populated. | `high`; block dispatch/pickup for failing rows. |
| `DQ-STATUS-DOMAIN` | Every order | Status belongs to catalog. | `critical`; do not guess temporal branches. |
| `DQ-PAID-TIME` | `order_status = PAID` | `paid_at` present and not earlier than `ordered_at`. | `high`; inspect event source. |
| `DQ-CANCEL-INFO` | `order_status = CANCELLED` | Reason, timestamp, and valid order sequence present. | `high`; investigate operations. |
| `DQ-AMOUNT-RANGE` | Record has required amounts | `gross ≥ 0`, `0 ≤ discount ≤ gross`. | `high`; exclude bad rows from revenue. |
| `DQ-AMOUNT-CONS` | Record has all amount components | `net = gross − discount`. | `high`; reconcile calculation source. |

**Illustrative rule specification (not an executable configuration):**

```yaml
rule_id: DQ-PAY-CARD
rule_version: "1.0.0"
dataset: staging_orders
scope: record
grain: "one order in batch snapshot"
prerequisite: "payment_method in CARD / BANK_TRANSFER / COD"
applicable_when: "payment_method = 'CARD'"
assertion: "card_token populated per normalization policy"
on_not_applicable: NOT_APPLICABLE
on_unknown_prerequisite: NOT_EVALUATED
on_failure: quarantine_record
dimension: validity
severity: critical
owner: "Payment Operations Team"
metrics:
  numerator: "FAIL count for rule on CARD orders"
  denominator: "PASS + FAIL count for rule on CARD orders"
evidence:
  - batch_id
  - ingest_row_id
  - rule_id
  - rule_version
  - reason_code
```

If `WEB` and `PARTNER` use different payment-method vocabularies, map them to **approved canonical codes** prior to rule execution; never infer mappings from similar-looking values. Increment `rule_version` on every logic change and record effective dates for historical comparison.

## 7. PostgreSQL: Executing Intra-Record Relational Rules

In `staging_orders` from Section 2, assume text IDs are properly typed and timestamps are `timestamptz`. The query below filters a batch and emits one final outcome per `(ingest_row_id, rule_id)`. `:batch_id` is supplied by the scheduler/SQL driver, not a built-in SQL variable.

```sql
WITH scoped AS (
    SELECT *
    FROM staging_orders
    WHERE batch_id = :batch_id
),
checks AS (
    SELECT
        s.batch_id, s.ingest_row_id,
        s.payment_method, s.fulfillment_method, s.order_status,
        CASE
            WHEN payment_method IN ('CARD', 'BANK_TRANSFER', 'COD')
                THEN 'PASS' ELSE 'FAIL'
        END AS payment_domain,
        CASE
            WHEN payment_method = 'CARD' THEN
                CASE WHEN NULLIF(BTRIM(card_token), '') IS NOT NULL
                     THEN 'PASS' ELSE 'FAIL' END
            WHEN payment_method IN ('BANK_TRANSFER', 'COD')
                THEN 'NOT_APPLICABLE'
            ELSE 'NOT_EVALUATED'
        END AS card_required,
        CASE
            WHEN payment_method = 'BANK_TRANSFER' THEN
                CASE
                    WHEN NULLIF(BTRIM(transfer_reference), '') IS NOT NULL
                    THEN 'PASS' ELSE 'FAIL'
                END
            WHEN payment_method IN ('CARD', 'COD')
                THEN 'NOT_APPLICABLE'
            ELSE 'NOT_EVALUATED'
        END AS transfer_required,
        CASE
            WHEN fulfillment_method IN ('DELIVERY', 'PICKUP')
                THEN 'PASS' ELSE 'FAIL'
        END AS fulfillment_domain,
        CASE
            WHEN fulfillment_method = 'DELIVERY' THEN
                CASE
                    WHEN NULLIF(BTRIM(shipping_address_id), '') IS NOT NULL
                     AND NULLIF(BTRIM(pickup_store_id), '') IS NULL
                    THEN 'PASS' ELSE 'FAIL'
                END
            WHEN fulfillment_method = 'PICKUP' THEN
                CASE
                    WHEN NULLIF(BTRIM(pickup_store_id), '') IS NOT NULL
                     AND NULLIF(BTRIM(shipping_address_id), '') IS NULL
                    THEN 'PASS' ELSE 'FAIL'
                END
            ELSE 'NOT_EVALUATED'
        END AS fulfillment_locator,
        CASE
            WHEN order_status IN ('NEW', 'PAID', 'FULFILLED', 'CANCELLED')
                THEN 'PASS' ELSE 'FAIL'
        END AS status_domain,
        CASE
            WHEN order_status = 'PAID' THEN
                CASE
                    WHEN ordered_at IS NULL THEN 'NOT_EVALUATED'
                    WHEN paid_at IS NOT NULL AND paid_at >= ordered_at
                        THEN 'PASS'
                    ELSE 'FAIL'
                END
            WHEN order_status IN ('NEW', 'FULFILLED', 'CANCELLED')
                THEN 'NOT_APPLICABLE'
            ELSE 'NOT_EVALUATED'
        END AS paid_time,
        CASE
            WHEN order_status = 'CANCELLED' THEN
                CASE
                    WHEN ordered_at IS NULL THEN 'NOT_EVALUATED'
                    WHEN cancelled_at IS NOT NULL
                     AND cancelled_at >= ordered_at
                     AND NULLIF(BTRIM(cancellation_reason), '') IS NOT NULL
                        THEN 'PASS'
                    ELSE 'FAIL'
                END
            WHEN order_status IN ('NEW', 'PAID', 'FULFILLED')
                THEN 'NOT_APPLICABLE'
            ELSE 'NOT_EVALUATED'
        END AS cancellation_info,
        CASE
            WHEN gross_amount IS NULL OR discount_amount IS NULL
                THEN 'NOT_EVALUATED'
            WHEN gross_amount >= 0
             AND discount_amount >= 0
             AND discount_amount <= gross_amount THEN 'PASS'
            ELSE 'FAIL'
        END AS discount_range,
        CASE
            WHEN gross_amount IS NULL OR discount_amount IS NULL
                 OR net_amount IS NULL THEN 'NOT_EVALUATED'
            WHEN net_amount = gross_amount - discount_amount
                THEN 'PASS'
            ELSE 'FAIL'
        END AS amount_consistency
    FROM scoped AS s
)
SELECT
    c.batch_id, c.ingest_row_id, x.rule_id,
    '1.0.0' AS rule_version, x.outcome
FROM checks AS c
CROSS JOIN LATERAL (
    VALUES
        ('DQ-PAY-DOMAIN', c.payment_domain),
        ('DQ-PAY-CARD', c.card_required),
        ('DQ-PAY-TRANSFER', c.transfer_required),
        ('DQ-FULFILL-DOMAIN', c.fulfillment_domain),
        ('DQ-FULFILL-LOCATOR', c.fulfillment_locator),
        ('DQ-STATUS-DOMAIN', c.status_domain),
        ('DQ-PAID-TIME', c.paid_time),
        ('DQ-CANCEL-INFO', c.cancellation_info),
        ('DQ-AMOUNT-RANGE', c.discount_range),
        ('DQ-AMOUNT-CONS', c.amount_consistency)
) AS x(rule_id, outcome)
ORDER BY c.ingest_row_id, x.rule_id;
```

### Explaining the SQL Design Decisions

1. **Branch-discriminator domain** rules run on every row. When `payment_method = NULL`, `payment_domain = FAIL`, while the two dependent rules become `NOT_EVALUATED`, not `PASS`.
2. For `CARD`, null or blank `card_token` is `FAIL`; for `COD`, the card token rule is `NOT_APPLICABLE`. Never use all orders as the denominator for the card-token pass rate.
3. For `DELIVERY`, a shipping address is required and a pickup store must be absent. If both are present, `DQ-FULFILL-LOCATOR` returns `FAIL` per the lesson contract.
4. When `ordered_at` is missing, temporal checks against `paid_at`/`cancelled_at` emit `NOT_EVALUATED`, and a separate **completeness rule for `ordered_at`** must surface the missing input; never certify the temporal relation as passing.
5. Both monetary rules evaluate only when required inputs exist. **Missing amounts** require separate completeness rules; never substitute 0 for null. With normalized `numeric` values and exact currency-unit formulas, `=` is appropriate; if taxes, fees, currencies, or rounding apply, adjust the formula and controlled tolerance accordingly.

These are **intra-record checks**; they do not catch duplicate order IDs across rows, amount mismatches against external invoices, or publication SLA breaches. Those require dataset-level rules or external reference sources.

## 8. Example: SQL Checking Compound Conditional Exceptions

An easily misread requirement is: "If a card order **has been successfully paid**, it must have both a card token and a payment timestamp." That differs from Section 7, which required a token on **every CARD order**, regardless of status.

Before altering the rule, lock down the exact scope:

- Do only `payment_method = CARD` AND `order_status = PAID` require both `card_token` and `paid_at`?
- Can `order_status = FULFILLED` be an unpaid COD order?
- If `payment_method` is out of catalog, should the rule return `NOT_EVALUATED` or immediately `FAIL`?
- If multiple payment attempts occurred, must the token belong to the **settled attempt** or any historical token?

For rules with two valid premises, express **every branch** explicitly in SQL:

```sql
SELECT
    ingest_row_id,
    CASE
        WHEN payment_method NOT IN ('CARD', 'BANK_TRANSFER', 'COD')
             OR payment_method IS NULL
             OR order_status NOT IN ('NEW', 'PAID', 'FULFILLED', 'CANCELLED')
             OR order_status IS NULL
            THEN 'NOT_EVALUATED'
        WHEN payment_method = 'CARD' AND order_status = 'PAID'
            THEN CASE
                WHEN NULLIF(BTRIM(card_token), '') IS NOT NULL
                 AND paid_at IS NOT NULL
                THEN 'PASS' ELSE 'FAIL'
            END
        ELSE 'NOT_APPLICABLE'
    END AS card_paid_fields_status
FROM staging_orders
WHERE batch_id = :batch_id;
```

This illustrates how multiple premises alter applicability. **Never run two different logic versions concurrently under the same `rule_id/rule_version`**. Rules must be owner-approved, versioned, and regression-tested against historical data so real defects do not silently flip to `NOT_APPLICABLE`.

## 9. Java 17: Expressing Equivalent Rules

Java fits well when validating directly inside an ingestion API or message consumer. The code below operates on `record`s already parsed into `Instant` and `BigDecimal`; never coerce an invalid timestamp string to "now" or a bad amount to 0. To stay consistent with the lesson SQL, `present` strips **only boundary ASCII spaces**; production code may need broader Unicode whitespace policies and shared SQL/Java test suites.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public final class CrossFieldOrderValidator {
    public enum Status { PASS, FAIL, NOT_APPLICABLE, NOT_EVALUATED }

    public record Order(
        String rowKey,
        String paymentMethod, String cardToken, String transferReference,
        String fulfillmentMethod, String shippingAddressId,
        String pickupStoreId,
        String orderStatus, Instant orderedAt, Instant paidAt,
        Instant cancelledAt, String cancellationReason,
        BigDecimal grossAmount, BigDecimal discountAmount,
        BigDecimal netAmount
    ) {}

    public record Result(
        String rowKey, String ruleId, Status status, String reasonCode
    ) {}

    private static boolean present(String text) {
        if (text == null) return false;
        int left = 0;
        int right = text.length();
        while (left < right && text.charAt(left) == ' ') left++;
        while (right > left && text.charAt(right - 1) == ' ') right--;
        return left < right;
    }

    private static void add(
        List<Result> out, Order row, String id,
        Status status, String reason
    ) {
        out.add(new Result(row.rowKey(), id, status, reason));
    }

    public static List<Result> evaluate(Order row) {
        List<Result> out = new ArrayList<>();

        boolean methodKnown = "CARD".equals(row.paymentMethod())
            || "BANK_TRANSFER".equals(row.paymentMethod())
            || "COD".equals(row.paymentMethod());
        add(out, row, "DQ-PAY-DOMAIN",
            methodKnown ? Status.PASS : Status.FAIL,
            methodKnown ? "OK" : "INVALID_PAYMENT_METHOD");

        if ("CARD".equals(row.paymentMethod())) {
            boolean ok = present(row.cardToken());
            add(out, row, "DQ-PAY-CARD",
                ok ? Status.PASS : Status.FAIL,
                ok ? "OK" : "MISSING_CARD_TOKEN");
        } else {
            add(out, row, "DQ-PAY-CARD",
                methodKnown ? Status.NOT_APPLICABLE : Status.NOT_EVALUATED,
                methodKnown ? "OTHER_PAYMENT_METHOD"
                            : "UNKNOWN_PAYMENT_METHOD");
        }

        if ("BANK_TRANSFER".equals(row.paymentMethod())) {
            boolean ok = present(row.transferReference());
            add(out, row, "DQ-PAY-TRANSFER",
                ok ? Status.PASS : Status.FAIL,
                ok ? "OK" : "MISSING_TRANSFER_REFERENCE");
        } else {
            add(out, row, "DQ-PAY-TRANSFER",
                methodKnown ? Status.NOT_APPLICABLE : Status.NOT_EVALUATED,
                methodKnown ? "OTHER_PAYMENT_METHOD"
                            : "UNKNOWN_PAYMENT_METHOD");
        }

        boolean fulfillmentKnown = "DELIVERY".equals(row.fulfillmentMethod())
            || "PICKUP".equals(row.fulfillmentMethod());
        add(out, row, "DQ-FULFILL-DOMAIN",
            fulfillmentKnown ? Status.PASS : Status.FAIL,
            fulfillmentKnown ? "OK" : "INVALID_FULFILLMENT_METHOD");

        if (fulfillmentKnown) {
            boolean delivery = "DELIVERY".equals(row.fulfillmentMethod());
            boolean locatorValid = delivery
                ? present(row.shippingAddressId())
                    && !present(row.pickupStoreId())
                : present(row.pickupStoreId())
                    && !present(row.shippingAddressId());
            add(out, row, "DQ-FULFILL-LOCATOR",
                locatorValid ? Status.PASS : Status.FAIL,
                locatorValid ? "OK" : "INVALID_FULFILLMENT_LOCATOR");
        } else {
            add(out, row, "DQ-FULFILL-LOCATOR",
                Status.NOT_EVALUATED, "UNKNOWN_FULFILLMENT_METHOD");
        }

        boolean statusKnown = "NEW".equals(row.orderStatus())
            || "PAID".equals(row.orderStatus())
            || "FULFILLED".equals(row.orderStatus())
            || "CANCELLED".equals(row.orderStatus());
        add(out, row, "DQ-STATUS-DOMAIN",
            statusKnown ? Status.PASS : Status.FAIL,
            statusKnown ? "OK" : "INVALID_ORDER_STATUS");

        if ("PAID".equals(row.orderStatus())) {
            if (row.orderedAt() == null) {
                add(out, row, "DQ-PAID-TIME", Status.NOT_EVALUATED,
                    "MISSING_ORDERED_AT");
            } else {
                boolean ok = row.paidAt() != null
                    && !row.paidAt().isBefore(row.orderedAt());
                add(out, row, "DQ-PAID-TIME",
                    ok ? Status.PASS : Status.FAIL,
                    ok ? "OK" : "MISSING_OR_EARLY_PAID_AT");
            }
        } else {
            add(out, row, "DQ-PAID-TIME",
                statusKnown ? Status.NOT_APPLICABLE : Status.NOT_EVALUATED,
                statusKnown ? "OTHER_ORDER_STATUS" : "UNKNOWN_ORDER_STATUS");
        }

        if ("CANCELLED".equals(row.orderStatus())) {
            if (row.orderedAt() == null) {
                add(out, row, "DQ-CANCEL-INFO", Status.NOT_EVALUATED,
                    "MISSING_ORDERED_AT");
            } else {
                boolean ok = row.cancelledAt() != null
                    && !row.cancelledAt().isBefore(row.orderedAt())
                    && present(row.cancellationReason());
                add(out, row, "DQ-CANCEL-INFO",
                    ok ? Status.PASS : Status.FAIL,
                    ok ? "OK" : "INVALID_CANCELLATION_INFO");
            }
        } else {
            add(out, row, "DQ-CANCEL-INFO",
                statusKnown ? Status.NOT_APPLICABLE : Status.NOT_EVALUATED,
                statusKnown ? "OTHER_ORDER_STATUS" : "UNKNOWN_ORDER_STATUS");
        }

        if (row.grossAmount() == null || row.discountAmount() == null) {
            add(out, row, "DQ-AMOUNT-RANGE", Status.NOT_EVALUATED,
                "MISSING_AMOUNT_PRECONDITION");
        } else {
            boolean ok = row.grossAmount().signum() >= 0
                && row.discountAmount().signum() >= 0
                && row.discountAmount().compareTo(row.grossAmount()) <= 0;
            add(out, row, "DQ-AMOUNT-RANGE",
                ok ? Status.PASS : Status.FAIL,
                ok ? "OK" : "DISCOUNT_OUTSIDE_GROSS");
        }

        if (row.grossAmount() == null || row.discountAmount() == null
                || row.netAmount() == null) {
            add(out, row, "DQ-AMOUNT-CONS", Status.NOT_EVALUATED,
                "MISSING_AMOUNT_PRECONDITION");
        } else {
            BigDecimal expected = row.grossAmount().subtract(
                row.discountAmount());
            boolean ok = row.netAmount().compareTo(expected) == 0;
            add(out, row, "DQ-AMOUNT-CONS",
                ok ? Status.PASS : Status.FAIL,
                ok ? "OK" : "NET_AMOUNT_MISMATCH");
        }
        return List.copyOf(out);
    }
}
```

**Reading the code accurately:**

- Java calls `"CARD".equals(...)` rather than `row.paymentMethod().equals(...)` to avoid `NullPointerException` when source data is missing.
- `BigDecimal.compareTo(...)` compares **numeric value**, whereas `BigDecimal.equals(...)` depends on scale; `10.0` and `10.00` should match in monetary rules if permitted by contract. Rounding and currency alignment must happen **before** evaluation.
- `Instant` represents an absolute point in time. If a source supplies only local wall-clock time, the parse stage must enforce a time-zone policy without guessing offsets.
- Single-row rules do not cover full dataset validation: business-key uniqueness, batch completeness, reference accuracy, and publication freshness must be checked separately.

If a pipeline receives raw text, run **type validation and safe conversion** first. Whenever timestamp or amount parsing fails, retain `raw_value` and `reason_code`; never default to `0` or current time, which could make an invalid cross-field relation spuriously `PASS`.

## 10. Measurement: Denominators for Conditional Rules

For the rule "CARD orders must have a token," the **eligible population** consists of rows with `payment_method = CARD` and resolved branch context. Metric:

\[
\text{Card Token Pass Rate}(\%) =
100 \times \frac{\text{CARD orders passing token requirement}}
{\text{evaluated CARD orders}}
\]

`COD` and `BANK_TRANSFER` rows are excluded from the CARD token denominator; rows with missing or invalid `payment_method` belong in the **domain rule** and **applicability coverage**.

| Metric | Numerator | Denominator | Purpose |
|---|---|---|---|
| **Rule failure rate** | `FAIL` occurrences of the rule in applicable set | `PASS + FAIL` of the rule | Which rule breaks most often? |
| **Record error rate** | Rows with at least one `FAIL` | All in-scope input rows | How many records are actually affected? |
| **Evaluated-check failure rate** | All `FAIL` occurrences across selected rules | All `PASS + FAIL` occurrences across those rules | Failure share among executed checks. |
| **Evaluation coverage** | Mandatory checks with `PASS/FAIL` | Expected checks required to execute | Catch skipped rules or execution failures. |
| **Applicability resolution rate** | Rows with valid branch discriminator | Rows needing branch resolution | Avoid hiding invalid discriminator values. |
| **Batch presence** | Batches/partitions received completely | Expected batches/partitions per manifest | Catch entire missing sources invisible to row checks. |

Example aggregation query over a persisted results table `dq_rule_results`, constrained to **one final outcome** per `(run_id, ingest_row_id, rule_id, rule_version)`:

```sql
SELECT
    rule_id,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (
        WHERE outcome = 'NOT_APPLICABLE'
    ) AS not_applicable,
    COUNT(*) FILTER (
        WHERE outcome = 'NOT_EVALUATED'
    ) AS not_evaluated,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'FAIL')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS','FAIL')), 0
        ), 2
    ) AS failure_rate_pct
FROM dq_rule_results
WHERE run_id = :run_id AND rule_version = :rule_version
GROUP BY rule_id
ORDER BY failed DESC, rule_id;
```

This query aggregates **only existing result rows**. It **cannot detect** a mandatory rule that failed to write any rows at all. To compute true coverage, generate expected checks per `run_id`, `rule_set_version`, and `applicable_when`, join with actual results, and detect missing pairs. Unresolved discriminator rows must be tracked in **applicability coverage**, never dropped silently from reporting.

An empty batch with zero `FAIL` checks **is not** a 100%-valid batch; return `N/A` for zero-denominator rates and add a batch presence/volume rule.

## 11. Anomaly Investigation and Handling Failing Records

Cross-field rules commonly uncover **process bugs**: updating status before capturing evidence, partial sync between microservices, writing conflicting fulfillment locators concurrently, or inconsistent calculations across API versions.

An operational dashboard should store `dataset_id`, `batch_id`, `ingest_row_id`, `source_system`, `rule_id`, `rule_version`, `outcome`, `reason_code`, `checked_at`, and a controlled reference to the raw payload. Payment tokens, addresses, and cancellation reasons may be sensitive; avoid emitting raw values to public alerting channels.

```mermaid
flowchart LR
    A["Raw + metadata"] --> B["Parse types and check domains"]
    B --> C["Resolve applicability"]
    C --> D["Evaluate cross-field rules"]
    D -->|PASS| E["Typed/curated data"]
    D -->|FAIL| F["Quarantine or block affected cohort"]
    D -->|NOT_EVALUATED| G["Investigate rule/precondition/coverage"]
    F --> H["Fix source or approved mapping"]
    H --> I["Idempotent replay"]
    I --> B
    E --> J["Metrics + freshness + monitoring"]
    G --> J
    F --> J
```

Signals worth monitoring:

1. **Missing card tokens spiking on WEB only:** may indicate an SDK or payment API schema change.
2. **Both shipping address and pickup store populated:** pipeline may fail to clear old locators when fulfillment mode changes; check whether historical data is legitimately retained.
3. **`paid_at < ordered_at` rising after a source time-zone change:** inspect parsing/time anchors before altering timestamps.
4. **`NOT_EVALUATED` rising:** branch-discriminator fields may be dropping or parsing may be failing; a falling check failure rate does not mean source quality improved.
5. **`net_amount` mismatches spiking after adding a service fee:** confirm the updated contract formula rather than mutating data to fit the old rule.

Quality gates should reflect severity: missing tokens on card payments may require immediate quarantine; status–time errors need investigation; monetary errors in financial datasets may block publishing the affected partition. For a row with multiple failures, **record error rate** counts that row once; **check failure rate** counts per failed rule, not per reason code.

**Never backfill fabricated history** to force rules to pass (e.g., setting `paid_at = ordered_at` or changing `PICKUP` to `DELIVERY` because an address is present). Corrections must rely on trusted sources with an audit log. Replays need idempotency keys and rule versions to avoid duplicates or untraceable shifts in historical metrics.

## 12. Hands-on Exercise: Computing Branch-Aware Check Counts

Suppose there are 6 orders. Two rules apply conditionally based on `payment_method`, and one domain rule runs on **every** row:

- `DQ-PAY-DOMAIN`: method in `CARD`, `BANK_TRANSFER`, `COD`.
- `DQ-PAY-CARD`: for `CARD`, card token must be populated; for the other two valid methods return `NOT_APPLICABLE`; for invalid method return `NOT_EVALUATED`.
- `DQ-PAY-TRANSFER`: for `BANK_TRANSFER`, transfer reference must be populated; for the other two valid methods return `NOT_APPLICABLE`; for invalid method return `NOT_EVALUATED`.

| Row | payment_method | card_token | transfer_reference |
|---|---|---|---|
| `r1` | `CARD` | `tok_A` | `NULL` |
| `r2` | `CARD` | `NULL` | `NULL` |
| `r3` | `BANK_TRANSFER` | `NULL` | `tr_B` |
| `r4` | `BANK_TRANSFER` | `NULL` | `''` |
| `r5` | `COD` | `NULL` | `NULL` |
| `r6` | `OTHER` | `tok_C` | `NULL` |

**Tasks:**

1. Assign `PASS`, `FAIL`, `NOT_APPLICABLE`, or `NOT_EVALUATED` to every row–rule pair (18 pairs).
2. Compute failure rates of `DQ-PAY-CARD` and `DQ-PAY-TRANSFER` over **evaluated checks**, and the **observed record error rate** across all 6 orders.
3. Compute the combined **check failure rate** across all three rules using exact numerators/denominators; explain why `FAIL` counts cannot be divided by all 18 potential pairs.
4. Explain why `r6` must `FAIL` the domain rule while returning `NOT_EVALUATED` on both dependent rules. If `r6` were marked `NOT_APPLICABLE`, what blind spot would the report hide?
5. Write SQL validating `fulfillment_method`: pickup requires store ID without shipping address; delivery requires shipping address without store ID. Add three boundary cases: both empty, both populated, and an out-of-catalog method.
6. Propose one `PAID` case missing `paid_at`, one `CANCELLED` case with `cancelled_at` before `ordered_at`, and one case with discount exceeding gross amount. Identify `rule_id` and reason.

### Reference Answers

| Row | PAY-DOMAIN | PAY-CARD | PAY-TRANSFER | FAIL Count |
|---|---|---|---|---:|
| `r1` | PASS | PASS | NOT_APPLICABLE | 0 |
| `r2` | PASS | **FAIL** | NOT_APPLICABLE | 1 |
| `r3` | PASS | NOT_APPLICABLE | PASS | 0 |
| `r4` | PASS | NOT_APPLICABLE | **FAIL** | 1 |
| `r5` | PASS | NOT_APPLICABLE | NOT_APPLICABLE | 0 |
| `r6` | **FAIL** | NOT_EVALUATED | NOT_EVALUATED | 1 |

**3 records fail** (`r2`, `r4`, `r6`), giving **observed record error rate = 3/6 = 50%**. `DQ-PAY-CARD` has **1/2 = 50%** failures; `DQ-PAY-TRANSFER` also has **1/2 = 50%**. The domain rule has **1/6 ≈ 16.67%** failures.

Across all **18 potential pairs**, there are 6 `NOT_APPLICABLE` outcomes (three on CARD, three on TRANSFER) and 2 `NOT_EVALUATED` outcomes on `r6`. Total `PASS + FAIL` checks = **18 − 6 − 2 = 10**; total `FAIL` = **3**, so **check failure rate = 3/10 = 30%**. Applicability for `r6` is **unresolved**; report **applicability resolution = 5/6 ≈ 83.33%** separately rather than treating those two checks as PASS or dropping them silently.

For fulfillment checks, if `DELIVERY` carries both locators then `DQ-FULFILL-LOCATOR = FAIL`; if `PICKUP` lacks a store ID it also returns `FAIL`; if fulfillment method is invalid then the domain rule `FAIL`s and the locator rule returns `NOT_EVALUATED`. For `PAID` with `paid_at = NULL` while `ordered_at` is present, `DQ-PAID-TIME = FAIL`; for `CANCELLED` with cancellation earlier than order placement, `DQ-CANCEL-INFO = FAIL`; if discount exceeds `gross_amount`, `DQ-AMOUNT-RANGE = FAIL`.

## 13. Checklist for Designing Intra-Record Conditional Validation

1. **Understand intended use:** confirm semantics of each status and method; never guess from column names.
2. **Define grain:** single order/snapshot vs. event/version; never use row-level rules to replace dataset-level uniqueness checks.
3. **State conditions explicitly:** separate preconditions, applicability, postconditions, and contracted exceptions.
4. **Validate branch-discriminator fields:** domain validity and completeness of `payment_method`, `fulfillment_method`, and `order_status`.
5. **Handle missing data explicitly:** `FAIL` when a conditionally required field is missing; `NOT_EVALUATED` on missing preconditions or technical failures; `NOT_APPLICABLE` when the branch does not apply.
6. **Keep SQL/Java consistent:** align whitespace normalization, monetary comparisons, and time zones; test with golden cases.
7. **Attach evidence and ownership:** `rule_id`, `rule_version`, `reason_code`, owner, row ID, batch, and access-controlled raw reference.
8. **Measure and operate:** display numerators/denominators, rule-specific rates, record error rate, applicability/evaluation coverage, volume, freshness, and quality gates.
9. **Remediate under control:** quarantine, notify sources, never fabricate evidence, replay idempotently, and track rule changes.

**Key takeaway:** A record is valid only when **business-related fields are mutually consistent under their applicability conditions**, not merely when each column passes a type check. Modeling clear `if–then` logic, distinguishing all four evaluation outcomes, and preserving row-level evidence enable DATA_QUALITY to catch process defects, quantify impact, and govern SQL/Java pipelines reliably.
