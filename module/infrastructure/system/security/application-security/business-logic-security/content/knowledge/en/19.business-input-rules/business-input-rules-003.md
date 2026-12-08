# Allowed Value Ranges — Permitted Value Ranges Under Business Rules

## 1. A Type-Valid Value Is Not Necessarily Permitted for Use

**Allowed value ranges** are the sets or intervals of values that a field is permitted to take in a specific operation, with defined units, precision, data relationships, and business context.

Successfully parsing a string into an integer only proves the data can be represented by that type. It does not prove the quantity is valid, the discount falls within authority, or sufficient quota remains to accept a new purchase.

This lesson belongs to the **Business Input Rules** chapter of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`. Its goal is to prevent business rule abuse via negative, oversized, over-precise, wrong-unit, split-request, or concurrent limit-bypassing values.

The running example is submitting a purchase order from draft to the next step:

- Each line has an integer quantity from 1 to 1,000.
- A request has from 1 to 50 lines.
- The total quantity of the same product in an order is also subject to a product-specific limit.
- The client may propose a discount per the API contract, but the server decides the accepted level based on policy and authority.
- Authoritative prices, currency, and totals are obtained from server data.
- Used quota must be accounted for under concurrency, not just checked on an isolated request.

The numbers are illustrative policy, not universal limits for every system. What matters is learning how to define and enforce value ranges properly.

OWASP distinguishes syntactic validation from semantic validation: data must match the right type/format and carry valid meaning for the operation. Validation also does not replace authorization checks on referenced resources. [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).

## 2. Describing Value Ranges with a Complete Contract

### 2.1. Do Not Just Write Min and Max

For each field, specify:

| Contract attribute | Questions to answer |
| --- | --- |
| Type and representation | Integer, fixed-point decimal, date string, or timestamp? Are numbers accepted as strings? |
| Unit | Piece, gram, VND, minor unit, percent, or basis point? |
| Lower / upper bounds | Are boundary endpoints inclusive or exclusive? |
| Value step | Integers only, multiples of 5, or at most two decimal places? |
| Missing / null | Required, optional, or has a defined default? |
| Context | Per which product, tenant, role/grant, state, or time? |
| Cross-field relationships | How are totals, date order, used portions, and remaining capacity checked? |
| Data source | What may the client propose, and what does the server compute or look up? |
| Error handling | Reject, require exception review, or follow a separate workflow? |

For instance, "quantity max 1,000" leaves unspecified whether quantity may be 0, `1.5`, omitted, sent as string `"10"`, or appear multiple times for the same product.

### 2.2. Express Boundary Endpoints Explicitly

```text
Integer quantity of a line:              1 <= quantity <= 1000
Proposed discount in hard policy:        0 <= discount_bps <= 2000
Validity window:                         valid_from <= t < valid_until
Usable remaining balance:                0 <= used <= limit
```

The closed interval `[1, 1000]` differs from the open interval `(1, 1000)`. For integers, step granularity must also be stated; you cannot apply the same interpretation as for a continuous measurement.

Negative values are not forbidden in every business domain. However, for the purchase action in this example, a negative quantity must not be used as an implicit way to create a return or replenish remaining quota. Returns are a separate action with correspondingly controlled quantities and permissions.

### 2.3. What Constraints Determine the Effective Upper Bound?

When multiple mandatory limits apply simultaneously, the valid range is their intersection:

```text
API contract limit
    ∩ product limit
    ∩ tenant / sales contract policy
    ∩ workflow conditions
    ∩ constraint of an appropriate authority source
    ∩ remaining resource / quota.
```

If mandatory upper bounds of 1,000, 100, and 60 apply simultaneously, the effective bound is 60, not the largest bound. However, multiple authorization grants may serve as alternative permitting sources; do not arbitrarily merge constraints across all grants into one mix. There must be a single matching grant that simultaneously covers the action, resource, scope, and conditions.

## 3. Separating Client-Proposed Values from Server-Authoritative Values

### 3.1. A Request Must Not Decide Prices and Limits on Its Own

For example, a valid request may contain a product ID, quantity, and proposed discount level. The server must retrieve the applicable price, currency, limits, and rules from controlled sources.

Do not trust fields such as:

```json
{
  "unit_price": 1,
  "total": 1,
  "max_allowed_quantity": 999999999,
  "max_discount_bps": 10000,
  "skip_limit_check": true
}
```

A value sitting inside a valid numeric range does not make it an authoritative source. `unit_price = 1` may be a positive integer yet still represent unauthorized price tampering.

If the business permits manual price proposals or limit overrides for exception review, a separate action/state is required. Recording an exception request does not mean immediately applying that price or discount to an already-accepted order.

### 3.2. Example Contextual Policy

| Value | Illustrative hard limit | Additional business conditions |
| --- | --- | --- |
| Quantity per line | Integer `[1, 1000]` | Product may allow less |
| Number of lines | `[1, 50]` | Do not allow multiple lines to evade per-product limit |
| Quantity per product/order | Per product policy | Sum all lines for the same product before comparing |
| Total order quantity | Max 5,000 in example | Sum using overflow-safe arithmetic |
| Proposed discount | `[0, 2000]` bps | Also subject to contract and matching grant constraint |
| Payable total | Min 1 currency unit in example, with server upper bound | Server recalculates from authoritative data |
| Quantity within quota | Must not exceed remaining | Must hold true under concurrent requests |

`1 bps = 0.01%`; therefore `2000 bps = 20%`, not 2,000%. Field names and documentation must clarify units so one layer does not interpret `20` as 20% while another interprets it as 0.20%.

In the example, VND amounts are stored in dong. For other currencies or units, scale and unit must be re-established—never assume every currency has the same number of decimal places.

## 4. Parsing and Checking Representations Before Using Values

### 4.1. Limit Costs Before and During Parsing

A number with millions of digits, an oversized array, or a deeply nested object can exhaust resources before the validator ever sees it. Request size, depth, number/string length, and element counts must be bounded at the ingestion/parser layer.

Post-parse validation does not protect a parser that has already run out of memory. Beyond JSON, CSVs, file imports, messages, and internal calls also need equivalent contracts for untrusted data.

### 4.2. Specify Coercion and Duplicate Fields Explicitly

For integer quantities in the example contract:

- Do not silently truncate `3.9` to `3`.
- Do not implicitly accept `"3"` if the API requires a JSON integer.
- Do not let values exceeding the target type wrap into small or negative numbers.
- Choose explicit duplicate-field handling; for example, reject two `quantity` fields in the same object instead of letting the gateway and backend pick different values.
- Uneditable fields must not bind onto entities simply because the client included them.

A parser may enable coercion by default for convenience. Inspect actual configuration rather than assuming a range annotation proves input formatting is strict.

### 4.3. JSON Numbers Do Not Guarantee the Application's Numeric Domain

Standard JSON forbids `NaN` or `Infinity` as numbers. However, numbers with huge exponents can still conform to the grammar while exceeding a target type's representable range. RFC 8259 allows implementations to set range/precision limits and notes interoperability issues with very large numbers. [RFC 8259, Section 6](https://www.rfc-editor.org/rfc/rfc8259.html#section-6).

Do not assume all entry points are strict JSON. Native APIs, libraries, or imported data can produce special floating-point values. If a domain must use machine floating-point numbers, check finiteness before comparing:

```java
if (!Double.isFinite(value) || value < min || value > max) {
    throw new InvalidRangeException();
}
```

Merely writing `value < min || value > max` fails to block `NaN`, because those comparisons never evaluate to true for `NaN`. For money and rates requiring fixed precision, choose scaled integers or suitable decimal types rather than relying on binary floating point.

## 5. Structural Validation in Java

### 5.1. DTOs Represent Only What the Client Is Permitted to Propose

Example using Jakarta Validation:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.UUID;

public record SubmitOrderInput(
    @NotNull @Min(0)
    Long expectedVersion,

    @NotNull @Size(min = 1, max = 50)
    List<@NotNull @Valid OrderLineInput> lines,

    @NotNull @Min(0) @Max(2000)
    Integer requestedDiscountBps
) {}

public record OrderLineInput(
    @NotNull UUID productId,

    @NotNull @Min(1) @Max(1000)
    Integer quantity
) {}
```

These are two illustrative types that can be placed in appropriate files in a real implementation. The framework or entry point must actually invoke validation; placing annotations does not automatically guard every service/job call.

Points to note:

- `@NotNull` separates presence requirements from numeric range conditions.
- `@Size` validates element count, not the contents of each line.
- `@Valid` cascades validation; `null` elements still need their own constraint.
- Wrappers like `Integer` help distinguish missing data from `0` when the contract requires it.
- The DTO omits authoritative unit price, total amount, owner, tenant, and approval state so the client cannot arbitrarily set them.

Jakarta Validation specifies that `@Min` accepts `null` as not violating that constraint itself, and does not directly support `double`/`float` under the annotation's standard contract. Therefore, choose the right constraints and data types rather than slapping `@Min` on every field. [Jakarta Validation: Min](https://jakarta.ee/specifications/bean-validation/3.0/apidocs/jakarta/validation/constraints/Min.html).

### 5.2. Annotations Do Not Know Current Business Data

A quantity of 100 may exceed a product cap of 75. A discount of 1,000 bps may exceed the caller's 500 bps authority. A product ID with valid UUID format may belong to another tenant or not be purchasable.

Those checks require server data and object-level policy. Keep structural validation early enough to reject malformed requests; perform contextual checks before creating business effects or leaking out-of-scope data.

## 6. Precision, Units, and Rounding Rules

### 6.1. Choose a Representation with Deterministic Semantics

For discounts, the lesson's primary contract uses integer basis points. If an alternative adapter accepts percentage strings with at most two decimal places, parse against a defined grammar rather than calling `Double.parseDouble` and casting.

For example, an adapter accepting only ASCII, no exponents, and no thousands separators:

```java
private static final Pattern PERCENT_TEXT = Pattern.compile(
    "(?:0|[1-9][0-9]{0,2})(?:[.][0-9]{1,2})?");

public static int parsePercentAsBps(String text) {
    if (text == null || text.length() > 6
            || !PERCENT_TEXT.matcher(text).matches()) {
        throw new InvalidPercentFormatException();
    }

    BigDecimal percent = new BigDecimal(text);
    if (percent.compareTo(BigDecimal.ZERO) < 0
            || percent.compareTo(new BigDecimal("20")) > 0) {
        throw new InvalidPercentRangeException();
    }

    return percent.movePointRight(2).intValueExact();
}
```

The skeleton uses `Pattern` and `BigDecimal` from the Java standard library; exceptions are illustrative domain types. This adapter is an alternative contract choice—never ask the client to send both percentage and bps simultaneously and leave the server guessing which field is right.

`20`, `20.0`, and `20.00` may be equivalent under this contract; `20.001`, `2e1`, `20,00`, strings with whitespace, or numbers with more digits than specified are rejected. Locale-based display formatting in the UI must never leak into API wire formats.

### 6.2. Numeric Value Comparison Differs from Representation Comparison

With `BigDecimal`, `compareTo` compares numeric value whereas `equals` also considers scale. `2.0` and `2.00` are numerically equal yet unequal under `equals`.

To check ranges, use numeric comparison. If the contract restricts representation/scale, validate that separately. Exact scale conversions or type casts can reject inputs if rounding or precision loss would occur. [Java BigDecimal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html).

Do not round out-of-range inputs back into range and treat them as valid. For example, an input of `20.004%` must not be rounded to `20.00%` before enforcing a contract that allows only two decimal places.

### 6.3. Define the Rounding Point for Derived Results

Input values and computed results are two separate problems. Inputs must be accepted strictly per contract; derived results may require rounding per business policy.

In the example, the amount consists solely of item total minus discount. Choosing to round the discount once at the order total level to the chosen currency unit using `HALF_UP` is an illustrative policy, not a universal rule for all financial systems.

If calculating per line, with taxes/fees, or tiered pricing, define it consistently and test the effect of splitting/merging lines. Do not let clients alter how lines are split to capture unintended rounding advantages.

## 7. Preventing Overflow and Validating Server-Computed Results

### 7.1. Valid Individual Operands Do Not Guarantee Valid Products or Sums

The following code can overflow in `int` before assignment to `long`:

```java
long lineTotal = unitPriceAsInt * quantityAsInt;
```

Choose controlled types and arithmetic from the start. In the example, you can use:

```java
long lineGross = Math.multiplyExact(
    trustedUnitPriceMinor, (long) quantity);

long newGross = Math.addExact(currentGross, lineGross);
```

`multiplyExact`, `addExact`, and corresponding exact operations throw an exception when the result exceeds the target type instead of silently continuing with a wrapped value. [Java Math](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Math.html).

Exceptions must be mapped so the operation does not execute and the error is handled under the right failure category. If overflow stems from corrupted server price data, investigate the data/infrastructure rather than assuming it is merely a user input error. Never catch the exception and substitute `0`, max value, or a default total to continue.

### 7.2. Example Money Calculation with Basis Points

```java
public static long payableMinor(long grossMinor, int discountBps) {
    if (grossMinor <= 0 || discountBps < 0 || discountBps > 2000) {
        throw new InvalidPricingInputException();
    }

    long discountMinor = BigDecimal.valueOf(grossMinor)
        .multiply(BigDecimal.valueOf(discountBps))
        .divide(BigDecimal.valueOf(10_000), 0, RoundingMode.HALF_UP)
        .longValueExact();

    return Math.subtractExact(grossMinor, discountMinor);
}
```

This illustrative function handles only arithmetic under the hard policy. It does not check whether the actor is authorized to request that discount, whether the contract/currency matches, or whether the total stays under the order limit.

After computation, you must still validate the results: gross/discount/payable have valid signs and relationships, totals fall within business bounds, units match, and the price data version is appropriate. If taxes/fees exist, they must be modeled and validated before persisting authoritative results.

### 7.3. Do Not Trust a Client-Sent Total for "Quick Verification"

A client may send an estimated total or quote version to detect stale data, yet the server must still recalculate. If prices/policy have changed, follow the re-confirmation contract rather than silently applying a value the user never agreed to.

Server-computed totals also need range checks. Coming from a database does not exempt prices from constraints, and a policy change can cause combined values to exceed storage limits or legacy authority thresholds.

## 8. Group Validation and Cross-Field Relationships

### 8.1. Aggregate by Business Key Before Applying Limits

Suppose product P has a cap of 100 units per order. Two lines for P with quantities 60 and 60 both pass the per-line `[1, 1000]` check, yet their sum of 120 must be rejected.

The contract may choose:

- Forbid lines with duplicate business keys.
- Or allow them and aggregate before checking the cap.

The business key must be sufficiently specific, such as product/variant or packaging unit per policy. Do not arbitrarily merge two distinct variants just because they share a display name.

If aggregating quantities:

```java
Map<UUID, Long> quantities = new HashMap<>();

for (OrderLineInput line : validatedInput.lines()) {
    quantities.merge(
        line.productId(),
        line.quantity().longValue(),
        (left, right) -> Math.addExact(left, right));
}

long totalUnits = 0;
for (long quantity : quantities.values()) {
    totalUnits = Math.addExact(totalUnits, quantity);
}
```

This snippet assumes structural validation has eliminated nulls, wrong types, and quantities outside hard bounds. After aggregation, each product must still be compared against the server cap and `totalUnits` against the order-wide limit.

### 8.2. Cross-Field Constraints Are Not Multiple Independent Ranges

Other examples:

```text
discount_amount <= gross_amount
return_quantity <= remaining_returnable_quantity
requested_refund <= remaining_refundable_amount
start_at < end_at
requested_units <= limit_units - used_units
```

Two dates both within an allowed year can still be inverted. A positive amount can still exceed the remaining refundable portion. Relationships must be evaluated rather than just checking individual fields.

### 8.3. Time Boundaries Require Explicit Timezones and Time Sources

If delivery dates are allowed within 1 to 90 days, you must know which timezone defines the baseline date, whether the end day is inclusive, and whether calendar days or absolute durations apply.

If limiting by quota window, the window ID/period must be determined by the server per policy. Clients must not pick an empty window to evade existing usage. Client-declared timestamps also cannot substitute for authoritative time in expiration decisions.

## 9. Quotas and Dynamic Ranges Must Hold Under Concurrency

### 9.1. "Check Then Write" Can Exceed Limits

50 quota units remain. Two requests concurrently read 50 and each proposes 30. Each request in isolation is valid, yet if both write without an atomic condition, the system accepts a total of 60.

This is a business invariant failure under concurrency. Adding `@Max(50)` or a frontend check does not solve it because remaining capacity changes across transactions.

### 9.2. A Quota Table with Local Constraints

```sql
CREATE TABLE actor_product_quota (
    tenant_id     uuid NOT NULL,
    principal_id  uuid NOT NULL,
    product_id    uuid NOT NULL,
    window_id     uuid NOT NULL,
    limit_units   bigint NOT NULL,
    used_units    bigint NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, principal_id, product_id, window_id),
    CHECK (limit_units >= 0),
    CHECK (used_units >= 0 AND used_units <= limit_units)
);
```

Tenant, principal, and window are chosen from verified context/policy. A conditional update:

```sql
UPDATE actor_product_quota
SET used_units = used_units + :requested_units
WHERE tenant_id = :verified_tenant_id
  AND principal_id = :trusted_principal_id
  AND product_id = :authorized_product_id
  AND window_id = :server_window_id
  AND :requested_units > 0
  AND :requested_units <= limit_units - used_units;
```

With an existing quota row and intact constraints, the update succeeds only when sufficient unused capacity remains; the affected row count must be verified to equal one. If no row exists, do not default to "unlimited". Quota initialization must also control uniqueness and race conditions.

If a request spans multiple products, quotas, budgets, or inventory, resource reservations and order state writes must occur within the same transaction or an appropriately designed distributed protocol. One failing product must not leave prior products' reservations committed when the API promises all-or-nothing.

### 9.3. Proposed Submit Flow

```mermaid
flowchart TD
    A["Limit request and parse per contract"] --> B["Structural validation"]
    B --> C["Verify actor, tenant, and resources"]
    C --> D["Lock draft and check idempotency"]
    D --> E["Validate state, version, and server pricing data"]
    E --> F["Aggregate quantities and validate policy ranges"]
    F --> G["Reserve quota or resources via atomic condition"]
    G --> H["Write totals, state, audit, outbox, and receipt"]
    H --> I["Commit and return success"]
```

Paths reserving or releasing the same resources require consistent lock ordering to minimize deadlocks. If a transaction fails and retries, dynamic data must be re-read and re-validated; never reuse an old quota snapshot as proof of sufficiency.

### 9.4. Idempotency Differs from Cumulative Limits

Retrying an already-committed operation must return the stored result without consuming quota again. However, two different keys can still be two new operations; quota and state must protect their combined effect.

Conversely, quota alone does not prevent a retry from accidentally creating a second order while quota remains. Both idempotency and data/resource constraints are required.

The operation's fingerprint must use a consistently defined business representation. If valid normalization steps exist, do not let the hashing layer and execution layer interpret two different meanings. Never clamp invalid input and inadvertently treat distinct commands as the same valid command.

## 10. State, Permissions, and Policy Changes

### 10.1. A Value Valid at One Step May Not Be Editable at Another

A quantity of 10 within the cap does not mean a client can modify an already-approved order. A discount within the hard cap also does not permit bypassing the authority holder or using a stale snapshot.

Write paths must check the state machine and version. If an edit alters approved content, it must invalidate or reopen the workflow per policy rather than preserving old approval evidence for new figures.

### 10.2. Do Not Mix Constraints Across Authorization Sources

A user with a high discount limit on project A and a low limit on project B cannot apply A's limit to an order in B. Dynamic limits must bind to a grant/role binding covering the specific resource.

If exceeding direct authority while eligible to request an exception, the server only creates an exception request under that action. Never auto-apply the excess and treat audit logging as sufficient safety.

### 10.3. Policy Changes Must Handle Existing Data

Lowering a product cap from 100 to 75 can make an old draft with 90 unsubmittable. Choose a policy for execution: validate against current policy, honor an active quote/policy snapshot, or require user re-confirmation.

Do not silently clamp quantity 90 to 75 or raise a discount to make the total fit a limit. Those actions alter intent and can break reviewed content.

Record the policy/pricing versions and authoritative figures used when needed to explain decisions. However, having a version in an audit log does not replace enforcing the right rules at write time.

## 11. Errors, Auditing, and Database Protection

### 11.1. Reject Explicitly, Never Continue with Defaults

Distinguish parse/format errors, hard-range errors, context errors, lack of authority, and dynamic data conflicts. HTTP statuses and error structures follow the API contract, without leaking resource data the caller is not authorized to see.

For instance, someone outside a tenant should not receive an error revealing exact stock or quota of another tenant's product just because dynamic validation ran before authorization.

Do not truncate an array to 50 lines, clamp negative quantities to 1, or replace unparseable numbers with 0 and continue. If a product supports input-adjustment suggestions, that is a proposed response for client confirmation, never a silent pre-commit mutation.

### 11.2. What Can the Database Protect?

`NOT NULL`, data types, and `CHECK` constraints block invalid stored states such as negative quantities or `used > limit` within a row. Cross-row conditions like multi-line sums, quota consumed across multiple orders, or alignment with actor permissions require appropriate protocols/operations.

Do not rely solely on a constraint that can evaluate to true/unknown on nulls; required columns must be declared `NOT NULL`. Likewise, direct updates via jobs/imports must preserve the same invariants, never using privileged accounts to retry around failed constraints.

### 11.3. Meaningful Minimal Auditing

Record the action, verified actor/tenant, object/version, reason code, policy version, and bounded values needed to explain decisions. For huge-number errors, do not dump entire numeric strings or payloads into logs and trigger a second resource exhaustion.

Rejected events must never be described as committed operations. On success, state/totals/quota and audit/outbox must be consistent. If failed attempts must be persisted across transaction rollbacks, use a collection path suited for that purpose.

## 12. Boundary and Abuse-Case Testing

### 12.1. Testing Bounds and Value Steps

For integer quantity `[1, 1000]`, test at least:

```text
0, 1, 2, 999, 1000, 1001
null, missing field, negative number, target-type overflow
1.5, string "1", exponent if contract forbids, non-canonical representation.
```

For dynamic ranges, do not test only the hard max. A product capped at 75 needs checks at 74/75/76 even though all three are below 1,000.

### 12.2. Business Test Matrix

| Scenario | Guarantee to verify |
| --- | --- |
| Missing/null/empty array or null element | Does not slip through solely via numeric annotations |
| More than 50 lines or oversized payload | Blocked at the appropriate layer, not silently truncated |
| Negative quantity to boost stock/quota | Purchase action does not execute |
| Decimal number in integer quantity | Not truncated into an accepted integer |
| `NaN`/`Infinity` on an entry path supporting floats | Does not slip past range comparisons |
| Huge exponent, excessive digits/scale | Bounded before causing uncontrolled cost |
| `20.001%` discount when contract allows max two decimals | Not rounded into range and accepted |
| Mixing percent, bps, dong, and minor units | Does not produce unit-mismatched results |
| Self-declared unit price / total / max limit | Does not replace authoritative data |
| Two lines for same product, each below cap but sum exceeds | Rejected by business-key aggregation |
| Multiple valid products whose total units/amount exceed limit | Not checked solely line-by-line |
| Addition or multiplication overflowing type | Does not proceed with wrapped, `0`, or default values |
| Product cap / price / policy changes after UI opens | Re-evaluated or requires confirmation per policy version |
| Valid quantity on an already-approved object | Cannot bypass state/version to alter content |
| High-limit grant belonging to another project | Scope is not mixed with a favorable constraint |
| Two requests racing for remaining quota | Committed total does not exceed limit |
| Retry with same key after commit | Does not increase used quota or recreate the order |
| Different keys across multiple requests | Cumulative quota remains protected |
| Last product fails after earlier product's quota was reserved | Whole operation rolls back if contract is atomic |
| Duplicate delivery of release/cancellation | Does not refund quota/resources multiple times |
| Product/reference belonging to another tenant | Does not leak cap/quota or create unauthorized links |
| Validation error containing huge numbers or payloads | Logs and responses are bounded, no secondary cost |

### 12.3. Property and Concurrency Testing

Test properties suited to the defined policy:

- With fixed pricing, no tiered pricing, and all else equal, increasing a valid quantity does not decrease gross.
- In this lesson's per-product aggregation model, splitting/merging lines does not change the product-cap outcome.
- Committed `used_units` always remains within `[0, limit_units]`.
- Rejected requests never illegally alter state, totals, quota, decisions, or outbox.
- Retrying the same operation produces only one business effect.

For concurrency, use two real connections/transactions racing for quota, then inspect committed data from another connection. Running sequentially twice does not prove the system prevents race conditions.

The Java snippets, DDL, and scenarios in this lesson are design illustrations; they have not been executed as a complete application.

## 13. Applied Exercise

A product has a hard cap of 1,000 per line, a business cap of 100 per order, and 150 quota remaining in the current window. The actor is authorized to propose at most 500 bps discount on project P1. The client sends two lines of the same product, 60 each, proposes 1,000 bps, and concurrently opens two requests with different keys.

Determine:

1. Which values are type-valid yet context-invalid, and which rules detect each issue?
2. Which key must the server aggregate data by before checking the cap?
3. Which fields come from the client, and which facts must be retrieved/computed on the server?
4. When each order is reduced to a valid level, what mechanism prevents two concurrent requests from exceeding the 150 quota?
5. Which bps representation, monetary representation, and exact arithmetic fit the chosen contract?
6. How do state/version, idempotency, and transactions coordinate so no order or quota reservation is left half-committed?
7. Which boundary points, invalid representations, and concurrency scenarios need testing?

Allowed value ranges must express numbers, units, precision, relationships, and context. A system protects the business only when it validates the exact values actually used, computes without losing information outside policy, and enforces dynamic limits consistently at the moment side effects occur.
