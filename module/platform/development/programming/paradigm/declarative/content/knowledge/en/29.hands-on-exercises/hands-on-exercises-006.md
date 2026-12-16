# Designing Multi-Field Data Validation and Returning a Violation List

## Objectives

In this hands-on exercise, you will build a data validator for an order-creation request. The validator takes a record, evaluates multiple independent fields and interdependent rules, and returns the complete list of violations in a single call.

Upon completion, you will be able to:

- Translate business requirements into rules with explicit conditions.
- Distinguish single-field validation from multi-field validation.
- Design violation results with stable field paths, error codes, and messages.
- Organize rules declaratively and compose them inside a validator.
- Collect all independent violations instead of stopping at the first error.
- Handle dependent rules without producing misleading cascading errors.
- Control time with a `Clock` so tests are reproducible.
- Test boundaries, cross-field rules, result ordering, and immutability.
- Determine which validations belong in the application layer and which invariants must be protected in the database.

## 1. Exercise Context

An e-commerce system receives order-creation requests from an API. Data arrives from external clients, so it may omit fields, violate domain types, be inconsistent, or break business rules.

If the validator stops at the very first error, users have to fix and resubmit repeatedly. This exercise requires the validator to evaluate all rules that can be safely assessed and return a list of violations.

Desired processing flow:

~~~text
Order request
     |
     v
Parse request
     |
     v
Validate fields and relationships
     |
     +---- No violations ----> Create order
     |
     +---- Violations -------> Return all violations
~~~

The validator only checks data and returns results. It does not mutate the request, write to the database, send messages, or create the order. Separating validation from side effects makes results easy to test and avoids creating partial data when a request is invalid.

### 1.1. Input Data

Use the following simple model:

~~~java
import java.math.BigDecimal;
import java.time.LocalDate;

record OrderDraft(
    String orderId,
    String customerEmail,
    BigDecimal total,
    String currency,
    Integer itemCount,
    LocalDate orderDate,
    LocalDate requestedDeliveryDate,
    String status,
    String paymentReference
) {}
~~~

Fields intentionally use nullable wrapper or reference types because API input may be incomplete. After validation, the application can map valid data into a stricter domain model.

### 1.2. Result Contract

Each violation needs to identify:

- The failing field or path.
- A stable error code for clients or UI handling.
- A user-displayable message.
- Optional severity or metadata if needed by the product.

Model:

~~~java
record Violation(
    String field,
    String code,
    String message
) {}
~~~

Example:

~~~json
{
  "field": "total",
  "code": "NEGATIVE",
  "message": "Total amount must be greater than or equal to 0"
}
~~~

Do not use the message as an error identifier because messages may be translated or edited. Clients should rely on `code` and `field`.

## 2. Reading Requirements and Building a Rule Table

Before writing code, translate requirements into a rule table. This table serves as the validator's contract and the basis for test design.

| Field | Condition | Error code |
|---|---|---|
| orderId | Required, not empty or whitespace-only | REQUIRED |
| customerEmail | Required, matches exercise's simple format | REQUIRED / INVALID_FORMAT |
| total | Required, non-negative, at most 2 significant decimal places | REQUIRED / NEGATIVE / SCALE_EXCEEDED |
| currency | Required, in configured allowlist | REQUIRED / UNSUPPORTED |
| itemCount | Required, greater than 0 | REQUIRED / MUST_BE_POSITIVE |
| orderDate | Required, not in the future according to business timezone | REQUIRED / FUTURE_DATE |
| requestedDeliveryDate | If present, not before orderDate and at most 90 days after orderDate | BEFORE_ORDER_DATE / TOO_FAR |
| status | Required, one of NEW, PAID, or CANCELLED | REQUIRED / UNSUPPORTED |
| paymentReference | Required when status is PAID | REQUIRED |

### 2.1. Multi-Field Rules

Beyond single-field checks, there are rules involving multiple fields:

- `requestedDeliveryDate` is compared with `orderDate`.
- The maximum delivery window is calculated from `orderDate`.
- `paymentReference` is required only when `status` is `PAID`.

These rules are cross-field validation. They cannot be fully evaluated using annotations on a single field in isolation.

### 2.2. Business Assumptions

The exercise uses the following assumptions:

- Currency is compared case-insensitively after trimming.
- Email is checked with a simple format check suited for the example, not intended to replace email verification or full RFC compliance.
- `total` uses `BigDecimal`; negative values and fractional parts exceeding two significant decimal places are invalid.
- Business dates are evaluated using an explicitly configured `ZoneId`.
- `requestedDeliveryDate` may be omitted.
- If `orderDate` is missing, the validator skips comparing delivery date against `orderDate` to avoid cascading errors; the `orderDate` `REQUIRED` error already reports the root cause.

If an assumption changes, update both the rule table and the tests.

## 3. Classifying Independent and Dependent Rules

A validator that collects all errors must distinguish two kinds of rules.

**Independent rules** can be evaluated without needing the outcome of another rule. For example, an empty `orderId` and an unsupported `currency` can be reported together.

**Dependent rules** only make sense when required input data exists and is valid. For example, comparing `requestedDeliveryDate` against `orderDate` requires `orderDate`.

Do not generate noisy extra errors. If `orderDate` is missing, report `orderDate` `REQUIRED` and skip the delivery-date comparison. If `status` is outside the allowed set, do not conclude `paymentReference` is missing based on an unrecognized status.

### 3.1. Dependency Table

| Rule | Dependency | When dependency is invalid |
|---|---|---|
| orderId required | None | Always check |
| total non-negative | total has a value | Report REQUIRED if null |
| delivery date range | orderDate and requestedDeliveryDate | Skip comparison if orderDate is null |
| payment reference required | status recognized as PAID | Skip if status is missing or unsupported |

This discipline keeps the violation list useful: it reports genuine errors derivable from the available data.

## 4. Designing ValidationContext

Some rules require data outside the request, such as the current date, business timezone, and supported currencies. Pass these dependencies via a context instead of reading global state inside the validator.

~~~java
import java.time.Clock;
import java.time.ZoneId;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

record ValidationContext(
    Clock clock,
    ZoneId businessZone,
    Set<String> allowedCurrencies,
    long maxDeliveryDays
) {
    ValidationContext {
        Objects.requireNonNull(clock, "clock");
        Objects.requireNonNull(businessZone, "businessZone");
        Objects.requireNonNull(allowedCurrencies, "allowedCurrencies");

        allowedCurrencies = allowedCurrencies.stream()
            .map(code -> code.trim().toUpperCase(Locale.ROOT))
            .collect(Collectors.toUnmodifiableSet());

        if (maxDeliveryDays < 0) {
            throw new IllegalArgumentException(
                "maxDeliveryDays must be non-negative"
            );
        }
    }
}
~~~

The context is normalized and kept immutable. This prevents another thread from modifying the allowlist while validation is running.

### 4.1. Why Inject Clock?

If a validator calls `LocalDate.now()` directly, the same input might be valid today and invalid tomorrow. Unit tests would also depend on wall-clock execution time.

Injecting `Clock` lets tests freeze time:

~~~java
Clock clock = Clock.fixed(
    Instant.parse("2026-12-09T10:00:00Z"),
    ZoneOffset.UTC
);

ValidationContext context = new ValidationContext(
    clock,
    ZoneId.of("Asia/Ho_Chi_Minh"),
    Set.of("VND", "USD", "EUR"),
    90
);
~~~

The business date is obtained via:

~~~java
LocalDate today = LocalDate.now(
    context.clock().withZone(context.businessZone())
);
~~~

Do not rely on the default timezone of the machine running the tests.

## 5. Designing Rules Declaratively

A rule accepts an `OrderDraft` and a `ValidationContext` and returns a list of violations. Rules never mutate input data directly.

~~~java
@FunctionalInterface
interface ValidationRule {
    List<Violation> validate(
        OrderDraft order,
        ValidationContext context
    );
}
~~~

The validator holds a list of rules in deterministic order:

~~~java
final class OrderValidator {
    private final List<ValidationRule> rules;

    OrderValidator(List<ValidationRule> rules) {
        this.rules = List.copyOf(rules);
    }

    List<Violation> validate(
            OrderDraft order,
            ValidationContext context) {

        Objects.requireNonNull(context, "context");

        if (order == null) {
            return List.of(new Violation(
                "$",
                "REQUIRED",
                "Order information is required"
            ));
        }

        return rules.stream()
            .flatMap(rule -> rule.validate(order, context).stream())
            .toList();
    }
}
~~~

This structure clearly conveys intent: run every rule on the same input and combine all violations into a single result. No rule aborts the entire pipeline when it detects an error.

### 5.1. Composing the Rules

Rules can be constructed using method references or lambdas:

~~~java
List<ValidationRule> rules = List.of(
    OrderRules::validateOrderId,
    OrderRules::validateEmail,
    OrderRules::validateTotal,
    OrderRules::validateCurrency,
    OrderRules::validateItemCount,
    OrderRules::validateOrderDate,
    OrderRules::validateDeliveryDate,
    OrderRules::validateStatusAndPayment
);

OrderValidator validator = new OrderValidator(rules);
~~~

Each method checks a single responsibility. When adding a new rule, append it to the list without rewriting the result-aggregation loop.

The list order dictates output order. Keeping a stable order makes API, test, and UI outputs predictable.

## 6. Implementing the Sample Rules

Create a class containing the rules. The code blocks from 6.1 through 6.8 are members to place inside this class:

~~~java
final class OrderRules {
    private OrderRules() {}

    // Place the static rule methods from the following sections here.
}
~~~

Each method returns `List.of()` when valid and one or more `Violation`s when errors are found.

### 6.1. Validating a Required Field

~~~java
static List<Violation> validateOrderId(
        OrderDraft order,
        ValidationContext context) {

    if (order.orderId() == null || order.orderId().isBlank()) {
        return List.of(new Violation(
            "orderId",
            "REQUIRED",
            "Order ID is required"
        ));
    }

    return List.of();
}
~~~

`isBlank` handles both empty strings and whitespace-only strings. If the contract permits trimming before saving, design normalization as a separate step rather than silently mutating input inside the validator.

### 6.2. Exercise-Level Email Validation

~~~java
static List<Violation> validateEmail(
        OrderDraft order,
        ValidationContext context) {

    String email = order.customerEmail();

    if (email == null || email.isBlank()) {
        return List.of(new Violation(
            "customerEmail",
            "REQUIRED",
            "Customer email is required"
        ));
    }

    if (!looksLikeEmail(email)) {
        return List.of(new Violation(
            "customerEmail",
            "INVALID_FORMAT",
            "Email is not in a supported format"
        ));
    }

    return List.of();
}

private static boolean looksLikeEmail(String value) {
    if (value.chars().anyMatch(Character::isWhitespace)) {
        return false;
    }

    int at = value.indexOf('@');

    if (at <= 0 || at != value.lastIndexOf('@')
            || at == value.length() - 1) {
        return false;
    }

    String domain = value.substring(at + 1);

    return domain.contains(".")
        && !domain.startsWith(".")
        && !domain.endsWith(".");
}
~~~

This is merely a simple shape check for the exercise. Production systems need a clearer email policy and proper address verification workflows. Do not use a complex homemade regex to claim full validation of all email addresses.

### 6.3. Validating total

~~~java
static List<Violation> validateTotal(
        OrderDraft order,
        ValidationContext context) {

    BigDecimal total = order.total();

    if (total == null) {
        return List.of(new Violation(
            "total",
            "REQUIRED",
            "Total amount is required"
        ));
    }

    List<Violation> violations = new ArrayList<>();

    if (total.signum() < 0) {
        violations.add(new Violation(
            "total",
            "NEGATIVE",
            "Total amount must be greater than or equal to 0"
        ));
    }

    if (total.stripTrailingZeros().scale() > 2) {
        violations.add(new Violation(
            "total",
            "SCALE_EXCEEDED",
            "Total amount must not have more than 2 significant decimal places"
        ));
    }

    return List.copyOf(violations);
}
~~~

Use `signum` to check the sign. Use `stripTrailingZeros().scale()` so `10.000` is not rejected merely because it was represented with trailing zeros. For instance, `10.001` still exceeds two-digit precision.

In multi-currency systems, the allowed decimal places should come from currency metadata rather than hardcoding two decimal places for every currency. This exercise fixes two digits to focus on rule organization.

### 6.4. Validating currency

~~~java
static List<Violation> validateCurrency(
        OrderDraft order,
        ValidationContext context) {

    String currency = order.currency();

    if (currency == null || currency.isBlank()) {
        return List.of(new Violation(
            "currency",
            "REQUIRED",
            "Currency is required"
        ));
    }

    String normalized = currency.trim().toUpperCase(Locale.ROOT);

    if (!context.allowedCurrencies().contains(normalized)) {
        return List.of(new Violation(
            "currency",
            "UNSUPPORTED",
            "Currency is not supported"
        ));
    }

    return List.of();
}
~~~

`Locale.ROOT` ensures locale-independent normalization regardless of machine locale. The rule only validates the value; if normalized currency needs to be stored, do that in a separate mapping step after validation.

### 6.5. Validating itemCount

~~~java
static List<Violation> validateItemCount(
        OrderDraft order,
        ValidationContext context) {

    Integer count = order.itemCount();

    if (count == null) {
        return List.of(new Violation(
            "itemCount",
            "REQUIRED",
            "Item count is required"
        ));
    }

    if (count <= 0) {
        return List.of(new Violation(
            "itemCount",
            "MUST_BE_POSITIVE",
            "Item count must be greater than 0"
        ));
    }

    return List.of();
}
~~~

### 6.6. Validating orderDate

~~~java
static List<Violation> validateOrderDate(
        OrderDraft order,
        ValidationContext context) {

    LocalDate orderDate = order.orderDate();

    if (orderDate == null) {
        return List.of(new Violation(
            "orderDate",
            "REQUIRED",
            "Order date is required"
        ));
    }

    LocalDate today = LocalDate.now(
        context.clock().withZone(context.businessZone())
    );

    if (orderDate.isAfter(today)) {
        return List.of(new Violation(
            "orderDate",
            "FUTURE_DATE",
            "Order date must not be in the future"
        ));
    }

    return List.of();
}
~~~

An order date equal to `today` is accepted. This is a boundary rule that needs its own test.

### 6.7. Validating Delivery Date Dependent on Order Date

~~~java
static List<Violation> validateDeliveryDate(
        OrderDraft order,
        ValidationContext context) {

    LocalDate deliveryDate = order.requestedDeliveryDate();
    LocalDate orderDate = order.orderDate();

    if (deliveryDate == null || orderDate == null) {
        return List.of();
    }

    if (deliveryDate.isBefore(orderDate)) {
        return List.of(new Violation(
            "requestedDeliveryDate",
            "BEFORE_ORDER_DATE",
            "Delivery date must not be before order date"
        ));
    }

    if (deliveryDate.isAfter(
            orderDate.plusDays(context.maxDeliveryDays()))) {
        return List.of(new Violation(
            "requestedDeliveryDate",
            "TOO_FAR",
            "Delivery date exceeds the allowed time window"
        ));
    }

    return List.of();
}
~~~

If `orderDate` is null, this rule skips evaluation because there is no reference point for comparison. The validator already reports `orderDate` `REQUIRED`. Do not synthesize a `BEFORE_ORDER_DATE` error when there is no data to prove it.

### 6.8. Validating Status and Payment Reference

~~~java
static List<Violation> validateStatusAndPayment(
        OrderDraft order,
        ValidationContext context) {

    String status = order.status();

    if (status == null || status.isBlank()) {
        return List.of(new Violation(
            "status",
            "REQUIRED",
            "Order status is required"
        ));
    }

    String normalized = status.trim().toUpperCase(Locale.ROOT);

    if (!Set.of("NEW", "PAID", "CANCELLED").contains(normalized)) {
        return List.of(new Violation(
            "status",
            "UNSUPPORTED",
            "Order status is not supported"
        ));
    }

    if ("PAID".equals(normalized)
            && (order.paymentReference() == null
                || order.paymentReference().isBlank())) {
        return List.of(new Violation(
            "paymentReference",
            "REQUIRED",
            "Paid orders must include a payment reference"
        ));
    }

    return List.of();
}
~~~

This rule checks `status` first before applying the dependent condition. If `status` is unrecognized, do not infer that `paymentReference` is required.

### 6.9. Required Imports

The snippets above use the following Java standard library types:

~~~java
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;
~~~

The records, interface, and classes can be split into separate files in a project. Because the examples use records and `Stream.toList`, they target Java 17 or later.

## 7. Assembling the Complete Validator

After defining the methods in `OrderRules`, build the list:

~~~java
List<ValidationRule> rules = List.of(
    OrderRules::validateOrderId,
    OrderRules::validateEmail,
    OrderRules::validateTotal,
    OrderRules::validateCurrency,
    OrderRules::validateItemCount,
    OrderRules::validateOrderDate,
    OrderRules::validateDeliveryDate,
    OrderRules::validateStatusAndPayment
);

OrderValidator validator = new OrderValidator(rules);
~~~

Invoke validation:

~~~java
List<Violation> violations = validator.validate(order, context);

if (violations.isEmpty()) {
    // Map OrderDraft into a domain command and continue processing.
} else {
    // Return all violations to the API caller.
}
~~~

Do not create the order before validation completes. Only when validation succeeds should the application proceed to persistence or command dispatch.

### 7.1. Why Return a List Instead of a Boolean?

A boolean only indicates valid or invalid. A list tells us:

- How many errors occurred.
- Which fields failed.
- What kind of error each is.
- Which fields the UI should highlight or focus.
- How the client can fix multiple fields in a single pass.

You can write a helper:

~~~java
boolean isValid(List<Violation> violations) {
    return violations.isEmpty();
}
~~~

Yet the violation list remains the primary result.

## 8. Practice Dataset and Expected Results

Use a context with a fixed clock:

~~~java
ValidationContext context = new ValidationContext(
    Clock.fixed(
        Instant.parse("2026-12-09T10:00:00Z"),
        ZoneOffset.UTC
    ),
    ZoneId.of("Asia/Ho_Chi_Minh"),
    Set.of("VND", "USD", "EUR"),
    90
);
~~~

Create a request containing multiple independent errors:

~~~java
OrderDraft invalidOrder = new OrderDraft(
    " ",
    "buyer@@example",
    new BigDecimal("-12.345"),
    "XYZ",
    0,
    LocalDate.of(2026, 12, 10),
    LocalDate.of(2026, 11, 1),
    "PAID",
    " "
);
~~~

With business date 2026-12-09, the result must include the following violations:

| Field | Code | Reason |
|---|---|---|
| orderId | REQUIRED | Whitespace only |
| customerEmail | INVALID_FORMAT | Contains multiple `@` characters |
| total | NEGATIVE | Total amount is negative |
| total | SCALE_EXCEEDED | More than 2 significant decimal places |
| currency | UNSUPPORTED | XYZ is not in the allowlist |
| itemCount | MUST_BE_POSITIVE | Quantity is 0 |
| orderDate | FUTURE_DATE | Order date is after today |
| requestedDeliveryDate | BEFORE_ORDER_DATE | Delivery date is before order date |
| paymentReference | REQUIRED | Status is PAID but payment reference is blank |

There are 9 violations. Output order follows rule registration order. Both `total` violations coexist because they check two independent conditions.

### 8.1. Verifying No Early Termination

If the validator only returned the first error, the test above would receive only one `Violation`. The exercise requires collecting all 9 errors determinable from the input.

### 8.2. Avoiding Cascading Errors

Try an input with null `orderDate` and a non-null `requestedDeliveryDate`. The result should include `orderDate` `REQUIRED`. The delivery-date rule skips the comparison due to the missing reference date; it must not emit `BEFORE_ORDER_DATE`.

## 9. Exercises to Complete

### Exercise 1 — Implement Field-Level Rules

Complete the rules:

- `orderId` required.
- `customerEmail` required and matching simple format.
- `total` non-null, non-negative, and at most two significant decimal places.
- `currency` in allowlist.
- `itemCount` greater than 0.
- `orderDate` not in the future.

**Output:** independent rules returning `List<Violation>` without mutating `OrderDraft`.

### Exercise 2 — Implement Cross-Field Rules

Complete:

- `requestedDeliveryDate` not before `orderDate`.
- `requestedDeliveryDate` not beyond `maxDeliveryDays` from `orderDate`.
- `paymentReference` required when `status` is `PAID`.

**Output:** dependent rules skip checks when prerequisite data is invalid, avoiding speculative errors.

### Exercise 3 — Compose Rules

Create `OrderValidator` accepting a list of `ValidationRule`s. The validator must run every rule in registration order and concatenate violation lists.

**Output:** a request with multiple errors returns all errors in a single call.

### Exercise 4 — Ensure Stable Output

Verify:

- Rule ordering does not change across runs.
- Every `Violation` has non-empty `field`, `code`, and `message`.
- The returned list cannot be mutated by the caller.
- The validator does not mutate `OrderDraft`.
- Identical input and fixed context produce identical violation lists.

**Output:** tests verifying determinism and immutability.

### Exercise 5 — Write Boundary Tests

Verify:

- `orderDate` equal to today is accepted.
- `orderDate` tomorrow is rejected.
- `deliveryDate` equal to `orderDate` is accepted.
- `deliveryDate` equal to `orderDate + maxDeliveryDays` is accepted.
- `deliveryDate` one day past the limit is rejected.
- `total` equal to 0 is accepted.
- `total` equal to 10.00 is accepted.
- `total` equal to 10.001 is rejected.
- `itemCount` equal to 1 is accepted, equal to 0 is rejected.

**Output:** boundary tests using no `sleep` or system wall-clock time.

### Exercise 6 — Design the API Response

Transform the `Violation` list into a structured response:

~~~json
{
  "valid": false,
  "violations": [
    {
      "field": "total",
      "code": "NEGATIVE",
      "message": "Total amount must be greater than or equal to 0"
    },
    {
      "field": "currency",
      "code": "UNSUPPORTED",
      "message": "Currency is not supported"
    }
  ]
}
~~~

**Output:** clients can display multiple errors and branch on `code` without parsing `message`.

## 10. Detailed Test Plan

Use JUnit to verify fixed examples. Optionally add jqwik or a similar property-based testing framework for invariants.

### 10.1. Example-Based Tests

| Scenario | Expected result |
|---|---|
| Valid request | Empty list |
| orderId null | orderId REQUIRED |
| orderId whitespace-only | orderId REQUIRED |
| Negative total | total NEGATIVE |
| total with 3 significant decimal places | total SCALE_EXCEEDED |
| Currency outside allowlist | currency UNSUPPORTED |
| itemCount equal to 0 | itemCount MUST_BE_POSITIVE |
| orderDate tomorrow | orderDate FUTURE_DATE |
| Delivery before orderDate | BEFORE_ORDER_DATE |
| Delivery too far | TOO_FAR |
| PAID missing paymentReference | paymentReference REQUIRED |
| Unsupported status | status UNSUPPORTED |

### 10.2. Property-Based Tests

Properties to verify on generated data:

- If `total` is non-null and negative, the result must include `total`/`NEGATIVE`.
- If `itemCount` is non-null and `<= 0`, the result must include `itemCount`/`MUST_BE_POSITIVE`.
- If normalized `status` is `PAID` and `paymentReference` is blank, the result must include `paymentReference`/`REQUIRED`.
- If `OrderDraft` satisfies every rule, the result must be empty.
- Validation does not alter any fields of `OrderDraft`.
- Identical input and fixed context always return identical lists.
- Every `Violation` has non-empty `field` and `code`.

Generators must produce both valid and invalid inputs. Generating only valid data will fail to exercise error-reporting paths.

### 10.3. Testing Ordering and Multiplicity

A field can have multiple violations, such as `total` being both negative and exceeding scale. The contract must allow multiple `Violation`s with the same `field` and different `code`s.

If an API or UI needs a single error per field, build a separate grouping/presentation step. Do not suppress violations inside the validator if they represent independent conditions requiring correction.

## 11. Common Design Mistakes

**Stopping at the first error.** Fails the requirement to return all violations and forces clients through multiple round-trips.

**Merging all errors into one generic message.** Clients do not know which field to fix, and localization becomes difficult.

**Using the message as the error code.** Messages change by language and wording; codes must remain stable.

**Letting rules mutate data.** Validation and normalization serve different purposes. Modifying input during checking obscures original input from callers and can create unexpected side effects.

**Reading `LocalDate.now()` directly.** Tests become dependent on run date and machine timezone. Inject `Clock` together with `ZoneId`.

**Using `double` for money.** Floating-point inaccuracy can corrupt comparison results. Use `BigDecimal` or an appropriate `Money` type.

**Comparing `BigDecimal` with `equals` for arithmetic business rules.** `equals` compares scale as well; `compareTo` is better for numeric equality. Scale rules still need explicit checks.

**Running cross-field checks when dependencies are missing.** This causes cascading errors. Evaluate dependent rules only when sufficient data exists to conclude.

**Using unbounded complex email regexes.** Regex cannot verify mailbox existence, and complex patterns can incur unnecessary computational cost.

**Relying solely on application validation.** Concurrent requests can still violate database invariants. Critical constraints must be enforced at the persistence layer.

**Returning a mutable list.** Callers could modify results after validation completes. Use `List.copyOf` or immutable collections.

## 12. Combining Validation with SQL Constraints

An application validator provides friendly multi-error feedback before writing data. Database constraints protect critical invariants even when another write path bypasses the application.

SQL example:

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    customer_email VARCHAR(320) NOT NULL,
    total DECIMAL(18, 2) NOT NULL CHECK (total >= 0),
    currency CHAR(3) NOT NULL,
    item_count INTEGER NOT NULL CHECK (item_count > 0),
    order_date DATE NOT NULL,
    status VARCHAR(16) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    payment_reference VARCHAR(128),
    CONSTRAINT paid_requires_reference CHECK (
        status <> 'PAID'
        OR (payment_reference IS NOT NULL AND TRIM(payment_reference) <> '')
    )
);
~~~

Some cross-field rules can use `CHECK` constraints if the database supports them and the rule fits, such as `PAID` status requiring a non-null, non-empty `payment_reference`.

However, date checks based on a clock and business timezone may belong in the application/service layer or database-specific expressions. Avoid duplicating rules in two places with diverging semantics.

### 12.1. Two Protection Layers with Different Purposes

- Application validation: return multiple errors, field paths, and user-friendly messages.
- Database constraints: protect data against race conditions and alternative write paths.
- Domain logic: enforce rules requiring transactions or multi-aggregate state.

If the database rejects a write due to a constraint, the application must translate the persistence error into an appropriate response without exposing raw SQL or internal details.

## 13. Acceptance Criteria

The exercise is considered complete when:

- [ ] `OrderDraft` model includes all fields specified in the problem.
- [ ] `ValidationContext` is immutable and injects `Clock`.
- [ ] `Violation` includes `field`, `code`, and `message`.
- [ ] Independent rules are cleanly separated.
- [ ] Cross-field rules are cleanly separated.
- [ ] Validator executes all rules and returns the combined result list.
- [ ] Sample invalid request produces the exact 9 stated violations.
- [ ] Dependent rules do not produce cascading errors when dependencies are missing.
- [ ] Result ordering is stable.
- [ ] Results cannot be modified by callers.
- [ ] Tests cover valid, invalid, and boundary cases.
- [ ] Property tests cover at least three invariants.
- [ ] Validator has zero side effects.
- [ ] Clear explanation of which rules require additional database constraint protection.

## 14. Exercise Extensions

After completing the core requirements, consider extending along these directions:

### 14.1. Rules with Severity

Add `ERROR` or `WARNING` severity. A warning may be displayed without blocking order creation, whereas an error must block it.

### 14.2. Nested Objects and Field Paths

Add a list of `OrderLine` items with `productId`, `quantity`, and `unitPrice`. Field paths might look like:

~~~text
items[2].quantity
items[2].unitPrice
~~~

Verify whether the sum of line items matches `total`. Define rounding and currency rules before comparing.

### 14.3. Metadata-Driven Rules

Instead of hardcoding the currency allowlist and `maxDeliveryDays`, load them from versioned configuration. Tests must pin configuration snapshots for reproducibility.

### 14.4. Async Validation

Some rules may need to verify whether a customer exists or a payment reference has already been used. Never make network calls inside pure rules without timeouts and cancellation. Separate synchronous validation from asynchronous domain checks and define how errors are aggregated when a dependency is unavailable.

### 14.5. Internationalization

Keep error codes and message keys in `Violation`, then render localized messages at the API layer. Do not tie the validator to the server's default locale.

## Conclusion

This exercise built a validator for a multi-field request with business relationships among fields. A rule-list design gives each condition a clear responsibility, independent testability, and composition into a stable violation list.

The key principle is collecting every determinable error without generating cascading errors. Dependent rules must check prerequisites first; time must be controlled via `Clock` and `ZoneId`; money must use appropriate decimal types; results need stable error codes and field paths.

Application validation makes fixing inputs convenient for users, while database constraints guard invariants against alternative write paths and race conditions. Upon completion, you have an extensible, testable, and explainable declarative pipeline for multi-field data.
