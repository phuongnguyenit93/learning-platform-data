# Preserving Decimal Precision with BigDecimal

When JSON contains prices, taxes, rates, or measurements requiring decimal precision, the Java `BigDecimal` type is generally more suitable than `double` and `float`. `BigDecimal` represents a decimal number using an unscaled integer value together with a scale, thereby avoiding the binary precision errors common when using floating-point types.

Jackson supports reading and writing `BigDecimal` directly. If a property's target type is `BigDecimal`, Jackson can read a JSON number token into a decimal value without passing through `double`. When writing, `BigDecimal` is emitted as a JSON number. To maintain precision end-to-end, you must pay attention to the Java type, how `BigDecimal` is constructed, configuration when reading untyped values, and calculations/formatting after mapping.

## 1. Why can `double` introduce decimal precision errors?

`double` uses IEEE 754 binary floating-point representation. Many finite decimal numbers cannot be represented accurately as finite binary fractions. Therefore, a familiar value like `0.1` may be stored as an approximation.

```java
double amount = 0.1 + 0.2;
System.out.println(amount); // often displays 0.30000000000000004
```

This is not a bug specific to Jackson. It is a characteristic of the `double` type. If a monetary value is converted from JSON to `double` and then converted to `BigDecimal`, the binary precision error may already be present before Jackson writes JSON.

```java
BigDecimal wrong = new BigDecimal(0.1);
System.out.println(wrong);
// 0.1000000000000000055511151231257827021181583404541015625

BigDecimal exact = new BigDecimal("0.1");
System.out.println(exact); // 0.1
```

`new BigDecimal(double)` converts the exact binary value currently stored in `double` into an exact decimal, so the result can be long and differ from the decimal value the user intended to enter. For data coming from JSON, input strings, or configuration, you should construct `BigDecimal` from the original decimal string.

If you already have a `double` and want to create a `BigDecimal` using its canonical string representation, `BigDecimal.valueOf(double)` usually avoids the long binary expansion:

```java
BigDecimal value = BigDecimal.valueOf(0.1);
System.out.println(value); // 0.1
```

However, when the data source is originally an exact decimal number, the best practice is still not to pass through `double` from the start.

## 2. Declaring `BigDecimal` in Java models

A DTO can declare a monetary property as `BigDecimal`:

```java
import java.math.BigDecimal;

public class InvoiceRequest {
    private String invoiceCode;
    private BigDecimal totalAmount;

    public InvoiceRequest() {
    }

    public String getInvoiceCode() {
        return invoiceCode;
    }

    public void setInvoiceCode(String invoiceCode) {
        this.invoiceCode = invoiceCode;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

JSON sends the monetary amount as a number:

```json
{
  "invoiceCode": "INV-2026-001",
  "totalAmount": 1234567890.123456789
}
```

Read using `ObjectMapper`:

```java
ObjectMapper mapper = new ObjectMapper();

InvoiceRequest request = mapper.readValue(json, InvoiceRequest.class);
BigDecimal amount = request.getTotalAmount();

System.out.println(amount); // 1234567890.123456789
```

Because the target type is already `BigDecimal`, Jackson uses the deserializer for `BigDecimal`. The value does not need to pass through `double` before being assigned to the property. Keep the `BigDecimal` type in subsequent layers if the business logic still requires that precision.

## 3. Jackson writes `BigDecimal` as a JSON number

Jackson has a built-in serializer for `BigDecimal`. For example:

```java
BigDecimal amount = new BigDecimal("1234567890.123456789");
String json = mapper.writeValueAsString(amount);

System.out.println(json);
```

The result is a JSON number:

```json
1234567890.123456789
```

When `BigDecimal` is an object property, it is also written as a number:

```java
InvoiceRequest request = new InvoiceRequest();
request.setInvoiceCode("INV-2026-001");
request.setTotalAmount(new BigDecimal("1234567890.123456789"));

String json = mapper.writeValueAsString(request);
```

The output looks like:

```json
{
  "invoiceCode": "INV-2026-001",
  "totalAmount": 1234567890.123456789
}
```

The value is not enclosed in quotes, so the JSON type remains number. This differs from writing the monetary amount as a string:

```json
{
  "totalAmount": "1234567890.123456789"
}
```

Number and string are two different JSON types. Only convert `BigDecimal` to a string if the API contract explicitly specifies the field as a string, such as for compatibility with clients unable to preserve large numeric precision. Do not arbitrarily change field types across API versions.

### 3.1. Using plain notation when exponent notation is not desired

`BigDecimal` can represent the same value using exponent notation. For example:

```java
BigDecimal amount = new BigDecimal("1E+3");
System.out.println(amount.toString()); // 1E+3
System.out.println(amount.toPlainString()); // 1000
```

JSON allows numbers to be represented using exponent notation, but some integrated systems want output always in standard decimal form. Jackson provides the `WRITE_BIGDECIMAL_AS_PLAIN` feature to write `BigDecimal` in plain notation:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(SerializationFeature.WRITE_BIGDECIMAL_AS_PLAIN);

String json = mapper.writeValueAsString(new BigDecimal("1E+3"));
System.out.println(json); // 1000
```

This feature changes how the number is presented; it does not change the JSON type to string and does not round the value. API names and configuration locations may change or be deprecated across Jackson 2 versions; check the version you are using. If there is no requirement for plain notation, the default serializer is usually sufficient.

## 4. Reading decimal numbers into untyped targets

When reading directly into a `BigDecimal` property, Jackson knows the target type and can create a `BigDecimal`. However, if reading JSON into `Object`, `Map<String, Object>`, or a structure without a specific type for numeric values, Jackson needs to pick a default type for floating-point numbers.

Under commonly used default configurations, real numbers in untyped data are represented as `Double`. When you need to preserve exact decimal numbers in `Object` or `Map`, enable:

```java
DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS
```

For example:

```java
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);

Map<String, Object> values = mapper.readValue(
        "{\"amount\": 0.1, \"tax\": 0.075}",
        new TypeReference<Map<String, Object>>() {}
);

BigDecimal amount = (BigDecimal) values.get("amount");
BigDecimal tax = (BigDecimal) values.get("tax");
```

This feature is intended for floating-point numbers read in an untyped manner. It is unnecessary when a DTO already explicitly declares the property as `BigDecimal`. Enable it when an API genuinely needs to read dynamic structures such as `Map<String, Object>` while keeping decimal numbers as `BigDecimal`.

## 5. Reading and writing `BigDecimal` with the streaming API

When working directly with `JsonParser` and `JsonGenerator`, Jackson provides dedicated methods for decimal numbers.

Reading a numeric token into `BigDecimal`:

```java
try (JsonParser parser = mapper.getFactory().createParser(
        "{\"amount\": 123.4500}"
)) {
    parser.nextToken(); // START_OBJECT
    parser.nextToken(); // FIELD_NAME: amount
    parser.nextToken(); // VALUE_NUMBER_FLOAT

    BigDecimal amount = parser.getDecimalValue();
    System.out.println(amount); // 123.4500
}
```

Writing `BigDecimal` as a numeric token:

```java
try (JsonGenerator generator = mapper.getFactory().createGenerator(outputStream)) {
    generator.writeStartObject();
    generator.writeNumberField("amount", new BigDecimal("123.4500"));
    generator.writeEndObject();
}
```

`writeNumberField()` writes a numeric value, not a string. If building a custom serializer, use `JsonGenerator.writeNumber(BigDecimal)` or `writeNumberField()` instead of calling `toString()` and writing with `writeStringField()`.

## 6. Preserving scale and rounding rules

`BigDecimal` stores both value and scale. Two numbers `12.5` and `12.50` have the same numeric value but different scales:

```java
BigDecimal a = new BigDecimal("12.5");
BigDecimal b = new BigDecimal("12.50");

System.out.println(a.compareTo(b) == 0); // true
System.out.println(a.equals(b));         // false
System.out.println(a.scale());           // 1
System.out.println(b.scale());           // 2
```

`compareTo()` compares numeric values, whereas `equals()` considers both value and scale. When checking whether two monetary amounts are numerically equivalent, `compareTo() == 0` is commonly used; if scale is part of the data contract, check scale separately.

### 6.1. Enforcing scale for currencies

If a currency requires two decimal places, you can normalize using `setScale()`:

```java
BigDecimal price = new BigDecimal("19.999");
BigDecimal rounded = price.setScale(2, RoundingMode.HALF_UP);

System.out.println(rounded); // 20.00
```

Do not call `setScale(2)` without passing a rounding mode when the current scale needs to be reduced and the value cannot be represented accurately at the new scale; that operation can throw `ArithmeticException`. Choose the rounding rule according to financial or business policy, such as `HALF_UP`, `HALF_EVEN`, `DOWN`, or `CEILING`.

### 6.2. Division requires specifying scale or precision

Division can produce repeating infinite decimals. For example, `1 / 3` has no finite decimal representation. Therefore:

```java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

BigDecimal result = one.divide(
        three,
        4,
        RoundingMode.HALF_UP
);

System.out.println(result); // 0.3333
```

Or use `MathContext` to limit precision:

```java
MathContext context = new MathContext(8, RoundingMode.HALF_EVEN);
BigDecimal result = one.divide(three, context);
```

If you call `divide()` without scale or `MathContext` for a non-terminating decimal result, `BigDecimal` may throw `ArithmeticException`. Rounding rules should reside in the business layer or domain service; the serializer should not round monetary amounts on its own when outputting JSON.

## 7. Do not pass through `double` mid-pipeline

A common mistake is reading a number as `double`, performing calculations, and then converting back to `BigDecimal` before writing:

```java
double amount = mapper.readValue("0.1", Double.class);
BigDecimal decimal = new BigDecimal(amount);
String json = mapper.writeValueAsString(decimal);
```

Here, the original decimal value has already been converted into binary floating point. When constructing `BigDecimal` from `double`, the error is retained rather than disappearing on its own.

Read directly into `BigDecimal`:

```java
BigDecimal amount = mapper.readValue("0.1", BigDecimal.class);
String json = mapper.writeValueAsString(amount);
```

If you must work with dynamic data, enable `USE_BIG_DECIMAL_FOR_FLOATS` before reading. When computing, continue using `BigDecimal` operations (`add`, `subtract`, `multiply`, `divide`) instead of floating-point operators.

## 8. `BigDecimal` in collections, maps, and wrappers

Jackson handles `BigDecimal` like other numeric types when it appears inside generic structures, provided the full target type is supplied.

For example, reading a list of decimal numbers:

```java
List<BigDecimal> prices = mapper.readValue(
        "[19.99, 20.50, 0.0001]",
        new TypeReference<List<BigDecimal>>() {}
);
```

Reading a map with `BigDecimal` values:

```java
Map<String, BigDecimal> rates = mapper.readValue(
        "{\"VAT\": 0.10, \"discount\": 0.075}",
        new TypeReference<Map<String, BigDecimal>>() {}
);
```

With a wrapper:

```java
public record MoneyResponse(String currency, BigDecimal amount) {
}

MoneyResponse response = mapper.readValue(
        "{\"currency\":\"VND\",\"amount\":125000.00}",
        MoneyResponse.class
);
```

If reading the same data into `Map<String, Object>` instead of `MoneyResponse`, consider `USE_BIG_DECIMAL_FOR_FLOATS` so decimal numbers are not converted into `Double`.

## 9. JSON number and limitations of consuming systems

JSON defines a single number form; there is no separate type named `BigDecimal`. `BigDecimal` is a Java type used to hold exact decimals during mapping. Other systems may use numeric types with different precision limits.

In particular, JavaScript commonly uses `Number` following IEEE 754 double precision for regular numeric values. Therefore, a JavaScript client may lose precision when handling very large integers or decimals with many digits, even though the Java server read and wrote `BigDecimal` accurately.

If the contract needs to transmit a value beyond the client's safe representation capability, both sides must agree on a representation. A JSON string containing the decimal or integer in string form can be used, but that is an API data type change and the client must parse it with a suitable decimal library. Do not arbitrarily change number to string on an endpoint without updating the contract and clients.

Example of two different contracts:

```json
{
  "amount": 12345678901234567890.123456789
}
```

```json
{
  "amount": "12345678901234567890.123456789"
}
```

In the first example, `amount` is a JSON number; in the second, `amount` is a JSON string. Choose according to the capabilities of participating systems and document it clearly in the OpenAPI/schema.

## 10. Things to avoid

- Do not use `double` or `float` for values requiring end-to-end decimal precision.
- Do not construct `BigDecimal` from `double` if the original intent is an exact decimal number; prefer the constructor accepting a string.
- Do not read into `Object`/`Map<String, Object>` and assume real numbers are already `BigDecimal`; configure `USE_BIG_DECIMAL_FOR_FLOATS` if needed.
- Do not call `doubleValue()` before calculating or writing JSON if precision must be preserved.
- Do not confuse JSON number with JSON string; `writeNumber()` and `writeString()` produce two different JSON types.
- Do not round inside a serializer; round according to business rules in the calculation layer.
- Do not use `equals()` when the goal is only to compare numeric values and scale may differ; consider `compareTo()`.
- Do not assume JavaScript clients or external systems have the same precision as `BigDecimal`; check the contract and the receiving party's limits.

## 11. Choosing configuration and usage

| Scenario | Appropriate approach |
|---|---|
| Java property has type `BigDecimal` | Read directly using `ObjectMapper.readValue()`; no need to pass through `Double`. |
| Writing `BigDecimal` to JSON | Use the default serializer or `JsonGenerator.writeNumber()` to produce a JSON number. |
| Want to avoid exponent notation | Consider `SerializationFeature.WRITE_BIGDECIMAL_AS_PLAIN` depending on Jackson version. |
| Reading decimals in `Object` or `Map<String, Object>` | Enable `USE_BIG_DECIMAL_FOR_FLOATS`. |
| Reading lists/maps/wrappers containing decimals | Provide `TypeReference`/`JavaType` and declare the value as `BigDecimal`. |
| Normalizing monetary amounts | Use `setScale(scale, roundingMode)` according to currency policy. |
| Dividing numbers with repeating results | Use `divide()` overloads with scale/rounding or `MathContext`. |
| Client cannot preserve JSON number precision | Agree on a string contract and decimal parsing on the client. |

`BigDecimal` only helps preserve precision when the entire data pipeline continues using exact decimal representation. Declare the proper type in DTOs, let Jackson read directly into `BigDecimal`, avoid passing through `double`, explicitly define scale and rounding in the business layer, and then write out a JSON number according to the API contract. For untyped data or clients with different numeric limits from Java, configure and agree on the representation clearly so precision is not lost at an intermediate step.
