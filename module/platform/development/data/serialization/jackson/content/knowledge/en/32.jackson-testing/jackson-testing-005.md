# Testing Large Numbers, Decimals, and Boundary Values

## 1. Why Numeric Data Needs Dedicated Testing

JSON has a single `number` syntax. A value such as `42`, `3.14`, or `1.2e10` is written as a number in JSON. However, when Jackson maps these to Java, the target type may be `byte`, `short`, `int`, `long`, `BigInteger`, `float`, `double`, or `BigDecimal`. Each type has a different range and precision.

Numeric bugs often do not show up with small sample data:

- An integer valid for `int` exceeds `long` bounds (or vice versa across schemas).
- A decimal value gets rounded when passing through `double`.
- A JSON number with a fractional part is unintentionally coerced into `int`.
- A string-formatted number is coerced into a number even though the contract allows only numeric tokens.
- A value is mathematically valid yet exceeds business limits.
- Large numbers lose precision in JavaScript consumers or other systems.
- `BigDecimal` values have the same numeric value but different scales, causing `equals()` to return `false`.

Numeric testing must cover JSON syntax, Java types, value ranges, precision, and business rules. Do not test only one "normal" example.

## 2. Java Numeric Types and Value Ranges

Primitive and wrapper integer types have fixed ranges:

| Type | Minimum value | Maximum value |
|---|---:|---:|
| `byte` / `Byte` | -128 | 127 |
| `short` / `Short` | -32,768 | 32,767 |
| `int` / `Integer` | -2,147,483,648 | 2,147,483,647 |
| `long` / `Long` | -9,223,372,036,854,775,808 | 9,223,372,036,854,775,807 |

`BigInteger` has no fixed arithmetic range limit like `long`; practical limits come from memory, processing time, and parser constraints.

For decimals:

- `float` uses 32-bit binary floating-point representation.
- `double` uses 64-bit binary floating-point representation.
- `BigDecimal` represents decimals with precision and scale, suitable when exact decimal arithmetic is required by the contract.

Do not choose a type based solely on the size of JSON text. A 30-digit integer is still a syntactically valid JSON token, yet it cannot fit into `long`. Jackson can read it into `BigInteger` if the target type and parser limits allow.

## 3. Testing Exact Integer Boundaries

For `int`, test at least:

1. One less than the minimum.
2. Exactly equal to the minimum.
3. A value inside the range.
4. Exactly equal to the maximum.
5. One greater than the maximum.

Example:

~~~java
ObjectMapper mapper = new ObjectMapper();

assertEquals(
        Integer.MIN_VALUE,
        mapper.readValue("-2147483648", Integer.class)
);

assertEquals(
        Integer.MAX_VALUE,
        mapper.readValue("2147483647", Integer.class)
);

assertThrows(
        JsonProcessingException.class,
        () -> mapper.readValue("-2147483649", Integer.class)
);

assertThrows(
        JsonProcessingException.class,
        () -> mapper.readValue("2147483648", Integer.class)
);
~~~

This example checks the wrapper type `Integer`. When a JSON value exceeds the `int` range, Jackson should not silently wrap around to another number. Out-of-range numeric conversion must fail.

Do not use casts or `intValue()` to inspect untrusted data before validating the range. Java narrowing numeric conversions can truncate high-order bits or fractional parts without throwing an error.

## 4. Testing Long Boundaries and Very Large Integers

`Long` has a wider range than `int` yet is still finite:

~~~java
assertEquals(
        Long.MIN_VALUE,
        mapper.readValue("-9223372036854775808", Long.class)
);

assertEquals(
        Long.MAX_VALUE,
        mapper.readValue("9223372036854775807", Long.class)
);

assertThrows(
        JsonProcessingException.class,
        () -> mapper.readValue("9223372036854775808", Long.class)
);
~~~

If the contract permits integers larger than `long`, use `BigInteger`:

~~~java
BigInteger value = mapper.readValue(
        "1234567890123456789012345678901234567890",
        BigInteger.class
);

assertEquals(
        new BigInteger("1234567890123456789012345678901234567890"),
        value
);
~~~

When converting a `BigInteger` down to a primitive type, use exact methods to detect overflow:

~~~java
BigInteger value = new BigInteger("2147483648");

assertThrows(
        ArithmeticException.class,
        value::intValueExact
);
~~~

`intValue()` can truncate the high bits of an integer. `intValueExact()` throws `ArithmeticException` if the value cannot be represented exactly in an `int`.

## 5. Testing BigDecimal Instead of double for Exact Decimals

Decimals such as `0.1` have no exact finite binary representation in `float` or `double`. Therefore:

~~~java
double amount = 0.1 + 0.2;
System.out.println(amount); // typically prints 0.30000000000000004
~~~

For currency, taxes, rates, or calculations requiring exact decimal rules, use `BigDecimal`:

~~~java
BigDecimal amount = new BigDecimal("0.10");
BigDecimal tax = new BigDecimal("0.20");

BigDecimal total = amount.add(tax);
assertEquals(new BigDecimal("0.30"), total);
~~~

Constructing `BigDecimal` from a `String` preserves the exact decimal value described. Avoid using:

~~~java
new BigDecimal(0.1)
~~~

The `double` constructor converts the approximate binary value held in `double` into `BigDecimal`, so the result can contain unexpected digits.

`BigDecimal.valueOf(0.1)` uses the canonical decimal string representation from `Double.toString` and generally produces more predictable results than the `double` constructor. Still, when originating from JSON, the best way to preserve the original decimal is to let Jackson parse directly into `BigDecimal` rather than going through `double`.

## 6. Reading JSON Numbers Directly into BigDecimal

Declare the DTO:

~~~java
public class Invoice {
    private BigDecimal amount;
    private BigDecimal taxRate;

    public BigDecimal getAmount() {
        return amount;
    }

    public void setAmount(BigDecimal amount) {
        this.amount = amount;
    }

    public BigDecimal getTaxRate() {
        return taxRate;
    }

    public void setTaxRate(BigDecimal taxRate) {
        this.taxRate = taxRate;
    }
}
~~~

JSON:

~~~json
{
  "amount": 12345678901234567890.123400,
  "taxRate": 0.075
}
~~~

Deserialize:

~~~java
Invoice invoice = mapper.readValue(json, Invoice.class);

assertEquals(
        new BigDecimal("12345678901234567890.123400"),
        invoice.getAmount()
);

assertEquals(new BigDecimal("0.075"), invoice.getTaxRate());
~~~

When the target property is `BigDecimal`, Jackson can obtain the decimal value from the parser without converting through `double`. This preserves the precision and scale of the decimal token as represented by the parser.

Do not declare the field as `double` and convert to `BigDecimal` afterward if the contract requires exact decimals. Rounding error may have already occurred before the `BigDecimal` is created.

## 7. Distinguishing Precision and Scale of BigDecimal

`BigDecimal` has two key properties:

- **Precision:** total number of significant digits.
- **Scale:** number of digits to the right of the decimal point.

Example:

~~~java
BigDecimal value = new BigDecimal("123.4500");

assertEquals(7, value.precision());
assertEquals(4, value.scale());
~~~

These two values are numerically equal:

~~~java
BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

assertEquals(0, a.compareTo(b));
assertNotEquals(a, b);
~~~

`compareTo()` compares numeric values and ignores scale differences. `equals()` requires both value and scale to match.

When testing decimals, decide what needs verification:

- If scale is part of the contract, use `equals`/`assertEquals` with a `BigDecimal` of the expected scale.
- If only numeric value matters, use `compareTo()` or a comparator-based assertion.
- If the API requires exactly two decimal places, check `scale()` or validate scale explicitly.

Do not write `assertEquals(new BigDecimal("1.0"), new BigDecimal("1.00"))` and conclude Jackson has a bug. Those two objects differ in scale according to `BigDecimal` semantics.

## 8. Testing Decimals with Exponents

JSON numbers can use exponent notation:

~~~json
{
  "small": 1.25e-7,
  "large": 6.02E23
}
~~~

`BigDecimal` supports both decimal and exponent forms:

~~~java
BigDecimal small = mapper.readValue("1.25e-7", BigDecimal.class);
BigDecimal large = mapper.readValue("6.02E23", BigDecimal.class);

assertEquals(new BigDecimal("1.25e-7"), small);
assertEquals(new BigDecimal("6.02E23"), large);
~~~

When comparing numeric values, use `compareTo()`, as representations can differ in scale or exponent. When a specific display format must be preserved, define explicit serialization rules; JSON numbers do not require consumers to preserve the original lexical notation.

A numeric round-trip does not imply a byte-for-byte round-trip. For instance, `1000`, `1e3`, and `1000.0` can represent the same numeric value with different spellings.

## 9. Division and Rounding Rules

`BigDecimal` addition, subtraction, and multiplication preserve exact decimal results within operation precision limits. Division can produce repeating decimals:

~~~java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

one.divide(three); // ArithmeticException without a rounding rule
~~~

Choose `scale` and `RoundingMode` according to the business contract:

~~~java
BigDecimal result = one.divide(
        three,
        2,
        RoundingMode.HALF_UP
);

assertEquals(new BigDecimal("0.33"), result);
~~~

Common modes:

| `RoundingMode` | General meaning |
|---|---|
| `UP` | Round away from zero |
| `DOWN` | Truncate toward zero |
| `CEILING` | Round toward positive infinity |
| `FLOOR` | Round toward negative infinity |
| `HALF_UP` | Nearest neighbor, ties away from zero |
| `HALF_DOWN` | Nearest neighbor, ties toward zero |
| `HALF_EVEN` | Nearest neighbor, ties toward the even digit |
| `UNNECESSARY` | Throw an error if rounding is required |

Do not pick `HALF_UP` or `HALF_EVEN` out of habit. The rule must align with the contract, accounting standards, and applicable business regulations.

## 10. Validating Scale and Precision Against Business Rules

A `BigDecimal` can hold an exact value and still violate business constraints. For example, a tax rate might allow at most 4 fractional digits, or an amount might allow only a specific precision.

Example validator:

~~~java
static void validateAmount(BigDecimal amount) {
    if (amount == null) {
        throw new IllegalArgumentException("amount is required");
    }

    if (amount.signum() < 0) {
        throw new IllegalArgumentException("amount must not be negative");
    }

    if (amount.precision() > 18) {
        throw new IllegalArgumentException("amount precision is too large");
    }

    if (amount.scale() > 2) {
        throw new IllegalArgumentException(
                "amount supports at most two fractional digits"
        );
    }
}
~~~

This is merely a policy example for one specific amount type. Do not apply `scale = 2` to all currencies; some currencies have zero fractional digits, while others have three. Scale must depend on the currency and domain contract.

If you want to accept extra digits and reject rather than round, use `setScale` with `RoundingMode.UNNECESSARY`:

~~~java
BigDecimal normalized = amount.setScale(
        2,
        RoundingMode.UNNECESSARY
);
~~~

If rounding is required by policy:

~~~java
BigDecimal rounded = amount.setScale(
        2,
        RoundingMode.HALF_EVEN
);
~~~

Test both cases: values that normalize without rounding and values that force rounding.

## 11. Testing ACCEPT_FLOAT_AS_INT

Jackson has the `ACCEPT_FLOAT_AS_INT` feature. In standard configurations, this feature is enabled by default and can allow JSON floating-point values to be coerced into integer types by dropping the fractional part.

Example:

~~~java
ObjectMapper defaultMapper = new ObjectMapper();
Integer value = defaultMapper.readValue("12.9", Integer.class);
~~~

If the contract requires strictly JSON integer tokens, disable this coercion:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
        .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
        .build();

assertThrows(
        JsonProcessingException.class,
        () -> strictMapper.readValue("12.9", Integer.class)
);
~~~

Test further:

- `12` must be accepted.
- `12.0` must be rejected if the contract requires an integer token.
- `12.9` must be rejected.
- String `"12"` must be handled per the string coercion policy.
- `null` must be handled per the separate null policy.

Do not rely on a decimal with a `.0` fractional part being treated as an integer token. In JSON, `12` and `12.0` represent the same mathematical value but are different token kinds.

## 12. Controlling String-to-Number Coercion

Jackson can convert numeric strings into numeric types depending on mapper features, coercion configuration, and target type. If the contract requires JSON numbers, do not accept by default:

~~~json
{"quantity": "12"}
~~~

in place of:

~~~json
{"quantity": 12}
~~~

Since Jackson Databind 2.12, you can configure coercion per logical type:

~~~java
ObjectMapper mapper = JsonMapper.builder().build();

mapper.coercionConfigFor(LogicalType.Integer)
        .setCoercion(
                CoercionInputShape.String,
                CoercionAction.Fail
        );

mapper.coercionConfigFor(LogicalType.Float)
        .setCoercion(
                CoercionInputShape.String,
                CoercionAction.Fail
        );
~~~

With this configuration, string input is rejected for logical integer/float types per the coercion policy. Check your actual property types and project Jackson version, because coercions can be overridden at the property level or by custom deserializers.

If the API deliberately permits numeric strings, define formatting, locale, decimal separator, and whitespace rules. Do not rely on implicit coercion uniformly across every endpoint.

## 13. Untyped Numbers in Object and Map

When reading JSON into a specific type:

~~~java
BigDecimal amount = mapper.readValue("123.45", BigDecimal.class);
~~~

the target type already requests `BigDecimal`. However, when reading into `Object` or `Map<String, Object>`, Jackson must choose a Java type for numbers without target type metadata.

Under default configuration, untyped integers are typically chosen among `Integer`, `Long`, and `BigInteger` depending on magnitude; floating-point numbers typically map to `Double`.

You can instruct Jackson to use `BigInteger` and `BigDecimal` for untyped numbers:

~~~java
ObjectMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.USE_BIG_INTEGER_FOR_INTS)
        .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS)
        .build();

Map<String, Object> values = mapper.readValue(
        """
        {
          "largeInteger": 123456789012345678901234567890,
          "decimal": 0.1234567890123456789012345
        }
        """,
        new TypeReference<Map<String, Object>>() {}
);

assertInstanceOf(BigInteger.class, values.get("largeInteger"));
assertInstanceOf(BigDecimal.class, values.get("decimal"));
~~~

`USE_BIG_INTEGER_FOR_INTS` and `USE_BIG_DECIMAL_FOR_FLOATS` are especially important for untyped data. They do not replace declaring explicit target types in DTOs.

When the schema is known, prefer explicit `BigInteger`/`BigDecimal` fields over `Map<String, Object>`, because explicit types make validation and testing much simpler.

## 14. Checking Token Types with JsonParser

When strict token-level policy is needed, inspect `JsonToken` before reading the value:

~~~java
JsonToken token = parser.currentToken();

if (token == JsonToken.VALUE_NUMBER_INT) {
    BigInteger value = parser.getBigIntegerValue();
} else if (token == JsonToken.VALUE_NUMBER_FLOAT) {
    BigDecimal value = parser.getDecimalValue();
} else {
    throw JsonMappingException.from(
            parser,
            "Expected a JSON number token"
    );
}
~~~

This distinguishes:

- Integer tokens such as `12`.
- Floating-point tokens such as `12.0` or `1.2e1`.
- String tokens such as `"12"`.

If a field requires an integer, accept only `VALUE_NUMBER_INT`. If a field requires a decimal, you may accept both integer and floating-point tokens and read both into `BigDecimal`.

Do not use `getValueAsInt()` as a strict validator. Convenience conversion methods can return fallback values or perform coercion; check the token and range first.

## 15. Testing JsonNode with Large Numbers

`JsonNode` provides methods to inspect numeric types:

- `isIntegralNumber()`: the node is an integral number.
- `isFloatingPointNumber()`: the node is a floating-point number.
- `bigIntegerValue()`: retrieves the `BigInteger` value of the numeric node.
- `decimalValue()`: retrieves the `BigDecimal` value of the numeric node.
- `canConvertToInt()` and `canConvertToLong()`: check whether the value fits in `int`/`long` ranges according to node rules.

Example:

~~~java
JsonNode node = mapper.readTree(
        """
        {
          "count": 2147483648,
          "ratio": 0.1234567890123456789
        }
        """
);

JsonNode countNode = node.path("count");
assertTrue(countNode.isIntegralNumber());
assertFalse(countNode.canConvertToInt());
assertTrue(countNode.canConvertToLong());

JsonNode ratioNode = node.path("ratio");
assertTrue(ratioNode.isNumber());
~~~

For floating-point nodes, do not rely solely on `canConvertToInt()` to decide whether business rules allow converting to `int`. Explicitly check token kind, fractional part, range, and rounding policy.

If exact decimals must be retained in the Tree Model, enable `USE_BIG_DECIMAL_FOR_FLOATS` when reading untyped numeric nodes and test exact behavior with your Jackson version. For DTOs with `BigDecimal` fields, reading directly into `BigDecimal` is usually clearer.

## 16. Checking Overflow in Custom Deserializers

A custom deserializer can read `BigInteger` first and then validate the `int` range:

~~~java
public class StrictIntDeserializer extends StdDeserializer<Integer> {
    public StrictIntDeserializer() {
        super(Integer.class);
    }

    @Override
    public Integer deserialize(
            JsonParser parser,
            DeserializationContext context
    ) throws IOException {
        if (parser.currentToken() != JsonToken.VALUE_NUMBER_INT) {
            throw JsonMappingException.from(
                    parser,
                    "Expected an integer JSON token"
            );
        }

        BigInteger value = parser.getBigIntegerValue();
        if (value.compareTo(BigInteger.valueOf(Integer.MIN_VALUE)) < 0
                || value.compareTo(BigInteger.valueOf(Integer.MAX_VALUE)) > 0) {
            throw JsonMappingException.from(
                    parser,
                    "Integer value is outside the 32-bit range"
            );
        }

        return value.intValue();
    }
}
~~~

Reading `BigInteger` first makes range logic clear and avoids lossy conversions. For `int`-typed fields, Jackson already performs range checks; a custom deserializer is useful when the contract also requires strict token types or custom error messages.

Do not catch `ArithmeticException` and return `0`. A fallback value like `0` can be valid business data and hide overflows.

## 17. Testing Digit Length Limits in the Parser

`BigInteger` and `BigDecimal` support arbitrary precision up to input size, but they are not free of resource limits. A number token with millions of digits can consume heavy CPU and memory.

Jackson Core provides `StreamReadConstraints` in supported versions:

~~~java
JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(
                StreamReadConstraints.builder()
                        .maxNumberLength(1_000)
                        .build()
        )
        .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

A limit of 1,000 characters is only an example. Choose based on the maximum precision permitted by the schema. If the business requires larger numbers, raise the limit intentionally rather than disabling limits.

Test:

- Tokens shorter than the limit.
- Tokens equal to the limit.
- Tokens exceeding the limit.
- Very long exponent tokens.
- Tokens with many leading or trailing digits permitted by JSON syntax.

Parser constraints are a resource-protection layer; domain validation still needs to check precision, scale, and range.

## 18. Testing Negative Numbers, Zero, and Signs

Boundary cases are not limited to `MIN_VALUE` and `MAX_VALUE`:

- Smallest negative number allowed by business rules.
- Negative value one unit outside the boundary.
- Zero (`0`).
- `-0` in JSON numbers.
- Very small negative decimals.
- Zero decimals with scale such as `0.00`.
- Numbers with negative exponents.

The JSON number grammar allows a leading minus sign, without a separate token type for negative numbers. When parsed numerically, `-0` may normalize depending on the target type; do not rely on negative zero to represent a distinct business state.

If you need to distinguish "unset" from `0`, use `null`/missing or an explicit presence state. Do not use `-0` or a sentinel number if that sentinel can occur validly.

## 19. Safe Integers When Exchanging Data with JavaScript

Java `long` can hold integers larger than the exact integer range of JavaScript `Number`. JavaScript `Number` uses IEEE-754 `double`, which represents all integers exactly only within:

~~~text
-(2^53 - 1) to +(2^53 - 1)
~~~

That is ±9,007,199,254,740,991.

If an API emits a `long` outside the safe integer range, JavaScript clients can round it when parsing JSON via `JSON.parse`. Jackson on the Java side preserves the exact value, but that does not guarantee the client will.

Options include:

- Representing large IDs as JSON strings.
- Using a BigInt-aware protocol or parser library supporting large integers.
- Using decimal strings for values that must remain exact on the client.
- Using integer minor units only when values remain inside the safe range and currency rules are defined.

Do not convert every number to a string arbitrarily; changing types changes the contract. Choose representation based on consumers and test against the actual client runtime.

## 20. Currency: Precision, Scale, and Currency Codes

Monetary data requires clear rules for:

- Currency code.
- Maximum precision.
- Scale per currency or business rule.
- Rounding mode.
- Allowed positive/negative ranges.
- Whether fractional values smaller than the currency unit are allowed.

A model:

~~~java
public record Money(
        String currency,
        BigDecimal amount
) {
}
~~~

JSON:

~~~json
{
  "currency": "USD",
  "amount": 1234.50
}
~~~

Do not use `double` for `amount` simply because JSON numbers can be read as `double`. `BigDecimal` preserves exact decimal calculations.

Do not assume every currency has scale 2. The currency and business rules dictate scale. If storing minor units as integers, you must know the currency exponent and range; some currencies have zero minor digits, while others have three.

## 21. Testing Serialization and Deserialization Round-Trip

Round-trip checks:

~~~text
Java numeric value
       |
       v
Jackson serialize
       |
       v
JSON number
       |
       v
Jackson deserialize
       |
       v
New Java numeric value
~~~

With `BigInteger`:

~~~java
BigInteger original =
        new BigInteger("987654321098765432109876543210");

String json = mapper.writeValueAsString(original);
BigInteger restored = mapper.readValue(json, BigInteger.class);

assertEquals(original, restored);
~~~

With `BigDecimal`:

~~~java
BigDecimal original = new BigDecimal("1234567890.12000");

String json = mapper.writeValueAsString(original);
BigDecimal restored = mapper.readValue(json, BigDecimal.class);

assertEquals(original, restored);
~~~

If the contract cares only about numeric value, check with `compareTo()`. If scale is part of the data, `assertEquals()` checks scale as well.

Round-tripping within Jackson alone does not prove cross-language consumers preserve the number. Run integration tests against actual clients, particularly when JavaScript, spreadsheets, or database numeric columns are involved.

## 22. Boundary Value Testing Matrix

A test suite can be organized as follows:

| Group | Values to test | Expected outcome |
|---|---|---|
| `Integer` | `MIN_VALUE - 1` | Reject overflow |
| `Integer` | `MIN_VALUE` | Accept |
| `Integer` | `0` | Accept |
| `Integer` | `MAX_VALUE` | Accept |
| `Integer` | `MAX_VALUE + 1` | Reject overflow |
| `Long` | `MIN_VALUE` and `MAX_VALUE` | Accept |
| `Long` | Outside `long` range | Reject or use `BigInteger` |
| `BigInteger` | Multi-digit integers | Preserve exact value |
| `BigDecimal` | Many fractional digits | Preserve precision/scale per contract |
| `BigDecimal` | `1.0` and `1.00` | Check `compareTo` and `equals` as intended |
| Decimal | `1e-10` and `1e20` | Parse exponent accurately |
| `Integer` target | JSON `12.9` | Reject if strict integer |
| `Integer` target | JSON `"12"` | Follow string coercion policy |
| Untyped numbers | Large integers and long decimals | Verify `USE_BIG_INTEGER`/`USE_BIG_DECIMAL` |
| Parser | Tokens exceeding `maxNumberLength` | Reject per constraint |
| Domain | Negative values, excess scale | Business validation rejects |
| Cross-language | Integers exceeding 2^53 - 1 | JavaScript consumer must not lose precision |

## 23. JUnit Parameterized Tests for Integer Boundaries

Use parameterized tests to avoid code duplication:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.*;

class IntegerBoundaryTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @ParameterizedTest
    @CsvSource({
            "-2147483648, true",
            "-1, true",
            "0, true",
            "1, true",
            "2147483647, true",
            "-2147483649, false",
            "2147483648, false"
    })
    void checksIntegerRange(String json, boolean valid) {
        if (valid) {
            assertDoesNotThrow(
                    () -> mapper.readValue(json, Integer.class)
            );
        } else {
            assertThrows(
                    JsonProcessingException.class,
                    () -> mapper.readValue(json, Integer.class)
            );
        }
    }
}
~~~

In your project, add tests for `byte`, `short`, `long`, and custom domain types. Keep boundary values as string literals so the test code itself does not accidentally round numbers before sending them to Jackson.

## 24. Property-Based Testing for Large Numbers and Decimals

Beyond fixed boundaries, property-based testing can generate diverse random numbers:

- `BigInteger` values of varying lengths.
- `BigDecimal` values with varying precision and scale.
- Negative, positive, and zero values.
- Positive and negative exponents.
- Values near `MIN`/`MAX`.

An important property:

~~~text
deserialize(serialize(value)) == value
~~~

For `BigDecimal`, decide whether equality means `equals` or `compareTo` depending on whether scale is part of the contract.

You can use jqwik or QuickTheories if the project already includes the dependency. Avoid adding a framework solely to test a few fixed boundaries; JUnit parameterized tests are sufficient for many projects.

For untrusted inputs, add fuzz tests for long number tokens, huge exponents, and non-numeric strings. The outcome must be either the exact value or a controlled error, never a hang or unbounded resource consumption.

## 25. Testing Custom Deserializers and Conversion Errors

If you have a custom deserializer, test separately:

- In-range integer tokens.
- Out-of-range integer tokens.
- Floating-point tokens.
- String tokens.
- Boolean, object, and array tokens.
- Null tokens via `getNullValue()`.
- Long numbers exceeding parser constraints.

Do not only assert that an exception was thrown. Verify:

- Appropriate error type (mapping, coercion, validation, or constraint).
- Property path if the error occurs inside an object.
- No silent fallback value.
- No side effects before validation completes.
- Error messages do not leak sensitive data.

For large numbers, the parser may throw `StreamConstraintsException` when a token exceeds `maxNumberLength`. That is a resource-limit failure, distinct from `Integer` or `Long` overflow.

## 26. Numeric Testing Workflow for an API

When designing tests for numeric fields:

1. Choose the Java type based on required range and precision.
2. Document which JSON tokens are allowed: integer, decimal, string, or multiple shapes.
3. Define domain range, precision, and scale.
4. Configure Jackson coercion to reject or intentionally permit conversions.
5. Test `null`/missing separately from numeric zero.
6. Test `MIN`/`MAX` and values one unit outside the boundary.
7. Test decimals with many digits, trailing zeros, and exponents.
8. Test serialization/deserialization round-trip.
9. Test parser limits with overly long tokens.
10. Test cross-language consumers if payloads cross platform boundaries.
11. Verify errors never silently turn into zero, `null`, or default values.

## 27. Common Mistakes

### Using `double` for Money

`double` is binary floating-point and cannot represent every decimal exactly. Use `BigDecimal` when exact decimals are required.

### Constructing `BigDecimal` from `double`

`new BigDecimal(0.1)` captures the binary approximation of `double`. Use `String` or parse directly from JSON into `BigDecimal`.

### Testing Only Small Numbers

Overflow bugs appear near boundaries. Test both boundary values and values immediately outside the boundary.

### Using `intValue()` or `longValue()` to Cast

These methods can truncate high bits. Use `intValueExact()`/`longValueExact()` or compare ranges beforehand.

### Not Distinguishing `12` and `12.0`

They are two different token forms. If a field requires an integer token, disable `ACCEPT_FLOAT_AS_INT` and test it.

### Allowing Unintended String Coercion

A string `"123"` may be coerced into a number depending on configuration. Set an explicit coercion policy.

### Using `Double` for Untyped Maps

Long decimal numbers can lose precision. Consider `USE_BIG_DECIMAL_FOR_FLOATS` and `USE_BIG_INTEGER_FOR_INTS`.

### Comparing `BigDecimal` with `equals` When Scale Does Not Matter

`1.0` and `1.00` are not `equals`. Use `compareTo` if comparing only numeric values.

### Forgetting Number Token Length Limits

`BigInteger`/`BigDecimal` have no fixed arithmetic bounds, yet the parser still needs length limits to protect resources.

### Testing Only Java-to-Java

JavaScript consumers can lose precision on integers beyond the safe range. Test against real client runtimes.

## 28. Conclusion

Numeric testing in Jackson must cover value ranges, token types, precision, scale, coercion, and parser limits. Use `Integer`/`Long` when ranges are bounded, `BigInteger` for large integers, and `BigDecimal` when decimal precision is required. Test `MIN`/`MAX` along with immediately out-of-bounds values; never narrow with `intValue`/`longValue` without checking ranges first. For `BigDecimal`, distinguish `equals()` from `compareTo()`, and specify scale and `RoundingMode` per business rules. Disable `ACCEPT_FLOAT_AS_INT` or configure coercion when strict numeric tokens are needed; use `USE_BIG_INTEGER_FOR_INTS` and `USE_BIG_DECIMAL_FOR_FLOATS` for untyped data when precision must be preserved. Finally, configure `maxNumberLength`, test round-trips, and verify multi-language consumers so numbers never overflow, round, or change silently.
