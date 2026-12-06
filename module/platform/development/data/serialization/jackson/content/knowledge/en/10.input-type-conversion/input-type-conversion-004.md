# Evaluating Float-to-Integer Conversion

JSON has a single number type, but Jackson must map that value into a specific Java type requested by the application. When JSON contains a number with a fractional part while the Java property is int, long, or another integral type, Jackson must decide whether to allow the conversion and, if allowed, how to handle the fractional part.

Jackson Databind has the ACCEPT_FLOAT_AS_INT feature to control converting JSON floating-point numbers into Java integral types. In Jackson 2.x default configuration, this feature is enabled: fractional values are converted by truncating the decimal portion, not rounding. For example, 12.9 becomes 12 and -12.9 becomes -12.

This behavior is convenient for some data, but it can cause data loss. If a contract requires integer quantities, retry counts, or sequence numbers to be true whole numbers, the application should reject inputs with floating-point tokens rather than silently truncating the fractional part.

## 1. JSON Numbers and Java Numeric Types

JSON defines a single generic number form. The same JSON number type can be written in multiple ways:

~~~json
12
~~~

~~~json
12.0
~~~

~~~json
12.75
~~~

~~~json
1.2e1
~~~

All of these values are valid JSON numbers. However, the parser can classify tokens according to integer or floating-point notation:

- 12 is an integer token.
- 12.0 has a decimal point, so it is a floating-point token.
- 12.75 is a floating-point token with a non-zero fractional part.
- 1.2e1 uses exponent notation, so it is a floating-point token even though its mathematical value is 12.

The target Java type determines how Jackson converts it:

| Target Java type | Meaning |
|---|---|
| int, Integer | 32-bit integer. |
| long, Long | 64-bit integer. |
| short, Short | 16-bit integer. |
| byte, Byte | 8-bit integer. |
| BigInteger | Arbitrary-precision integer. |
| float, Float | Single-precision floating-point number. |
| double, Double | Double-precision floating-point number. |
| BigDecimal | Arbitrary-precision decimal number, suitable for calculations requiring decimal control. |

JSON does not declare whether a field means int or BigDecimal. The API contract and the application's Java type determine the interpretation.

## 2. Jackson's Default Behavior When Reading Floats into Integers

The DeserializationFeature.ACCEPT_FLOAT_AS_INT feature controls whether Jackson allows converting floating-point JSON tokens into Java integral types.

In Jackson Databind 2.x, this feature is enabled by default. When enabled, Jackson discards the fractional part by truncating toward zero, rather than rounding to the nearest integer.

For example:

~~~java
ObjectMapper mapper = new ObjectMapper();

Integer a = mapper.readValue("12.9", Integer.class);   // 12
Integer b = mapper.readValue("12.1", Integer.class);   // 12
Integer c = mapper.readValue("-12.9", Integer.class);  // -12
Integer d = mapper.readValue("-12.1", Integer.class);  // -12
Integer e = mapper.readValue("12.0", Integer.class);   // 12
~~~

For negative numbers, truncation toward zero differs from rounding down toward negative infinity:

- -12.9 is truncated to -12.
- floor(-12.9) would be -13.
- round(-12.9) under standard rounding rules may also produce a different result depending on tie-breaking rules.

Do not interpret this behavior as "rounding". Jackson is dropping the fractional part when coercing to an integer.

Some examples by target type:

| JSON number | Target type | Result when coercion is allowed |
|---|---|---|
| 7 | Integer | 7 |
| 7.0 | Integer | 7 |
| 7.8 | Integer | 7 |
| -7.8 | Integer | -7 |
| 7.8 | Long | 7 |
| 7.8 | BigInteger | 7 |

These examples illustrate the conversion when values are within the target type's range. They do not imply that every floating-point value can be safely converted to every integral type.

## 3. Why Truncating the Fractional Part Can Be Dangerous

A conversion may be technically valid while violating business semantics.

### Quantities

If JSON sends:

~~~json
{
  "quantity": 2.7
}
~~~

and the DTO declares:

~~~java
public record OrderItemRequest(int quantity) {}
~~~

Jackson can construct the object with quantity equal to 2 when ACCEPT_FLOAT_AS_INT is enabled. If the application only checks that quantity is greater than 0, the request can pass validation even though the client sent a non-integer quantity.

### Money and rates

If an amount field receives 1250.99 while the DTO uses long, the fractional part may be discarded. This is typically a serious mistake because the monetary value changes before business logic executes.

For money, use BigDecimal and explicitly define currency, scale, and rounding rules. Do not convert to long merely to avoid decimals.

### Duration, percentages, and measurements

Some fields may appear integral, yet their semantics prohibit arbitrary truncation. For example, turning a 3.75% rate into 3% loses information. If the domain needs decimals, keep a decimal type in the data model.

### Indices and iteration counts

For page numbers, retry counts, or item counts, fractional parts should typically be rejected. Automatic truncation can allow malformed requests to be processed as valid requests.

Design principle: if the domain requires a whole number, validate that the input is a whole number. Do not use coercion as a substitute for validation.

## 4. Rejecting Floating-Point Numbers When the Target Java Type Is Integral

If the contract requires the JSON token to be an integer, disable ACCEPT_FLOAT_AS_INT:

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;

ObjectMapper strictMapper = JsonMapper.builder()
    .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
    .build();
~~~

Reading integers still succeeds:

~~~java
Integer quantity = strictMapper.readValue("12", Integer.class);
~~~

However, floating-point tokens will be rejected:

~~~java
strictMapper.readValue("12.5", Integer.class);
~~~

Jackson throws a mapping error because the input has a floating-point shape while the target type is integral and coercion is disabled.

Note carefully: 12.0 is still a floating-point token because the JSON contains a decimal point. Even though the mathematical value has no fractional part, strict mode may still reject it. Likewise, 1e3 uses exponent notation and is processed by the parser as a floating-point token.

If the contract requires integer syntax, this is the appropriate behavior. If the contract permits 12.0 while rejecting 12.5, an explicit mathematical value check is needed instead of relying solely on token shape.

## 5. Enabling Strict Mode for a Single ObjectReader

Not every data type in an application needs the same policy. You can create a dedicated strict reader for DTOs receiving integers:

~~~java
ObjectReader quantityReader = mapper
    .readerFor(Integer.class)
    .without(DeserializationFeature.ACCEPT_FLOAT_AS_INT);

Integer quantity = quantityReader.readValue("12");
~~~

With a DTO:

~~~java
public record InventoryRequest(int quantity, long warehouseId) {}

ObjectReader inventoryReader = mapper
    .readerFor(InventoryRequest.class)
    .without(DeserializationFeature.ACCEPT_FLOAT_AS_INT);

InventoryRequest request = inventoryReader.readValue(
    """
    {
      "quantity": 12,
      "warehouseId": 9001
    }
    """
);
~~~

If the input sends quantity as 12.5, deserialization fails. This reader applies its configuration only on the read paths where it is actually used.

In Spring MVC, request bodies are typically read by an HTTP message converter. Creating a separate ObjectReader in a service does not automatically change how the converter deserializes @RequestBody. If strict mode is needed for an endpoint, configure the corresponding mapper/converter or explicitly use the reader in the ingestion path.

## 6. Using CoercionConfig to Control by Logical Type

Starting in Jackson 2.12, coercion configuration enables controlling conversions by logical type and input shape. This is useful when adjusting a specific coercion without disabling an entire related feature.

Example of rejecting floating-point tokens when the target belongs to the integer type group:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.cfg.CoercionAction;
import com.fasterxml.jackson.databind.cfg.CoercionInputShape;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.databind.type.LogicalType;

ObjectMapper mapper = JsonMapper.builder().build();

mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.Float, CoercionAction.Fail);
~~~

The configuration above sets the Fail action for inputs with a Float shape when the target belongs to the Integer logical type. It applies to the integral type group rather than just a single property.

Common CoercionAction values include:

| Action | Meaning |
|---|---|
| Fail | Reject conversion and throw a mapping error. |
| TryConvert | Attempt conversion per the deserializer's capability. |
| AsNull | Convert input to null if the target type allows it. |
| AsEmpty | Use the deserializer's empty value. |

For numeric data, AsNull or AsEmpty can lose information about the original input. If properly formatted integers are required, Fail is usually the clearer and safer policy.

CoercionConfig is an advanced configuration API. Verify that the Jackson version in use supports this API and inspect the actual mapper after the framework applies customizers or modules. If you only need to reject float-to-integer across the whole mapper, ACCEPT_FLOAT_AS_INT is simpler.

## 7. If Rounding Is Desired, Define a Business Rule

Jackson does not round floating-point numbers when coercing to integers. If the business requires rounding, receive the data in a type capable of preserving the fractional part and then perform rounding explicitly.

Example using BigDecimal:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal input = new BigDecimal("12.75");

int rounded = input.setScale(0, RoundingMode.HALF_UP).intValueExact();
~~~

With HALF_UP, 12.75 becomes 13. If the business requires truncating the fractional part, RoundingMode.DOWN can be used:

~~~java
int truncated = input.setScale(0, RoundingMode.DOWN).intValueExact();
~~~

RoundingMode.DOWN truncates toward zero, so -12.75 becomes -12. RoundingMode.FLOOR produces -13 for -12.75. These two rules are not the same.

Do not convert a JSON number to double before rounding if the data must preserve decimal precision. BigDecimal constructed directly from a decimal string or deserialized directly by Jackson from a JSON number avoids introducing binary floating-point error.

Example DTO:

~~~java
public record PriceAdjustmentRequest(BigDecimal adjustment) {}
~~~

Deserializing:

~~~java
PriceAdjustmentRequest request =
    mapper.readValue(json, PriceAdjustmentRequest.class);

int wholeUnits = request.adjustment()
    .setScale(0, RoundingMode.HALF_UP)
    .intValueExact();
~~~

Rounding should live in the business layer or an intentional conversion layer, where the rule is named, tested, and documented. Do not let the JSON mapper's default behavior dictate monetary or measurement rules.

## 8. Checking Whether a Value Is Truly an Integer Without Rounding

Sometimes an API permits JSON numbers written like 12.0, yet only accepts them if the mathematical value is a whole number. In that case, deserialize into BigDecimal, check the fractional part, and convert exactly.

~~~java
BigDecimal value = mapper.readValue(json, BigDecimal.class);

if (value.stripTrailingZeros().scale() > 0) {
    throw new IllegalArgumentException("Value must be a whole number");
}

int quantity = value.intValueExact();
~~~

Explanation:

- stripTrailingZeros removes unnecessary trailing decimal zeros.
- A scale greater than 0 after normalization indicates a non-zero fractional part remains.
- intValueExact rejects if the value is not a whole number or exceeds the int range.

Results:

| Input | After stripTrailingZeros | Validation result |
|---|---|---|
| 12 | 12 | Valid |
| 12.0 | 12 | Valid |
| 12.000 | 12 | Valid |
| 12.5 | 12.5 | Invalid |
| -12.0 | -12 | Valid |
| 2147483648 | 2147483648 | Integer, but exceeds int range |

If long is needed, use longValueExact. For larger value ranges, BigInteger can be used after verifying there is no fractional part.

This approach distinguishes two rules:

- Strict token rule: accepts only JSON tokens shaped as integers.
- Mathematical integer rule: accepts both 12 and 12.0 because they represent the same whole-number value.

The contract should state clearly which rule applies.

## 9. Checking the Range of the Integer Type

Even when an input has no fractional part, it can still exceed the range of the Java type.

For example, int ranges from -2,147,483,648 to 2,147,483,647. Larger values cannot be stored accurately in int.

~~~java
BigInteger raw = mapper.readValue("3000000000", BigInteger.class);

int value = raw.intValueExact();
~~~

intValueExact throws ArithmeticException if the value is out of range or not an integer. Similarly, longValueExact checks the long range.

For Jackson, reading directly into Integer or Long with an out-of-range value typically results in a mapping/overflow error rather than an accurate integer result. Do not rely on truncation or numeric wraparound to handle overflow.

If values can exceed long, use BigInteger. If decimals require exact precision, use BigDecimal. Choose the Java type based on the value domain, not just a small sample payload.

## 10. Verifying Behavior with JUnit

Tests should verify default behavior, strict mode, and floating-point cases with mathematically integral values.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import org.junit.jupiter.api.Test;

class FloatToIntegerTest {

    private final ObjectMapper defaultMapper = new ObjectMapper();

    private final ObjectMapper strictMapper = JsonMapper.builder()
        .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT)
        .build();

    @Test
    void defaultConfigurationTruncatesFloatingPointInput() throws Exception {
        assertEquals(12, defaultMapper.readValue("12.9", Integer.class));
        assertEquals(-12, defaultMapper.readValue("-12.9", Integer.class));
        assertEquals(12, defaultMapper.readValue("12.0", Integer.class));
    }

    @Test
    void strictConfigurationRejectsFloatingPointToken() {
        assertThrows(
            JsonProcessingException.class,
            () -> strictMapper.readValue("12.9", Integer.class)
        );
    }

    @Test
    void strictConfigurationStillAcceptsIntegerToken() throws Exception {
        assertEquals(12, strictMapper.readValue("12", Integer.class));
    }
}
~~~

The first test proves default behavior truncates toward zero. The second test confirms strict mode rejects floating-point tokens. The third test ensures disabling coercion does not break valid integer inputs.

If the application uses CoercionConfig, add tests for that configuration. If the DTO uses primitive int instead of Integer, also test null and missing properties separately because those are governed by different rules from float-to-integer.

## 11. Choosing Policies by Field Semantics

| Field | Typically suitable Java type | Policy to consider |
|---|---|---|
| Product quantity | int or long | Reject decimal tokens. |
| Retry count | int | Reject floats, validate non-negative bounds. |
| Numeric identifier | String or identifier type | Do not coerce to numeric if leading zeros are meaningful. |
| Money | BigDecimal | Keep decimal, define explicit scale and rounding. |
| Percentage | BigDecimal or double depending on requirements | Do not truncate decimals if the domain permits decimals. |
| Physical measurement | BigDecimal or double | Specify precision and units. |
| Page number | int | Reject floats, validate page bounds. |

An API may have multiple numeric fields with different policies. Disabling coercion globally is not always required if some cases have compatibility reasons to accept floats. However, if the application's contract requires integer tokens for integral types, a strict reader or coercion config makes the policy explicit.

## Conclusion

Jackson allows converting floating-point tokens to Java integral types by default through ACCEPT_FLOAT_AS_INT, and the fractional part is truncated toward zero rather than rounded. That can cause data loss or break business rules if the field truly requires whole numbers.

Disable ACCEPT_FLOAT_AS_INT or configure CoercionConfig to reject floats when strict input is needed. If business logic requires rounding or accepting decimals with mathematically integral values like 12.0, receive them as BigDecimal and validate/convert explicitly. Finally, test positive numbers, negative numbers, decimal tokens, exponent notation, and type bounds to ensure Jackson enforces the contract properly.
