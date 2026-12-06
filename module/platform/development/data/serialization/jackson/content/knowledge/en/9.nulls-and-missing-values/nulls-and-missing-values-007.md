# Applying JsonInclude for Null, Empty, and Default Values

When serializing a Java object into JSON, Jackson can include every property in the output, including properties currently holding `null`, empty strings, empty collections, or default values such as `0` and `false`. In many APIs, we want to omit certain values to keep the JSON concise or to accurately reflect the data contract.

Jackson provides the **`@JsonInclude`** annotation to specify when a property is included in JSON. This annotation can be applied at the class level or per property; `ObjectMapper` configuration can also set a default policy for the entire application. Beyond deciding whether to emit a property, Jackson also allows specifying how elements inside a collection, array, or Map are filtered.

The key point is to clearly distinguish `null`, empty values, and default values. They are not synonymous, and each `JsonInclude.Include` mode has its own criteria.

## 1. What Is JsonInclude Used For?

`@JsonInclude` belongs to Jackson Annotations. It controls **serialization**: whether a property or the content inside a property is written to JSON.

For example, a DTO has several optional properties:

```java
public class Profile {
    private String name;
    private String nickname;
    private List<String> roles;
    private Integer age;
    private boolean active;

    // Constructor, getters, and setters
}
```

If `nickname` is `null`, `roles` is an empty list, `age` is `null`, and `active` is `false`, the default output may include all of those properties:

```json
{
  "name": "An",
  "nickname": null,
  "roles": [],
  "age": null,
  "active": false
}
```

If you want to omit `null` properties, you can add:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class Profile {
    // Properties and accessors
}
```

Then `nickname` and `age` do not appear in the JSON. `roles` remains `[]` and `active` remains `false`, because those two values are not `null`.

### 1.1. JsonInclude only controls output

`@JsonInclude` is a serialization rule. It does not dictate deserialization behavior when input JSON lacks a field or contains a `null` value.

For example, if `nickname` is omitted from JSON due to `NON_NULL`, when reading that JSON back, Jackson does not automatically infer that `nickname` must receive a business default value. Behavior when a field is missing also depends on constructors, setters, field initializers, and deserialization configuration.

If you need to specify how `null` is handled when reading JSON, look into `@JsonSetter`, `Nulls`, creator properties, and the corresponding `DeserializationFeature` settings. Do not use `@JsonInclude` as a validation or defaulting mechanism for input.

## 2. JsonInclude.Include Modes

`JsonInclude.Include` provides the following commonly used modes:

| Mode | Condition to include property in JSON |
|---|---|
| `ALWAYS` | Always include, even when the value is `null` or empty. |
| `NON_NULL` | Include only when the value is not `null`. |
| `NON_ABSENT` | Omit `null` or absent values, especially useful with reference types such as `Optional`. |
| `NON_EMPTY` | Omit `null`, absent, and empty values such as empty strings, empty arrays, empty collections, or empty Maps. |
| `NON_DEFAULT` | Omit values considered default according to Jackson's rules. |
| `CUSTOM` | Use a custom filter to decide which values are excluded. |
| `USE_DEFAULTS` | Use the default policy from a higher configuration level. |

### 2.1. ALWAYS: always emit the property

`ALWAYS` is the common default mode when no other inclusion policy is set. `null` values are still represented as JSON `null`:

```java
@JsonInclude(JsonInclude.Include.ALWAYS)
private String middleName;
```

Example output:

```json
{
  "middleName": null
}
```

This mode is useful when the API contract requires the key to always be present, even when there is no data yet. Some clients explicitly distinguish between an absent key and a key present with a `null` value.

### 2.2. NON_NULL: omit null values

`NON_NULL` only checks whether the property value is `null`:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class UserResponse {
    private String name;
    private String avatarUrl;
    private Integer age;

    // Constructor, getters, and setters
}
```

If `avatarUrl` and `age` are `null`, they are omitted from the output. However, the string `""`, list `[]`, number `0`, and boolean `false` are still emitted.

Example:

```json
{
  "name": "An",
  "avatarUrl": "",
  "age": 0
}
```

This is a suitable choice when you want to omit fields without data while preserving empty values or meaningful `false`/`zero` values.

### 2.3. NON_ABSENT: omit null and absent values

`NON_ABSENT` extends the meaning of `NON_NULL` to reference types that have an absent state. A typical example is `Optional` when the application uses the module supporting JDK 8 types:

```java
public class UserResponse {
    @JsonInclude(JsonInclude.Include.NON_ABSENT)
    private Optional<String> nickname;

    // Constructor, getters, and setters
}
```

With the module supporting `Optional`, `Optional.empty()` is treated as absent and can be omitted from JSON. `Optional.of("An")` is still serialized as the corresponding value.

For Jackson to handle JDK 8 types such as `Optional`, the application needs the appropriate module, typically `jackson-datatype-jdk8`:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new Jdk8Module());
```

In a framework application, use the mapper configured by the framework and verify that the module is present at runtime. `NON_ABSENT` does not mean every empty value is omitted; an empty string or empty collection does not automatically become absent.

### 2.4. NON_EMPTY: omit empty values

`NON_EMPTY` omits values that Jackson considers empty. Common cases include:

- `null`.
- Absent values, such as `Optional.empty()` when the supporting module is registered.
- Zero-length strings (`""`).
- Zero-length arrays.
- Collections with no elements.
- Maps with no entries.

Example:

```java
@JsonInclude(JsonInclude.Include.NON_EMPTY)
public class SearchResponse {
    private String keyword;
    private List<String> results;
    private Map<String, String> metadata;
    private String description;

    // Constructor, getters, and setters
}
```

If `keyword` is `""`, `results` is an empty list, `metadata` is an empty map, and `description` is `null`, these properties are omitted from the output.

`NON_EMPTY` does not mean omitting every value considered "not useful" by business logic. For example:

| Value | Omitted by `NON_EMPTY`? |
|---|---|
| `null` | Yes |
| `""` | Yes |
| `"   "` | No, this is still a string with characters |
| `0` | No |
| `false` | No |
| `new int[0]` | Yes |
| `List.of()` | Yes |
| `Map.of()` | Yes |
| List with one element | No |

In particular, a whitespace-only string such as `"   "` is still not empty in the technical sense. If you want to trim or omit whitespace-only strings, normalize the data at the appropriate layer or use a custom filter.

In modern Jackson versions, `NON_EMPTY` focuses on null/absent values and empty containers/strings. Do not use it expecting it to automatically omit `0` or `false`; if you need to omit default values, look at `NON_DEFAULT`.

### 2.5. NON_DEFAULT: omit default values

`NON_DEFAULT` is used to exclude values considered default. Common Java default values:

| Type | Default value |
|---|---|
| `boolean` | `false` |
| `byte`, `short`, `int`, `long` | `0` |
| `float`, `double` | `0.0` |
| `char` | `\u0000` |
| Reference types | `null` |

Example:

```java
@JsonInclude(JsonInclude.Include.NON_DEFAULT)
public class FeatureSettings {
    private boolean enabled;
    private int retryCount;
    private String label;

    // Constructor, getters, and setters
}
```

If `enabled` is `false`, `retryCount` is `0`, and `label` is `null`, these properties can be omitted from JSON. When `enabled` is `true` or `retryCount` is greater than `0`, they are included.

**Note on scope of application:** `NON_DEFAULT` at the class level can determine defaults by instantiating a default instance of the POJO and comparing property values against that instance. As a result, custom initializers inside the class can also be treated as defaults:

```java
@JsonInclude(JsonInclude.Include.NON_DEFAULT)
public class RetryPolicy {
    private int maxAttempts = 3;
    private boolean enabled = true;

    public RetryPolicy() {
    }

    // Getters and setters
}
```

If an instance has `maxAttempts = 3` and `enabled = true`, those values may be omitted because they match the values on the default instance. How defaults are determined at the class level depends on the ability to create a default instance and the POJO's structure.

When `NON_DEFAULT` is placed globally or on an individual property, Jackson compares against the type's default (for example `null`, zero, `false`), not necessarily the custom initializer values of another instance. Therefore, distinguish where the annotation is placed when you want to omit a business-defined default value.

If a class has no default constructor or creating a default instance has side effects, do not rely on class-level default comparison without verifying the behavior of your Jackson version. You can use a custom filter or represent defaults explicitly at the model layer.

### 2.6. CUSTOM: define a custom exclusion condition

When standard modes do not satisfy business rules, you can use `CUSTOM` with `valueFilter`. Jackson instantiates the filter and uses `equals()` to determine which values are excluded.

For example, the application wants to omit `retryCount` when its value equals `0`:

```java
public class ZeroFilter {
    @Override
    public boolean equals(Object other) {
        return Integer.valueOf(0).equals(other);
    }
}

public class JobStatus {
    @JsonInclude(
        value = JsonInclude.Include.CUSTOM,
        valueFilter = ZeroFilter.class
    )
    private Integer retryCount;

    // Getters and setters
}
```

If `retryCount` equals `0`, the filter returns `true` on comparison and Jackson omits the property. If the value is non-zero, the property is kept. Filters should have no mutable state and should have clear, stable `equals()` behavior.

`CUSTOM` also supports `contentFilter` to filter elements or values inside a container. Choose `valueFilter` or `contentFilter` depending on whether you want to exclude the entire property or only child values.

### 2.7. USE_DEFAULTS: inherit policy from another level

`USE_DEFAULTS` instructs Jackson to use the inclusion policy from the default configuration or an enclosing configuration level. It is useful when a property or class wants to revert to the globally configured policy.

For example, the mapper sets a default of `NON_NULL`, and a property needs to use the inherited default policy:

```java
@JsonInclude(JsonInclude.Include.USE_DEFAULTS)
private String optionalNote;
```

`USE_DEFAULTS` does not mean `ALWAYS`; it means not specifying a separate inclusion policy at that location.

## 3. Distinguishing Value Inclusion and Content Inclusion

`@JsonInclude` has two important attributes:

- `value`: decides whether to include the property itself in JSON.
- `content`: decides whether to keep the values inside the property, such as collection/array elements or Map values.

These two policies are independent. A list may be non-empty so the property is emitted, yet still contain `null` elements that need to be removed.

### 3.1. Omitting the entire collection when empty

```java
@JsonInclude(JsonInclude.Include.NON_EMPTY)
private List<String> tags;
```

If `tags` is `null` or an empty list, the `tags` key is omitted. If the list has elements, the property is kept.

### 3.2. Keeping the collection while filtering null elements

```java
@JsonInclude(
    value = JsonInclude.Include.ALWAYS,
    content = JsonInclude.Include.NON_NULL
)
private List<String> tags;
```

With data:

```java
tags = Arrays.asList("java", null, "jackson");
```

Jackson keeps the property and removes `null` elements from the collection content. The output looks like:

```json
{
  "tags": ["java", "jackson"]
}
```

If the list is empty, the key is still emitted as `"tags": []` because `value` is `ALWAYS`.

### 3.3. Combining omitting empty containers and filtering null elements

```java
@JsonInclude(
    value = JsonInclude.Include.NON_EMPTY,
    content = JsonInclude.Include.NON_NULL
)
private List<String> tags;
```

Result:

| Java value | JSON |
|---|---|
| `null` | Omit `tags` key |
| Empty list | Omit `tags` key |
| `Arrays.asList("java", null)` | `"tags": ["java"]` |
| `List.of("java", "jackson")` | `"tags": ["java", "jackson"]` |

For `Map`, `content` applies to entry values, not keys:

```java
@JsonInclude(
    value = JsonInclude.Include.NON_EMPTY,
    content = JsonInclude.Include.NON_NULL
)
private Map<String, String> metadata;
```

An empty Map is omitted; entries with `null` values are filtered out; keys with non-null values are kept.

## 4. Placing JsonInclude at Different Scopes

Jackson allows placing inclusion policies at multiple levels. Choose an appropriate scope to avoid overly broad configuration.

### 4.1. Property level

Place the annotation directly on a field or accessor when only one property needs a specific policy:

```java
public class UserResponse {
    private String name;

    @JsonInclude(JsonInclude.Include.NON_EMPTY)
    private String nickname;

    @JsonInclude(JsonInclude.Include.NON_NULL)
    private String avatarUrl;
}
```

Property scope is appropriate when each field has a different meaning. For example, an empty `nickname` does not need to be displayed, whereas an avatar URL only needs to be omitted when `null`.

### 4.2. Class level

Place the annotation on a class to apply a default policy to the class's properties:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class UserResponse {
    private String name;
    private String nickname;
    private String avatarUrl;

    @JsonInclude(JsonInclude.Include.ALWAYS)
    private String statusMessage;
}
```

Regular properties follow the class-level policy. `statusMessage` has its own policy so it always appears, even when `null`. When multiple configuration levels exist, check specific annotations and mapper configuration to verify the effective policy.

### 4.3. ObjectMapper level for the entire application

Default inclusion can be configured on the mapper:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.setDefaultPropertyInclusion(
    JsonInclude.Value.construct(
        JsonInclude.Include.NON_NULL,
        JsonInclude.Include.ALWAYS
    )
);
```

The first argument is the default value inclusion; the second argument is the default content inclusion. In the example, `null` properties are omitted, while collection/Map contents are not filtered by the default content policy.

In a framework application, configure the mapper during startup or use the Jackson configuration mechanism provided by the framework. Avoid mutating a shared mapper after it has begun serializing/deserializing.

### 4.4. Dedicated configuration for a Java type

If you want to apply a policy to a specific type without annotating the class, you can use `configOverride`:

```java
mapper.configOverride(AuditEvent.class)
    .setInclude(
        JsonInclude.Value.construct(
            JsonInclude.Include.NON_EMPTY,
            JsonInclude.Include.ALWAYS
        )
    );
```

This is useful when you do not own the source class or want to keep models independent of JSON configuration. Configure overrides before the mapper is used and avoid creating conflicting rules across annotations, type overrides, and default inclusion.

## 5. Comprehensive Example

Suppose an API returns profile information where:

- `null` fields do not need to be emitted.
- Empty strings and empty collections do not need to be emitted.
- `false` is a meaningful business value and must still be emitted.
- `null` elements in the tag list should be omitted.
- The `status` field must always be present so clients know the processing status.

This can be modeled as follows:

```java
@JsonInclude(JsonInclude.Include.NON_EMPTY)
public class ProfileResponse {
    private String name;

    @JsonInclude(JsonInclude.Include.NON_EMPTY)
    private String nickname;

    @JsonInclude(
        value = JsonInclude.Include.NON_EMPTY,
        content = JsonInclude.Include.NON_NULL
    )
    private List<String> tags;

    private boolean active;

    @JsonInclude(JsonInclude.Include.ALWAYS)
    private String status;

    // Constructor, getters, and setters
}
```

With data:

```java
ProfileResponse response = new ProfileResponse();
response.setName("An");
response.setNickname("");
response.setTags(Arrays.asList("java", null, "jackson"));
response.setActive(false);
response.setStatus(null);
```

Expected JSON:

```json
{
  "name": "An",
  "tags": ["java", "jackson"],
  "active": false,
  "status": null
}
```

This example demonstrates the differences among the three concepts: `nickname` is omitted because it is an empty string; the `null` element in `tags` is filtered out by `content`; `active=false` still appears because `NON_EMPTY` does not exclude default booleans; `status` remains present due to the property-level `ALWAYS` policy.

## 6. Null, Missing, and Default Values During Deserialization

When working with APIs, distinguish:

1. **Property absent from JSON:** the client did not send that key.
2. **Property with null value:** the client sent the key with JSON `null`.
3. **Property with empty value:** the client sent `""`, `[]`, or `{}`.
4. **Property with default value:** the client sent `0`, `false`, or a value the domain considers default.

`JsonInclude` only decides which cases are written to output. When reading input, the cases above can carry different meanings.

For example, `@JsonSetter` can specify how `null` is handled:

```java
public class UpdateProfileRequest {
    private String nickname = "guest";

    @JsonSetter(nulls = Nulls.SKIP)
    public void setNickname(String nickname) {
        this.nickname = nickname;
    }

    public String getNickname() {
        return nickname;
    }
}
```

With the setter configured with `Nulls.SKIP`, a `null` value from JSON does not trigger assigning `null` to the property; the existing initialized value is preserved. If the property is completely absent, the setter is also not called and the initialized value remains. This is a deserialization policy, independent of `@JsonInclude` during serialization.

Some common `Nulls` values:

| Value | Meaning when receiving JSON null |
|---|---|
| `SET` | Assigns `null` to the property (typical behavior). |
| `SKIP` | Skips assignment, keeping the current/initialized value. |
| `FAIL` | Reports an error when receiving `null`. |
| `AS_EMPTY` | Converts `null` to an empty value per the target type if possible. |
| `DEFAULT` | Uses the configuration's default policy. |

For creator-based immutable objects, missing or `null` fields are handled when Jackson prepares creator parameters. Check features such as `FAIL_ON_MISSING_CREATOR_PROPERTIES`, `FAIL_ON_NULL_CREATOR_PROPERTIES`, and `FAIL_ON_NULL_FOR_PRIMITIVES` if those values are required.

## 7. Common Misconceptions

**Using `NON_NULL` yet still seeing `""` or `[]`.** This is expected behavior: `NON_NULL` only omits `null`. Use `NON_EMPTY` if you want to omit empty strings, arrays, collections, or Maps.

**Using `NON_EMPTY` yet still seeing `0` and `false`.** These are not empty values under modern Jackson policies. If you want to omit default values, consider `NON_DEFAULT`.

**Assuming a whitespace-only string is empty.** Jackson treats `"   "` as a string with non-zero length. Trim or normalize before serialization if the contract requires it.

**Assuming `NON_EMPTY` removes null elements inside a list.** Container inclusion and content inclusion are two separate concerns. Use `content = NON_NULL` if you need to filter `null` elements.

**Assuming `NON_NULL` makes the deserializer ignore null.** This annotation controls output. To handle input `null`, use `@JsonSetter(nulls = ...)` or appropriate deserialization configuration.

**Assuming `NON_DEFAULT` always compares against object initializer values.** The rule depends on the scope of application. Class-level inclusion can compare against a default POJO instance; global/property-level inclusion uses type defaults. Choose the right scope and verify the output.

**Setting inclusion globally without checking the API contract.** Omitting `null` or default values can cause clients to misinterpret "not provided" versus "explicitly specified as null/false/0". Policies should match each field's semantics.

## 8. Process for Choosing a JsonInclude Policy

When designing a DTO or JSON response, you can follow these steps:

1. **Determine the meaning of null.** Does a `null` key need to be emitted to indicate an unset state?
2. **Determine the meaning of empty values.** Do empty strings, empty lists, and empty maps mean something different from omitting the key?
3. **Determine default values.** Are `0` or `false` valid data that must be kept? Are there business-specific defaults such as a default retry count of `3`?
4. **Choose the value inclusion mode.** Use `NON_NULL`, `NON_ABSENT`, `NON_EMPTY`, `NON_DEFAULT`, or `CUSTOM` based on specific criteria.
5. **Check container content.** If `null` elements or `null` Map values must be filtered, configure `content` separately.
6. **Choose the scope.** Place at the property if only one field needs a specific policy; class level if the whole DTO shares it; mapper/type override if it is an application-wide configuration rule.
7. **Separate serialization and deserialization.** If input has its own null/missing rules, configure `@JsonSetter`, creators, or deserialization features.
8. **Verify actual JSON.** Use the application's real mapper and test at least `null`, empty, default, valid values, and containers with `null` elements.

## Conclusion

`@JsonInclude` helps control which properties and content are emitted in JSON. `NON_NULL` omits `null`; `NON_ABSENT` also handles absent values; `NON_EMPTY` omits empty containers/strings; `NON_DEFAULT` omits default values; and `CUSTOM` enables applying custom business rules. The `value` attribute decides whether to emit the entire property, while `content` filters elements or values inside a container. When choosing a policy, keep the distinctions among `null`, missing, empty, and default clear, and remember that `JsonInclude` controls serialization rather than dictating how input is deserialized.
