# Preserving Large Integers and Validating Value Ranges

JSON has a single number data type, whereas Java has multiple numeric types with different limits and precision. When Jackson reads JSON, the choice of the target Java type determines how accurately a value is stored and within what range it can be represented. When writing JSON, the Java type and generator configuration determine how the value is emitted.

The most noticeable issues occur with large integers such as IDs, sequence numbers, cumulative counters, or values from financial systems. If you read them via `double`, `Object`, or an integer type that is too small, the value may lose precision or cause an out-of-range overflow error. In addition, some JSON clients such as JavaScript use IEEE 754 double-precision numbers, so even when Jackson preserves large integers, the client may still round them upon receiving the data.

To preserve data, you must choose the right Java type, pass the full generic type when needed, configure how untyped numbers are handled, and validate value ranges according to business rules.

## 1. JSON number and the precision problem

JSON defines a single number data type. It does not separately distinguish `int`, `long`, `BigInteger`, `float`, or `BigDecimal`. A token such as:

```json
{
  "accountId": 9007199254740993,
  "balance": 12345678901234567890.123456789
}
```

consists merely of numbers according to JSON syntax. When Jackson reads the tokens, the mapper must convert them into a specific Java type.

Precision depends on that type:

- `int` only holds integers within the signed 32-bit range.
- `long` holds integers within the signed 64-bit range.
- `BigInteger` holds integers of arbitrary length, with practical limits depending on memory and parser constraints.
- `float` and `double` use binary floating-point representation and cannot accurately represent every decimal number.
- `BigDecimal` represents decimal numbers with controlled precision and scale.

For integers exceeding the target type's range, Jackson cannot store them accurately into a smaller type. For decimal numbers, if converted to `double`, some digits may be rounded.

### 1.1. Safe limits when exchanging data with JavaScript

JavaScript typically represents numbers using IEEE 754 double precision. Integers are only represented consecutively and accurately up to:

```text
Number.MAX_SAFE_INTEGER = 9007199254740991 = 2^53 - 1
```

Therefore, integers larger than this limit may be rounded when passing through a JavaScript client:

```javascript
const id = 9007199254740993;
console.log(id); // May display 9007199254740992
```

This is a client-side issue, not a bug specific to Jackson. Jackson can read and write `BigInteger` accurately, but the client may still lose data if it interprets that token as a JavaScript `Number`.

If an ID larger than the safe integer range needs to pass through a browser, consider representing the ID as a string in the JSON contract:

```json
{
  "accountId": "9007199254740993"
}
```

Using a string for non-computational IDs helps preserve every single digit across multiple platforms. If the field is a quantity that requires calculation, choose an appropriate numeric type and transmission convention on both sides.

## 2. Choosing a Java type by value range

Integer types have different ranges:

| Java Type | Value Range |
|---|---|
| `byte` | -128 to 127 |
| `short` | -32,768 to 32,767 |
| `int` | -2,147,483,648 to 2,147,483,647 |
| `long` | -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 |
| `BigInteger` | Arbitrary-length integer, limited by resources and parser configuration |

Decimal types:

| Java Type | Characteristics |
|---|---|
| `float` | 32-bit floating point; finite precision |
| `double` | 64-bit floating point; finite precision, typically around 15–17 significant decimal digits |
| `BigDecimal` | Exact decimal number according to the parsed value and scale; suitable for monetary values and decimals requiring control |

You should not choose a type merely because current sample values fit its range. Base your choice on the valid domain range and potential data growth.

For example:

- Item quantities in an order typically use `int` if the domain imposes clear limits.
- Timestamps or numeric IDs can use `long` if the contract guarantees they will not exceed the 64-bit range.
- IDs from distributed systems, global sequence numbers, or large integers may require `BigInteger`.
- Monetary amounts, rates, or quantities that must preserve exact decimal digits should use `BigDecimal`, not `double`.

## 3. Reading large integers with BigInteger

When the target type is known to be `BigInteger`, Jackson can convert a JSON integer token directly into `BigInteger`:

```java
import java.math.BigInteger;

public class AccountRequest {
    private BigInteger accountId;

    public BigInteger getAccountId() {
        return accountId;
    }

    public void setAccountId(BigInteger accountId) {
        this.accountId = accountId;
    }
}
```

Deserialize:

```java
ObjectMapper mapper = new ObjectMapper();

AccountRequest request = mapper.readValue(
        """
        {
          "accountId": 9007199254740993
        }
        """,
        AccountRequest.class
);

System.out.println(request.getAccountId());
// 9007199254740993
```

Jackson does not need to convert the number through `double` before assigning it to `BigInteger`. The integer value in the token is preserved if the parser and target type use the exact integer processing path.

You can read a root number directly:

```java
BigInteger sequence = mapper.readValue(
        "123456789012345678901234567890",
        BigInteger.class
);
```

### 3.1. Reading a list of large integers

When JSON contains an array of large integers, declare the element type as `BigInteger`:

```java
List<BigInteger> identifiers = mapper.readValue(
        """
        [
          9007199254740993,
          123456789012345678901234567890,
          -98765432109876543210987654321
        ]
        """,
        new TypeReference<List<BigInteger>>() {}
);
```

`TypeReference` preserves the element type of the collection. If you only pass `List.class`, Jackson does not receive an explicit instruction that each element must be a `BigInteger`.

### 3.2. Reading a map with BigInteger values

```java
Map<String, BigInteger> counters = mapper.readValue(
        json,
        new TypeReference<Map<String, BigInteger>>() {}
);
```

This approach is useful for payloads with dynamic keys, such as statistics by customer code or counters by event name.

## 4. Reading exact decimals with BigDecimal

Do not use `double` for decimal numbers whose values must be preserved. For example, a binary floating-point expression:

```java
System.out.println(0.1 + 0.2);
// 0.30000000000000004
```

does not produce the exact decimal result expected from decimal arithmetic addition.

For money or data requiring exact digit preservation, use `BigDecimal`:

```java
public class PaymentRequest {
    private BigDecimal amount;

    public BigDecimal getAmount() {
        return amount;
    }

    public void setAmount(BigDecimal amount) {
        this.amount = amount;
    }
}
```

Deserialize:

```java
PaymentRequest request = mapper.readValue(
        """
        {
          "amount": 12345678901234567890.123456789
        }
        """,
        PaymentRequest.class
);

System.out.println(request.getAmount());
// 12345678901234567890.123456789
```

When the property is explicitly declared as `BigDecimal`, Jackson reads the decimal number into this type without passing through `double`.

### 4.1. Do not construct BigDecimal from double when accuracy is required

The following approach can retain the precision error already present in `double`:

```java
BigDecimal amount = new BigDecimal(0.1);
```

You should construct it from a decimal string or let Jackson read the JSON token directly into `BigDecimal`:

```java
BigDecimal amount = new BigDecimal("0.1");
```

Or:

```java
BigDecimal amount = mapper.readValue("0.1", BigDecimal.class);
```

### 4.2. Scale and comparing BigDecimal

`BigDecimal` retains scale, i.e., the number of digits after the decimal point. Therefore:

```java
BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.compareTo(b) == 0); // true
System.out.println(a.equals(b));        // false
```

The two values are numerically equal but differ in scale. When validating ranges or comparing monetary values, choose `compareTo()` if you only care about the numeric value. If scale is part of the contract (e.g., always having two decimal places), check scale separately.

## 5. When the target type is Object or Number

Some applications read dynamic JSON into `Map<String, Object>` or `Object` instead of a DTO with fixed field types. In that case, Jackson has to choose the numeric type for the token itself because the application does not provide a specific type.

For example:

```java
Map<String, Object> values = mapper.readValue(
        json,
        new TypeReference<Map<String, Object>>() {}
);
```

With the default configuration, untyped integers are typically chosen based on token size, such as `Integer`, `Long`, or `BigInteger`; decimal numbers are typically represented as `Double`. If the application needs all untyped integers to become `BigInteger` or all untyped floating-point numbers to become `BigDecimal`, configure the corresponding features.

### 5.1. USE_BIG_INTEGER_FOR_INTS

`DeserializationFeature.USE_BIG_INTEGER_FOR_INTS` instructs Jackson to use `BigInteger` for integers when the target type is untyped `Object` or `Number`:

```java
ObjectMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.USE_BIG_INTEGER_FOR_INTS)
        .build();

Map<String, Object> values = mapper.readValue(
        """
        {
          "small": 10,
          "large": 9007199254740993
        }
        """,
        new TypeReference<Map<String, Object>>() {}
);
```

When this feature is enabled, even small values like 10 in an untyped context are represented as `BigInteger`, not just numbers exceeding `long`.

This feature is suitable when dynamic JSON structures contain integers with unknown ranges and the application wants to avoid depending on whether Jackson picks `Integer` or `Long`.

### 5.2. USE_LONG_FOR_INTS

`DeserializationFeature.USE_LONG_FOR_INTS` instructs Jackson to represent untyped integers as `Long` instead of `Integer` whenever possible. This feature does not extend the range beyond 64 bits; very large integers still require `BigInteger` to maintain accuracy.

If both `USE_BIG_INTEGER_FOR_INTS` and `USE_LONG_FOR_INTS` are enabled, `USE_BIG_INTEGER_FOR_INTS` takes higher priority. If the goal is to preserve arbitrary-size integers in dynamic maps/objects, choose `USE_BIG_INTEGER_FOR_INTS`.

### 5.3. USE_BIG_DECIMAL_FOR_FLOATS

For untyped decimal numbers, `DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS` instructs Jackson to use `BigDecimal` instead of `Double`:

```java
ObjectMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.USE_BIG_INTEGER_FOR_INTS)
        .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS)
        .build();

Map<String, Object> values = mapper.readValue(
        """
        {
          "count": 9007199254740993,
          "amount": 12345678901234567890.123456789
        }
        """,
        new TypeReference<Map<String, Object>>() {}
);
```

The features above apply to untyped data. If a DTO already declares fields as `BigInteger` or `BigDecimal`, use explicit target types; there is no need to enable these features just to handle fields that already have specific types.

## 6. Reading dynamic JSON with JsonNode or a streaming parser

When you do not want to map immediately into a DTO, you can use the tree model:

```java
JsonNode root = mapper.readTree(json);
JsonNode idNode = root.get("accountId");
```

If the node represents an integer, use the appropriate accessor method:

```java
BigInteger accountId = idNode.bigIntegerValue();
```

For decimal numbers:

```java
BigDecimal amount = root.get("amount").decimalValue();
```

The tree model may choose the numeric node type based on the token and mapper configuration. When accuracy is mandatory, check the node type/features in the Jackson version in use or convert directly to the target type `BigInteger`/`BigDecimal`. Avoid calling `asLong()` for a number that could exceed the long range, or `doubleValue()` for a decimal that must stay exact.

If you only need to read a numeric value at a specific location and want direct control over tokens, the streaming API allows retrieving exact values:

```java
try (JsonParser parser = mapper.getFactory().createParser(json)) {
    while (parser.nextToken() != null) {
        if ("accountId".equals(parser.currentName())) {
            parser.nextToken();
            BigInteger accountId = parser.getBigIntegerValue();
            // Process accountId
        }
    }
}
```

The parser provides `getBigIntegerValue()` for integers and `getDecimalValue()` for decimals. This approach is useful for large files or when you do not want to build an entire object tree, though you must carefully manage parser state and token structure.

## 7. Validating value ranges after deserialization

Preserving a number accurately does not automatically mean that the number is valid according to business rules. For example, `BigInteger` can hold an arbitrarily large value, yet a system's ID may be restricted to a specific range.

There are two layers of validation:

1. **Java type representation range:** whether the value can be stored in `int`, `long`, `BigInteger`, or `BigDecimal`.
2. **Business range:** whether the value is valid for the domain, such as quantity must be positive, ratio must be within 0–1, or monetary amount must not exceed a limit.

### 7.1. Checking the limits of int and long

`Integer.MIN_VALUE`, `Integer.MAX_VALUE`, `Long.MIN_VALUE`, and `Long.MAX_VALUE` represent type limits:

```java
long maxId = Long.MAX_VALUE;
long minId = Long.MIN_VALUE;
```

If JSON contains an integer exceeding the target type's range, Jackson will report a conversion error rather than being able to store the value accurately in `long`. Do not rely on narrowing casts such as:

```java
long id = bigInteger.longValue(); // May lose high-order bits if it exceeds the long range
```

Check beforehand:

```java
if (bigInteger.compareTo(BigInteger.valueOf(Long.MIN_VALUE)) < 0
        || bigInteger.compareTo(BigInteger.valueOf(Long.MAX_VALUE)) > 0) {
    throw new IllegalArgumentException("ID is outside the long range");
}

long id = bigInteger.longValueExact();
```

`longValueExact()` throws `ArithmeticException` if the value cannot be represented accurately as a `long`.

### 7.2. Using Bean Validation for business ranges

For DTOs, constraints can be declared using Bean Validation:

```java
public class TransferRequest {
    @NotNull
    @Min(1)
    @Max(1000000)
    private BigInteger quantity;

    @NotNull
    @DecimalMin("0.01")
    @DecimalMax("999999999999.99")
    @Digits(integer = 12, fraction = 2)
    private BigDecimal amount;

    // Getter/setter
}
```

Meaning:

- `@Min` and `@Max` define integer bounds.
- `@DecimalMin` and `@DecimalMax` define decimal bounds; boundary values are inclusive by default unless specified otherwise.
- `@Digits` restricts the number of integer and fractional digits.
- `@NotNull` rejects null values.

Validation does not run automatically just because a DTO has annotations. The application must invoke a validator or integrate Bean Validation via a framework (for example `@Valid` in Spring MVC). Deserialization and validation are two distinct steps.

### 7.3. Validating in code when not using Bean Validation

For domain objects or services, you can validate directly:

```java
public static BigDecimal requirePositiveAmount(BigDecimal amount) {
    if (amount == null || amount.signum() <= 0) {
        throw new IllegalArgumentException("amount must be greater than 0");
    }

    if (amount.scale() > 2) {
        throw new IllegalArgumentException("amount may have at most 2 decimal places");
    }

    return amount;
}
```

`signum()` returns -1, 0, or 1. This approach avoids converting through `double` just to check positivity.

If you need to check a decimal range, use `compareTo()`:

```java
BigDecimal min = new BigDecimal("0.01");
BigDecimal max = new BigDecimal("999999.99");

if (amount.compareTo(min) < 0 || amount.compareTo(max) > 0) {
    throw new IllegalArgumentException("amount is outside the allowed range");
}
```

## 8. Controlling coercion when reading numbers

Jackson has coercion rules to convert one token form to a target Java type. Some cases may be accepted under the default configuration, such as numeric strings into numeric fields or decimal numbers into integer types.

### 8.1. Avoiding silent truncation of fractional parts

In Jackson 2.x, `DeserializationFeature.ACCEPT_FLOAT_AS_INT` is enabled by default. This allows certain floating-point values to be converted into integer types by truncating the fractional part according to conversion rules.

For example, if a DTO has:

```java
public class CounterRequest {
    private long count;

    public void setCount(long count) {
        this.count = count;
    }
}
```

The input `{"count": 12.9}` can be converted to 12 when this feature is enabled. If the domain requires an integer token, disable the feature:

```java
ObjectMapper mapper = JsonMapper.builder()
        .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
        .build();
```

Then, floating-point tokens for integer types will be rejected instead of having their fractional parts truncated.

### 8.2. Controlling numeric strings

Some APIs may receive both:

```json
{"quantity": 10}
```

and:

```json
{"quantity": "10"}
```

Jackson has coercion mechanisms to convert strings into numeric types. If the contract requires accepting only JSON number tokens, configure coercion appropriately for your Jackson version or use a custom deserializer that checks the token type.

Do not assume that declaring a field as `long` automatically guarantees the input contains only integer tokens. The target Java type and the JSON token type are two separate aspects.

### 8.3. Range overflow is not business validation

If a JSON integer is too large for `int` or `long`, Jackson usually raises an input coercion/mapping error. This is a representation capability check. Conversely, a value like `999999` may deserialize successfully into `int` yet violate a business limit, such as a maximum quantity of 100.

Therefore, you must handle both type conversion errors and post-deserialization validation.

## 9. Writing BigInteger and BigDecimal to JSON

Jackson can serialize `BigInteger` and `BigDecimal` as JSON numbers:

```java
Map<String, Object> payload = new LinkedHashMap<>();
payload.put("id", new BigInteger("9007199254740993"));
payload.put("amount", new BigDecimal("1234567890.123456789"));

String json = mapper.writeValueAsString(payload);
```

Numeric values are written without converting to `double`. However, when the payload is consumed by JavaScript or another system with different precision limits, you should still consider string representation for IDs or large values.

### 9.1. Writing BigDecimal in plain notation

`BigDecimal` can have a scientific notation representation. If the contract requires standard decimal form, you can configure the generator feature `WRITE_BIGDECIMAL_AS_PLAIN` in supported Jackson 2.x versions:

```java
JsonFactory factory = JsonFactory.builder()
        .enable(JsonGenerator.Feature.WRITE_BIGDECIMAL_AS_PLAIN)
        .build();

ObjectMapper mapper = JsonMapper.builder(factory).build();
```

For example, a value can be written as `0.0000001` instead of `1E-7`. This changes the textual representation, not the arithmetic value.

Do not enable this feature mechanically if consumers accept exponent notation and payloads may contain numbers with extremely large scale. Choose according to the schema and integration requirements.

### 9.2. When should IDs be serialized as strings?

If an ID is larger than JavaScript's safe integer limit, a stable approach for public APIs is to use a DTO with a string field:

```java
public class AccountResponse {
    private String accountId;

    public AccountResponse(BigInteger accountId) {
        this.accountId = accountId.toString();
    }

    public String getAccountId() {
        return accountId;
    }
}
```

JSON:

```json
{
  "accountId": "9007199254740993"
}
```

This makes it clear that the ID is an identifier, not a quantity for the client to perform arithmetic on. If the consumer is a Java system or a system supporting arbitrary-precision integers, you can keep a JSON number and declare the contract accordingly.

## 10. Limiting numeric token length and untrusted data

`BigInteger` and `BigDecimal` can represent very large values, but that does not mean an application should accept arbitrarily long numeric tokens. Untrusted payloads could send millions of digits, consuming CPU and memory.

Starting from Jackson Core 2.15, you can configure `StreamReadConstraints` to limit numeric token length:

```java
StreamReadConstraints constraints = StreamReadConstraints.builder()
        .maxNumberLength(1000)
        .build();

JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(constraints)
        .build();

ObjectMapper mapper = JsonMapper.builder(factory).build();
```

This limit protects the parser against overly long numeric tokens. It does not replace business range validation: a 100-digit number can still be within the parser limit while invalid for the domain. Conversely, a business-valid value might require a token longer than the configured limit depending on settings.

Choose the limit based on the schema, the largest valid number size, and the system's resource requirements.

## 11. Combined example: API receiving large integers and monetary amounts

A DTO can declare types matching the true nature of the data:

```java
public class PaymentRequest {
    private BigInteger transactionId;
    private BigDecimal amount;
    private int installmentCount;

    public BigInteger getTransactionId() {
        return transactionId;
    }

    public void setTransactionId(BigInteger transactionId) {
        this.transactionId = transactionId;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public void setAmount(BigDecimal amount) {
        this.amount = amount;
    }

    public int getInstallmentCount() {
        return installmentCount;
    }

    public void setInstallmentCount(int installmentCount) {
        this.installmentCount = installmentCount;
    }
}
```

JSON:

```json
{
  "transactionId": 123456789012345678901234567890,
  "amount": 123456789012345.67,
  "installmentCount": 12
}
```

Deserialize:

```java
PaymentRequest request = mapper.readValue(json, PaymentRequest.class);
```

In this design:

- `transactionId` uses `BigInteger` so it is not limited to 64 bits.
- `amount` uses `BigDecimal` to preserve exact decimal values.
- `installmentCount` uses `int` because the domain can clearly bound the number of installments; validation is needed to enforce the business range.

Validation example:

```java
if (request.getTransactionId() == null
        || request.getTransactionId().signum() <= 0) {
    throw new IllegalArgumentException("transactionId must be a positive integer");
}

if (request.getAmount() == null
        || request.getAmount().compareTo(BigDecimal.ZERO) <= 0) {
    throw new IllegalArgumentException("amount must be greater than 0");
}

if (request.getInstallmentCount() < 1
        || request.getInstallmentCount() > 60) {
    throw new IllegalArgumentException("installmentCount must be within 1..60");
}
```

The example illustrates domain validation at the service layer. In a real application, these conditions can be moved to Bean Validation or a domain constructor for reuse and standardized API error responses.

## 12. Testing number preservation and value ranges

Tests should verify not only that deserialization succeeds, but also that values are preserved intact:

```java
@Test
void shouldPreserveLargeIntegerAndDecimal() throws Exception {
    ObjectMapper mapper = new ObjectMapper();

    PaymentRequest request = mapper.readValue(
            """
            {
              "transactionId": 9007199254740993,
              "amount": 12345678901234567890.123456789,
              "installmentCount": 12
            }
            """,
            PaymentRequest.class
    );

    assertEquals(
            new BigInteger("9007199254740993"),
            request.getTransactionId()
    );

    assertEquals(
            new BigDecimal("12345678901234567890.123456789"),
            request.getAmount()
    );
}
```

You can test round-trip behavior:

```java
String json = mapper.writeValueAsString(request);
PaymentRequest restored = mapper.readValue(json, PaymentRequest.class);

assertEquals(request.getTransactionId(), restored.getTransactionId());
assertEquals(0, request.getAmount().compareTo(restored.getAmount()));
```

Use `compareTo()` if scale is not part of the requirement; use `equals()` if you need to verify scale as well.

Boundary test cases should be added:

- Values equal to `Long.MAX_VALUE` and `Long.MIN_VALUE`.
- Values larger than the `long` range yet valid for `BigInteger`.
- Values larger than (2^{53}-1) passing through a JavaScript client.
- Decimal numbers with many significant digits.
- Negative numbers, zero, and values equal to min/max bounds.
- Values immediately below and immediately above the bounds.
- Decimal numbers sent to an integer field when `ACCEPT_FLOAT_AS_INT` is disabled.
- Overly long numeric tokens exceeding `StreamReadConstraints`.

## 13. Type selection and validation workflow

When designing a numeric property in a DTO, you can follow this sequence:

1. **Identify the meaning of the data.** IDs, counts, monetary amounts, rates, and measurements have different requirements.
2. **Determine the valid range.** Find minimum/maximum values, number of decimal places, and growth potential.
3. **Choose the Java type.** Use an appropriately sized integer type, `BigInteger` for large integers, and `BigDecimal` for exact decimals.
4. **Pass the full target type.** For generic collections/maps, use `TypeReference` or `JavaType`.
5. **Configure untyped numbers when needed.** Use `USE_BIG_INTEGER_FOR_INTS` and `USE_BIG_DECIMAL_FOR_FLOATS` if reading into `Object`/dynamic maps.
6. **Control coercion.** Disable `ACCEPT_FLOAT_AS_INT` if truncating fractional parts into integer fields is not allowed.
7. **Validate business ranges.** Use Bean Validation or domain validation after binding.
8. **Consider the consumer.** If passing through JavaScript, consider sending large IDs as strings.
9. **Limit input size.** Configure `StreamReadConstraints` for untrusted payloads.
10. **Test boundaries and round-trips.** Verify that values are preserved across deserialization, serialization, and related systems.

## 14. Conclusion

Preserving large integers starts with not passing values through a type with a smaller range or lower precision than required. Use `BigInteger` for integers exceeding the `long` range, use `BigDecimal` for decimals requiring precision, and configure untyped features when data is read into `Object` or dynamic maps. For generic collections, you must provide full element types so Jackson does not convert them into unintended maps or default numeric types.

After preserving the value, the application still needs to validate business ranges, control coercion, and account for the precision of consumers such as JavaScript. Combining appropriate data types, validation, and boundary value testing ensures JSON keeps numbers accurate from input to output.

## References

- [RFC 8259 — JSON Number and Interoperability](https://www.rfc-editor.org/rfc/rfc8259)
- [Jackson Databind — DeserializationFeature API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/DeserializationFeature.html)
- [Jackson Core — StreamReadConstraints API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/StreamReadConstraints.html)
- [Jackson Core — JsonGenerator Feature API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/JsonGenerator.Feature.html)
- [Java BigInteger API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigInteger.html)
- [Java BigDecimal API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html)
