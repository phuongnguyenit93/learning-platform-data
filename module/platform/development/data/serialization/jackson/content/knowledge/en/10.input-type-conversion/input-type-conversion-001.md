# Distinguishing Syntactically Valid JSON from Target-Type-Valid Data

A JSON string can be completely valid syntactically and still fail to convert into the Java type required by the application. These are two distinct steps in the process of reading data with Jackson:

1. **Parsing:** checks whether the input text conforms to JSON grammar, then produces tokens such as object, array, string, number, boolean, and null.
2. **Data binding:** interprets those tokens according to the target Java type, locates the corresponding property, converts the value, and constructs the object.

For example, `{"age": "hai mươi"}` is syntactically valid JSON because `age` has a valid string value. However, if the Java type declares `age` as `int`, Jackson cannot convert the string `"hai mươi"` into an integer under standard rules. The error occurs at the data-binding step, not because the JSON is syntactically malformed.

In the **Input Type Conversion** chapter of Data Serialization Jackson, it is necessary to separate text validity, target-type binding capability, and business-rule validity. These three validation layers help pinpoint the exact cause of an error and choose the appropriate conversion policy.

## 1. Three Validation Layers for Input Data

A JSON request should be examined at three layers:

| Layer | Question to answer | Example errors |
|---|---|---|
| JSON syntax | Is the text valid JSON? | Missing quotation marks, misplaced comma, unclosed string. |
| Java type mapping | Can the JSON be converted into the target type? | Sending an object into an `int` field, sending an unconvertible string into a number, unrecognized property name. |
| Data/business rules | Is the mapped value allowed? | Negative age, malformed email, quantity equal to 0 when it must be greater than 0. |

Example with a target class:

```java
public class UserRequest {
    private String name;
    private int age;

    public UserRequest() {
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public int getAge() {
        return age;
    }

    public void setAge(int age) {
        this.age = age;
    }
}
```

The following inputs illustrate different scenarios:

```json
{"name":"An","age":20}
```

Syntactically valid JSON that can be mapped to `UserRequest`.

```json
{"name":"An","age":"hai mươi"}
```

Syntactically valid JSON, but the `age` value cannot be converted to `int`.

```json
{"name":"An","age":-5}
```

Syntactically valid JSON that can be mapped to `UserRequest`, but may violate business rules if age must be non-negative.

```json
{"name":"An","age":20
```

Syntactically invalid JSON because the object is not closed with `}`. Jackson cannot complete the parsing step.

## 2. JSON Parsing and Data Binding in Jackson

Jackson Core reads JSON text and produces tokens. Jackson Databind uses those tokens along with the target type to construct Java objects.

```mermaid
flowchart TD
    A[JSON text] --> B[JsonFactory / JsonParser]
    B --> C{Valid JSON syntax?}
    C -->|No| D[JsonParseException]
    C -->|Yes| E[JSON token stream]
    E --> F[ObjectMapper / Deserializer]
    F --> G{Can map to target type?}
    G -->|No| H[JsonMappingException or subclass]
    G -->|Yes| I[Java object]
    I --> J[Validation and business checks]
    J --> K{Value accepted?}
    K -->|No| L[Validation / business error]
    K -->|Yes| M[Continue processing]
```

At the parsing step, Jackson does not yet need to know whether `age` in the example must be an `int` or a `String`; the parser only identifies the token as a string. The target type is applied only when data binding processes the `age` property.

Reading JSON with `ObjectMapper`:

```java
ObjectMapper mapper = new ObjectMapper();

UserRequest request = mapper.readValue(
        "{\"name\":\"An\",\"age\":20}",
        UserRequest.class
);
```

`readValue()` typically performs both parsing and data binding in a single call. When an error occurs, the exception type and path information help identify which layer caused the error.

## 3. Syntactically Valid JSON That Does Not Match the Java Type

JSON has a few basic value categories: object, array, string, number, boolean, and null. The target Java type may require a specific shape. If a token has an incompatible shape, Jackson typically throws a mapping error.

### 3.1. Objects and arrays are not arbitrarily interchangeable

Suppose the target type is `UserRequest`:

```json
{"name":"An","age":20}
```

This is an object suitable for a POJO. However, the following JSON is an array:

```json
["An", 20]
```

It is still syntactically valid JSON, but it does not have the regular object-property shape expected by `UserRequest`. Without a corresponding delegating creator or custom deserializer, Jackson cannot map this array to `UserRequest`.

Conversely, if the target type is `List<UserRequest>`, a single JSON object does not automatically become a list either:

```json
{"name":"An","age":20}
```

To create a list, the JSON needs an array, for example:

```json
[
  {"name":"An","age":20},
  {"name":"Bình","age":25}
]
```

### 3.2. Scalars of the wrong type

The following examples may all be syntactically valid JSON, yet fail to map to their corresponding target types:

| JSON value | Target Java type | Possible issue |
|---|---|---|
| `"hello"` | `Integer` | String cannot represent an integer. |
| `{}` | `String` | Object is not a string value. |
| `[]` | `User` | Array is not an object following a standard POJO structure. |
| `true` | `LocalDate` | Boolean is not a valid date representation. |
| `null` | `int` | Primitives cannot hold null; default behavior may convert to the default value if the rejection feature is not enabled. |

In some cases, Jackson can perform coercion—converting between scalar forms. Therefore, one should not assume every mismatch between string and number will always throw an error. The outcome depends on the target type, Jackson version, coercion configuration, and the specific deserializer.

### 3.3. Numeric strings and JSON numbers are two different tokens

Both of the following JSON payloads are valid:

```json
{"age": 20}
```

```json
{"age": "20"}
```

The first token is a number; the second token is a string. Jackson may convert a numeric string to an integer depending on the current coercion configuration. However, the API contract should clearly specify the data type being sent. If a field is defined as a number, clients should send a number rather than relying on implicit conversion from a string.

## 4. Common Errors When Reading JSON

Jackson provides specific exceptions to distinguish syntax errors from mapping errors. Some commonly encountered types:

| Exception | Error layer | Example |
|---|---|---|
| `JsonParseException` | Parsing | JSON missing braces, unclosed string, invalid token. |
| `MismatchedInputException` | Databinding | Object/array/scalar does not match the target type. |
| `InvalidFormatException` | Databinding | Value has a scalar shape but cannot be converted to the target type's format, e.g., string `"abc"` for an integer. |
| `UnrecognizedPropertyException` | Databinding | JSON contains a property not recognized by the target class and the configuration rejects unknown fields. |
| `JsonMappingException` | General databinding | Other mapping errors, usually accompanied by the path to the offending property or element. |

`JsonProcessingException` is a common high-level exception class when handling JSON; `JsonParseException` and mapping exceptions reside within Jackson's exception hierarchy. When handling errors, preserve the error type and path information rather than only logging a generic message such as "Invalid JSON".

Example of catching errors:

```java
try {
    UserRequest request = mapper.readValue(json, UserRequest.class);
} catch (JsonParseException ex) {
    // Malformed JSON syntax.
    System.err.println("Invalid JSON syntax: " + ex.getOriginalMessage());
} catch (MismatchedInputException ex) {
    // Token or data shape does not match target type.
    System.err.println("Input shape mismatch: " + ex.getOriginalMessage());
} catch (JsonMappingException ex) {
    // Other mapping error.
    System.err.println("JSON mapping failed: " + ex.getOriginalMessage());
}
```

In real-world applications, do not return raw internal messages or stack traces to clients. Translate errors into appropriate API error messages and log details on the server side according to security policies.

## 5. Properties That Do Not Exist in the Target Type

A JSON object may contain syntactically valid properties that have no corresponding property in the Java class.

Example JSON:

```json
{
  "name": "An",
  "age": 20,
  "isAdmin": true
}
```

If `UserRequest` does not have an `isAdmin` property, Jackson normally treats it as an unknown property. With `FAIL_ON_UNKNOWN_PROPERTIES` enabled, deserialization throws `UnrecognizedPropertyException`.

You can keep strict mode:

```java
mapper.enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

Or ignore unknown fields:

```java
mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
```

An option scoped to a specific class is:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public class UserRequest {
    // Supported properties
}
```

Ignoring unknown properties can be useful when compatibility with clients sending additional new fields is needed. However, it can also hide typos in property names, such as a client sending `usernmae` instead of `username`. For internal APIs or contracts requiring strictness, strict mode helps catch errors earlier.

## 6. Value Conversion Depends on Coercion Configuration

Jackson has coercion rules for certain conversions between JSON tokens and Java types. These rules can allow or reject conversions such as:

- String to integer/float.
- Number to string.
- Empty string to null or a default value for certain types.
- Scalar to a single-element collection under certain configurations.

Do not rely on implicit coercions when the data contract needs to be explicit. With Jackson 2.12 and later, `CoercionConfig` enables control by logical type group and input shape.

Example of rejecting strings when an integer type is expected:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.cfg.CoercionAction;
import com.fasterxml.jackson.databind.cfg.CoercionInputShape;
import com.fasterxml.jackson.databind.type.LogicalType;

ObjectMapper mapper = new ObjectMapper();
mapper.coercionConfigFor(LogicalType.Integer)
        .setCoercion(CoercionInputShape.String, CoercionAction.Fail);
```

With this configuration, string values such as `"20"` are not coerced into integers for the integer logical type group. JSON number `20` remains an acceptable input. The coercion API has more options, so consult the documentation for your exact Jackson version and verify the impact on the types in use.

## 7. Date/Time, Enum, and Special Types

Not every syntactically valid scalar value can be converted into a specialized Java type.

### 7.1. Date/Time

Example JSON:

```json
{"createdAt":"not-a-date"}
```

This is syntactically valid JSON because the value is a string. However, if `createdAt` is a `LocalDateTime`, that string does not follow a date/time format accepted by the deserializer. Jackson may throw a mapping/format error.

To support the Java Time API, applications typically register `JavaTimeModule` compatible with the Jackson version:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JavaTimeModule());
mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
```

A string like `"2026-11-12T09:30:00"` can be read into `LocalDateTime` via the corresponding serializer/deserializer. The exact format depends on the date/time type and configuration. `LocalDateTime` contains no timezone; `Instant` represents a point in time in UTC. Choose the target type according to the actual semantics of the data.

### 7.2. Enum

Suppose we have an enum:

```java
public enum Status {
    NEW,
    ACTIVE,
    DISABLED
}
```

JSON `{"status":"ACTIVE"}` can map to `Status.ACTIVE`. JSON `{"status":"RUNNING"}` is still syntactically valid but matches no enum constant; Jackson typically reports an error stating that the value cannot be converted.

If the API needs to accept case-insensitive values, you can enable the appropriate feature:

```java
mapper.enable(MapperFeature.ACCEPT_CASE_INSENSITIVE_ENUMS);
```

Do not automatically ignore unknown enums if that value carries critical business meaning. When an API evolves an enum, establish a clear compatibility strategy, such as an `UNKNOWN` enum constant with a custom deserializer if the contract allows.

## 8. Checking Trailing Tokens After a JSON Document

Another case is when the input text contains a valid JSON document followed by additional tokens or content:

```text
{"name":"An","age":20} {"name":"Bình","age":25}
```

Each individual object is valid JSON, but the overall string is not a single JSON document under standard contracts. Under default configuration, some value-reading overloads may stop after the first document and not reject trailing tokens.

If the API requires strictly one document and must reject trailing data, enable:

```java
mapper.enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
```

This feature instructs Jackson to verify that no JSON tokens remain after reading the root value. This helps detect cases where a client appends an extra document or unexpected tokens. For streaming protocols with consecutive documents, use the appropriate streaming API instead of enabling the single-document-only rule.

## 9. Inspecting JSON Structure with `JsonNode` Before Converting to DTO

When you need to validate the data shape before data binding, you can read the JSON into a tree using `readTree()`:

```java
JsonNode root = mapper.readTree(json);

if (!root.isObject()) {
    throw new IllegalArgumentException("Expected a JSON object");
}

JsonNode ageNode = root.get("age");
if (ageNode == null || !ageNode.isIntegralNumber()) {
    throw new IllegalArgumentException("age must be an integer JSON number");
}

UserRequest request = mapper.treeToValue(root, UserRequest.class);
```

`JsonNode` allows explicit inspection of tokens and structure before converting to a DTO. This approach is useful when the API needs per-field error reporting or accepts multiple input forms with custom rules. However, if only standard DTO mapping is needed, reading a tree and then converting adds an extra step and intermediate structure; `readValue()` can be used directly.

Some commonly used inspection methods:

| Method | Check |
|---|---|
| `isObject()` | Node is a JSON object. |
| `isArray()` | Node is a JSON array. |
| `isTextual()` | Node is a JSON string. |
| `isNumber()` | Node is a numeric value. |
| `isIntegralNumber()` | Node is a JSON integer number. |
| `isBoolean()` | Node is a JSON boolean. |
| `isNull()` | Node is JSON null. |
| `has("field")` | Whether the object has the field name. |
| `hasNonNull("field")` | Field exists and does not have a null value. |

`get("field")` returns null when the field does not exist, whereas a JSON null node is a `NullNode`. This difference can be used to distinguish a missing field from a field that is present with a null value.

## 10. Successful Mapping Does Not Mean Business-Valid Data

Consider the following JSON:

```json
{
  "name": "An",
  "age": -10
}
```

Jackson can construct `UserRequest` successfully because `name` is a string and `age` is an integer. However, if the system requires age to be non-negative, the data is still invalid.

Use Bean Validation to express constraints:

```java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

public record UserRequest(
        @NotBlank String name,
        @Min(0) int age
) {
}
```

In Spring MVC:

```java
@PostMapping("/users")
public UserResponse create(@Valid @RequestBody UserRequest request) {
    return userService.create(request);
}
```

Jackson handles parsing and binding. Bean Validation checks constraints on the object after construction. The service/domain layer continues checking permissions and state-dependent rules. For example, age may be non-negative while the birth date still fails a specific policy; or a customer ID may be properly formatted yet not exist.

## 11. Handling Errors at the API Boundary

For REST APIs, input errors can be standardized to `400 Bad Request`, but the message should accurately reflect the issue:

- Malformed JSON syntax: ask the client to send valid JSON text.
- Wrong shape or type: state the field and expected type, e.g., `age` must be an integer.
- Unknown property: name the unsupported field if the API policy is strict.
- Validation: return the list of fields and violated constraints.

Do not return stack traces, internal class names, file paths, or sensitive content from exceptions. On the server side, logs can record the exception type, property path, request ID, and details needed for investigation; avoid logging the entire body if it contains passwords, tokens, or personal data.

## 12. Choosing the Right Tool for Each Problem

| Problem | Tool or approach |
|---|---|
| Malformed JSON text | `JsonParser`/`ObjectMapper`; handle `JsonParseException`. |
| Object/array/scalar does not match target type | Specify the right `JavaType`/`Class`; handle mapping errors. |
| Numeric strings or unwanted coercion | Configure coercion explicitly; require clients to send the right JSON type. |
| JSON field not present in DTO | Choose strict or `FAIL_ON_UNKNOWN_PROPERTIES`/`@JsonIgnoreProperties` per contract. |
| Unconvertible date/time string or enum | Use supported modules/formats and enum values. |
| Trailing tokens after a JSON document | `FAIL_ON_TRAILING_TOKENS` if only a single document is allowed. |
| Need structural inspection before binding | `JsonNode` with `readTree()`. |
| Correct type but outside allowed domain | Bean Validation and business validation. |

Syntactically valid JSON only proves that the text follows JSON grammar. It does not prove that the data fits the target Java type, and certainly does not prove that the data satisfies business rules. When reading data with Jackson, determine whether the error occurred during parsing, data binding, or validation; provide an explicit target type, configure coercion intentionally, and translate errors into safe, clear API responses.
