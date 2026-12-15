# Range validation

## 1. From "valid value" to a measurable requirement

Range validation checks that a value falls within an allowed domain. That domain can be a numeric range, a date range, a resource limit, or a range dependent on business state.

For example, "quantity must be valid" is insufficient to implement. A clearer requirement is:

> Each quote line must have an integer quantity from 1 to 1,000, inclusive. The server must reject out-of-range values before saving the quote line or emitting business events.

This statement specifies the data field, value type, bounds, enforcement point, and check timing. To become a complete contract, it still needs to specify input format, missing-data handling, error codes, units, and post-calculation limits.

In the security requirements specification module, range validation ties directly to three goals:

- Protecting integrity: negative numbers, excessive ratios, or wrong calculations do not corrupt business state.
- Protecting availability: a very large value does not trigger work or resource allocation beyond design capacity.
- Ensuring verifiable control: it is possible to show which values are accepted, which are rejected, and what must not happen upon rejection.

Limit values in this lesson are design examples for a hypothetical quoting API, not mandatory thresholds for every system.

## 2. Validation layers to distinguish

A string that looks like a number does not necessarily represent an allowed value; a number within range is also not necessarily authorized for the sender to use.

| Validation layer | Question | Example |
| --- | --- | --- |
| Presence | Is the field required? | Missing quantity must be rejected |
| Syntax and type | Does data represent the right kind of value? | quantity rejects decimal strings |
| Value domain | Does the value fall within the range? | quantity must belong to `[1, 1000]` |
| Cross-field relationship | Are fields consistent? | `from` must be less than `to` |
| Derived value | Is the calculated result within limits? | `quantity × unitPrice` does not exceed cap |
| Business state | Does the condition still hold at execution? | `available` must cover the requested issue quantity |
| Authorization | Is the subject allowed to perform the action? | Has permission to enter prices for this tenant |

OWASP recommends analyzing input validation by both structure and business semantics, performing validation on the server side without relying on client-side checks. This is the basis for placing range validation in a processing chain with a clear contract; see [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).

For example, `"1001"` may be a syntactically valid integer yet exceed the allowed range. `"10.5"` is not an integer quantity under the contract. A value `10` valid in range also does not permit the sender to pull inventory from another tenant.

Do not use a "passed validation" result as a blanket access permission.

## 3. Specifying the value domain accurately

### 3.1. Closed bounds, open bounds, and discrete domains

With lower bound `L` and upper bound `U`:

| Domain | Condition |
| --- | --- |
| `[L, U]` | L ≤ x ≤ U |
| `(L, U)` | L < x < U |
| `[L, U)` | L ≤ x < U |
| `(L, U]` | L < x ≤ U |

Do not write only "from L to U" if implementers and testers might interpret the bounds differently.

Product quantity is a discrete domain: in the example, only integers from 1 to 1,000 are accepted. Unit price is expressed in the test currency unit CU, with a smallest step of 0.01 CU. Thus, `0.001` does not become valid merely because it is greater than 0.

A range condition often needs to accompany a value-set condition:

```text
quantity is an integer
AND 1 <= quantity <= 1000

unitPrice has at most two decimal digits
AND 0.01 <= unitPrice <= 100000.00
```

For ratios, specify clearly whether `0.15` means 15% or 0.15. Do not put client and server in a situation where both receive the same number yet apply two different units.

### 3.2. Business domains differ from representation domains

Java's `int` type accepts far more values than the API's quantity range. "Successfully parsed into `int`" proves only that the value is representable by that type; it does not prove the value is valid for the business.

Similarly:

- A representable timestamp is not necessarily within the permitted booking window.
- A representable pagination value does not mean the corresponding query has acceptable cost.
- A discount rate storable in the database does not mean the user is allowed to apply that rate.

The specification must state the business domain separately rather than defaulting to data-type bounds or column sizes.

### 3.3. Units and precision are part of the contract

A timeout requirement stating only `max = 300` can be read as milliseconds or seconds. A size requirement `10 MB` can be interpreted under two different unit systems.

Write it explicitly, for instance:

```text
timeoutMillis:
  type: integer
  unit: millisecond
  range: [100, 30000]
  out-of-range rule: reject, do not auto-increase or decrease

unitPrice:
  unit: CU per product
  smallest increment: 0.01 CU
  range: [0.01, 100000.00]
  input rounding: not allowed
```

In the unit price example, reject `1.999` rather than rounding it to `2.00`. Another product might permit rounding, yet must publish the timing, rounding mode, and whether bounds apply before or after rounding.

## 4. Input formats and value conversion

### 4.1. Strings that can be interpreted differently

The same mathematical value has many representations:

```text
100
0100
+100
1e2
100.00
 100
```

Not every API must forbid all of these forms. What is mandatory is that the contract specifies which forms are accepted and every component applies the same interpretation.

The quoting API in this lesson chooses a simple contract:

- `quantity` is a string of ASCII digits, unsigned, no whitespace, no leading zeros.
- `unitPrice` is a base-10 decimal string, dot separator, no exponent notation, no grouping separators.
- `unitPrice` may omit the fractional part or have one or two digits after the dot.
- Strings with a leading zero in the integer part are rejected, except when the integer part itself is `0`.
- Do not auto-trim, strip characters, or swap separators to rescue an out-of-contract value.

Using strings in the payload is an example choice to illustrate exact input formatting. An API using JSON numbers needs a different binding contract and must analyze conversion steps before the validator runs.

### 4.2. Missing, null, empty, and zero

These four cases are not implicitly equivalent:

| Data | Meaning to specify |
| --- | --- |
| Field absent | No value provided |
| `null` | Field present with no value |
| Empty string | String value present, not representing a number |
| `0` | Concrete numeric value |

In the quote creation API, both `quantity` and `unitPrice` are required. Do not turn missing data into `0` and rely on a single range check to explain every error.

With PATCH, a missing field may mean keep the existing value, while `null` may mean clear or be forbidden. This rule must belong to the PATCH contract rather than being accidentally inherited from the create DTO.

### 4.3. Limits before parsing

A string of millions of digits should not be fed directly into an arbitrary number converter before checking whether it exceeds the business cap.

In the example API:

- The body has a size limit at the receiving layer.
- `quantity` has at most 4 characters per the chosen contract.
- `unitPrice` has at most 9 characters.
- Syntax is checked before parsing.
- After parsing, numeric range is still checked.

The 9-character limit comes from at most 6 integer digits, one dot, and 2 fractional digits. It does not replace the 100,000 CU cap check: `999999.99` matches the size and syntax yet exceeds the range.

## 5. Post-calculation values must also be checked

### 5.1. Individually valid fields do not guarantee a valid result

In the quoting system:

```text
1 <= quantity <= 1000
0.01 <= unitPrice <= 100000.00
lineTotal = quantity × unitPrice
lineTotal <= 1000000.00
```

Both input fields can be valid while the line total exceeds the cap:

```text
quantity = 11
unitPrice = 100000.00

lineTotal = 1100000.00
=> reject for exceeding quote line cap
```

If a quote has multiple lines, per-line limits also do not prove the quote total is within limits. Add line-count, total-amount, and processing-cost limits matching the operation's risks.

Derived values must be computed on the server from permitted data. A client-sent `lineTotal` field must not be trusted as the authoritative result. Similarly, a purchase endpoint must retrieve prices from an authoritative pricing policy; allowing unit price input in a quoting API does not grant the same permission to every customer.

### 5.2. Numeric overflow can corrupt range decisions

A dangerous pattern is computing in too narrow a type before checking:

```java
// Anti-example: multiplication already occurred in int.
int total = quantity * unitPriceMinor;
if (total > MAX_TOTAL_MINOR) {
    throw new IllegalArgumentException("TOTAL_TOO_LARGE");
}
```

If the mathematical result exceeds the representable domain, the compared value may no longer be the intended result. CWE-190 describes integer overflow or wraparound risks and their impact on security decisions; see [CWE-190](https://cwe.mitre.org/data/definitions/190.html).

Even `long total = a * b` still multiplies in `int` if both `a` and `b` are `int`. In that case, promote one operand to `long` before the operation while still ensuring the result fits within `long`.

For bounded integers, overflow-checking functions such as `Math.multiplyExact` and `Math.addExact` can be used with controlled error handling; see [Java SE 17 Math](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html). These methods check representability, not business caps.

### 5.3. Decimals and special values

For decimal money in the example, construct `BigDecimal` from the validated string. Compare ranges with `compareTo`; do not substitute `equals` for arithmetic comparison because scale also affects `equals`. See [Java SE 17 BigDecimal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html).

If a data domain genuinely uses `double`, specify handling for `NaN` and infinity. A condition checking only `value < min || value > max` can miss `NaN`. Check finiteness first:

```java
if (!Double.isFinite(value) || value < min || value > max) {
    throw new IllegalArgumentException("VALUE_OUT_OF_RANGE");
}
```

`Double.isFinite` is documented at [Java SE 17 Double](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Double.html#isFinite(double)). This applies when the ingestion layer or computations can produce those values; it does not mean every interchange format permits them.

## 6. Execution flow and control placement

A processing flow for requests that modify data:

```mermaid
flowchart TD
    A[Receive data with size limits] --> B[Check required fields and syntax]
    B --> C[Parse into chosen type]
    C --> D[Check static ranges and derived values]
    D --> E[Check permissions and business policy]
    E --> F[Check state with atomic update operation]
    F --> G[Commit data and events per contract]
```

The diagram shows dependencies among checks. A system may authenticate or run preliminary authorization checks earlier to avoid information disclosure; it is not mandatory to defer every permission check until step E.

Control points have distinct roles:

| Location | Role |
| --- | --- |
| Client | Assists users in entering valid values, displays limits |
| Gateway or parser | Bounds request size, format, and ingestion cost |
| Application service | Enforces value domains and authoritative policies |
| Database | Enforces appropriate data invariants, supports atomic updates |
| Background worker | Applies the same rules when receiving data via queues or imports |

Do not let an import path or background job bypass all range checks merely because it does not pass through a controller. For internal data, identify which sources are genuinely trusted and which invariants must still be protected at the update point.

## 7. State-dependent limits and concurrent updates

### 7.1. A value valid at check time may be invalid at use time

Suppose inventory has 10 units remaining. Two requests both ask for 8 units and both read stock as 10:

```text
Request A reads available = 10
Request B reads available = 10
A checks 8 <= 10: true
B checks 8 <= 10: true
```

If each request updates without protecting the invariant, both can succeed despite a combined demand of 16. Range checking on the DTO does not solve this problem.

The requirement must address the time when the decision takes effect:

> The issued quantity must belong to `[1, 1000]` and not exceed available quantity at the time the update takes effect. The system must guarantee non-negative inventory under concurrent requests.

An illustrative approach is a conditional update:

```sql
UPDATE inventory
SET available = available - :requested
WHERE tenant_id = :tenantId
  AND sku_id = :skuId
  AND :requested BETWEEN 1 AND 1000
  AND available >= :requested;
```

This is illustrative SQL using bound parameters; exact binding syntax depends on the tooling. The application must inspect the affected row count and coordinate transactions for related data. Tenant and product authorization checks remain a separate requirement.

### 7.2. Dynamic quotas need clear sources and versions

Limits such as withdrawal limits, per-tenant quotas, or concurrent task limits can change according to policy.

Specify:

- Which source determines the limit.
- Whether the limit applies per request, per user, per tenant, or system-wide.
- The time window if cumulative.
- The reference timestamp and concurrency protection mechanism.
- Behavior when configuration or state sources are unavailable.
- The policy version used to explain a decision.

In the example system, do not use a client-sent `maxAllowed` as the real limit. If a mandatory limit for a sensitive operation cannot be retrieved, reject in a controlled manner rather than assuming no limit exists.

## 8. Date ranges and time spans

Range validation is not only for money. A hypothetical report export API might specify:

```text
fromDate: start date, inclusive
toDate: end date, exclusive

fromDate < toDate
Calendar days between fromDate and toDate <= 31
```

The interval `[fromDate, toDate)` helps describe contiguous windows without overlapping edges. If the product wants the end date included, choose a different contract and specify how the day count is computed accordingly.

Distinguish:

- Calendar dates versus instants on a timeline.
- Number of calendar days versus number of seconds.
- Display timezone versus the timezone used to define business boundaries.
- Fixed limits versus conditions dependent on server time.

Do not compare arbitrary date strings before parsing into the designated type. Do not take client-declared timestamps as authoritative for conditions such as "editable only within 15 minutes after creation."

With two fields, checking each field individually is still insufficient. Two dates can both be format-valid while `fromDate > toDate` must be rejected. Whether an empty interval is permitted must also be decided explicitly.

## 9. Java example: range checking for a quote line

The following example uses Java 17 APIs and illustrates only the contract chosen in this lesson. Input parameters are strings extracted from the payload of an authorized quote-entry endpoint.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.regex.Pattern;

public final class QuoteRangeValidator {
    private static final Pattern QUANTITY_FORMAT =
            Pattern.compile("[1-9][0-9]{0,3}");

    private static final Pattern PRICE_FORMAT =
            Pattern.compile("(?:0|[1-9][0-9]{0,5})(?:\\.[0-9]{1,2})?");

    private static final BigDecimal MIN_PRICE =
            new BigDecimal("0.01");

    private static final BigDecimal MAX_PRICE =
            new BigDecimal("100000.00");

    private static final BigDecimal MAX_LINE_TOTAL =
            new BigDecimal("1000000.00");

    private QuoteRangeValidator() {
    }

    public static BigDecimal validatedLineTotal(
            String quantityText,
            String unitPriceText
    ) {
        if (quantityText == null) {
            throw invalid("QUANTITY_REQUIRED");
        }
        if (quantityText.length() > 4
                || !QUANTITY_FORMAT.matcher(quantityText).matches()) {
            throw invalid("QUANTITY_FORMAT");
        }

        int quantity = Integer.parseInt(quantityText);
        if (quantity < 1 || quantity > 1000) {
            throw invalid("QUANTITY_RANGE");
        }

        if (unitPriceText == null) {
            throw invalid("UNIT_PRICE_REQUIRED");
        }
        if (unitPriceText.length() > 9
                || !PRICE_FORMAT.matcher(unitPriceText).matches()) {
            throw invalid("UNIT_PRICE_FORMAT");
        }

        BigDecimal unitPrice = new BigDecimal(unitPriceText);
        if (unitPrice.compareTo(MIN_PRICE) < 0
                || unitPrice.compareTo(MAX_PRICE) > 0) {
            throw invalid("UNIT_PRICE_RANGE");
        }

        BigDecimal lineTotal =
                unitPrice.multiply(BigDecimal.valueOf(quantity));

        if (lineTotal.compareTo(MAX_LINE_TOTAL) > 0) {
            throw invalid("LINE_TOTAL_RANGE");
        }

        return lineTotal.setScale(2, RoundingMode.UNNECESSARY);
    }

    private static IllegalArgumentException invalid(String code) {
        return new IllegalArgumentException(code);
    }
}
```

Points to read from the example:

- Length and syntax are checked before parsing; these bounds ensure `quantity` fits in an `int`.
- `quantity` of 0 is blocked immediately by the chosen syntax; `quantity` of 1001 reaches the range check and is rejected there.
- `unitPrice` of `0.00` is syntactically valid yet fails the lower bound.
- `100000.01` is syntactically valid yet exceeds the upper bound.
- `1e2`, `1,00`, `+1`, strings with whitespace, and `1.001` are outside the format contract.
- Multiplication uses decimal arithmetic from the validated values.
- The result keeps two decimal places without rounding inputs.
- The method does not write data, reserve inventory, or emit events before deciding validity.

The application must map exceptions to responses per the API contract; do not assume throwing `IllegalArgumentException` automatically yields an appropriate response. Body size limits must also precede construction of these strings. The example does not implement authorization, inventory, or multi-line quote totals.

### Does Bean Validation replace all rules?

For a DTO already bound to numeric types, part of the bounds can be expressed via annotations:

```java
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import java.math.BigDecimal;

public record QuoteLineDto(
        @NotNull
        @Min(1)
        @Max(1000)
        Integer quantity,

        @NotNull
        @DecimalMin(value = "0.01", inclusive = true)
        @DecimalMax(value = "100000.00", inclusive = true)
        @Digits(integer = 6, fraction = 2)
        BigDecimal unitPrice
) {
}
```

Per [Jakarta Bean Validation 3.0, built-in constraints](https://jakarta.ee/specifications/bean-validation/3.0/jakarta-bean-validation-spec-3.0.html#builtinconstraints), `@Min`, `@Max`, `@DecimalMin`, `@DecimalMax`, and `@Digits` allow `null`; required fields need a separate constraint such as `@NotNull`.

This is a different DTO representation from the string payload in the previous example. It does not prove the client used the exact original character notation. Annotations also do not check the product of two fields, dynamic quotas, or concurrent updates on their own. Implementers must ensure validation is actually invoked on the corresponding entry path.

## 10. Security requirement set with owners and evidence

| ID | Requirement for the example system | Owner | Expected acceptance evidence |
| --- | --- | --- | --- |
| RV-01 | Server enforces integer `quantity` in `[1, 1000]`, independent of client | API team | Direct out-of-bounds requests are rejected |
| RV-02 | Server enforces CU unit price in `[0.01, 100000.00]`, at most two decimal digits | API team | Boundary and invalid-precision cases |
| RV-03 | All out-of-contract representations are rejected before business processing | API and integration team | Exponential, signed, and whitespace forms |
| RV-04 | `lineTotal` is calculated by server and does not exceed `1000000.00` CU | Domain team | Two valid fields whose product exceeds cap are rejected |
| RV-05 | Limits apply across all equivalent data-creation paths | Service owner | API, import, and queue share the same policy |
| RV-06 | Errors create no quote lines, inventory holds, or success events | Domain team | Observe state before and after rejected cases |
| RV-07 | Calculations do not silently overflow, narrow types, or round to bypass checks | Backend team | Large cases and data-type settings reconciled |
| RV-08 | Inventory check and update protect the same invariant under contention | Persistence team | Concurrent request scenario never yields negative stock |
| RV-09 | Dynamic limits come from authoritative sources; failure behavior is defined | Policy owner | Source outage or bad config handled per contract |
| RV-10 | Error codes are stable, echoing no sensitive payloads or internal errors | API and observability team | Responses and audits of negative cases |

Not every requirement needs the same owner. Yet cross-layer requirements like RV-06 or RV-08 should not be assigned solely to the DTO author, because enforcement lives in services and persistence mechanisms.

A detailed expression for RV-04:

```yaml
id: RV-04
title: Quote line derived value limit
scope: Authorized quote entry endpoint
inputs:
  quantity:
    type: integer
    minimum: 1
    maximum: 1000
    bounds: inclusive
  unitPrice:
    unit: CU
    minimum: "0.01"
    maximum: "100000.00"
    fractionDigits: 2
derived:
  lineTotal:
    expression: quantity * unitPrice
    maximum: "1000000.00"
    upperBound: inclusive
requiredBehavior:
  - Compute on server from validated values
  - Reject when cap is exceeded
  - Do not auto-reduce quantity or round unit price to accept
  - Produce no business side effects on rejection
evidence:
  - Case exactly at cap is accepted if other conditions pass
  - Case over cap is rejected even when individual fields pass
owner: Domain team
```

The YAML snippet is illustrative specification content, not auto-executed configuration.

## 11. Designing boundary-based verification criteria

Do not pick just a few random numbers. For each boundary, select values just below, right at, and just above according to the domain's smallest increment.

The table below uses the example's contract. "Accepted" refers only to range and format, assuming other authorization and business conditions are met.

| Data | Expected outcome | Reason |
| --- | --- | --- |
| `quantity = "1"` | Accepted | Exact lower bound |
| `quantity = "1000"` | Accepted | Exact upper bound |
| `quantity = "0"` | Rejected | Outside chosen quantity format |
| `quantity = "1001"` | Rejected | Exceeds upper bound |
| `quantity = "-1"` | Rejected | Negative numbers disallowed |
| `quantity = "1.5"` | Rejected | Not an integer per contract |
| `quantity = "01"` | Rejected | Leading zeros disallowed |
| `quantity` missing or null | Rejected | Required field |
| `unitPrice = "0.01"` | Accepted | Exact lower bound |
| `unitPrice = "100000.00"` | Accepted when `quantity` fits | Exact upper bound of unit price |
| `unitPrice = "0.00"` | Rejected | Below lower bound |
| `unitPrice = "100000.01"` | Rejected | Above upper bound |
| `unitPrice = "1.001"` | Rejected | Exceeds two decimal digits |
| `unitPrice = "1e2"` | Rejected | Exponents disallowed |
| `unitPrice = "1,00"` | Rejected | Decimal commas disallowed |
| `quantity = "10"`, `unitPrice = "100000.00"` | Accepted | Total is exactly `1000000.00` |
| `quantity = "11"`, `unitPrice = "100000.00"` | Rejected | Total exceeds cap |
| Oversized numeric string | Rejected early | Exceeds input representation limit |

For negative cases, evidence must include both the rejection decision and the absence of side effects. An error response does not prove the database or queue was untouched beforehand.

Additional verification groups should be designed across the whole system:

1. **Client bypass:** send requests directly to prove the server enforces the same ranges.
2. **Other entry paths:** ingest the same data via batch, queue, or admin tools in scope.
3. **Concurrency:** have multiple operations contend on the same quota or stock quantity.
4. **Configuration changes:** verify policy version and effective timestamp.
5. **Policy source failures:** test fallback behavior rather than silently defaulting to unlimited.
6. **Time spans:** test start/end ordering, empty intervals, day-count edges, and time sources.
7. **Resources:** test large payloads blocked before parsing or heavy allocation.

This is a verification plan to translate requirements into implementation work. It is not a claim that a specific product has already run and passed these cases.

## 12. Error responses and operational observability

The API may return errors with a stable structure such as:

```json
{
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "quantity",
      "reason": "OUT_OF_RANGE",
      "minimum": 1,
      "maximum": 1000
    }
  ],
  "requestId": "range-example-017"
}
```

Publishing min/max suits public input limits. Do not return private quotas, another tenant's inventory, or sensitive policy data in responses by default.

The API contract must choose and consistently apply HTTP status codes for format errors, value-domain errors, and state conflicts. An error may be caught at different layers, yet callers should not have to guess its meaning randomly.

Audits can log route, failing field, reason code, and policy version. There is no need to retain full payloads to count out-of-range events. Breakdown by reason helps detect a client sending wrong units or a burst attempting heavy work.

## 13. Common specification mistakes

| Writing or implementation | Issue | Clarification |
| --- | --- | --- |
| "Positive value" | Can still be arbitrarily huge | State lower and upper bounds |
| "From 0 to 100" | Ambiguous endpoints and units | State `[0, 100]` and unit |
| HTML min/max only | Client can be bypassed | Require server-side enforcement |
| Only parse into numeric type | Business domain unchecked | Validate range after parsing |
| Check then cast to narrower type | Used value can differ from checked value | Specify type and checked conversions |
| Compare total after multiplication overflowed | Decision based on wrong result | Choose safe operations and types |
| Auto-clamp amount to bounds | Alters request intent | Reject or publish separate conversion policy |
| Both fields have min/max | Relationship between them can be wrong | Add cross-field invariant |
| Separate stock check and update | Easily breaks under concurrency | Protect invariant at update time |
| Treat `0` as "unlimited" | Can accidentally open quotas | Separate special modes and permissions |
| Use client-sent limit | Subject dictates policy | Obtain limits from authoritative sources |

A complete range validation requirement must answer: which value is checked, in what type and unit, within what domain, at what time, using which policy source, and with what consequences on failure. When these elements are documented clearly, controls can trace from threat model to design, implementation, and verification evidence without relying on hidden assumptions.
