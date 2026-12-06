# Handling Numbers Sent to String or Boolean Fields

JSON has its own data types: string, number, boolean, object, array, and null. When Jackson maps JSON into Java, the type of an input value sometimes differs from the type of the target property. For example, a payload may send the number `123` to a Java `String` property, or send the number `1` to a Java `boolean` property.

Jackson can perform certain scalar coercions to support such data. However, automatic conversion can mask API contract errors or alter the meaning of data. It is important to understand the difference between JSON numbers and JSON strings, know when Jackson permits coercion, and configure strict mode when the system requires exact types.

## 1. JSON Types and Java Types Are Not the Same

Consider this payload:

```json
{
  "code": 123,
  "enabled": 1
}
```

In JSON:

- `123` is a number.
- `1` is also a number.
- Neither is a string because there are no quotation marks.
- `true` and `false` are the two JSON boolean values.

If the Java class declares:

```java
public class FeatureRequest {
    private String code;
    private Boolean enabled;

    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }
}
```

then the target types do not strictly match the input JSON types:

| Input JSON | Target Java type | Does it convert? |
|---|---|---|
| `123` (number) | `String` | Jackson can normally convert scalar numbers to strings |
| `12.5` (number) | `String` | Jackson can normally convert scalar numbers to strings |
| `1` (integer) | `Boolean` | May be coerced depending on configuration/version |
| `0` (integer) | `Boolean` | May be coerced depending on configuration/version |
| `true` (boolean) | `Boolean` | Direct mapping |
| `"123"` (string) | `String` | Direct mapping |
| `"1"` (string) | `Boolean` | May be coerced depending on configuration/version |

The key point is that Jackson performs type conversion during data binding. The original JSON payload still contains a number; it does not magically become a string in the JSON contract.

## 2. JSON Numbers Mapped to String

Jackson can read a scalar number value and place its textual representation into a Java `String` property.

Example:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public class StringNumberExample {
    public static class ProductRequest {
        private String productCode;

        public String getProductCode() {
            return productCode;
        }

        public void setProductCode(String productCode) {
            this.productCode = productCode;
        }
    }

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        String json = """
            {
              "productCode": 12345
            }
            """;

        ProductRequest request =
            mapper.readValue(json, ProductRequest.class);

        System.out.println(request.getProductCode());
    }
}
```

Output:

```text
12345
```

In this example, the JSON number `12345` is assigned to `productCode` as the Java string `"12345"`.

### 2.1. Re-serializing emits a JSON string

After reading a number into a String property, if you write the object back out to JSON:

```java
String output = mapper.writeValueAsString(request);
System.out.println(output);
```

The result looks like:

```json
{"productCode":"12345"}
```

The input used a number, but the output uses a string because the Java property type is `String`. Coercion can therefore change the JSON type as data passes through the application.

If the API requires `productCode` to always be a string, clients should send:

```json
{
  "productCode": "12345"
}
```

This reflects the contract accurately and avoids relying on coercion.

### 2.2. Do not use coercion to define identifier rules

Values such as customer codes, product codes, phone numbers, account numbers, or postal codes often look like numbers, yet serve as identifiers rather than quantities for arithmetic.

For example:

```json
{
  "postalCode": "00123"
}
```

If sent as a number:

```json
{
  "postalCode": 123
}
```

then the leading zeros are already lost in the payload. Jackson cannot recover that information when converting a number to a String.

Therefore, if data can contain leading zeros, letters, or does not participate in arithmetic, define it as a JSON string right at the sender.

For decimal numbers, textual representations may differ, such as `12.50`, `12.5`, or scientific notation. Do not rely on number-to-String conversion to preserve the original formatting of business data. If formatting carries meaning, send the data as a string following a published convention.

## 3. JSON Integers Mapped to Boolean

In some Jackson 2.x configurations, scalar coercion allows integers to be converted to booleans. The common convention is:

- `0` is interpreted as `false`.
- `1` is interpreted as `true`.
- Some permissive coercion paths may treat any non-zero integer as true.

Example with JSON:

```json
{
  "enabled": 1,
  "archived": 0
}
```

and Java class:

```java
public class Flags {
    private boolean enabled;
    private Boolean archived;

    public boolean isEnabled() {
        return enabled;
    }

    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }

    public Boolean getArchived() {
        return archived;
    }

    public void setArchived(Boolean archived) {
        this.archived = archived;
    }
}
```

When Jackson configuration allows the corresponding coercion, the result can be:

```text
enabled = true
archived = false
```

This is a library conversion behavior, not the JSON boolean type. Standard JSON represents booleans with `true` and `false`; using `1` and `0` is a legacy convention of certain systems.

### 3.1. Distinguishing integers and floating-point numbers

Do not assume every JSON number can convert to Boolean. Jackson parsers and configurations have separate rules for integer and float tokens; some versions/configurations allow integer coercion while still rejecting float-to-boolean.

For example:

```json
{
  "enabled": 1.0
}
```

should not be treated as equivalent to:

```json
{
  "enabled": 1
}
```

if the contract uses 0/1 integer flags. Test the actual token sent by the system and do not assume all numeric representations convert identically.

### 3.2. Primitive boolean and Boolean wrapper

Java has two commonly used types:

| Type | Can hold null? | Default value when field is unassigned |
|---|---|---|
| `boolean` | No | `false` |
| `Boolean` | Yes | `null` |

Example:

```java
public class Request {
    private boolean active;
    private Boolean verified;
}
```

If the JSON omits the `active` key, the primitive field may keep its default value `false`. If the JSON omits the `verified` key, the wrapper field may remain `null`.

When JSON contains the key with a `null` value, handling is a separate case. For primitives, Jackson may convert it to the default value or throw an error depending on features; for wrappers, the null value can be preserved.

If the application needs to distinguish clearly among "not sent", "sent false", and "sent true", `Boolean` is generally more suitable than `boolean`, though null handling must still be specified.

## 4. Distinguishing JSON Numbers from Digit-Containing Strings

The following two payloads are not the same:

```json
{"enabled": 1}
```

```json
{"enabled": "1"}
```

The first case is a JSON integer token. The second case is a JSON string token containing the character `1`.

Jackson has different coercion paths for each input shape. Under some scalar coercion configurations, strings `"true"`, `"false"`, `"1"`, or `"0"` may convert to Boolean. However, do not treat all these forms as a stable contract without explicitly specifying the version and mapper configuration.

For new APIs, require actual JSON booleans:

```json
{
  "enabled": true
}
```

If integrating with a legacy system sending `0`/`1`, explicitly define the mapping and accept only the allowed values.

## 5. Why Automatic Coercion Can Be Dangerous

Coercion aids compatibility with inconsistent data, but it can also hide client-side errors.

### 5.1. Masking type mismatches in the contract

Suppose an API expects:

```json
{
  "quantity": "12"
}
```

Yet the client sends:

```json
{
  "quantity": 12
}
```

If the mapper automatically converts the number to a string, the request may still succeed. The client never realizes it is sending the wrong type per the contract.

### 5.2. Losing meaning or formatting

Identifiers, phone numbers, area codes, and product codes may have leading zeros or special formatting. Converting a number to a String cannot restore lost characters.

### 5.3. Booleans from numbers lacking clear business meaning

If the system accepts any non-zero number as true, values like `2`, `-1`, or `99` may be interpreted as the same state. That can conceal corrupted data or mapping bugs from the source system.

If the contract allows only 0 and 1, validate exactly those two values rather than accepting a "non-zero is true" rule.

### 5.4. Output may differ in type from input

A number read into a String and re-serialized becomes a quoted string. An integer read into a Boolean and re-serialized becomes `true` or `false`. Therefore, do not assume reading and writing JSON preserves the original token types intact.

## 6. Configuring Strict Coercion in Jackson 2.12+

Starting in Jackson 2.12, the coercion configuration system allows controlling conversions by logical type and input shape. This is a clear way to reject numbers when the target is String or Boolean.

Example mapper configuration:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.cfg.CoercionAction;
import com.fasterxml.jackson.databind.cfg.CoercionInputShape;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.databind.type.LogicalType;

ObjectMapper mapper = JsonMapper.builder().build();

// Reject JSON integer/float for String properties.
mapper.coercionConfigFor(LogicalType.Textual)
    .setCoercion(CoercionInputShape.Integer, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.Float, CoercionAction.Fail);

// Accept only true JSON booleans for Boolean properties.
mapper.coercionConfigFor(LogicalType.Boolean)
    .setCoercion(CoercionInputShape.Integer, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.Float, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.String, CoercionAction.Fail);
```

After configuration:

- `{"code": 123}` for a String property will be rejected.
- `{"enabled": 1}` for a Boolean property will be rejected.
- `{"enabled": "true"}` will also be rejected because the input is a string.
- `{"enabled": true}` is still accepted because the JSON token is already boolean.

The coercion config above applies by logical type, so it affects corresponding properties handled by the mapper. If only a single field needs a different rule, consider a custom deserializer or a separate input DTO to limit the policy scope.

### 6.1. Strict coercion only for numbers, still allowing boolean strings

If the API wants to reject numbers into Boolean while still accepting `"true"` and `"false"` as strings, configure only the numeric input shapes:

```java
mapper.coercionConfigFor(LogicalType.Boolean)
    .setCoercion(CoercionInputShape.Integer, CoercionAction.Fail)
    .setCoercion(CoercionInputShape.Float, CoercionAction.Fail);
```

This configuration expresses a narrower policy. Test both number tokens and string tokens since they are two different input shapes.

### 6.2. Older versions

Coercion configuration by `LogicalType` arrived in Jackson 2.12. If the application uses an older version, this API may not be available. In that case, you can:

- Upgrade Jackson to a version compatible with the framework.
- Use a custom deserializer for the type or field requiring control.
- Receive the value in an intermediate DTO with the appropriate type, then validate and convert explicitly at the mapping layer.

Do not upgrade a single Jackson module independently without checking version alignment across Core, Databind, and the framework managing dependencies.

## 7. Explicit Conversion for 0/1 Numeric Flags

If a source system is required to send integers 0 or 1, receive them as an integer type and convert explicitly after validation.

Input DTO:

```java
public class LegacyFeatureRequest {
    private Integer enabled;

    public Integer getEnabled() {
        return enabled;
    }

    public void setEnabled(Integer enabled) {
        this.enabled = enabled;
    }
}
```

Business mapper:

```java
public boolean toBooleanFlag(Integer value) {
    if (value == null) {
        throw new IllegalArgumentException("enabled is required");
    }

    return switch (value) {
        case 0 -> false;
        case 1 -> true;
        default -> throw new IllegalArgumentException(
            "enabled must be 0 or 1"
        );
    };
}
```

This approach provides benefits:

- Accepts only the two defined values.
- Does not accidentally treat `2` or `-1` as true.
- Can return specific validation errors.
- Keeps legacy rules at the integration boundary rather than leaking into the domain model.

If the field is a decimal number or data can arrive as a string, decide explicitly whether those forms are allowed. Do not silently parse arbitrary types into integers.

## 8. Using a Custom Deserializer for Custom Rules

If the API needs to accept multiple shapes while maintaining precise control, you can write a custom deserializer.

Example accepting only JSON booleans or integers 0/1:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonDeserializer;
import com.fasterxml.jackson.databind.JsonMappingException;

import java.io.IOException;

public class StrictBooleanDeserializer
        extends JsonDeserializer<Boolean> {

    @Override
    public Boolean deserialize(
            JsonParser parser,
            DeserializationContext context) throws IOException {

        JsonToken token = parser.currentToken();

        if (token == JsonToken.VALUE_TRUE) {
            return true;
        }

        if (token == JsonToken.VALUE_FALSE) {
            return false;
        }

        if (token == JsonToken.VALUE_NUMBER_INT) {
            int value = parser.getIntValue();

            if (value == 1) {
                return true;
            }
            if (value == 0) {
                return false;
            }
        }

        throw JsonMappingException.from(
            parser,
            "Expected JSON boolean or integer 0/1"
        );
    }

    @Override
    public Boolean getNullValue(DeserializationContext context) {
        return null;
    }
}
```

Attach the deserializer to the field:

```java
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;

public class FeatureRequest {
    @JsonDeserialize(using = StrictBooleanDeserializer.class)
    private Boolean enabled;

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }
}
```

In this example, JSON booleans and integers 0/1 are accepted. Other integers, decimal numbers, and strings are rejected. If the field is required, also check for a missing key; `getNullValue` above only specifies how a null token is handled and does not turn a missing property into an error.

A custom deserializer is suitable when rules apply to a single field or domain type. For general policies across all Strings/Booleans, coercion configuration is usually easier to manage.

## 9. Inspecting Tokens Before Mapping with JsonNode

When JSON structure varies across sources or token-specific error messages are needed, you can read into a `JsonNode` first:

```java
JsonNode root = mapper.readTree(json);
JsonNode enabledNode = root.path("enabled");

if (enabledNode.isBoolean()) {
    boolean enabled = enabledNode.booleanValue();
} else if (enabledNode.isIntegralNumber()) {
    int flag = enabledNode.intValue();

    if (flag != 0 && flag != 1) {
        throw new IllegalArgumentException("enabled must be 0 or 1");
    }

    boolean enabled = flag == 1;
} else {
    throw new IllegalArgumentException(
        "enabled must be a boolean or integer 0/1"
    );
}
```

This approach clearly distinguishes boolean, integer, float, string, null, and missing tokens. The trade-off is that the application must manage field checks and mapping manually. For stable DTOs, a deserializer or coercion config is usually cleaner.

## 10. Testing Coercion Cases

Verify not only valid payloads, but also disallowed token types.

Example with the strict coercion configuration in section 6:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.databind.cfg.CoercionAction;
import com.fasterxml.jackson.databind.cfg.CoercionInputShape;
import com.fasterxml.jackson.databind.JsonMappingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.databind.type.LogicalType;
import org.junit.jupiter.api.Test;

class ScalarCoercionTest {
    private final ObjectMapper mapper = createStrictMapper();

    private static ObjectMapper createStrictMapper() {
        ObjectMapper mapper = JsonMapper.builder().build();
        mapper.coercionConfigFor(LogicalType.Textual)
            .setCoercion(CoercionInputShape.Integer, CoercionAction.Fail)
            .setCoercion(CoercionInputShape.Float, CoercionAction.Fail);
        mapper.coercionConfigFor(LogicalType.Boolean)
            .setCoercion(CoercionInputShape.Integer, CoercionAction.Fail)
            .setCoercion(CoercionInputShape.Float, CoercionAction.Fail)
            .setCoercion(CoercionInputShape.String, CoercionAction.Fail);
        return mapper;
    }

    @Test
    void acceptsCorrectJsonTypes() throws Exception {
        FeatureRequest request = mapper.readValue(
            """
            {
              "code": "123",
              "enabled": true
            }
            """,
            FeatureRequest.class
        );

        assertEquals("123", request.getCode());
        assertEquals(Boolean.TRUE, request.getEnabled());
    }

    @Test
    void rejectsNumberForStringProperty() {
        assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(
                """
                {"code": 123, "enabled": true}
                """,
                FeatureRequest.class
            )
        );
    }

    @Test
    void rejectsNumberForBooleanProperty() {
        assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(
                """
                {"code": "123", "enabled": 1}
                """,
                FeatureRequest.class
            )
        );
    }
}
```

In a complete test, `createStrictMapper()` must return the mapper configured with coercion as shown in section 6. Additional tests can be added for floats, the string `"1"`, null, and missing properties to ensure the policy is enforced consistently.

## 11. Choosing Policies Based on API Contract

| Requirement | Appropriate approach |
|---|---|
| Identifiers must be strings | Require JSON strings and reject number-to-string |
| Quantities and prices are numbers | Use an appropriate numeric type; do not switch to String just to accept data more easily |
| Standard JSON status flags | Use `true`/`false` and reject numeric coercion |
| Legacy system sends 0/1 flags | Receive Integer, validate strictly 0/1, then convert to Boolean |
| Only one field has special rules | Use a custom deserializer or intermediate DTO |
| Entire application needs strict typing | Configure coercion by logical type and run contract tests |

The guiding principle is that the DTO's Java type should reflect the true semantics of the data. `String` is for text or identifiers; `Boolean` is for two-state flags; numeric types are for computable quantities. If a legacy source sends a different type, convert at the integration boundary and validate explicitly.

## 12. Key Takeaways

- JSON number `123` differs from JSON string `"123"`; quotation marks determine the token type.
- Jackson can convert numbers into String; when re-serialized, a String property will be written as a JSON string.
- Some Jackson configurations allow integer coercion to Boolean, typically using 0=false and 1=true; do not rely on broad coercion for new contracts.
- Distinguish integer tokens from float tokens and numeric tokens from digit-containing strings.
- From Jackson 2.12, use `CoercionConfig` to reject unwanted input shapes by logical type.
- If a legacy system sends 0/1, receive an integer and validate those exact two values before converting.
- Distinguish missing fields, null, and false values; use `Boolean` when an unprovided state needs to be represented.
