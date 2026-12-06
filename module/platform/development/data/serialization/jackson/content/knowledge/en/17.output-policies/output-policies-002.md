# Controlling Output Properties with JsonInclude

When serializing a Java object into JSON, Jackson must decide which properties will appear in the result. Some APIs require keeping every key, even when the value is `null`; other APIs want to omit missing values, empty strings, or empty collections. Some cases also need to omit default values such as `0` and `false`, or apply custom rules to a specific data type.

Jackson provides the **`@JsonInclude`** annotation and inclusion configuration APIs to control whether a property is written to JSON. The policy can be placed on an individual property, an entire class, a specific Java type, or as the default for an `ObjectMapper`. For containers and reference types, you can also configure how content inside the property is filtered separately.

To use `JsonInclude` properly, first define the JSON contract: must null keys appear, what do empty values mean, are `0`/`false` valid data, and should null elements inside collections be kept?

## 1. What Does JsonInclude Control?

`@JsonInclude` belongs to Jackson Annotations. It determines **the condition under which a property is included in JSON during serialization**.

Example DTO:

```java
public class UserResponse {
    private String name;
    private String nickname;
    private String avatarUrl;
    private List<String> roles;
    private Integer age;
    private boolean active;

    // Constructor, getters, and setters
}
```

If an instance has `nickname = null`, `avatarUrl = ""`, `roles = []`, `age = null`, and `active = false`, the default JSON might contain:

```json
{
  "name": "An",
  "nickname": null,
  "avatarUrl": "",
  "roles": [],
  "age": null,
  "active": false
}
```

If `NON_NULL` is set, properties with null values are omitted, while empty strings, empty lists, and `false` are still output. If `NON_EMPTY` is set, empty strings/lists can also be omitted. To omit `false` or `0`, consider `NON_DEFAULT` or a custom filter.

`JsonInclude` does not change values inside the Java object. It only affects the generated JSON. A property omitted from output still exists in the object and can be used in application logic.

## 2. JsonInclude.Include Modes

`JsonInclude.Include` defines the inclusion criteria. Commonly used values:

| Mode | When is the property output? |
|---|---|
| `ALWAYS` | Always output, even if null or empty. |
| `NON_NULL` | Output when the value is non-null. |
| `NON_ABSENT` | Omits null and absent values of reference types such as `Optional.empty()` when a supporting module is registered. |
| `NON_EMPTY` | Omits null/absent and empty values as defined by Jackson/serializers. |
| `NON_DEFAULT` | Omits values considered defaults according to the configuration scope. |
| `CUSTOM` | Uses a custom filter to determine values to omit. |
| `USE_DEFAULTS` | Inherits the default policy from configuration applied at another level. |

### 2.1. ALWAYS: Keep the Key in All Cases

`ALWAYS` is the choice when the API contract requires the key to always be present, even when its value is null:

```java
public class UserResponse {
    @JsonInclude(JsonInclude.Include.ALWAYS)
    private String middleName;
}
```

When `middleName` is null, the output still contains:

```json
{
  "middleName": null
}
```

This is useful when clients need to distinguish between a key returned with a null value and a key that does not appear at all.

### 2.2. NON_NULL: Omit Only Null

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class UserResponse {
    private String name;
    private String nickname;
    private Integer age;
    private boolean active;
}
```

If `nickname` and `age` are null, those two keys do not appear. However, `""`, `0`, and `false` are non-null values and are still written.

Example:

```json
{
  "name": "An",
  "active": false
}
```

`NON_NULL` is suitable when you only want to omit properties with no value while preserving empty data or meaningful boolean/numeric values.

### 2.3. NON_ABSENT: Omit Absent Values Too

`NON_ABSENT` covers null and absent values of reference types. A typical case is `Optional.empty()` when the application registers the JDK 8 module:

```java
public class UserResponse {
    @JsonInclude(JsonInclude.Include.NON_ABSENT)
    private Optional<String> nickname;

    public Optional<String> getNickname() {
        return nickname;
    }
}
```

For Jackson to handle `Optional`, the application needs the `jackson-datatype-jdk8` module:

```java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new Jdk8Module());
```

With this module, `Optional.empty()` is considered absent and can be omitted; `Optional.of("An")` is serialized to its corresponding value. `NON_ABSENT` does not mean omitting every empty value: empty strings `""` and empty collections do not automatically become absent.

In framework applications, use the framework-configured mapper and confirm that the required modules are present at runtime. Avoid creating a new default mapper just to serialize one DTO because that mapper may lack modules registered in the application.

### 2.4. NON_EMPTY: Omit Empty Values

`NON_EMPTY` omits null, absent, and values Jackson considers empty. Common cases:

- Strings of length 0 (`""`).
- Arrays with no elements.
- Empty collections.
- Empty maps.
- Null or absent values.

Example:

```java
@JsonInclude(JsonInclude.Include.NON_EMPTY)
public class SearchResponse {
    private String keyword;
    private List<String> results;
    private Map<String, String> metadata;
    private String description;
}
```

If `keyword = ""`, `results = []`, `metadata = {}`, and `description = null`, those properties are omitted from JSON.

`NON_EMPTY` does not mean omitting every "insignificant" value according to business rules:

| Java Value | Omitted by NON_EMPTY? |
|---|---|
| `null` | Yes |
| `""` | Yes |
| `"   "` | No; this is still a string with characters |
| `0` | No |
| `false` | No |
| Empty array | Yes |
| Empty collection | Yes |
| Empty map | Yes |
| Collection with elements | No |

A whitespace-only string still has a length greater than 0. If the API wants to omit whitespace-only strings as well, trim or normalize the data before serializing, or define a custom filter.

`NON_EMPTY` also does not replace validation. It does not check whether a string is valid according to business rules; it only applies the emptiness criteria recognized by Jackson.

### 2.5. NON_DEFAULT: Omit Default Values

`NON_DEFAULT` omits values considered defaults. For primitive Java types, defaults are typically:

| Type | Default Value |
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
}
```

If `enabled = false`, `retryCount = 0`, and `label = null`, these properties can be omitted. If `enabled = true` or `retryCount = 3`, they are kept.

**Annotation placement scope affects how defaults are determined.** When `NON_DEFAULT` is placed at the class level, Jackson can instantiate a default POJO instance and compare the serialized object's properties against the corresponding values on that default instance. As a result, custom field initializers in the class can also be treated as defaults:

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

With the default instance, `maxAttempts = 3` and `enabled = true`. Those values can be omitted when serializing another instance with the same values.

When `NON_DEFAULT` is used at the global or property level, comparisons are typically based on type defaults such as null, zero, or false, rather than business initialization values of a POJO. Therefore, if a custom default is `3` or `true`, choose the appropriate scope or use a custom filter.

Class-level `NON_DEFAULT` requires the ability to create a suitable default instance. If a default constructor does not exist, cannot safely instantiate the object, or has side effects, consider another policy and verify the behavior with your project's Jackson version.

### 2.6. CUSTOM: Application-Defined Criteria

When standard modes are not enough, `CUSTOM` allows using a filter. Jackson calls the filter's `equals()` method to determine whether a value should be suppressed: if the filter treats the value as equal to the sentinel value, the property is omitted.

Example: omitting `retryCount` when it equals `0`:

```java
public class ZeroFilter {
    @Override
    public boolean equals(Object value) {
        return Integer.valueOf(0).equals(value);
    }
}

public class JobStatus {
    @JsonInclude(
        value = JsonInclude.Include.CUSTOM,
        valueFilter = ZeroFilter.class
    )
    private Integer retryCount;
}
```

If `retryCount` is 0, the filter returns true and the property is omitted. If the value is non-zero, the property is output. A filter should have stable `equals()` behavior, not depend on mutable state, and have a suitable constructor for Jackson to instantiate.

`CUSTOM` can also be used for `contentFilter` to filter content inside containers or reference types. Value filters and content filters are explained in the next section.

### 2.7. USE_DEFAULTS: Use Inherited Policy

`USE_DEFAULTS` does not mean always outputting the property. It tells Jackson to use the inclusion policy provided at another configuration level:

```java
@JsonInclude(JsonInclude.Include.USE_DEFAULTS)
private String note;
```

For example, if the mapper defaults to `NON_NULL`, a property using `USE_DEFAULTS` follows that default policy instead of setting `ALWAYS` or `NON_EMPTY` itself.

## 3. Distinguishing Value Inclusion and Content Inclusion

`@JsonInclude` has two independent configuration attributes:

- `value`: decides whether to output the property itself.
- `content`: decides whether to keep values inside the property, such as collection/array elements or Map values and reference types.

### 3.1. Omitting the Entire Collection When Empty

```java
@JsonInclude(JsonInclude.Include.NON_EMPTY)
private List<String> tags;
```

If `tags` is null or an empty list, the `tags` key is omitted. If the list has elements, the property is output.

### 3.2. Keeping the Property While Filtering Null Content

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

Jackson keeps the property and filters out null elements inside the collection content. The output looks like:

```json
{
  "tags": ["java", "jackson"]
}
```

If the list is empty, the key is still output as `"tags": []` because `value` is `ALWAYS`.

### 3.3. Omitting Empty Containers and Filtering Null Elements

```java
@JsonInclude(
    value = JsonInclude.Include.NON_EMPTY,
    content = JsonInclude.Include.NON_NULL
)
private List<String> tags;
```

Result:

| Java Value | JSON |
|---|---|
| `null` | Omit `tags` key |
| Empty list | Omit `tags` key |
| `Arrays.asList("java", null)` | `"tags": ["java"]` |
| `List.of("java", "jackson")` | `"tags": ["java", "jackson"]` |

For Maps, `content` applies to entry values:

```java
@JsonInclude(
    value = JsonInclude.Include.NON_EMPTY,
    content = JsonInclude.Include.NON_NULL
)
private Map<String, String> metadata;
```

An empty map is omitted; entries with null values are filtered out; entries with non-null values are kept. Content inclusion is not a way to filter Map keys.

## 4. Applying JsonInclude on a Property

Place the annotation directly on a field or accessor when only a single property needs its own policy:

```java
public class UserResponse {
    private String name;

    @JsonInclude(JsonInclude.Include.NON_EMPTY)
    private String nickname;

    @JsonInclude(JsonInclude.Include.NON_NULL)
    private String avatarUrl;

    @JsonInclude(JsonInclude.Include.ALWAYS)
    private String status;
}
```

In the example:

- `nickname` is omitted if null or an empty string.
- `avatarUrl` is only omitted if null; an empty string is still output.
- `status` is always output, even if null.
- `name` follows the mapper/class default policy.

The annotation can also be placed on a getter:

```java
public class UserResponse {
    private String nickname;

    @JsonInclude(JsonInclude.Include.NON_EMPTY)
    public String getNickname() {
        return nickname;
    }
}
```

Jackson merges fields and accessors into logical properties according to introspection rules. To avoid confusing configurations, place annotations consistently in one intentional location, especially when fields, getters, and setters are annotated together.

### 4.1. An Omitted Property Does Not Mean It Is Ignored When Reading JSON

`@JsonInclude` controls serialization. It does not automatically change deserialization behavior when input JSON lacks a key or contains null.

For example, if `nickname` is omitted from a response due to `NON_EMPTY`, that does not mean Jackson will ignore a `nickname` sent in a request. To control input, look at `@JsonProperty(access = ...)`, `@JsonSetter`, `Nulls`, or appropriate deserialization settings.

### 4.2. JsonInclude Does Not Replace JsonIgnore

The two annotations serve different purposes:

- `@JsonInclude` keeps a property when its value satisfies a condition.
- `@JsonIgnore` excludes a property from mapping according to ignore policy, regardless of its value.

If a field must never be output, use `@JsonIgnore` or an appropriate access mode. If you only want to omit the field when null/empty, use `@JsonInclude`.

## 5. Applying Policy at the Class Level

Place `@JsonInclude` on a class to apply a default policy to properties of that type:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class UserResponse {
    private String name;
    private String nickname;
    private String avatarUrl;

    @JsonInclude(JsonInclude.Include.ALWAYS)
    private String status;
}
```

Regular properties follow the class-level policy; `status` has its own configuration to always appear. This is suitable when most fields in a DTO share the same criteria.

Class-level annotations are also useful for keeping serialization policy close to the model. However, if the same model is used for multiple APIs with different contracts, a class-level annotation may not be flexible enough. In that case, consider mappers/views or separate response DTOs per contract.

## 6. Configuring Default Inclusion on ObjectMapper

If many DTOs in an application share the same policy, you can set default inclusion on the mapper instead of repeating annotations.

```java
ObjectMapper mapper = new ObjectMapper();

mapper.setDefaultPropertyInclusion(
    JsonInclude.Value.construct(
        JsonInclude.Include.NON_NULL,
        JsonInclude.Include.ALWAYS
    )
);
```

The first argument is the default inclusion for property values; the second argument is the default inclusion for content. In the example, null properties are omitted, while collection/Map contents are not filtered by a separate content policy.

You can also write this using the `JsonInclude.Value` builder style:

```java
JsonInclude.Value inclusion = JsonInclude.Value.empty()
    .withValueInclusion(JsonInclude.Include.NON_NULL)
    .withContentInclusion(JsonInclude.Include.NON_NULL);

mapper.setDefaultPropertyInclusion(inclusion);
```

This is a default configuration. Class/property annotations and type overrides can provide more specific policies. When multiple configuration layers apply, verify the result with the actual mapper and Jackson version instead of looking at just one configuration line.

In framework applications, configure the mapper during startup through the framework's supported mechanisms. Do not change inclusion on a singleton mapper per request after the mapper has started serializing.

## 7. Configuring by Java Type with configOverride

Sometimes you cannot or do not want to modify a source class to add annotations. `ObjectMapper.configOverride()` lets you set inclusion configuration for a specific Java type:

```java
mapper.configOverride(AuditEvent.class)
    .setInclude(
        JsonInclude.Value.construct(
            JsonInclude.Include.NON_EMPTY,
            JsonInclude.Include.ALWAYS
        )
    );
```

In the example, properties of `AuditEvent` use `NON_EMPTY` as the default value inclusion; content still follows `ALWAYS` unless configured more specifically.

This approach is useful when:

- The class comes from an external library and annotations cannot be edited.
- An application wants to decouple JSON policies from domain models.
- One type has a different output policy from the mapper-wide default.

Perform overrides before the mapper is used and keep rules centralized in configuration. Avoid scattering overrides without documenting the JSON contract.

## 8. Understanding How Configuration Scopes Combine

An application can simultaneously have:

1. Default inclusion on `ObjectMapper`.
2. A type override for a class using `configOverride()`.
3. Class-level annotations.
4. Property-level annotations.

Configuration layers are merged by Jackson during property introspection. More specific annotation policies usually take precedence over broader defaults; property annotations are closest to the attribute for expressing exceptions. However, when multiple configuration sources exist, the final result also depends on how `JsonInclude.Value` is merged and the Jackson version.

To avoid conflicts:

- Use the mapper default for general rules.
- Use class annotations or type overrides for type-specific rules.
- Use property annotations for per-field exceptions.
- Use `USE_DEFAULTS` when you want a property/class to fall back to the enclosing policy.
- Avoid placing conflicting rules on a field and getter of the same logical property.
- Write serialization tests for important cases using the production mapper.

Do not deduce output solely from annotations visible on a field. Jackson can detect properties from getters, fields, constructors, or mix-ins; mapper configuration also participates in the final decision.

## 9. Using Custom Filters for Business Rules

If a value is only considered empty according to business logic, a filter can express that rule.

### 9.1. valueFilter: Omitting the Entire Property by Value

For example, omitting the string `"N/A"` from output:

```java
public class NotAvailableFilter {
    @Override
    public boolean equals(Object value) {
        return "N/A".equals(value);
    }
}

public class ReportResponse {
    @JsonInclude(
        value = JsonInclude.Include.CUSTOM,
        valueFilter = NotAvailableFilter.class
    )
    private String department;
}
```

If `department` is `"N/A"`, the filter returns true and the property is omitted. If it is `"Finance"`, the property is output.

A filter compares values via `equals()`. Write filters without mutable state, handle null intentionally, and avoid calling services or performing I/O inside `equals()`.

### 9.2. contentFilter: Filtering Values Inside Containers

To keep the property while removing elements with sentinel values, use `content = CUSTOM`:

```java
public class UnknownValueFilter {
    @Override
    public boolean equals(Object value) {
        return "UNKNOWN".equals(value);
    }
}

public class ReportResponse {
    @JsonInclude(
        value = JsonInclude.Include.ALWAYS,
        content = JsonInclude.Include.CUSTOM,
        contentFilter = UnknownValueFilter.class
    )
    private List<String> labels;
}
```

With `List.of("READY", "UNKNOWN", "DONE")`, the content is filtered according to the content filter while the `labels` property is kept. Check the container type's serializer and the Jackson version, because custom container types may need a dedicated serializer to support content suppression.

### 9.3. Custom Filter or Data Normalization?

Filters are appropriate when the rule is strictly for output. If `"N/A"` actually represents a business state, consider normalizing it to an enum or clear domain value before serialization. Do not let filters hide bad data or replace validation.

## 10. JsonInclude with Optional and Reference Types

`Optional<T>` represents the presence or absence of a value. When using the `jackson-datatype-jdk8` module, inclusion modes can be combined:

```java
public class UserResponse {
    @JsonInclude(JsonInclude.Include.NON_ABSENT)
    private Optional<String> nickname;

    @JsonInclude(JsonInclude.Include.NON_EMPTY)
    private Optional<String> note;
}
```

`NON_ABSENT` focuses on absent/null. `NON_EMPTY` can also exclude empty content, such as `Optional.of("")`, if the reference type's serializer reports the contained value as empty. Verify the behavior of the module and serializer in use.

For other reference types, serializers may define what counts as empty or absent. `JsonInclude` relies on the capabilities of the serializer/type handler; not all custom wrappers share the same semantics.

## 11. JsonInclude and Property Naming/Visibility

`JsonInclude` only affects properties that Jackson has detected. If a property does not appear due to visibility or ignore rules, an inclusion policy will not make it appear.

For example, a private field with no getter and no suitable annotation/visibility may not be detected by Jackson under default settings. Adding `@JsonInclude(NON_NULL)` to that field does not automatically enable field visibility.

Similarly, if a getter produces a different property name from the field, inconsistent annotations on the two locations can lead to unexpected settings. Identify the actual logical property across accessors and annotations before investigating inclusion.

`@JsonInclude` is also not an allowlist for all fields. If the requirement is to allow only a specific set of property names to be serialized, look at `@JsonIncludeProperties` or an appropriate property filter mechanism; that is a property selection problem, distinct from omitting properties based on value.

## 12. Comprehensive Example: API Response with Multiple Policies

Suppose a profile response API has these requirements:

- Omit null properties.
- Omit empty strings and empty collections on certain optional fields.
- Keep `active = false` because it is a meaningful state.
- Keep `status` even when null because clients always need this key.
- Filter null elements inside `roles`.

You can write:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public class ProfileResponse {
    private String name;

    @JsonInclude(JsonInclude.Include.NON_EMPTY)
    private String nickname;

    @JsonInclude(
        value = JsonInclude.Include.NON_EMPTY,
        content = JsonInclude.Include.NON_NULL
    )
    private List<String> roles;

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
response.setRoles(Arrays.asList("ADMIN", null, "USER"));
response.setActive(false);
response.setStatus(null);
```

Expected output:

```json
{
  "name": "An",
  "roles": ["ADMIN", "USER"],
  "active": false,
  "status": null
}
```

`nickname` is omitted because it is an empty string. `roles` is output because the list is non-empty, but the null element is filtered out. `active` is output because `NON_NULL` does not exclude false. `status` is output because the `ALWAYS` annotation is more specific than the class policy.

## 13. Testing JsonInclude with ObjectMapper

Inclusion is a serializer behavior, so test the actual JSON output rather than only checking that annotations exist.

JUnit example:

```java
class ProfileResponseTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void omitsEmptyAndNullButKeepsFalseAndExplicitStatus() throws Exception {
        ProfileResponse response = new ProfileResponse();
        response.setName("An");
        response.setNickname("");
        response.setRoles(Arrays.asList("ADMIN", null, "USER"));
        response.setActive(false);
        response.setStatus(null);

        JsonNode json = mapper.readTree(mapper.writeValueAsString(response));

        assertEquals("An", json.get("name").asText());
        assertFalse(json.has("nickname"));
        assertEquals(2, json.get("roles").size());
        assertFalse(json.get("active").asBoolean());
        assertTrue(json.has("status"));
        assertTrue(json.get("status").isNull());
    }
}
```

Assertions should distinguish between:

- `json.has("field")`: whether the key appears.
- `json.get("field").isNull()`: whether the key is present with a JSON null value.
- Empty values such as `""`, `[]`, `{}`.
- Default values such as `0` or `false`.
- Container contents after content inclusion is applied.

Do not carelessly use `get("field") == null` to distinguish a missing key from a JSON null key; in Jackson's tree model, `get()` returns null when a field does not exist and returns `NullNode` when the field has a JSON null value. Clear assertions ensure tests catch the exact output contract.

## 14. Common Mistakes

**Using `NON_NULL` and still seeing empty strings or empty lists.** This is correct by definition: `NON_NULL` only omits null. Use `NON_EMPTY` if you want to omit empty values.

**Using `NON_EMPTY` and still seeing `0` or `false`.** These values are not empty. To omit defaults, look at `NON_DEFAULT` or a custom filter.

**Assuming whitespace-only strings are empty.** `"   "` is still a string with characters. Trim/normalize or write a custom filter.

**Assuming omitting a container means filtering its elements.** `value` and `content` have different scopes. Use `content` when filtering elements or values inside a container.

**Assuming JsonInclude controls deserialization.** It is a serialization policy. To handle null/missing values on read, use the corresponding deserialization settings.

**Assuming `NON_DEFAULT` always uses the object's initialized values.** How defaults are determined depends on the annotation/configuration scope. Class-level and global/property-level scopes have different semantics.

**Placing an annotation on a field when the property is detected from another accessor.** Check the logical property, visibility, and annotation merging; place rules consistently.

**Mutating a singleton mapper after it has been used.** Inclusion is a serializer configuration. Configure the mapper before sharing it, never per request.

**Using JsonInclude as an allowlist.** Inclusion decides omission by value; a property-name allowlist is a different requirement.

## 15. Process for Choosing an Output Policy

1. Identify which keys must always appear, even when null.
2. Identify which fields can be omitted when null.
3. Distinguish null from empty strings, empty collections, and absent values.
4. Decide whether `0` and `false` are valid values to keep or defaults to omit.
5. Choose `value` inclusion for the whole property.
6. If collection/Map contents need filtering, configure `content` separately.
7. Choose the scope: property, class, type override, or mapper default.
8. Use `CUSTOM` when business rules cannot be expressed with standard modes.
9. Check logical properties and annotation merging when both fields and getters exist.
10. Write JSON tests verifying missing keys, null keys, empty values, defaults, and filtered content.

## Conclusion

`@JsonInclude` controls the conditions under which a property and its inner content are output to JSON. `ALWAYS`, `NON_NULL`, `NON_ABSENT`, `NON_EMPTY`, `NON_DEFAULT`, and `CUSTOM` express different criteria; `value` applies to the property itself, while `content` applies to elements or values inside container types. Policies can be placed on properties, classes, Java types, or as defaults on `ObjectMapper`. Choose the scope according to the API contract, keep serialization logic separate from deserialization, and verify actual output to ensure clients receive the exact keys they need.
