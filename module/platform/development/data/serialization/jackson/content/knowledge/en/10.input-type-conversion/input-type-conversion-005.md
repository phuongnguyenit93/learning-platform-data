# Handling Empty Strings and Whitespace During Type Conversion

When Jackson reads JSON, string values are sometimes converted into other Java types. For example, a client might send a quantity as the string `"25"`, or send a search field with the value `""` or only spaces. These values are not identical, and not every Java type handles them in the same way.

In Jackson, it is necessary to distinguish:

- **Empty string:** `""`, meaning a string of length 0.
- **Whitespace-only string:** `"   "`, containing characters but no non-whitespace content.
- **String with content and leading/trailing whitespace:** `" 25 "`.
- **JSON null:** `null`, which is a distinct JSON value, not a string.
- **Missing property:** the field name does not appear in the JSON object at all.

During type conversion, these states can lead to different outcomes: preserving the string, converting to null, converting to an empty value of the target type, or throwing an error. Understanding Jackson's coercion rules helps the application clearly define accepted data and avoid silently turning invalid input into default values.

## 1. Four Input Forms to Distinguish

Consider the `quantity` property in a JSON request:

```json
{ "quantity": "25" }
```

This is a string with content. If the target Java type is `Integer`, Jackson may convert the numeric string into an integer according to active coercion rules.

The following inputs carry different meanings:

```json
{ "quantity": "" }
```

An empty string containing no characters.

```json
{ "quantity": "   " }
```

This string contains whitespace characters but no actual content.

```json
{ "quantity": null }
```

This is JSON null, not an empty string.

And finally:

```json
{}
```

The `quantity` property is completely missing. For a bean with a field initializer or constructor setting a default value, this state may preserve the initialized value.

Do not lump these states together into a generic concept of "no data". An API contract may define them differently—for instance, empty string means the user cleared the value, whitespace is trimmed to empty, null means unknown, and a missing field means leave the current value unchanged.

## 2. How Jackson Handles Strings When the Target Is String

For a Java property of type `String`, Jackson normally preserves the received string content. It does not automatically trim every string just because it has leading or trailing whitespace.

For example:

```java
public record SearchRequest(String keyword) {}
```

With these inputs:

```json
{ "keyword": "  jackson  " }
```

the `keyword` value normally remains `"  jackson  "`.

```json
{ "keyword": "   " }
```

the value remains a string containing three spaces, not automatically turned into `null` or `""`.

```json
{ "keyword": "" }
```

the value is an empty string.

If leading/trailing whitespace should be removed, define normalization explicitly. This can be done in a setter, a custom deserializer, or a request conversion layer. Trimming is an application business rule; do not assume Jackson performs it automatically for all string types.

### 2.1. Normalizing Strings with a setter

For a simple DTO, normalization can happen upon assignment:

```java
public class SearchRequest {
    private String keyword;

    public String getKeyword() {
        return keyword;
    }

    public void setKeyword(String keyword) {
        this.keyword = keyword == null ? null : keyword.strip();
    }
}
```

`strip()` was introduced in Java 11 and removes leading and trailing whitespace as defined by Unicode. If a project uses an older Java version, `trim()` can be used, though `trim()` has narrower rules and does not handle all Unicode whitespace.

After normalization:

- `"  jackson  "` becomes `"jackson"`.
- `"   "` becomes `""`.
- `""` remains `""`.
- `null` remains `null`.

If whitespace-only strings should become null, write that explicitly:

```java
public void setKeyword(String keyword) {
    if (keyword == null) {
        this.keyword = null;
        return;
    }

    String normalized = keyword.strip();
    this.keyword = normalized.isEmpty() ? null : normalized;
}
```

Do not automatically trim every String field if whitespace carries meaning in some cases, such as text content, identifiers with specific conventions, or data that must remain intact for digital signing.

## 3. Coercion When the Target Is a Numeric Type

Jackson Databind can convert certain JSON scalars into Java numeric types, depending on the target type, version, and mapper configuration. For example, a JSON string value containing a number like `"25"` can be converted into `Integer`.

```java
public record QuantityRequest(Integer quantity) {}
```

Input:

```json
{ "quantity": "25" }
```

When coercion is allowed, the result can be `Integer.valueOf(25)`. However, `""` and whitespace-only strings are not valid numeric strings under normal conversion. Jackson has separate rules to decide whether they become null, an empty value, attempt conversion, or fail.

For critical data such as quantities, prices, or pagination limits, do not rely on a general assumption that every empty string automatically becomes `0` or null. Define the policy by target type and test against the Jackson version used by the project.

## 4. CoercionConfig: Configuring Empty-String Handling

Since Jackson Databind 2.12, the coercion API allows configuring how specific input shapes are converted by logical type or specific Java type.

Key concepts:

- `CoercionInputShape`: the input shape, e.g., `EmptyString`, `EmptyArray`, `Integer`, `Float`, `Boolean`.
- `CoercionAction`: the action Jackson performs when encountering that shape.
- `LogicalType`: logical type groups such as Integer, Float, Textual, Boolean, DateTime, or POJO.
- `CoercionConfig`: coercion configuration for a type group or target type.

Common actions:

| CoercionAction | Meaning |
| --- | --- |
| `TryConvert` | Attempt conversion using the normal deserializer. |
| `AsNull` | Convert the input to the target type's null value. |
| `AsEmpty` | Use the empty value provided by the target type's deserializer. |
| `Fail` | Reject the conversion and report an error. |

For example, to turn empty strings into null when reading integer types:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.cfg.CoercionAction;
import com.fasterxml.jackson.databind.cfg.CoercionInputShape;
import com.fasterxml.jackson.databind.type.LogicalType;

ObjectMapper mapper = new ObjectMapper();

mapper.coercionConfigFor(LogicalType.Integer)
        .setCoercion(CoercionInputShape.EmptyString, CoercionAction.AsNull);
```

After this configuration, empty strings are treated as null for the integer logical type group per the configured coercion. The exact subsequent result also depends on the target Java type: `Integer` can hold null, whereas `int` is primitive and cannot hold null.

### 4.1. Configuring for a specific Java type

If you only want to apply this to a specific target type, configure by class:

```java
mapper.coercionConfigFor(Integer.class)
        .setCoercion(CoercionInputShape.EmptyString, CoercionAction.AsNull);
```

Scoping configuration by type limits impact. For instance, an API may accept an empty string as null for `Integer` while requiring `BigDecimal` to receive a valid numeric value.

### 4.2. Whitespace-only strings

The empty string `""` and whitespace-only string `"   "` are two different input shapes. Newer Jackson versions support configuring blank-string handling via `acceptBlankAsEmpty` in coercion configuration. For example, default configuration for a mapper:

```java
mapper.coercionConfigDefaults()
        .setAcceptBlankAsEmpty(true);
```

This setting instructs Jackson to treat whitespace-only strings as empty when applying corresponding coercion rules. Check the API of the Jackson version in use because coercion capabilities and application details can differ across versions.

If strict behavior is needed, set `setAcceptBlankAsEmpty(false)` or configure `CoercionAction.Fail` for `EmptyString` on the appropriate logical type/target type. Do not enable a global blank-string policy if some text fields must preserve whitespace.

## 5. Choosing AsNull, AsEmpty, or Fail?

The three commonly used actions represent three different data contracts.

### 5.1. AsNull: treating empty strings as null

```java
mapper.coercionConfigFor(LogicalType.Integer)
        .setCoercion(CoercionInputShape.EmptyString, CoercionAction.AsNull);
```

Appropriate when a numeric field is optional and a client sending an empty string is understood as providing no value. For wrapper `Integer`, the result can be null. For primitive `int`, Jackson must apply its null-handling rules for primitives; depending on features and target type, it may receive the primitive default value or be rejected.

### 5.2. AsEmpty: using the target type's empty value

```java
mapper.coercionConfigFor(LogicalType.Integer)
        .setCoercion(CoercionInputShape.EmptyString, CoercionAction.AsEmpty);
```

`AsEmpty` asks the deserializer to provide an empty value for the target type. For numeric types, the empty value may be zero depending on implementation; for other types, the meaning of empty value may differ. Do not assume `AsEmpty` always produces the string `""` or always returns null.

### 5.3. Fail: rejecting empty strings

```java
mapper.coercionConfigFor(LogicalType.Integer)
        .setCoercion(CoercionInputShape.EmptyString, CoercionAction.Fail);
```

This policy is suitable when a numeric field, if present, must contain a valid numeric value. An input of `""` triggers a conversion error instead of being silently interpreted as null or zero.

## 6. Distinguishing Coercion from Legacy Features

Jackson has several features serving specific empty-input cases. They are not completely equivalent to coercion config.

### 6.1. ACCEPT_EMPTY_STRING_AS_NULL_OBJECT

`DeserializationFeature.ACCEPT_EMPTY_STRING_AS_NULL_OBJECT` allows an empty String to be accepted as null when deserializing certain object/structured types. This feature is typically associated with POJOs or structured types, not as a general rule for all scalars like numbers, booleans, and Strings.

```java
import com.fasterxml.jackson.databind.DeserializationFeature;

mapper.enable(DeserializationFeature.ACCEPT_EMPTY_STRING_AS_NULL_OBJECT);
```

Do not rely on this feature expecting every numeric property to handle `""` in a specific way. For scalar coercion, configure `CoercionConfig` by logical type or class.

### 6.2. ALLOW_COERCION_OF_SCALARS

`MapperFeature.ALLOW_COERCION_OF_SCALARS` relates to permitting certain scalar conversions beyond natural JSON types. If the application needs strict control over input types, consider disabling unwanted coercion and setting explicit rules per type.

CoercionConfig provides more specific expression for each input shape and logical type. When using both legacy features and coercion config, check precedence order and behavior for the project's Jackson version.

## 7. Boolean, Enum, and Other Types

Empty strings or whitespace do not affect only numeric types. Other scalar types also have their own rules:

- **Boolean:** `"true"` or `"false"` may be converted depending on coercion; `""` is not a normal valid boolean value.
- **Enum:** empty or blank strings may be handled per coercion and enum-specific features; do not assume it automatically selects a default enum.
- **Date/Time:** an empty string is not a valid date/time. To treat it as null or empty, configure explicitly and check the Java Time module in use.
- **POJO:** `ACCEPT_EMPTY_STRING_AS_NULL_OBJECT` or coercion config can affect whether an empty string is used as null for an object.
- **Collection/Map:** JSON arrays/objects have a different structure from an empty string. If receiving an empty string for a collection type, specify clearly whether to reject or convert to an empty collection.

For critical business types, prefer explicit input contracts and specific validation. Successful coercion only indicates Jackson produced a Java value, not that the value is valid under business rules.

## 8. Normalizing Whitespace with a Custom Deserializer

If trimming applies only to certain String fields or blank strings must become null, a custom deserializer is an option. The following example uses Java 11 or later:

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.DeserializationContext;
import com.fasterxml.jackson.databind.JsonDeserializer;
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;

import java.io.IOException;

public class TrimmedStringDeserializer extends JsonDeserializer<String> {
    @Override
    public String deserialize(JsonParser parser,
                              DeserializationContext context) throws IOException {
        String value = parser.getValueAsString();
        if (value == null) {
            return null;
        }

        String normalized = value.strip();
        return normalized.isEmpty() ? null : normalized;
    }
}
```

Attach the deserializer to the property:

```java
public class SearchRequest {
    @JsonDeserialize(using = TrimmedStringDeserializer.class)
    private String keyword;

    public String getKeyword() {
        return keyword;
    }

    public void setKeyword(String keyword) {
        this.keyword = keyword;
    }
}
```

With this configuration, `"  jackson  "` becomes `"jackson"`; empty or whitespace-only strings become null. The deserializer applies only to the annotated property, avoiding changing every String field in the application.

If empty strings should be preserved while only trimming whitespace, return `normalized` instead of converting empty strings to null. To apply the rule globally to all Strings, a custom deserializer can be registered via a module, though the impact on fields that must preserve literal text should be carefully considered.

## 9. Example Configuring a DTO with Clear Rules

Suppose an API receives a product filter:

```java
import com.fasterxml.jackson.annotation.JsonSetter;
import com.fasterxml.jackson.annotation.Nulls;
import com.fasterxml.jackson.databind.annotation.JsonDeserialize;

public class ProductFilter {
    @JsonDeserialize(using = TrimmedStringDeserializer.class)
    private String keyword;

    @JsonSetter(nulls = Nulls.SKIP)
    private Integer pageSize = 20;

    public String getKeyword() {
        return keyword;
    }

    public void setKeyword(String keyword) {
        this.keyword = keyword;
    }

    public Integer getPageSize() {
        return pageSize;
    }

    public void setPageSize(Integer pageSize) {
        this.pageSize = pageSize;
    }
}
```

The rules are specifically designed:

- `keyword` is trimmed; blank strings are normalized to null.
- `pageSize` keeps default 20 if the property is missing.
- `pageSize` also keeps default 20 if JSON sends null because null setter assignment is skipped.
- If `pageSize` is a numeric string, conversion behavior depends on the mapper's coercion config.
- If `pageSize` is an empty string, the application needs to explicitly configure `AsNull`, `AsEmpty`, or `Fail` for the integer type according to the desired contract.

In a real codebase, split the deserializer class and DTO into separate Java files. The snippet above illustrates how mechanisms can be combined, not a default policy suitable for every API.

## 10. Behavior Selection Table

| Input | Target type String | Target type Integer (coercion-dependent) | Meaning to define |
| --- | --- | --- | --- |
| Missing property | No assignment; default may be kept | No assignment; default may be kept | Field not provided |
| `""` | Empty string | May be AsNull, AsEmpty, Fail, or TryConvert | Empty string |
| `"   "` | Whitespace string kept unless normalized | Depends on blank-string coercion and version/config | Whitespace only |
| `" 25 "` | Kept as-is unless trimmed | May convert to number if deserializer accepts numeric strings with whitespace | String with content and whitespace |
| `null` | null | null for wrapper; primitive needs separate policy | JSON null |
| `25` | May convert to string depending on coercion/config | Natural integer | JSON number |

Do not rely on a single generic default table to deduce behavior across all Jackson versions. When upgrading versions, review coercion config and write tests for key inputs such as `""`, `" "`, `null`, valid numeric strings, and malformed numeric strings.

## 11. Key Takeaways

- `""`, `"   "`, `null`, and a missing property are four distinct states.
- Jackson does not automatically trim every String value; if trimming is needed, specify it via a setter, custom deserializer, or data normalization layer.
- When converting strings to numbers or other scalar types, empty/blank string behavior depends on logical type, coercion config, version, and target Java type.
- `CoercionAction.AsNull`, `AsEmpty`, `TryConvert`, and `Fail` represent different policies.
- `CoercionConfig` can be configured by logical type or class; blank strings may need separate configuration via `acceptBlankAsEmpty` on supported versions.
- `ACCEPT_EMPTY_STRING_AS_NULL_OBJECT` targets certain object/structured types and does not replace coercion config for all scalars.
- Coercion only converts data; business validation must still inspect values after deserialization.

When designing an API, document the meaning of empty strings and whitespace for each field. Choose the right conversion policy, limit configuration scope, and test both empty strings and blank strings to prevent invalid data from silently turning into null or unintended default values.
