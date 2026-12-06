# Handling Strings Sent to Numeric Fields

In JSON, a numeric value and a string containing digits are two different data types:

```json
{
  "quantity": 12,
  "price": "1250.50"
}
```

`quantity` is a JSON number, whereas `price` is a JSON string. However, in some systems, numeric data is sent as strings—for example from HTML forms, legacy systems, or APIs with inconsistent input contracts. When Jackson maps JSON into a Java field of type `int`, `long`, `Integer`, `BigDecimal`, or another numeric type, the application must decide whether to allow converting that string into a number.

Jackson Databind supports **scalar coercion**: converting certain JSON scalar types into other Java scalar types. In commonly used Jackson versions, a string with numeric content can be converted into a numeric type under default configuration. Starting in Jackson 2.12, `CoercionConfig` enables finer-grained control over conversions by logical type or specific Java type.

## 1. Distinguishing JSON Numbers from JSON Strings

The following two payloads differ in JSON token type:

```json
{
  "quantity": 12
}
```

```json
{
  "quantity": "12"
}
```

The first payload contains a number token. The second payload contains a string token. If the Java model is:

```java
public record OrderRequest(int quantity) {
}
```

Jackson receives the number token and maps it directly to `int`. For a string token containing digits, Jackson may perform coercion depending on configuration:

```java
ObjectMapper mapper = new ObjectMapper();

OrderRequest request = mapper.readValue(
        "{\"quantity\":\"12\"}",
        OrderRequest.class
);

System.out.println(request.quantity()); // 12
```

This conversion capability is useful when integrating with data sources that do not send the exact JSON type expected by the model. Even so, applications should recognize this as a type-conversion policy, not proof that the payload conforms to the JSON contract.

For new APIs controlled by the application, numeric fields should generally be sent as JSON numbers. For instance, `"quantity": 12` expresses the data type more clearly than `"quantity": "12"` and leaves less guesswork for different consumers.

## 2. How Jackson Converts Numeric Strings to Numeric Types

Jackson can convert a string like `"12"` into corresponding numeric types when the target type allows it and coercion is enabled. For example:

```java
public record NumericData(
        int quantity,
        long totalCount,
        Integer retryCount,
        BigDecimal amount,
        Double ratio
) {
}

String json = """
        {
          "quantity": "12",
          "totalCount": "9000000000",
          "retryCount": "3",
          "amount": "1250.75",
          "ratio": "0.85"
        }
        """;

NumericData data = mapper.readValue(json, NumericData.class);
```

When a string has a numeric format accepted by the target type, Jackson converts it to a numeric value. Different numeric types have their own limits and rules:

- `int` and `Integer` represent integers only within the 32-bit range.
- `long` and `Long` represent integers within the 64-bit range.
- `BigInteger` represents integers of arbitrary magnitude subject to memory limits.
- `float` and `double` use binary floating-point representation and may have rounding errors.
- `BigDecimal` is suitable when representing decimal numbers with decimal precision, such as monetary amounts.

If a string cannot be parsed into the target numeric type, Jackson typically throws a mapping error such as `InvalidFormatException`. If the value exceeds the target type's range, conversion can also fail. Coercion should not be treated as a mechanism that automatically cleans up arbitrary input strings.

## 3. Example with Data from Forms or External Systems

Many forms submit values as strings, even when a UI field is considered numeric. Example payload:

```json
{
  "productId": "501",
  "quantity": "4",
  "unitPrice": "199.90"
}
```

Model receiving the data:

```java
public record ProductOrderRequest(
        Long productId,
        Integer quantity,
        BigDecimal unitPrice
) {
}
```

It can be read directly if appropriate coercion is enabled:

```java
ProductOrderRequest request = mapper.readValue(
        json,
        ProductOrderRequest.class
);
```

The result is Java fields with the corresponding numeric types. The business processing layer still needs to check whether `productId` exists, `quantity` is greater than 0, and `unitPrice` falls within valid pricing rules.

If the API can be changed, standardize the contract to send numbers as JSON numbers. If legacy clients sending strings must be supported, treat accepting strings as an intentional compatibility policy and document when it can be retired.

## 4. Controlling Coercion with CoercionConfig

Starting in Jackson 2.12, `CoercionConfig` provides a way to control conversions based on the input token shape and target data type. This is a clear choice when specifying whether numeric fields accept JSON strings.

Commonly used API classes:

- `CoercionInputShape`: the input data shape, e.g., `String`, `EmptyString`, `BlankString`, `Integer`, `Float`, `Boolean`, `Array`, or `Object`.
- `CoercionAction`: the action Jackson performs, e.g., `TryConvert`, `Fail`, `AsNull`, or `AsEmpty`.
- `LogicalType`: logical type groups such as `Integer`, `Float`, `Textual`, `Boolean`, `DateTime`.

### 4.1. Rejecting strings for the integer type group

If the contract requires integer fields to be sent as JSON numbers, you can reject JSON strings for the integer logical type group:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.cfg.CoercionAction;
import com.fasterxml.jackson.databind.cfg.CoercionInputShape;
import com.fasterxml.jackson.databind.type.LogicalType;

ObjectMapper strictMapper = new ObjectMapper();

strictMapper.coercionConfigFor(LogicalType.Integer)
        .setCoercion(CoercionInputShape.String, CoercionAction.Fail);
```

After this configuration, an `int` or `Integer` field belonging to the integer logical group will reject strings like `"12"` instead of automatically converting them to numbers. JSON number `12` is still read normally.

### 4.2. Rejecting strings for the floating-point group

If a similar policy is needed for the floating-point group, configure additionally:

```java
strictMapper.coercionConfigFor(LogicalType.Float)
        .setCoercion(CoercionInputShape.String, CoercionAction.Fail);
```

The `LogicalType.Float` group includes floating-point types that Jackson classifies into this group, which can include `float`, `double`, and corresponding decimal types. If the application needs a different policy for a specific class, configure by Java class instead of logical group.

### 4.3. Applying only to a single Java type

You can configure specifically for `Integer.class`:

```java
ObjectMapper mapper = new ObjectMapper();

mapper.coercionConfigFor(Integer.class)
        .setCoercion(CoercionInputShape.String, CoercionAction.Fail);
```

Class-level configuration distinguishes the policy for `Integer` from other numeric types. When both logical-type and class-level configurations exist, the specific target-type configuration can take precedence over the group configuration. Configure explicitly and verify the exact Java types used by the model, especially when both primitives and wrappers are present.

### 4.4. Explicitly accepting conversion

If you want to state explicitly that strings are allowed to convert to numbers, set the `TryConvert` action:

```java
mapper.coercionConfigFor(LogicalType.Integer)
        .setCoercion(CoercionInputShape.String, CoercionAction.TryConvert);
```

`TryConvert` instructs Jackson to attempt conversion using the target type's parser/deserializer. It does not mean every string is valid. A string like `"abc"` is still not a valid integer and will cause an error.

`AsNull` and `AsEmpty` actions can be used in certain cases when business policy permits, but extra care is required with primitive types, wrappers, and required data. Do not turn a malformed string into `0` or `null` just to avoid an error if doing so destroys the ability to detect corrupted data.

## 5. Differences Between Empty Strings, Blank Strings, and JSON Null

The following values are not equivalent:

```json
{
  "a": "",
  "b": "   ",
  "c": null,
  "d": "0"
}
```

| Input | Meaning |
|---|---|
| `""` | Empty JSON string |
| `"   "` | JSON string containing whitespace |
| `null` | JSON null token |
| `"0"` | JSON string containing digit 0 |
| `0` | JSON number with value 0 |

Jackson has separate `CoercionInputShape` entries for `EmptyString` and `BlankString`. Therefore, policies for empty or whitespace-only strings can be set independently of strings with content. For example:

```java
mapper.coercionConfigFor(LogicalType.Integer)
        .setCoercion(CoercionInputShape.EmptyString, CoercionAction.Fail)
        .setCoercion(CoercionInputShape.BlankString, CoercionAction.Fail);
```

Do not infer that if `"12"` is converted to `12`, then `""` or `"   "` must also convert to some numeric value. The result of empty/blank coercion depends on Jackson configuration and target type.

JSON `null` is a separate case. For wrapper types like `Integer`, null can be assigned as `null` under the default policy. For primitives like `int`, Java has no null value; `DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES` can be enabled to reject JSON null instead of using the primitive's default value.

```java
ObjectMapper mapper = new ObjectMapper()
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES);
```

The feature above handles JSON null for primitives. It is not a configuration to reject strings `""`, `"null"`, or blank strings; those cases require appropriate coercion policies.

## 6. Invalid Numeric Strings and Mapping Errors

When a string cannot represent a number according to the target type, Jackson reports an error. For example:

```java
public record PaymentRequest(BigDecimal amount, Integer quantity) {
}

String invalidJson = """
        {
          "amount": "12,500.00",
          "quantity": "three"
        }
        """;

PaymentRequest request = mapper.readValue(
        invalidJson,
        PaymentRequest.class
);
```

With the default numeric configuration, the string `"three"` cannot be converted to `Integer`, so Jackson throws a deserialization error. The string `"12,500.00"` is also not the standard decimal representation expected by `BigDecimal` by default, because thousands-separator commas are not automatically interpreted by locale.

Do not strip commas, dots, or currency characters with a generic replace before parsing. Conventions like `1,234.56` and `1.234,56` vary by locale. If the input contract requires formatted separators or currency symbols, build a dedicated parser/deserializer and validate the locale/format explicitly.

### 6.1. Handling errors at the appropriate layer

Jackson typically throws `JsonProcessingException` or a subclass such as `InvalidFormatException` when content cannot be mapped to the target type. At the API layer, catch this error to return a structured request error indicating the invalid field.

```java
try {
    PaymentRequest request = mapper.readValue(json, PaymentRequest.class);
    process(request);
} catch (JsonProcessingException exception) {
    // Translate into an invalid-input error per the API contract.
}
```

Do not swallow the error and substitute `0` for the invalid value. That allows bad data to continue into business logic and can corrupt calculations.

## 7. Distinguishing Coercion from Validation

Coercion answers the question: **Can Jackson convert the input token into the target Java type?** Validation answers the question: **Is the converted value valid according to business rules?**

For example, the string `"-5"` can be converted to `Integer` successfully, yet a product quantity cannot be negative. That is a validation error, not a number-parsing error.

```java
public record StockRequest(
        @NotNull
        @Positive
        Integer quantity
) {
}
```

After deserialization, the application needs to run Bean Validation or corresponding domain checks. With Spring MVC, `@Valid` on the request body triggers validation according to the application configuration.

Similarly, a string `"999999999"` can convert to a valid `Integer` yet exceed a business threshold. Conversely, a string `"999999999999999999999999"` can overflow the `Integer` range right at the deserialization step.

## 8. Choosing the Right Numeric Type for the Data

Converting a string to a number does not eliminate the limits of the target type:

| Java type | Use when | Notes |
|---|---|---|
| `Integer` / `int` | Small-range integers | Primitive `int` cannot hold null |
| `Long` / `long` | Larger-range integers | Still has a 64-bit limit |
| `BigInteger` | Large integers | No fixed bit limit like primitives, though still bounded by resources |
| `Double` / `double` | Approximate floating-point values | Subject to binary floating-point rounding error |
| `BigDecimal` | Decimal numbers requiring precision, e.g., money | Scale and rounding should be controlled in business logic |

For money, `BigDecimal` should generally be used instead of `double`. For example:

```java
public record InvoiceRequest(BigDecimal totalAmount) {
}

InvoiceRequest invoice = mapper.readValue(
        "{\"totalAmount\":\"1250.75\"}",
        InvoiceRequest.class
);
```

`BigDecimal` preserves decimal values in decimal representation, making it better suited for financial calculations requiring controlled scale and rounding. Choosing the number of decimal places, rounding mode, and value bounds remains part of business rules.

## 9. Float-to-Integer Is a Different Kind of Coercion

Do not confuse converting a JSON string to a number with converting a JSON number that has a fractional part into an integral type.

For example:

```json
{
  "quantity": 12.8
}
```

Here, the input token is a JSON floating-point number, not a string. Jackson has `DeserializationFeature.ACCEPT_FLOAT_AS_INT` to control accepting float values when the target type is an integer. This is a separate policy from coercion from `CoercionInputShape.String`.

If the contract requires quantity to be an integer, consider disabling this feature:

```java
ObjectMapper mapper = new ObjectMapper()
        .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT);
```

Thus, two questions need to be configured separately:

- Is `"12"` (JSON string) allowed to become `Integer`? Use scalar coercion/`CoercionConfig`.
- Is `12.8` (float JSON number) allowed to become `Integer`? Use `ACCEPT_FLOAT_AS_INT`.

Separating these two policies prevents the API from accidentally accepting data with a different type or precision than specified by the contract.

## 10. Scoping Coercion to a Single Property or Data Type

A global policy should not always be applied. If only a single legacy property receives numbers as strings, you can create a dedicated input DTO or custom deserializer for that property. This limits the impact on other payloads.

One option is to keep the input as a `String` and convert it explicitly in a request conversion layer:

```java
public record LegacyOrderPayload(String quantity) {
}

public record OrderCommand(int quantity) {
}

OrderCommand toCommand(LegacyOrderPayload payload) {
    int quantity;
    try {
        quantity = Integer.parseInt(payload.quantity());
    } catch (NumberFormatException exception) {
        throw new IllegalArgumentException("quantity must be an integer", exception);
    }

    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }

    return new OrderCommand(quantity);
}
```

The benefit of this approach is that the application controls the error message, format, and validation right at the boundary. The trade-off is having to write manual conversion and error handling. Choose this approach when a legacy contract has specialized rules or when you do not want to relax coercion across the entire mapper.

## 11. Policy Selection Table

| Requirement | Suitable approach |
|---|---|
| Accept valid numeric strings for numeric fields | Keep appropriate coercion or set `CoercionAction.TryConvert` |
| Require JSON numbers for the integer group | `coercionConfigFor(LogicalType.Integer)` with `String -> Fail` |
| Require JSON numbers for the decimal group | `coercionConfigFor(LogicalType.Float)` with `String -> Fail` |
| Reject strings for only one Java type | `coercionConfigFor(Integer.class)` or corresponding target class |
| Reject empty/blank strings | Configure `EmptyString` and `BlankString` separately |
| Reject JSON null for primitives | `FAIL_ON_NULL_FOR_PRIMITIVES` |
| Reject JSON floats into integral types | `ACCEPT_FLOAT_AS_INT` |
| Only one legacy DTO accepts numeric strings | Dedicated String DTO or custom deserializer |
| Check positive numbers, bounds, scale | Bean Validation or domain validation after deserialization |

## 12. Key Takeaways

Jackson can convert digit-containing strings into numeric Java fields via scalar coercion. This capability is helpful for compatibility with legacy data sources, but it should be treated as an input contract decision. Invalid, out-of-range, or locale-formatted strings are not automatically fixed into numbers.

Distinguish JSON strings from JSON numbers, empty strings from JSON null, and coercion from validation. Use `CoercionConfig` from Jackson 2.12 onward to set explicit policies by logical type or Java class; use `FAIL_ON_NULL_FOR_PRIMITIVES` and `ACCEPT_FLOAT_AS_INT` for those two separate cases. For critical business data, choose the appropriate numeric type and never silently replace invalid data with default values.
