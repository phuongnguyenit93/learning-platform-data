# Handling Out-of-Range Numbers and Incompatible Data Types

JSON has only one numeric value type, whereas Java has many numeric types with different ranges and precisions: `byte`, `short`, `int`, `long`, `float`, `double`, `BigInteger`, and `BigDecimal`. When Jackson reads JSON, the application must convert numbers in the payload into the declared Java types. If a number exceeds the range, loses precision, or has an incompatible input shape, binding can fail or produce a value different from what the producer intended.

The issue is not just catching exceptions. A data contract must specify clearly whether a field expects an integer or a decimal, minimum/maximum limits, whether numeric strings are accepted, whether rounding is allowed, and what precision must be preserved.

Key principle: **choose a Java type wide enough for the data domain, define coercion explicitly, and validate range/precision before passing values into business logic.** Do not rely on Java casts or Jackson defaults to decide data semantics.

## 1. JSON numbers and Java numeric types

JSON has a single `number` data type. In JSON syntax, numbers can be written in integer, decimal, or exponent notation:

~~~json
12
-12
12.50
1.25e3
-4E-2
~~~

Jackson distinguishes numeric tokens according to their representation in the input:

- `VALUE_NUMBER_INT`: integer forms such as `12` or `-12`.
- `VALUE_NUMBER_FLOAT`: forms with a fractional part or exponent such as `12.0`, `1.25e3`.

Mathematically, `12`, `12.0`, and `1.2e1` can represent the same value. At the parser level, however, they do not necessarily share the same token type. This difference matters if the contract requires an integer field to be sent using integer syntax.

Java has these core numeric types:

| Type | Range / characteristics | When appropriate |
|---|---|---|
| byte | -128 to 127 | Very small integer values |
| short | -32,768 to 32,767 | Small bounded integer values |
| int | -2,147,483,648 to 2,147,483,647 | Quantities or indices with moderate range |
| long | -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 | Numeric IDs or large counters |
| float | 32-bit floating point, finite precision | Approximate calculations where low memory matters |
| double | 64-bit floating point, finite precision | Scientific or approximate calculations |
| BigInteger | Arbitrary-precision integers limited by memory and processing bounds | Integers exceeding `long` |
| BigDecimal | Exact decimal numbers with decimal representation | Money, rates, and data requiring scale control |

There is no single best numeric type for every field. The target type must reflect the value range and semantics of the data.

## 2. When does numeric overflow occur?

Overflow occurs when a value to be represented falls outside the target type's range.

~~~java
int max = Integer.MAX_VALUE; // 2147483647
long maxLong = Long.MAX_VALUE;
~~~

JSON:

~~~json
{
  "quantity": 3000000000
}
~~~

The value `3,000,000,000` is greater than `Integer.MAX_VALUE`. If the DTO declares:

~~~java
public record Request(int quantity) {}
~~~

Jackson cannot accurately represent that value as an `int`. Deserialization typically throws a mapping/coercion error rather than wrapping around to a negative number like a primitive Java cast would.

If the field can genuinely exceed `int` range, use `long` or `BigInteger`:

~~~java
public record Request(long quantity) {}
~~~

Or:

~~~java
public record Request(BigInteger quantity) {}
~~~

Choosing a wider type solves only representation limits. The application still must validate business bounds, such as ensuring `quantity` is non-negative or does not exceed an allowed quota.

### 2.1. Overflow is not the same as a business-invalid value

A number can fit within `int` range and still be invalid:

~~~json
{
  "quantity": -5
}
~~~

`-5` is representable as an `int`, so binding can succeed. If `quantity` must be between `1` and `100`, this error belongs to business validation.

Conversely, `3,000,000,000` is not representable as an `int`. This is a range error during conversion to the Java type.

| Situation | Example | Handling layer |
|---|---|---|
| Not representable by target type | `3000000000` into `int` | Databind / numeric range |
| Representable but outside API bounds | `-5` into `quantity` | Validation |
| Unacceptable JSON type | `"five"` into `int` | Coercion / format |
| Valid type and range but invalid business relation | `endDate` before `startDate` | Business validation |

## 3. How does Jackson handle out-of-range numbers?

When deserializing a JSON number into a specific Java type, Jackson uses the corresponding deserializer. If the value cannot be represented by the target type, the process usually fails with a mapping or coercion error.

~~~java
public record SmallCounter(int value) {}

String json = """
    {"value": 3000000000}
    """;

SmallCounter counter =
    mapper.readValue(json, SmallCounter.class);
~~~

The value does not fit in `int`, so Jackson should not silently wrap it to another number. The exact exception depends on the read path, Jackson version, and target type; common exceptions belong to `JsonMappingException` or `InputCoercionException`.

Do not catch every error and substitute `0`. Zero may be a valid value, and substituting it hides corrupted data.

### 3.1. Using long when the data range exceeds int

~~~java
public record CounterRequest(long value) {}
~~~

JSON `3,000,000,000` binds to `long` because it falls within `long` range.

However, if input exceeds `Long.MAX_VALUE`, `long` is still insufficient. When the numeric range has no fixed bound fitting primitive types, use `BigInteger`.

### 3.2. Using BigInteger for very large integers

~~~java
public record LedgerSequence(BigInteger sequence) {}
~~~

JSON:

~~~json
{
  "sequence": 1234567890123456789012345678901234567890
}
~~~

`BigInteger` holds large integers accurately without 32/64-bit limits. Practical size is still constrained by memory, Jackson's token length limits, and application resource limits.

Do not use `BigInteger` for every field. It carries different performance characteristics and semantics than `int`/`long`; use it only when the contract truly permits large integer ranges.

### 3.3. Using BigDecimal for exact decimal numbers

For money or rates requiring exact decimal representation, use `BigDecimal`:

~~~java
public record PaymentRequest(BigDecimal amount) {}
~~~

JSON:

~~~json
{
  "amount": 12345678901234567890.1250
}
~~~

`BigDecimal` preserves the decimal value and scale from the numeric representation read. This is far better suited than `double` when comparing, computing, and rounding according to financial rules.

## 4. Distinguishing precision and scale in BigDecimal

`BigDecimal` represents decimal numbers with two concepts:

- Precision: total number of significant digits.
- Scale: number of digits to the right of the decimal point.

| Value | Precision | Scale |
|---|---:|---:|
| 12 | 2 | 0 |
| 12.5 | 3 | 1 |
| 12.50 | 4 | 2 |
| 0.0125 | 3 | 4 |
| 123456.789 | 9 | 3 |

`12.5` and `12.50` have the same numerical value but different scales. If scale is part of the contract, do not arbitrarily normalize or round without explicit rules.

### 4.1. Do not use double for money just because JSON has numbers

`double` uses binary floating-point representation. Many decimal numbers cannot be represented accurately in binary floating point.

~~~java
double value = 0.1 + 0.2;
System.out.println(value); // often prints 0.30000000000000004
~~~

With `BigDecimal`:

~~~java
BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");

BigDecimal result = a.add(b);
// 0.3
~~~

Construct `BigDecimal` from decimal strings or let Jackson read JSON numbers directly into `BigDecimal`. Avoid:

~~~java
new BigDecimal(0.1)
~~~

because the `double` value already carries binary representation error before conversion to `BigDecimal`.

### 4.2. Rounding differs from checking scale

If a contract allows at most two decimal places, there are two distinct policies.

Rounding:

~~~java
BigDecimal rounded = amount.setScale(2, RoundingMode.HALF_UP);
~~~

Rejecting if rounding would be needed:

~~~java
BigDecimal exact = amount.setScale(2, RoundingMode.UNNECESSARY);
~~~

`UNNECESSARY` throws `ArithmeticException` if the number cannot be represented at the requested scale without rounding.

Do not use `setScale(2, HALF_UP)` as a validation method if the contract must reject input with too many decimal digits. It alters the data sent by the producer.

### 4.3. Checking precision and scale

You can check explicitly:

~~~java
if (amount.precision() > 12 || amount.scale() > 2) {
    throw new IllegalArgumentException("Amount precision/scale is invalid");
}
~~~

Consider negative numbers and negative scales resulting from exponents. If the contract permits exponents, `BigDecimal` can have a negative scale. Define rules clearly instead of relying on a single naive scale comparison.

Bean Validation provides `@Digits`:

~~~java
public record PaymentRequest(
    @Digits(integer = 10, fraction = 2)
    BigDecimal amount
) {}
~~~

`@Digits` checks the number of integer and fractional digits per `BigDecimal` semantics. It does not automatically round values.

## 5. Decimal numbers coerced into integers

A common incompatibility is JSON sending a number with a fractional part while the DTO declares `int` or `long`.

~~~json
{
  "quantity": 5.8
}
~~~

Jackson has `DeserializationFeature.ACCEPT_FLOAT_AS_INT`. In many Jackson 2 configurations, this feature is enabled by default; when permitted, floating-point input may be converted to an integral type per the deserializer's conversion rules, typically truncating the fractional part.

That can yield `quantity = 5` even though the producer sent `5.8`.

If `quantity` must be a JSON integer, reject floats:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
    .build();
~~~

Since Jackson 2.12, `CoercionConfig` can express policies by logical type:

~~~java
strictMapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(
        CoercionInputShape.Float,
        CoercionAction.Fail
    );
~~~

If the contract wants to accept `5.0` while rejecting `5.8`, that rule differs from simply disabling float-to-int. Parse as `BigDecimal`, verify the fractional part is zero, and check range before converting to `int`/`long`. Do not rely on casts to decide automatically.

### 5.1. Integers written as decimal tokens

The following inputs are mathematically equivalent:

~~~json
5
5.0
5e0
~~~

However, the parser may emit `VALUE_NUMBER_INT` for `5` and `VALUE_NUMBER_FLOAT` for the other two.

If the contract accepts only integer token syntax, reject float tokens. If the contract cares only about mathematical integer value, accept decimals when the fractional part is zero while still checking range.

This is a schema decision and should not be left to implicit default coercion.

## 6. Numeric strings and coercion

Some clients send numbers as JSON strings:

~~~json
{
  "quantity": "25"
}
~~~

Jackson may convert numeric strings into numeric types in some default configurations. However, `string` and `number` are two different JSON types. If the schema specifies `quantity` as a number, accepting `"25"` can mask producer bugs.

Decide:

- Are only digits accepted, or negative signs as well?
- Is whitespace trimmed?
- Are decimal points/exponents allowed?
- Is an empty string treated as `null`?
- Are thousands separators permitted?
- Is there a maximum length for numeric strings?

### 6.1. Rejecting string-to-integer via CoercionConfig

~~~java
ObjectMapper strictMapper = JsonMapper.builder().build();

strictMapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.Fail);
~~~

You can configure `LogicalType.Float` similarly if string numbers must also be rejected:

~~~java
strictMapper.coercionConfigFor(LogicalType.Float)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.Fail);
~~~

`CoercionConfig` supports actions such as:

| CoercionAction | Meaning |
|---|---|
| Fail | Reject the input shape |
| TryConvert | Attempt conversion via the deserializer |
| AsNull | Treat input as `null` |
| AsEmpty | Use the target type's empty value |

`AsNull` or `AsEmpty` can cause silent data loss if a client sends a bad string and the application proceeds with `null`/empty. Use them only when the contract explicitly defines those semantics.

### 6.2. When numeric strings are part of the valid contract

If the API genuinely specifies a number as a string, declare the DTO property as `String` or use a custom deserializer/value object to validate the grammar:

~~~java
public record AccountNumber(String value) {
    public AccountNumber {
        if (value == null || !value.matches("[0-9]{1,20}")) {
            throw new IllegalArgumentException("Invalid account number");
        }
    }
}
~~~

Do not declare `long` for an identifier consisting solely of digits if arithmetic has no meaning. Account numbers, postal codes, or phone numbers are usually string identifiers because leading zeros may matter and they are not quantities for arithmetic.

## 7. Features for numbers in untyped Object and Map

When a DTO declares a specific type like `int`, `long`, or `BigDecimal`, Jackson uses that target type. When reading JSON into `Object` or `Map<String, Object>`, however, Jackson must choose a Java type for numbers itself.

Relevant features:

| Feature | Effect |
|---|---|
| USE_LONG_FOR_INTS | For integers in untyped contexts, prefer `Long` over `Integer` when applicable |
| USE_BIG_INTEGER_FOR_INTS | For integers in untyped contexts, use `BigInteger` |
| USE_BIG_DECIMAL_FOR_FLOATS | For floating-point numbers in untyped contexts, use `BigDecimal` instead of `Double` |

Example:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.USE_BIG_INTEGER_FOR_INTS)
    .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS)
    .build();

Map<String, Object> values = mapper.readValue(
    """
    {
      "sequence": 123456789012345678901234567890,
      "amount": 0.10
    }
    """,
    new TypeReference<Map<String, Object>>() {}
);
~~~

Large integers can become `BigInteger` and decimal numbers become `BigDecimal`.

These features primarily affect how Jackson selects types when the target is `Object`/`Number` or untyped structures. They do not automatically change a field declared as `int` into `BigInteger`. If a DTO has `int quantity`, the target remains `int` and its range must still be satisfied.

### 7.1. Do not rely on inferred types in Maps for stable contracts

A `Map<String, Object>` reduces type safety. The same field can become `Integer`, `Long`, `BigInteger`, or `Double` depending on value and configuration.

When the schema is stable, use strongly typed DTOs:

~~~java
public record LedgerEntry(
    BigInteger sequence,
    BigDecimal amount
) {}
~~~

Untyped maps fit dynamic metadata or flexible payloads, yet the business layer should convert them to explicit types and validate.

## 8. Numeric overflow in the Streaming API

When using `JsonParser` directly, numeric read methods verify convertibility to the requested type.

~~~java
JsonParser parser = factory.createParser(input);

if (parser.nextToken() != JsonToken.VALUE_NUMBER_INT) {
    throw new IOException("Expected an integer token");
}

int value = parser.getIntValue();
~~~

If the token value exceeds `Integer.MAX_VALUE` or is less than `Integer.MIN_VALUE`, `getIntValue()` can throw `InputCoercionException` instead of wrapping.

| Method | Return type |
|---|---|
| getIntValue() | `int` |
| getLongValue() | `long` |
| getBigIntegerValue() | `BigInteger` |
| getFloatValue() | `float` |
| getDoubleValue() | `double` |
| getDecimalValue() | `BigDecimal` |
| getNumberValue() | `Number` chosen by the parser |
| getNumberType() | Classification of the token's numeric type |

Example reading a large integer:

~~~java
if (parser.currentToken() != JsonToken.VALUE_NUMBER_INT) {
    throw new IOException("Expected an integer");
}

BigInteger value = parser.getBigIntegerValue();
~~~

Example reading an exact decimal:

~~~java
if (parser.currentToken() != JsonToken.VALUE_NUMBER_INT
        && parser.currentToken() != JsonToken.VALUE_NUMBER_FLOAT) {
    throw new IOException("Expected a JSON number");
}

BigDecimal amount = parser.getDecimalValue();
~~~

Then validate business range:

~~~java
if (amount.compareTo(BigDecimal.ZERO) < 0
        || amount.compareTo(new BigDecimal("1000000.00")) > 0) {
    throw new IOException("Amount is outside the allowed range");
}
~~~

Reading with `BigInteger`/`BigDecimal` avoids narrowing too early. Still, enforce token length limits and maximum business bounds.

## 9. Checking range before type conversion

Do not use a narrowing cast to check range:

~~~java
long raw = 3_000_000_000L;
int quantity = (int) raw;
~~~

This cast discards high bits and produces a completely different number. It does not throw an exception on overflow.

Use an explicit check:

~~~java
static int toIntExact(BigInteger value) {
    if (value.compareTo(BigInteger.valueOf(Integer.MIN_VALUE)) < 0
            || value.compareTo(BigInteger.valueOf(Integer.MAX_VALUE)) > 0) {
        throw new IllegalArgumentException("Value does not fit in int");
    }

    return value.intValue();
}
~~~

Or with `BigDecimal`:

~~~java
int quantity = decimal.intValueExact();
~~~

`intValueExact()` rejects nonzero fractional parts or values outside `int` range.

Similarly:

- `longValueExact()` verifies whether an integer fits in `long`.
- `shortValueExact()` and `byteValueExact()` check narrower ranges.
- `toBigIntegerExact()` rejects nonzero fractional parts.

These exact methods express intent better than `intValue()` or `longValue()` when data preservation is required.

## 10. Precision of float and double

`float` and `double` have wide representation ranges but finite precision. Extremely large JSON numbers can overflow finite bounds; extremely small numbers can underflow when converted to floating point.

For example:

- `float` has roughly 7 significant decimal digits.
- `double` has roughly 15–16 significant decimal digits.
- Decimal values like `0.1` usually cannot be represented exactly in binary floating point.

If data requires preserving exact digits, use `BigDecimal`. If data is for measurements or approximate math, `float`/`double` may fit, provided an acceptable error tolerance is defined.

### 10.1. Do not compare double results with ==

~~~java
double total = 0.1 + 0.2;

if (total == 0.3) {
    // Do not rely on this branch.
}
~~~

Use an epsilon tolerance:

~~~java
double epsilon = 1e-9;

if (Math.abs(total - 0.3) < epsilon) {
    // Values are sufficiently close within the chosen tolerance.
}
~~~

Tolerance must match the units and scale of the data. For money, use `BigDecimal` and explicit rounding rules instead of epsilon.

### 10.2. NaN and Infinity are not valid JSON numbers

Standard JSON has no `NaN`, `Infinity`, or `-Infinity` tokens. If a Java object holds `Double.NaN` or `Double.POSITIVE_INFINITY`, Jackson may handle it according to generator configuration, commonly writing it as a quoted string to avoid emitting an invalid JSON number.

Do not let these values enter a contract as ordinary numbers. Check:

~~~java
if (!Double.isFinite(value)) {
    throw new IllegalArgumentException("Value must be finite");
}
~~~

If the domain needs to represent an undefined state, use `null`, an enum, or an explicit state object per the contract.

## 11. Numeric identifiers and JavaScript limits

A Java `long` holds exact numbers up to `Long.MAX_VALUE`. However, many JavaScript clients use `Number` based on IEEE-754 `double` and represent all integers accurately only up to:

~~~text
2^53 - 1 = 9007199254740991
~~~

If an API sends an ID larger than that limit as a JSON number, a JavaScript client may round it and send back a different ID.

Example:

~~~json
{
  "id": 9007199254740993
}
~~~

Jackson on the Java side can read it accurately into `long` or `BigInteger`, yet a JavaScript client may fail to preserve the original integer value.

For large IDs, account numbers, or non-arithmetic identifiers, consider using JSON strings:

~~~json
{
  "id": "9007199254740993"
}
~~~

This is an API contract decision. Changing a number to a string requires migrating existing clients; do not change representations without version management.

## 12. JSON types incompatible with Java types

Beyond range, input may have the wrong JSON shape or wrong scalar type.

DTO:

~~~java
public record Request(int quantity, boolean active) {}
~~~

Possible payloads:

| JSON input | Target | Problem |
|---|---|---|
| `"5"` | `int` | String-to-number coercion |
| `5.5` | `int` | Float-to-integer coercion |
| `true` | `int` | Wrong scalar type |
| `{"value":5}` | `int` | Object instead of number |
| `[5]` | `int` | Array instead of scalar |
| `"yes"` | `boolean` | String not matching boolean grammar |
| `1` | `boolean` | Number instead of boolean |
| `null` | `int` | Null for primitive |
| missing field | `int` | Default primitive or creator policy |

Do not assume Jackson automatically rejects every type mismatch. Some scalar coercions are supported depending on target type and configuration. Configure allowed conversions explicitly.

### 12.1. Object or array into a scalar

~~~json
{
  "quantity": {
    "value": 5
  }
}
~~~

If the target is `int`, Jackson cannot treat this object as an integer without a custom deserializer specifying how to do so. The error usually belongs to `MismatchedInputException`/`JsonMappingException`.

Do not extract a `value` field from an unexpected object just because it happens to be named `value`. If the API wants an object, declare a DTO:

~~~java
public record QuantityValue(int value) {}
~~~

If the API wants a scalar, the producer must send a number per the schema.

### 12.2. Booleans and numbers should not substitute for each other

Do not treat `true` as `1` or `false` as `0` unless a legacy contract explicitly requires it. Booleans represent two-state flags; numbers represent quantities. Coercion between them can lose meaning and introduce business bugs.

## 13. Primitives, wrappers, and null

Primitives cannot hold Java `null`. Wrappers like `Integer`, `Long`, and `BigDecimal` can.

~~~java
public record PrimitiveRequest(int quantity) {}
public record WrapperRequest(Integer quantity) {}
~~~

If JSON sends:

~~~json
{
  "quantity": null
}
~~~

For primitives, Jackson may assign the default value `0` unless the feature rejecting null for primitives is enabled. Enable:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
    .build();
~~~

Wrapper `Integer` can accept `null`. Whether `null` is valid is a validation question.

Distinguish:

- Missing field.
- Explicit `null` field.
- Field with value `0`.
- Field with out-of-range value.

Do not use primitives if the API needs to distinguish `null` from `0`. In request DTOs, wrappers generally clarify validation and presence semantics; however, missing fields and explicit nulls can still both become `null` without a dedicated presence mechanism.

## 14. Coercion policy for numbers using CoercionConfig

Starting in Jackson 2.12, `CoercionConfig` allows specifying behavior by `LogicalType` or specific Java class.

Strict policy example for integers:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
    .build();

mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.Float, CoercionAction.Fail);
~~~

For decimal numeric types:

~~~java
mapper.coercionConfigFor(LogicalType.Float)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.Fail);
~~~

This policy specifies that numeric fields must receive properly shaped JSON numbers; numeric strings and empty strings are rejected.

You can configure a specific class if only one target type needs a custom policy:

~~~java
mapper.coercionConfigFor(Integer.class)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail);
~~~

Class-specific configuration narrows scope compared to `LogicalType`. When multiple configuration levels exist, test on your exact Jackson version to confirm the rules apply as intended.

### 14.1. Do not apply one strict mapper mechanically to every contract

A system may receive payloads from a legacy partner that still sends numeric strings. You may need a compatible mapper at that adapter, while newer APIs use a strict mapper.

Recommended practices:

- Separate policies along integration boundaries.
- Do not mutate a shared mapper's configuration after it is in use.
- Create separate mappers/`ObjectReader`s when contracts truly differ.
- Record and monitor legacy payloads.
- Plan to remove legacy coercion once producers upgrade.

Mappers are typically configured once and reused. Do not alter a shared `CoercionConfig` per request, as that can cause inconsistent behavior across processing threads.

## 15. Choosing numeric types for untyped input

When reading into `JsonNode`, check the node type before extracting the value:

~~~java
JsonNode node = root.path("amount");

if (!node.isNumber()) {
    throw new IllegalArgumentException("amount must be a JSON number");
}

BigDecimal amount = node.decimalValue();
~~~

When reading into `Object` or `Map<String, Object>`, the Java type of numbers depends on features and values. When control is needed, use `JsonNode` or strongly typed DTOs.

~~~java
JsonNode root = mapper.readTree(json);
JsonNode sequence = root.path("sequence");

if (!sequence.isIntegralNumber()) {
    throw new IllegalArgumentException("sequence must be an integer token");
}

BigInteger exact = sequence.bigIntegerValue();
~~~

`bigIntegerValue()` expresses the intent to preserve large integers. If the node is floating-point, reject it beforehand rather than truncating the fractional part.

## 16. Limiting number length and preventing resource-exhaustion payloads

`BigInteger` and `BigDecimal` can represent huge numbers, but that does not mean an application should accept arbitrarily long tokens.

A JSON number can contain millions of digits or an enormous exponent. Parsing such numbers consumes CPU and memory.

Jackson 2.15+ includes `StreamReadConstraints` to cap nesting depth and token lengths, including number length:

~~~java
StreamReadConstraints constraints =
    StreamReadConstraints.builder()
        .maxNumberLength(1_000)
        .maxStringLength(1_000_000)
        .maxNestingDepth(100)
        .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

The numbers above are examples. Choose limits based on your schema and real payloads.

Beyond parser limits, restrict:

- HTTP request/file size.
- Number of fields and records.
- Processing time.
- Allowed precision/scale digits.
- Business ranges.
- Request rate and batch size.

Token length limits do not replace value validation. A 20-digit number can still exceed a business limit even though the parser accepts it.

## 17. Exception types when numbers or data types are incompatible

The exact exception name depends on the reading path, version, and error type. Common ones include:

| Exception | Common scenario |
|---|---|
| JsonParseException | Invalid JSON syntax or invalid token |
| InputCoercionException | Parser cannot convert token to requested type or value is out of range |
| InvalidFormatException | Value cannot convert to target format, e.g. non-numeric string |
| MismatchedInputException | Input shape does not fit target, e.g. object into `int` |
| JsonMappingException | General databinding error, usually carrying a property path |
| StreamConstraintsException | Exceeded read limits such as number/token length or nesting depth |

Do not depend on an exact exception class if the same contract is read through multiple APIs. Classify errors at the application level: malformed JSON, wrong JSON type, numeric overflow, precision/scale violation, or business range violation.

### 17.1. Reading the error path

`JsonMappingException` typically carries path information pointing to the failing property. Retrieve it:

~~~java
catch (JsonMappingException ex) {
    String path = ex.getPathReference();
    throw new InvalidPayloadException(
        "Invalid value at " + path,
        ex
    );
}
~~~

Do not return stack traces or entire payloads to clients. API responses should provide an error code and an understandable field path, such as:

~~~json
{
  "code": "INVALID_NUMBER",
  "field": "items[2].quantity",
  "message": "quantity must be an integer within the supported range"
}
~~~

The message should describe schema requirements without exposing Jackson internals.

## 18. Separating binding, range validation, and business validation

A clear pipeline:

~~~text
JSON parsing
     |
     v
Type binding / coercion
     |
     v
Numeric representability
     |
     v
Bean Validation
     |
     v
Business validation
     |
     v
Domain operation
~~~

DTO example:

~~~java
public record TransferRequest(
    @NotNull
    @Digits(integer = 15, fraction = 2)
    @DecimalMin("0.01")
    @DecimalMax("1000000000.00")
    BigDecimal amount,

    @NotNull
    @Min(1)
    @Max(100000)
    Integer installmentCount
) {}
~~~

Once Jackson binding succeeds, Bean Validation checks nullability, precision/scale, and range via annotations.

Notes:

- `@Digits` does not replace parser range; the value must bind to `BigDecimal` first.
- `@Min`/`@Max` check values after binding.
- Bean Validation does not control whether numeric strings or float-to-int conversions are accepted.
- Business validation can check relationships across multiple fields or account-specific limits.
- If the DTO uses primitives, `@NotNull` cannot detect JSON `null` that became `0`; choose wrappers when null semantics are needed.

## 19. Designing DTOs around value domains

| Field | Usually suitable type | Reason |
|---|---|---|
| Small product quantity | `int` or `Integer` | Small range, integer arithmetic |
| Very large total record count | `long` | 64-bit counter |
| Sequence exceeding 64-bit | `BigInteger` | Beyond 64-bit bounds |
| Monetary amount | `BigDecimal` | Exact decimal and explicit scale |
| Percentage rate | `BigDecimal` | Needs contract-defined precision/scale |
| Approximate measurement | `double` | Floating-point approximation acceptable |
| Account number with leading zeros | `String` | Identifier, not a numeric quantity |
| Large ID sent to JavaScript | `String` may fit | Avoids integer precision loss on the client |
| Status boolean | `boolean`/`Boolean` | Do not replace with 0/1 without a contract |

Do not pick `Long` simply because it is larger than `Integer`. If a value is an identifier, `String` may reflect its semantics better. Do not pick `BigDecimal` for counts when the domain expects integers; use `BigInteger` when huge integers are required.

## 20. Testing overflow and incompatible types

Tests should cover boundaries and rejected input shapes, not just one ordinary number.

### 20.1. int boundaries

~~~java
@Test
void acceptsIntegerBoundaries() throws Exception {
    IntRequest min = mapper.readValue(
        "{\"value\":-2147483648}",
        IntRequest.class
    );

    IntRequest max = mapper.readValue(
        "{\"value\":2147483647}",
        IntRequest.class
    );

    assertEquals(Integer.MIN_VALUE, min.value());
    assertEquals(Integer.MAX_VALUE, max.value());
}
~~~

### 20.2. Rejecting overflow

~~~java
@Test
void rejectsIntegerOverflow() {
    assertThrows(JsonProcessingException.class, () ->
        mapper.readValue(
            "{\"value\":2147483648}",
            IntRequest.class
        )
    );
}
~~~

This test verifies that values outside `int` range do not silently wrap. Depending on version and binding path, the exact exception may be a different subclass of `JsonProcessingException`; choose assertions matching your application's error contract if stability across versions is needed.

### 20.3. Rejecting float for integer when strict

~~~java
@Test
void rejectsFloatingPointForIntegerWhenStrict() {
    ObjectMapper strict = JsonMapper.builder()
        .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
        .build();

    assertThrows(JsonProcessingException.class, () ->
        strict.readValue("{\"value\":5.8}", IntRequest.class)
    );
}
~~~

### 20.4. Rejecting numeric strings when strict

~~~java
@Test
void rejectsStringNumberWhenStrict() {
    ObjectMapper strict = JsonMapper.builder().build();

    strict.coercionConfigFor(LogicalType.Integer)
        .setCoercion(
            CoercionInputShape.String,
            CoercionAction.Fail
        );

    assertThrows(JsonProcessingException.class, () ->
        strict.readValue("{\"value\":\"5\"}", IntRequest.class)
    );
}
~~~

### 20.5. Preserving precision with BigDecimal

~~~java
@Test
void readsDecimalWithoutDoubleConversion() throws Exception {
    PaymentRequest request = mapper.readValue(
        "{\"amount\":0.10}",
        PaymentRequest.class
    );

    assertEquals(new BigDecimal("0.10"), request.amount());
}
~~~

This test assumes the DTO declares `BigDecimal` and the mapper reads the JSON number directly into that target.

### 20.6. Checking exact integer conversion

~~~java
@Test
void rejectsFractionalBigDecimalAsInteger() {
    BigDecimal value = new BigDecimal("5.8");

    assertThrows(ArithmeticException.class, value::intValueExact);
}
~~~

### 20.7. Recommended test matrix

| Target | JSON input | Expected result under strict contract |
|---|---|---|
| int | `2147483647` | Accept |
| int | `2147483648` | Reject overflow |
| int | `-2147483648` | Accept |
| int | `-2147483649` | Reject overflow |
| int | `5.0` | Reject if only integer tokens are accepted |
| int | `"5"` | Reject if string coercion is disallowed |
| int | `true` | Reject |
| int | `null` | Per null/primitive policy |
| long | `9223372036854775807` | Accept |
| long | `9223372036854775808` | Reject |
| BigInteger | Very large integer | Accept within token/resource limits |
| BigDecimal | `0.10` | Preserve decimal per `BigDecimal` target |
| BigDecimal | Number exceeding contract precision/scale | Binding may succeed, validation rejects |
| double | `0.1` | Accept approximately per floating-point semantics |
| double | Number exceeding finite range | Reject or handle per explicit policy |
| String ID | `"000123"` | Preserve leading zeros |

## 21. Testing untyped numeric behavior

If the application reads into `Map<String, Object>`, test the runtime types produced:

~~~java
@Test
void usesBigNumberTypesForUntypedValues() throws Exception {
    ObjectMapper configured = JsonMapper.builder()
        .enable(DeserializationFeature.USE_BIG_INTEGER_FOR_INTS)
        .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS)
        .build();

    Map<String, Object> values = configured.readValue(
        """
        {
          "sequence": 123456789012345678901234567890,
          "amount": 0.10
        }
        """,
        new TypeReference<Map<String, Object>>() {}
    );

    assertInstanceOf(BigInteger.class, values.get("sequence"));
    assertInstanceOf(BigDecimal.class, values.get("amount"));
}
~~~

This tests untyped numeric mapping. If a DTO explicitly declares `BigInteger`/`BigDecimal`, these features are not needed to get those target types.

## 22. Common pitfalls

| Pitfall | Cause | Resolution |
|---|---|---|
| `int` overflows | Target type chosen too narrow | Use `long`/`BigInteger` or reject input |
| Casting `long` to `int` produces another number | Narrowing conversion without range check | Use exact conversion or compare min/max |
| `5.8` becomes `5` | Float-to-int coercion permitted | Disable `ACCEPT_FLOAT_AS_INT` or configure `Fail` |
| `"5"` accepted as a number | String-to-number coercion | Configure `CoercionConfig` per contract |
| Monetary rounding errors | Using `double`/`float` | Use `BigDecimal` |
| `BigDecimal` silently rounded | Calling `setScale` with a rounding mode | Use `UNNECESSARY` or validation |
| Large IDs altered by JavaScript clients | Number exceeds safe integer range | Send IDs as strings |
| Unstable runtime number types in `Map` | Reading into `Object`/`Number` | Use DTOs or configure `USE_BIG_INTEGER`/`USE_BIG_DECIMAL` |
| `null` becomes `0` | Primitive null policy | Use wrappers or `FAIL_ON_NULL_FOR_PRIMITIVES` |
| Object sent for `int` field | Incompatible JSON shape | Fix schema or intentional custom deserializer |
| Huge numeric payloads exhaust resources | Unbounded number tokens | Use `StreamReadConstraints` and request limits |
| Validation does not run | Deserialized without invoking validator | Run Bean Validation after binding |
| Catching all exceptions and returning `0` | Hides invalid data | Return error with field path and clear cause |

## 23. Workflow for handling out-of-range numbers and incompatible types

1. Identify field semantics: quantity, count, money, or identifier.
2. Choose a Java type with appropriate range and precision.
3. Specify the JSON shape: integer token, number, string, or object.
4. Decide whether string-to-number and float-to-int coercions are permitted.
5. Configure `CoercionConfig` and needed `DeserializationFeature` flags.
6. Use `long`/`BigInteger` for large integers and `BigDecimal` for exact decimals.
7. Validate range and precision/scale before business processing.
8. Distinguish binding errors from validation errors.
9. Cap number token length and request size.
10. Normalize errors into clear error codes and field paths for clients.
11. Test min/max, overflow, underflow, fractional values, strings, nulls, and wrong JSON shapes.
12. Test both strongly typed DTOs and untyped `Map`s if the application uses them.
13. When upgrading Jackson or changing mapper configuration, re-run contract fixtures.

## 24. Principles to follow

- Never use a numeric type narrower than the contract's value domain.
- Jackson should not silently wrap values exceeding the target's range.
- Use `BigInteger` for integers exceeding `long` and `BigDecimal` for decimals requiring exactness.
- Do not use `double` for money or data needing exact decimal comparisons.
- Distinguish `5`, `5.0`, and `"5"` per contract even though they represent close or equal values.
- Disable `ACCEPT_FLOAT_AS_INT` if integer fields must not accept floats.
- Use `CoercionConfig` to state rules explicitly for strings, empty strings, and other input shapes.
- Use `USE_BIG_INTEGER_FOR_INTS`/`USE_BIG_DECIMAL_FOR_FLOATS` for untyped numeric data when needed.
- Check range, precision, and scale at the appropriate layer.
- Use `String` for identifiers when arithmetic has no meaning or leading zeros must be preserved.
- Consider JavaScript's safe integer limit when exposing large IDs as JSON numbers.
- Cap number token length and total payload size.
- Distinguish parse, coercion, overflow, and validation errors.
- Test boundary values and wrong-type payloads as part of the API contract.

Handling out-of-range numbers and incompatible types requires coordinating Java types, Jackson coercion policies, and business validation. Target types must be wide enough to represent valid data; invalid shapes or out-of-range inputs must be rejected per published rules; exact decimals must use `BigDecimal`. Testing boundaries, precision, string coercion, and mismatched payloads prevents data meaning from silently changing during deserialization.
