# Distinguishing Numeric Types When Reading Untyped Data

JSON has only one numeric value type: `number`. It does not separately declare `int`, `long`, `float`, `double`, `BigInteger`, or `BigDecimal` as Java does. When Jackson reads a number into a Java property with a specific type, the target type tells it how to convert. However, when reading **untyped** data such as `Object`, `Map<String, Object>`, or `List<Object>`, Jackson must choose a Java type itself to represent each number.

That choice can affect precision, value range, subsequent calculations, and how code processes the data. For example, a decimal value read as `Double` may not accurately preserve the original decimal representation; a very large integer may exceed the `long` limit; and a small integer is typically represented as `Integer`.

Jackson provides configuration options such as `USE_BIG_DECIMAL_FOR_FLOATS`, `USE_BIG_INTEGER_FOR_INTS`, and `USE_LONG_FOR_INTS` to adjust how numbers are mapped in untyped data. When finer control is needed, you can read using `JsonNode`, inspect token types, or map into a strongly typed DTO.

## 1. JSON does not distinguish int, long, float, and double

JSON has six basic value types: object, array, string, number, boolean, and null. Among them, `number` can be written in integer form or with a fractional/exponent part.

```json
{
  "quantity": 12,
  "unitPrice": 19.95,
  "largeId": 9223372036854775808,
  "scientificValue": 1.25e6
}
```

All of the values above are JSON numbers. JSON syntax does not state that `quantity` is a Java `int`, `unitPrice` is a `double`, or `largeId` is a `BigInteger`. The receiving system must select an appropriate representation type.

Different ways of writing numbers have different syntactic meanings:

| JSON number | Form | Remarks |
|---|---|---|
| `12` | Integer | No fractional or exponent part |
| `12.0` | Number with fractional part | Mathematically equal to 12, but the token has a fractional part |
| `1e3` | Number with exponent | Mathematically equal to 1000, but the token uses exponent notation |
| `-0` | Negative zero integer | Syntactically has a minus sign |
| `-0.0` | Negative zero with fractional part | May differ from `-0` in floating-point sign representation |
| `123456789012345678901234567890` | Very large integer | Exceeds the limit of `long` |

JSON does not mandate a universal value range or maximum precision that every implementation must support identically. A system may limit token length or numeric range. Therefore, the API contract should clearly define value ranges if the data has precision requirements or business limits.

## 2. Java types commonly used to represent numbers

Java types have different value ranges and characteristics:

| Java Type | Characteristics | Common use cases |
|---|---|---|
| `Integer` / `int` | Signed 32-bit integer | Small quantities, bounded counters |
| `Long` / `long` | Signed 64-bit integer | Numeric IDs, numeric timestamps, large counters |
| `BigInteger` | Arbitrary-length integer, limited by resources | Integers exceeding the `long` range or needing exact preservation |
| `Float` / `float` | 32-bit floating-point number | Scientific/graphics data when approximation is acceptable |
| `Double` / `double` | 64-bit floating-point number | Approximate numerical calculations, measurements |
| `BigDecimal` | Arbitrary-precision decimal number with scale | Currencies, rates, decimal data requiring precision |

`Integer` and `Long` have fixed bounds. `BigInteger` can hold large integers without overflowing within available resource limits. `Double` and `Float` use IEEE 754 binary representation, so many decimal fractions cannot be represented accurately. `BigDecimal` is suitable when operating on decimal values with exact rules and explicit scale.

For example, `0.1` has no finite binary representation in `double`. The calculation:

```java
double total = 0.1 + 0.2;
System.out.println(total);
```

may print a value near `0.30000000000000004` rather than exactly `0.3`. If monetary calculations are needed, use `BigDecimal`:

```java
BigDecimal total = new BigDecimal("0.1")
    .add(new BigDecimal("0.2"));

System.out.println(total); // 0.3
```

You should create `BigDecimal` from a decimal string or from accurately parsed data. Avoid `new BigDecimal(0.1)` because the `double` value already contains precision error before being passed to `BigDecimal`.

## 3. How does Jackson map untyped numbers?

When reading JSON into `Object`, `Map<String, Object>`, or `List<Object>`, Jackson must choose a natural Java type for each value.

With the common default configuration of Jackson Databind:

- An integer is mapped to `Integer` if the value fits within the `int` range.
- If it exceeds the `int` range but still fits within the `long` range, the value is mapped to `Long`.
- If it exceeds the `long` range, Jackson can use `BigInteger`.
- Numbers with fractional parts or exponents are typically mapped to `Double`.
- Strings remain `String`; JSON booleans become `Boolean`; objects become `Map`; arrays become `List`; null becomes Java null.

Example:

```java
ObjectMapper mapper = new ObjectMapper();

String json = """
    {
      "small": 12,
      "medium": 3000000000,
      "large": 9223372036854775808,
      "ratio": 0.25,
      "scientific": 1.2e4
    }
    """;

Map<String, Object> values = mapper.readValue(
    json,
    new TypeReference<Map<String, Object>>() {}
);

values.forEach((key, value) ->
    System.out.println(key + " -> " + value.getClass().getName())
);
```

With the sample data and default configuration, integer values will be chosen according to their representation range; values with fractional/exponent parts will typically be `Double`. Exact results should be verified against the Jackson version and configuration in use.

A key point to remember is that the declared type on the left-hand side does not determine the inner element types if Jackson does not receive generic type information. For example:

```java
Map<String, Object> values = mapper.readValue(json, Map.class);
```

The values inside the map remain the natural types from untyped deserialization. If different numeric types are needed, configure the mapper/reader or perform controlled conversion after parsing.

## 4. Adjusting numeric types with DeserializationFeature

Jackson has features for numbers when deserializing untyped data.

| Feature | Behavior |
|---|---|
| `USE_LONG_FOR_INTS` | Uses `Long` instead of `Integer` for untyped integers within the appropriate range |
| `USE_BIG_INTEGER_FOR_INTS` | Uses `BigInteger` for untyped integers |
| `USE_BIG_DECIMAL_FOR_FLOATS` | Uses `BigDecimal` instead of `Double` for untyped numbers with fractional parts or exponents |

These features mainly affect the mapping of untyped numeric values, such as properties declared as `Object`, elements in `List<Object>`, or values in `Map<String, Object>`. If a DTO explicitly declares a field as `int`, `long`, `double`, or `BigDecimal`, Jackson still maps according to the target type and corresponding conversion rules; do not expect untyped features to alter explicitly declared DTO types.

### 4.1. Using Long for untyped integers

```java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.USE_LONG_FOR_INTS);

Map<String, Object> data = mapper.readValue(
    json,
    new TypeReference<Map<String, Object>>() {}
);
```

This feature is useful when an application wants regular integers in dynamic data to consistently have the `Long` type, such as when transferring data from a JSON source into a shared map model.

### 4.2. Using BigInteger for untyped integers

```java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.USE_BIG_INTEGER_FOR_INTS);

Map<String, Object> data = mapper.readValue(
    json,
    new TypeReference<Map<String, Object>>() {}
);

BigInteger id = (BigInteger) data.get("largeId");
```

With this feature, untyped integers are represented as `BigInteger`, even when the value is small. This avoids guessing whether a specific number will fall into `Integer` or `Long`, though it changes the runtime type received by downstream code.

### 4.3. Using BigDecimal for untyped decimal numbers

```java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);

Map<String, Object> data = mapper.readValue(
    json,
    new TypeReference<Map<String, Object>>() {}
);

BigDecimal ratio = (BigDecimal) data.get("ratio");
```

This feature is especially useful when decimal data is read into `Object`, maps, or collections without fixed element types. It avoids converting decimal tokens to `double` before the application processes them.

### 4.4. Combining features

If dynamic data needs to preserve both large integers and exact decimals, you can configure:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.USE_BIG_INTEGER_FOR_INTS);
mapper.enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
```

There is no need to enable `USE_LONG_FOR_INTS` alongside `USE_BIG_INTEGER_FOR_INTS` if the goal is to force all untyped integers to `BigInteger`; the `BigInteger` feature already dictates that type. Choose an intentional policy so map-handling code does not have to check too many different numeric types.

## 5. Setting features on ObjectReader instead of changing a shared mapper

If only one integration flow needs exact decimal numbers, it is not necessary to change the policy for the entire application. You can create a dedicated reader:

```java
ObjectReader exactNumberReader = mapper.reader()
    .with(DeserializationFeature.USE_BIG_INTEGER_FOR_INTS)
    .with(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);

Map<String, Object> payload = exactNumberReader.readValue(json);
```

The reader keeps its own reading policy without modifying the original mapper. You can create a specialized reader in an adapter's constructor and reuse it:

```java
public final class DynamicPayloadReader {
    private final ObjectReader reader;

    public DynamicPayloadReader(ObjectMapper mapper) {
        this.reader = mapper.reader()
            .with(DeserializationFeature.USE_BIG_INTEGER_FOR_INTS)
            .with(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
    }

    public Map<String, Object> read(String json) throws IOException {
        return reader.readValue(json);
    }
}
```

This is a useful approach when a system has multiple kinds of data: a business API uses DTOs with specific types, while a dynamic event processor needs to preserve numbers inside a map.

## 6. Mapping numbers into strongly typed DTOs

If the data contract is stable, the best practice is usually to declare explicit target types rather than receiving every value as `Object`.

Example payment data:

```json
{
  "transactionId": 1024,
  "quantity": 3,
  "unitPrice": 125000.50
}
```

DTO:

```java
public class PaymentLine {
    private long transactionId;
    private int quantity;
    private BigDecimal unitPrice;

    public long getTransactionId() {
        return transactionId;
    }

    public void setTransactionId(long transactionId) {
        this.transactionId = transactionId;
    }

    public int getQuantity() {
        return quantity;
    }

    public void setQuantity(int quantity) {
        this.quantity = quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }
}
```

Jackson will map according to the declared types:

- `transactionId` into `long`.
- `quantity` into `int`.
- `unitPrice` into `BigDecimal`.

Using `BigDecimal` for prices avoids the binary precision error of `double`. The application still needs to specify scale, rounding rules, currency unit, and valid value limits.

Example total calculation:

```java
BigDecimal total = line.getUnitPrice()
    .multiply(BigDecimal.valueOf(line.getQuantity()));
```

Do not use `double` for money just because JSON sends a number with a decimal point. The Java type should be chosen based on the meaning of the data and business precision requirements.

## 7. Reading untyped data with JsonNode

The Tree Model is a useful option when the JSON structure is unknown beforehand or some fields may carry different numeric types. `JsonNode` provides methods to inspect the node type before retrieving the value.

```java
JsonNode root = mapper.readTree(json);
JsonNode amountNode = root.path("amount");

if (!amountNode.isNumber()) {
    throw new IllegalArgumentException("amount must be a number");
}

BigDecimal amount = amountNode.decimalValue();
```

Commonly used inspection methods:

| Method | Meaning |
|---|---|
| `isNumber()` | Node is a numeric value |
| `isIntegralNumber()` | Node is an integer |
| `isFloatingPointNumber()` | Node is a number with a fractional part or exponent |
| `numberType()` | Reports the internal numeric type of the node |
| `canConvertToInt()` | Checks whether it can convert into the `int` range |
| `canConvertToLong()` | Checks whether it can convert into the `long` range |
| `bigIntegerValue()` | Retrieves the value as `BigInteger` |
| `decimalValue()` | Retrieves the value as `BigDecimal` |

Before converting to `int` or `long`, verify that the node is an integer and within the target range. Avoid calling `asInt()` blindly because `asXxx()` methods may perform coercion or return default values in certain situations, masking invalid data.

Example checking an integer within the `long` range:

```java
JsonNode idNode = root.path("id");

if (!idNode.isIntegralNumber() || !idNode.canConvertToLong()) {
    throw new IllegalArgumentException("id must be a valid long integer");
}

long id = idNode.longValue();
```

If an integer larger than `long` is needed, retrieve `bigIntegerValue()` and validate business ranges afterward.

### 7.1. Preserving exact decimals in the Tree Model

When reading JSON into a tree, floating-point numbers may be represented as `DoubleNode` by default. If `BigDecimal` is required, configure `USE_BIG_DECIMAL_FOR_FLOATS` before reading:

```java
ObjectReader exactTreeReader = mapper.reader()
    .with(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);

JsonNode root = exactTreeReader.readTree(json);
BigDecimal amount = root.path("amount").decimalValue();
```

If the data needs to preserve scale or the verbatim lexical representation of the token such as `1.00` versus `1.0`, inspect additional node factory configuration and storage requirements. `BigDecimal` has both value and scale, but parsing/writing JSON may normalize the representation depending on configuration. If preserving the exact original text is required, store the original token/string rather than only the parsed numeric value.

## 8. Checking numeric types at the Streaming API level

When reading a large JSON stream, you can inspect the token type and retrieve the number in the appropriate type without building an entire object graph.

```java
try (JsonParser parser = mapper.getFactory().createParser(input)) {
    while (parser.nextToken() != null) {
        JsonToken token = parser.currentToken();

        if (token == JsonToken.VALUE_NUMBER_INT
                || token == JsonToken.VALUE_NUMBER_FLOAT) {

            JsonParser.NumberType numberType = parser.getNumberType();
            Number value = parser.getNumberValue();

            System.out.println(numberType + " -> " + value);
        }
    }
}
```

`getNumberType()` can report whether Jackson is representing the token as `INT`, `LONG`, `BIG_INTEGER`, `FLOAT`, `DOUBLE`, or `BIG_DECIMAL`. Only call numeric retrieval methods after confirming the current token is a numeric token.

If specific precision is required, you can ask the parser for the corresponding value:

```java
BigInteger integer = parser.getBigIntegerValue();
BigDecimal decimal = parser.getDecimalValue();
```

These methods help avoid forcing a large number into a small type. However, the parser is still subject to resource limits and token constraints configured in `JsonFactory`; overly long or overly large inputs must be rejected according to input policy.

## 9. Distinguishing integers and decimals syntactically

A JSON number does not have a specified Java type, yet how the token is written still lets the parser distinguish integer form from floating-point form.

For example:

```json
{
  "a": 1,
  "b": 1.0,
  "c": 1e0
}
```

The three values have the same mathematical value, but `a` is an integer token, whereas `b` and `c` are floating-point tokens according to JSON syntax. For untyped data, this can result in different Java types.

If an application wants to accept `1`, `1.0`, and `1e0` for an integer field, it must clearly specify the conversion rules. Do not automatically truncate the fractional part using `intValue()` if the fractional part is non-zero. For example, converting `3.9` to `3` can corrupt data without raising an error.

For fields that must be integers, verify that the token or node is integral. For fields accepting decimal numbers, use an appropriate type such as `BigDecimal` and validate scale/range as required.

## 10. Numeric precision limits and JavaScript systems

An integer may fit within Java's `long` range yet still exceed JavaScript's safe integer range. JavaScript `Number` uses IEEE 754 double-precision floating point; integers are represented continuously and accurately only within the range:

\[
-(2^{53}-1) \le n \le 2^{53}-1
\]

If an API sends an ID larger than this limit as a JSON number, a JavaScript client may round the value when parsing. For example, a 64-bit ID may no longer remain intact even though the Java server uses `long` accurately.

For large IDs or integers that must remain exact across multiple platforms, consider representing them as strings:

```json
{
  "accountId": "9223372036854775808"
}
```

DTO:

```java
public class AccountReference {
    private String accountId;

    public String getAccountId() {
        return accountId;
    }

    public void setAccountId(String accountId) {
        this.accountId = accountId;
    }
}
```

If arithmetic operations are needed, the string can be converted to `BigInteger` in the application layer after format validation. If the value is purely an identifier, keeping it as a string is usually simpler and safer.

## 11. Do not let untyped numeric types leak across the application

`Map<String, Object>` is useful for dynamic data, but downstream code must handle many different runtime types. A value might be `Integer`, `Long`, `BigInteger`, `Double`, or `BigDecimal`, depending on the JSON value and mapper configuration.

Example of error-prone code:

```java
Object value = data.get("amount");
Double amount = (Double) value;
```

If the JSON contains `100` instead of `100.0`, the value may be mapped to `Integer` or `Long`, leading to a `ClassCastException`.

If you need to work with a general numeric value, you can check for `Number`:

```java
Object value = data.get("amount");

if (!(value instanceof Number number)) {
    throw new IllegalArgumentException("amount must be numeric");
}

BigDecimal amount;
if (number instanceof BigDecimal decimal) {
    amount = decimal;
} else if (number instanceof BigInteger integer) {
    amount = new BigDecimal(integer);
} else {
    amount = new BigDecimal(number.toString());
}
```

The code above handles common numeric types. If `number` is a `Double`, `number.toString()` produces the shortest decimal representation of the current double value; it does not recover the precision of the original JSON token if it was already lost earlier. To preserve precision, enable `USE_BIG_DECIMAL_FOR_FLOATS` right at deserialization or map the field to `BigDecimal`.

With a stable schema, a strongly typed DTO is generally better than a dynamic map:

```java
public record InvoiceLine(
    long productId,
    int quantity,
    BigDecimal unitPrice
) {
}
```

Explicit types allow the compiler to assist with type checking, clarify the contract, and reduce casts in business code.

## 12. Coercion and validation when reading numbers

Jackson can support certain conversions between string form and numeric form depending on coercion configuration. For example, an API may receive:

```json
{"quantity": "12"}
```

while the DTO declares `int quantity`. Whether to accept numeric strings or reject them must be an API contract decision. Do not rely on implicit coercion if clients are expected to send the proper JSON type.

When a strict policy is needed, you can configure coercion by logical type or validate the input JSON before mapping. Either way, business validation still needs to check:

- Whether the value falls within the valid range.
- Whether quantities are negative or exceed limits.
- Whether decimal numbers have too many digits after the decimal point.
- Whether monetary amounts match the unit and rounding rules.
- Whether required fields are missing or null.
- Whether integers can be safely converted to the target type.

Successful parsing only means Jackson could construct a Java value according to conversion rules; it does not mean the value is valid for business logic.

## 13. Testing numeric types

When using untyped data, you should test both the value and the runtime class:

```java
class UntypedNumberTest {
    @Test
    void usesBigDecimalForUntypedFloatingPointNumbers() throws Exception {
        ObjectMapper mapper = new ObjectMapper()
            .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);

        Map<String, Object> values = mapper.readValue(
            "{\"amount\": 0.10}",
            new TypeReference<Map<String, Object>>() {}
        );

        assertInstanceOf(BigDecimal.class, values.get("amount"));
        assertEquals(new BigDecimal("0.10"), values.get("amount"));
    }
}
```

If the contract requires preserving scale, also test `scale()` rather than only comparing values with `compareTo`, since `BigDecimal("0.10")` and `BigDecimal("0.1")` have the same numeric value but different scales.

Tests should cover important boundaries:

- Integers within the `int` range.
- Integers larger than `Integer.MAX_VALUE` yet still within the `long` range.
- Integers exceeding the `long` range.
- Decimal numbers with many digits after the decimal point.
- Numbers in exponent form such as `1.25e6`.
- Negative values, zero, and `-0.0` if the negative sign of zero is meaningful.
- Numeric strings when the API does or does not allow coercion.
- Numbers exceeding business limits or parser limits.

Do not test only with small numbers like `1` or `2`; overflow and precision loss bugs often appear only at range boundaries.

## 14. Numeric type selection workflow

When designing a DTO or processing dynamic JSON, follow these steps:

1. Identify the meaning of the field: count, identifier, monetary amount, ratio, measurement, or technical value.
2. Determine the minimum/maximum value range and the required precision.
3. If the schema is stable, declare explicit Java types in the DTO.
4. If reading untyped data, choose the appropriate feature: `USE_LONG_FOR_INTS`, `USE_BIG_INTEGER_FOR_INTS`, or `USE_BIG_DECIMAL_FOR_FLOATS`.
5. If only a single adapter needs a dedicated policy, use `ObjectReader` instead of modifying the shared mapper.
6. If using `JsonNode` or the Streaming API, check the token/type and range before converting.
7. Validate values against business rules after parsing.
8. Test boundary values, large numbers, decimals, and different representations.
9. If JSON passes through JavaScript or other systems, verify precision preservation on the consumer side.

## 15. Cheat sheet

| Need | Suitable type or configuration |
|---|---|
| Small, bounded count | `int` / `Integer` |
| 64-bit integer | `long` / `Long` |
| Very large integer | `BigInteger` |
| Approximate calculations | `double` / `Double` |
| Money and decimals requiring precision | `BigDecimal` |
| Untyped integers wanting Long | `USE_LONG_FOR_INTS` |
| Untyped integers wanting BigInteger | `USE_BIG_INTEGER_FOR_INTS` |
| Untyped decimals wanting BigDecimal | `USE_BIG_DECIMAL_FOR_FLOATS` |
| Need to check numeric type and range in JSON tree | `JsonNode.isIntegralNumber()`, `numberType()`, `canConvertToLong()` |
| Need to read numeric tokens in a stream | `JsonParser.getNumberType()`, `getBigIntegerValue()`, `getDecimalValue()` |

JSON does not carry `int`, `long`, `double`, or `BigDecimal` metadata with it; the application must choose the representation. For data with a clear schema, a DTO declaring explicit types is the easiest option to understand. For `Object`, maps, or untyped collections, you must decide Jackson's numeric policy to avoid wrong casts and precision loss. For monetary data or critical decimal numbers, use `BigDecimal` from the beginning and test boundary values rather than converting after precision has already been lost.
