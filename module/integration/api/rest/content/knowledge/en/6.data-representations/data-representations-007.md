# Numeric Types, Precision, and Cross-Language Limits

## 1. Why are numeric types part of a REST API contract?

In the **Data Representations** chapter of the `INTEGRATION_API_REST` module, numeric representation determines whether data keeps its meaning as it travels through HTTP, JSON parsers, application code, databases, and client SDKs. A request can be syntactically valid JSON yet still cause business discrepancies if a client rounds an identifier or the server processes money with floating-point numbers.

Consider this response:

```json
{
  "orderId": 9007199254740993,
  "total": 0.3,
  "quantity": 2
}
```

A Java server can hold `orderId` exactly in a `long`. However, when JavaScript parses the response with `JSON.parse`, that value can no longer be represented accurately as a `Number`. The monetary `total` carries a different risk: subsequent addition or multiplication can expose binary rounding errors. Meanwhile, `quantity` is a small count that can normally use a JSON integer with explicit bounds.

Because fields all appear as digits does not mean they should share the same data type. The contract must state:

- Is the field a count, identifier, monetary amount, ratio, or measured quantity?
- What value range, unit, and number of decimal places are accepted?
- Must the value be exact, or is bounded error acceptable?
- At which step is rounding applied, and under what rule?
- Which clients and languages must read the data?

After this lesson, learners can choose numeric representations for REST APIs, document constraints in OpenAPI, and implement validation in Java/Spring or equivalent technologies.

## 2. JSON and programming-language numeric types

### 2.1. JSON carries no runtime type tags for numbers

JSON has a `number` value type, but it does not attach `int32`, `int64`, `BigInteger`, or `BigDecimal` labels to individual numbers. The `integer` concept in schemas adds a whole-number constraint; it does not create a separate JSON token type.

Upon receiving a number, the parser and target type determine how it is stored. A Java DTO declaring `long` differs from one declaring `double`; a JavaScript client using standard `JSON.parse` reads JSON numbers into `Number`. The exact same body may preserve precision in one environment and lose it in another.

### 2.2. Syntactically valid does not mean contract-valid

| Representation | Meaning in JSON |
| --- | --- |
| `42`, `-12`, `0.5`, `1e3` | Valid JSON numbers |
| `NaN`, `Infinity`, `-Infinity` | Not valid JSON numbers |
| `+1` | Leading plus sign is not allowed |
| `01` | Leading zeros like this are not allowed on integers |
| `.5`, `5.` | Missing required digits before or after decimal point |
| `1,25` | Comma is not a JSON decimal separator |

`1e400` is syntactically valid, yet exceeds the finite range of IEEE 754 binary64. Therefore, distinguish **valid JSON**, **contract-valid**, and **representable in the target type**.

Data exchange uses a decimal point, independent of locale. If an API accepts money as strings, the contract should also specify a single format:

```json
{
  "amount": "1234.50",
  "currency": "USD"
}
```

Do not let clients guess thousands separators or currency units. UIs can format with locale-specific decimal commas after parsing the exact value and currency.

## 3. Common limits across languages

### 3.1. Fixed-width integers and arbitrary-precision integers

| Type / runtime | Range or representation capability | API implication |
| --- | --- | --- |
| Java `int` | From −2³¹ to 2³¹ − 1 | Suitable for small counts with explicit business bounds |
| Java `long` | From −2⁶³ to 2⁶³ − 1 | Represents many integers accurately that JavaScript `Number` cannot |
| Java `BigInteger` | Arbitrary precision, practically bounded by resources | Does not automatically solve client readability |
| JavaScript `Number` | Binary64; safe integers from −(2⁵³ − 1) to 2⁵³ − 1 | Requires bounding JSON integers or changing representation |
| JavaScript `BigInt` | Arbitrary-precision integers, practically bounded by resources | Not a distinct JSON number type; requires serialize/parse conventions |
| Python `int` | Arbitrary-precision integers, practically bounded by resources | Python clients preserving large ints does not mean all clients can |
| Python `float` | Typically binary64 in common environments | Does not replace decimal types where exact decimals are needed |

Key milestones to remember:

```text
Java int max:                     2,147,483,647
Java long max:        9,223,372,036,854,775,807
JS Number safe max:       9,007,199,254,740,991
```

"Unsafe" does not mean every integer above the threshold is corrupted. Some larger values remain exactly representable. The issue is losing the guarantee that **every** integer in the range is preserved and consecutive values stay distinct.

### 3.2. Example of identifier loss in JavaScript

```javascript
const response = JSON.parse('{"orderId":9007199254740993}');

console.log(response.orderId);                       // 9007199254740992
console.log(Number.isSafeInteger(response.orderId)); // false
```

Once `JSON.parse` has lost precision, calling `BigInt(response.orderId)` cannot recover the original ID. Converting to a string likewise yields a string of the corrupted value.

The contract should transmit identifiers as strings from the start:

```json
{
  "orderId": "9007199254740993"
}
```

```javascript
const response = JSON.parse('{"orderId":"9007199254740993"}');
console.log(response.orderId); // Preserves every digit

// Only convert when actual integer arithmetic is required.
const numericId = BigInt(response.orderId);
```

By default, `JSON.stringify` cannot serialize `BigInt` values and throws an error without custom handling. If large integers used for arithmetic must be exchanged, agree on string conversion and parsing rules. For IDs used purely as resource references, keeping them as strings is usually simpler.

### 3.3. Decimal does not mean unbounded

Java provides `BigDecimal`, Python provides `decimal.Decimal`, and JavaScript can use decimal libraries. These tools support exact base-10 arithmetic under their own models, yet still require configuration and operation bounds.

For example, Python's `Decimal` has a context affecting precision and rounding of arithmetic operations. Java's `BigDecimal` can use a `MathContext` for calculation precision. Choosing a decimal type does not automatically define accepted digit counts, business ranges, or API rounding policy.

## 4. Floating-point numbers and binary rounding error

### 4.1. Why simple addition produces surprising results

Values like `0.1` have no finite binary representation. When stored in binary64, the runtime uses the closest representable value:

```javascript
console.log(0.1 + 0.2);         // 0.30000000000000004
console.log(0.1 + 0.2 === 0.3); // false
```

The same behavior occurs with Java `double`. This is a property of the representation; it cannot be permanently fixed by appending extra trailing zeros in JSON.

Holding very large magnitudes and preserving exact decimal fractions are separate properties. Binary64 has a wide range yet a finite number of significant bits. Switching to a wider binary type does not automatically satisfy monetary or reconciliation requirements.

### 4.2. Absolute and relative tolerance

For measurement data, small tolerances may be acceptable. When comparing, both absolute and relative thresholds can be used:

```text
|a − b| ≤ max(absTolerance, relTolerance × max(|a|, |b|))
```

- Absolute tolerance is useful near 0.
- Relative tolerance is useful when values span different orders of magnitude.
- Both thresholds must derive from the unit and business requirements.

Do not use one tiny constant for every quantity. A tolerance suitable for temperature does not automatically fit distance or exchange rates. Never use approximate comparison to validate identifiers, integer counts, or exact monetary amounts.

### 4.3. Edge cases requiring explicit decisions

| Case | Risk | Design approach |
| --- | --- | --- |
| Overflow | Result exceeds finite range or target type bounds | Reject or handle per published rule |
| Underflow | Tiny value rounds to 0 or loses relative precision | Define input range and suitable representation |
| `NaN` / infinity | Exists in some runtime types but invalid in standard JSON | Validate finite values before emitting JSON |
| `-0` | Some runtimes distinguish from `0` in certain operations | Normalize if the domain makes no distinction |
| Scientific notation | Hand-written parsers or validators may differ | Publish whether allowed or forbidden per field |

For physical measurements such as temperature or coordinates, floating-point JSON numbers may be suitable when the contract specifies units, range, and allowed error. For payment values, stricter exactness policies are required.

## 5. Designing money and exact decimals

### 5.1. Option A: decimal string with currency unit

```json
{
  "amount": "1234.50",
  "currency": "USD"
}
```

The advantage is preserving exact digits over the wire, even for clients whose default number type is binary64. However, a string has no built-in arithmetic semantics. Specify:

- Whether negative signs are allowed.
- Maximum digits before and after the decimal point.
- Whether scientific notation, whitespace, or `+` signs are permitted.
- Valid range and currency units.
- Whether `"12.5"` and `"12.50"` are both accepted.
- Rounding rule when calculation results have more digits than specified.

If the convention requires exactly two decimal places, the server may accept only `"12.50"`. Never silently accept `"12.509"` and round it in an API where clients are told exact monetary amounts are transmitted.

### 5.2. Option B: integer in minor units

```json
{
  "amountMinor": 123450,
  "currency": "USD",
  "scale": 2
}
```

Formula explaining the representation above:

```text
amount = amountMinor × 10^(−scale)
       = 123450 × 10^(−2)
       = 1234.50
```

This is convenient for addition, subtraction, and reconciliation, though client integer limits still apply. If `amountMinor` can exceed `Number.MAX_SAFE_INTEGER`, transmit it as a string or set a smaller range and enforce it.

Do not assume every currency or business workflow has `scale = 2`. Systems may need finer units for unit prices, exchange rates, or intermediate calculations. `scale` can be a fixed rule per data type rather than a client-supplied field. If accepting `scale` from clients, the server must validate it against the contract instead of letting clients alter monetary meaning arbitrarily.

### 5.3. Option C: JSON numbers with decimal parsers

A server using `BigDecimal` might emit JSON like:

```json
{
  "amount": 1234.50
}
```

The server can preserve the exact value, yet ordinary JavaScript reads it into `Number`. Therefore, this option suits only cases where parties agree on decimal parsers and corresponding type mappings, or where the domain accepts client precision limits.

Changing a server DTO from `double` to `BigDecimal` is necessary in many monetary tasks, yet it does not by itself guarantee precision across all clients.

### 5.4. Precision and scale are distinct constraints

For `1234.50` in `BigDecimal`:

- `precision` is 6: the number of digits in the unscaled integer value, here `123450`.
- `scale` is 2: the value corresponds to `123450 × 10^−2`.

Forms like `12.5` and `12.50` have the same numeric value yet different scales. Database types like `DECIMAL(p, s)` also use precision and scale, though out-of-range insert behavior depends on the DBMS and configuration. APIs should validate before persisting rather than relying on the database to round or reject as desired.

In `BigDecimal`, scale can also be negative, such as a value parsed from `"1E+3"`. Hence, checking `scale <= 2` alone is insufficient to enforce "two digits after the decimal point." When text formatting matters in the contract, validate the input string or use a strictly constrained deserializer.

## 6. Java: using `BigDecimal` appropriately

### 6.1. Construct from exact decimal data

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");
BigDecimal sum = a.add(b);

System.out.println(sum.toPlainString()); // 0.3

BigDecimal fromBinary = new BigDecimal(0.1);
System.out.println(fromBinary.toPlainString());
// Contains a long fractional part from converting the approximated double value.
```

Use the string constructor when the original input is textual decimal data. `BigDecimal.valueOf(double)` is generally preferable to the `double` constructor because it uses `double`'s canonical string representation, yet it cannot restore precision lost earlier:

```java
BigDecimal preservedError = BigDecimal.valueOf(0.1 + 0.2);
System.out.println(preservedError.toPlainString());
// 0.30000000000000004
```

Therefore, never parse monetary values into `double` before converting to `BigDecimal`.

### 6.2. Division requires an explicit rounding policy

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal total = new BigDecimal("10.00");
BigDecimal share = total.divide(
    new BigDecimal("3"),
    2,
    RoundingMode.HALF_EVEN
);

System.out.println(share.toPlainString()); // 3.33
```

`total.divide(new BigDecimal("3"))` has no finite decimal expansion and throws `ArithmeticException`. Systems must choose the scale and rounding mode for each business operation.

| Mode | General meaning |
| --- | --- |
| `HALF_UP` | Nearest; ties round away from 0 |
| `HALF_EVEN` | Nearest; ties round toward the even retained digit |
| `DOWN` | Truncate excess fraction toward 0 |
| `FLOOR` | Round toward negative infinity |
| `UNNECESSARY` | Disallow losing significant digits; throw if rounding is needed |

For negative numbers, `DOWN` and `FLOOR` produce different results. Avoid informal phrases like "round down" without specifying the exact mode.

Dividing `10.00` into three equal shares of `3.33` sums only to `9.99`. The remaining `0.01` must be allocated by a deterministic rule, such as assigning it to the first share in a fixed order. Allocation rules are part of business logic; choosing `BigDecimal` alone does not solve the full problem.

### 6.3. Comparing numeric value vs. comparing scale too

```java
BigDecimal x = new BigDecimal("2.0");
BigDecimal y = new BigDecimal("2.00");

System.out.println(x.equals(y));    // false
System.out.println(x.compareTo(y)); // 0
```

`BigDecimal.equals` compares both value and scale; `compareTo` compares numeric value. When checking price thresholds or balances, typically use `compareTo`. When using `BigDecimal` as a `HashMap` key or `HashSet` element, account for this difference and normalize consistently if needed.

To emit strings without scientific notation, use `toPlainString()`. However, this method does not pad missing zeros per contract. If the contract requires two decimal places, set the scale appropriately before formatting.

### 6.4. Prevent overflow in intermediate integer arithmetic

```java
long unitMinor = 8_000_000_000_000_000_000L;
long quantity = 2L;

long totalMinor = Math.multiplyExact(unitMinor, quantity);
// Throws ArithmeticException because the result exceeds long range.
```

Inputs may fit in `long` individually while their product overflows. Use overflow-checked arithmetic or promote to `BigInteger`/`BigDecimal` per the data model. Never cast `long` to `int` and silently discard high bits without checking.

When converting `BigDecimal` to an integer where exactness is mandatory, methods like `longValueExact()` reject fractional parts or out-of-range values. `longValue()` provides no such guarantee.

## 7. Designing a clear OpenAPI contract

Suppose an order creation API enforces these rules:

- Product ID is a digit string, max 19 characters, no leading zeros.
- Quantity is an integer from 1 to 1,000.
- Unit price is a non-negative decimal string, up to 9 digits before the decimal point and exactly 2 digits after.
- The example accepts only `USD` and fixes unit price scale at 2.
- The server calculates totals with decimal arithmetic; it does not accept client-computed totals as payment authority.

Corresponding schema section in OpenAPI 3.1:

```yaml
openapi: 3.1.0
info:
  title: Order API
  version: 1.0.0
paths: {}
components:
  schemas:
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required:
        - productId
        - quantity
        - unitPrice
        - currency
      properties:
        productId:
          type: string
          minLength: 1
          maxLength: 19
          pattern: '^[1-9][0-9]{0,18}$'
          description: Identifier not used for arithmetic operations.
          example: '9007199254740993'
        quantity:
          type: integer
          format: int32
          minimum: 1
          maximum: 1000
          example: 3
        unitPrice:
          type: string
          minLength: 4
          maxLength: 12
          pattern: '^(0|[1-9][0-9]{0,8})\.[0-9]{2}$'
          description: Unit price from 0.00 to 999999999.99, with exactly two decimal places.
          example: '19.90'
        currency:
          type: string
          enum: [USD]
          example: USD
```

`productId` here is a digit code of up to 19 characters, not a promise that every ID fits in a Java `long`. If the system allows only positive `long` range, add corresponding numeric bounds checks or choose another identifier format consistently from the start.

Length bounds support resource limits and clarify the contract. Inside single-quoted YAML strings, `\.` in the pattern above represents a literal regex dot.

Annotations like `format: int32` or `format: int64` do not expand JavaScript's number capabilities. Enforcement of `format` and type mapping varies across tools; pair them with `minimum`, `maximum`, and runtime validation. An `integer/int64` schema for large IDs can still generate a TypeScript SDK using `number` and cause data loss.

`additionalProperties: false` must also be enforced by a schema validator or JSON binding configuration. Declaring it in OpenAPI does not automatically change how Spring handles unknown properties.

## 8. Java/Spring example: accept strings, validate, and compute with decimal

### 8.1. DTO protecting basic format and range

The following example uses Jakarta Bean Validation, suitable for Spring projects using the `jakarta.validation` namespace. The project requires a Bean Validation provider and matching MVC configuration.

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreateOrderRequest(
    @NotNull
    @Size(min = 1, max = 19)
    @Pattern(regexp = "[1-9][0-9]{0,18}")
    String productId,

    @NotNull
    @Min(1)
    @Max(1000)
    Integer quantity,

    @NotNull
    @Size(min = 4, max = 12)
    @Pattern(regexp = "(0|[1-9][0-9]{0,8})\\.[0-9]{2}")
    String unitPrice,

    @NotNull
    @Pattern(regexp = "USD")
    String currency
) {}
```

Using `Integer` instead of `int` here distinguishes a missing or `null` field from 0. `@NotNull` handles missing/null; `@Min` and `@Max` enforce range bounds. `@Pattern` constraints validate the entire string under Bean Validation.

This DTO is validated when a controller receives `@Valid @RequestBody CreateOrderRequest request`. However, annotations do not control all JSON binder coercion rules. A configuration might coerce JSON numbers into `String`, or truncate fractional numbers into integers before Bean Validation runs.

If the contract requires the `unitPrice` token to be a JSON string and `quantity` to be an integer, configure coercion rejection for your library version or use a deserializer/schema validator that checks token types. Tests should include `"quantity": 1.5`, `"quantity": "3"`, and `"unitPrice": 19.90` to confirm prohibited forms are actually rejected.

### 8.2. Compute total without going through `double`

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class OrderAmounts {
    private OrderAmounts() {}

    public static String totalOf(CreateOrderRequest request) {
        // Precondition: request has already passed format and range validation.
        BigDecimal unitPrice = new BigDecimal(request.unitPrice());
        BigDecimal quantity = BigDecimal.valueOf(request.quantity().longValue());

        BigDecimal total = unitPrice.multiply(quantity)
            .setScale(2, RoundingMode.UNNECESSARY);

        return total.toPlainString();
    }
}
```

With a two-decimal-place unit price and an integer quantity, multiplication does not produce fractional digits beyond scale 2. `UNNECESSARY` expresses that expectation: if a future change in the calculation introduces rounding, the system fails loudly instead of silently altering amounts.

Request:

```json
{
  "productId": "9007199254740993",
  "quantity": 3,
  "unitPrice": "19.90",
  "currency": "USD"
}
```

Illustrative response when the order resource is created:

```http
HTTP/1.1 201 Created
Location: /orders/ord_7f3a
Content-Type: application/json

{
  "id": "ord_7f3a",
  "productId": "9007199254740993",
  "quantity": 3,
  "unitPrice": "19.90",
  "total": "59.70",
  "currency": "USD"
}
```

In a real sales API, the server usually looks up unit prices from an authoritative source and verifies price-override permissions. Numeric validation ensures valid shape and bounds; it does not replace authentication, authorization, or pricing rules.

### 8.3. Synchronize bounds of derived values

With a maximum unit price of `999999999.99` and maximum quantity of `1000`, the total can reach `999999999990.00`. The total needs up to 12 digits before the decimal point and 2 digits after, corresponding to precision 14 at the boundary.

Therefore, never blindly reuse `unitPrice`'s schema or database column definition for `total`. Responses, storage types, and business bounds must accommodate the computed result. If the system imposes a lower order-total cap, validate that cap before persistence.

This example does not cover tax calculation timing, promotions, or remainder allocation. When adding them, document intermediate precision and rounding points explicitly.

## 9. Report numeric errors so clients can fix requests

Errors should distinguish wrong token type, malformed format, out-of-range values, and invalid calculation results. A contract may choose `400 Bad Request` for unreadable or mistyped payloads, and `422 Unprocessable Content` for readable payloads violating business rules. This is the example's policy; projects must map errors consistently and document them in API specs.

Example where `quantity` is 0:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/numeric-validation",
  "title": "Invalid numeric value",
  "status": 422,
  "detail": "One or more fields are outside allowed bounds.",
  "errors": [
    {
      "field": "quantity",
      "code": "OUT_OF_RANGE",
      "message": "quantity must be an integer from 1 to 1000."
    }
  ]
}
```

`errors` is an API-defined extension field. Clients should rely on stable error codes and field names; never parse human-readable messages to infer error categories.

When using Spring with `@Valid`, add an exception handler to produce the structure above and enforce the chosen status code policy; DTOs and Bean Validation alone do not emit this exact response.

Operational rules:

- Never let overflow or `ArithmeticException` surface as an opaque 500 error when the cause is out-of-bounds input.
- Never silently convert `"1,25"` into `"1.25"` unless permitted by the contract.
- Never coerce malformed numbers into 0, because 0 can be a valid business value.
- Enforce request size and numeric token length limits at ingress; do not wait until after parsing a huge number to run Bean Validation.
- When logging errors, record only necessary details, avoiding echoing oversized payloads or sensitive data.

## 10. Consistency with caching, idempotency, and contract evolution

### 10.1. Same numeric value does not mean same bytes

The following JSON documents represent the same numeric value with different bytes:

```json
{"amount":1}
```

```json
{"amount":1.0}
```

```json
{"amount":1e0}
```

If ETags or hashes are computed from raw bodies, they may yield different results. If a system detects duplicate requests by content, decide whether to compare raw bytes or canonicalized data.

With monetary strings, `"1.0"` and `"1.00"` are two distinct strings. Requiring exactly two decimal places yields a stable representation for the example domain, yet does not replace full JSON canonicalization when signatures or canonical hashes are required.

An `Idempotency-Key` flow can store a fingerprint of the payload canonicalized per the contract. When the same key is reused, the server checks the corresponding data. Canonicalization must not erase semantically meaningful differences such as currency units or sign. Clients must also preserve IDs and amounts intact when retrying requests.

### 10.2. Changing a field's type is a managed contract change

Switching from:

```json
{"id":123456789}
```

to:

```json
{"id":"123456789"}
```

can break clients expecting `id` to be a number. This is a breaking contract change, even though humans see the same sequence of digits.

Migration approaches include adding a new field during a transition window, bumping the API version, or releasing a new SDK with a clear compatibility timeline. Never change the type in production assuming every client will coerce it gracefully.

## 11. Numeric contract test matrix

Testing should cover raw JSON, parsed values, arithmetic, and serialized responses. Comparing two objects that were both already rounded is not enough to catch precision loss.

| Category | Data to test | Expected outcome |
| --- | --- | --- |
| Large IDs | `"9007199254740993"` | Preserves every digit when read and sent back |
| Valid quantities | `1`, `1000` | Accepts both boundary values |
| Out of range | `0`, `1001`, negative numbers | Rejected with documented error code |
| Wrong token type | `"3"`, `1.5`, `true` for quantity | Not silently coerced into a valid quantity |
| Valid prices | `"0.00"`, `"19.90"`, `"999999999.99"` | Accepted and preserves two-decimal format |
| Malformed prices | `"19.9"`, `"019.90"`, `"1,20"`, `"1e2"` | Rejected per contract pattern |
| Wrong price type | `19.90` instead of `"19.90"` | Rejected when contract requires a string |
| Missing / null | Omitting quantity or sending `null` | Distinguished from 0 and returns clear error |
| Maximum total | Max price multiplied by max quantity | No overflow in storage column / response schema |
| Resource limits | Very long digit string or numeric token | Blocked by request/parser limits |
| Division / rounding | `10.00 / 3`, midpoints, negative numbers | Follows exact scale, mode, and allocation rule |
| Heterogeneous clients | Java, JavaScript, and actual supported languages | Share contract understanding and preserve data |

A small JavaScript check for string IDs and money:

```javascript
const raw = `{
  "id": "9007199254740993",
  "unitPrice": "19.90",
  "quantity": 3,
  "total": "59.70",
  "currency": "USD"
}`;

const order = JSON.parse(raw);

if (order.id !== "9007199254740993") {
  throw new Error("ID was altered");
}
if (typeof order.total !== "string" || order.total !== "59.70") {
  throw new Error("Amount did not preserve contract");
}
```

Do not convert `order.total` to `Number` for exact monetary arithmetic. Use a suitable decimal library or keep calculations on the server per the contract.

## 12. Choosing representations by field semantics

| Data | Typically suitable representation | What must be published |
| --- | --- | --- |
| Counts, page sizes | JSON integer in a small range | Minimum, maximum, and default if any |
| IDs that may be large or non-arithmetic | String | Format, length, case sensitivity if relevant |
| Money requiring exactness | Decimal string or minor-unit integer | Currency, scale, bounds, rounding |
| Ratios requiring exact calculation | Decimal string with appropriate precision | Whether 0.05 or 5, scale, range |
| Measurements with tolerance | JSON floating-point number | Unit, range, allowed error, finite requirement |
| Large integers for arithmetic | Integer string or agreed custom parser | Range, resource limits, parse/serialize rules |

Do not pick a type solely from the field name. For instance, `rate = 5` could mean 5%, a 5x multiplier, or 5 base units; a numeric type alone does not describe units. Use names like `discountPercent`, `ratio`, or an object with explicit units per API conventions.

To apply this to an endpoint, learners should follow these steps:

1. Write down the meaning and unit of each numeric field.
2. Determine value bounds and exactness requirements, including intermediate results.
3. Choose an over-the-wire representation compatible with supported clients.
4. Document in OpenAPI and enforce identical constraints at runtime.
5. Specify rounding, error codes, and serialization format.
6. Verify data across the full receive → compute → store → return → client-read cycle.

## 13. Practice exercises

### Exercise 1: fix a lossy contract

An existing API returns:

```json
{
  "accountId": 9007199254740993,
  "balance": 1250000.10,
  "interestRate": 0.05
}
```

Redesign it so browser clients read the ID and balance accurately. Specify the currency unit, the meaning of `interestRate`, allowed digit counts, and the interest rounding policy. Do not only change Java types; rewrite both the JSON and schemas for the modified fields.

Hint: ID can be a string, balance can be a decimal string with currency, and `interestRate` should state that `0.05` represents a 5% rate if that is the intended meaning. Digit counts for interest rates do not have to match those for monetary balances.

### Exercise 2: pinpoint the data-loss step

A server uses exact `BigDecimal` yet emits `amount` as a JSON number. A JavaScript client calls `JSON.parse` and then converts the result into a decimal library.

Explain why using a decimal library at the end still fails to guarantee recovery of the original value. Propose a representation or parser change to avoid passing through a rounded `Number`.

### Exercise 3: verify result bounds

Given maximum `unitPrice` `999999999.99` and maximum `quantity` `1000`:

1. Compute the maximum total.
2. Select response schema bounds and storage precision/scale large enough to hold the total.
3. Write test cases right at the boundary and just outside the range.
4. Add a tax calculation introducing a third decimal place, then specify the rounding step and midpoint rule explicitly.

A strong numeric contract preserves data meaning across every technology boundary while telling API consumers precisely which values are accepted and which results are predictable.
