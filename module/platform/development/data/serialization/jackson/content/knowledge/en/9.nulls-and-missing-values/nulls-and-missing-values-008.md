# Checking the Meaning of Default Values by Type and Configuration

When Jackson reads JSON, a property may be absent, appear with a `null` value, or appear with an empty value such as an empty string, an empty array, or an empty object. These cases carry different meanings and can produce different Java results depending on the property type, how the object is initialized, and Jackson's configuration.

For example, a request that omits the `retryCount` field may mean using the default value `3`. If the request sends `retryCount` as `null`, the contract may require rejecting it, resetting it to `0`, or keeping the default value. If the request sends `retryCount` as an empty string, the application needs to decide whether to convert it, treat it as `null`, or report an error.

Therefore, do not just look at the Java value after deserialization and guess the original input. Clearly identify the three states—**missing, null, and empty**—and then specify behavior by data type and Jackson configuration.

## 1. Distinguishing Missing, Null, and Empty

Three common cases:

| JSON state | Example | Meaning |
|---|---|---|
| Missing | Field absent from the object | The sender did not provide the property |
| Explicit null | "name": null | The sender provided the field, but the value is empty per JSON `null` |
| Empty value | "name": "", "items": [], "metadata": {} | The field is present with an empty value of the corresponding type |

Example:

~~~json
{
  "id": 10,
  "nickname": null,
  "tags": [],
  "metadata": {}
}
~~~

In the payload above:

- `id` has a value.
- `nickname` is present, but its value is `null`.
- `tags` is present and is an empty array.
- `metadata` is present and is an empty object.
- If the `locale` field does not appear, `locale` is missing.

Jackson may handle these states differently. The result depends on how the object is created, field types, annotations, and enabled features.

### 1.1. Missing is not synonymous with null

When a field does not appear in JSON, Jackson normally does not assign a value to that property during setter/field-based deserialization. If the Java field has already been initialized, the initialized value can be retained.

Conversely, when a field appears with `null`, Jackson receives an input value and may call the setter or assign `null` to the property. A previously initialized value may be overwritten.

Example:

~~~java
public class UserPreferences {

    private String locale = "vi";

    public String getLocale() {
        return locale;
    }

    public void setLocale(String locale) {
        this.locale = locale;
    }
}
~~~

With JSON missing `locale`:

~~~json
{}
~~~

If Jackson creates the object using a no-arg constructor and binds properties, `locale` remains `"vi"` because the setter is not invoked.

With JSON:

~~~json
{
  "locale": null
}
~~~

The setter can be invoked with `null`, turning `locale` into `null`. This is why missing and explicit `null` must be tested separately.

### 1.2. Empty values also take many forms

There is no single empty value for all types:

- Empty string: `""`.
- Empty collection: `[]`.
- Empty map: `{}`.
- Empty array: `[]`.
- String containing only whitespace: `"   "` — not synonymous with an empty string.
- Number `0` and boolean `false` are valid values, not JSON `null`.
- JSON object `{}` is present but contains no properties.

Jackson has coercion rules to convert certain input shapes into target types. Do not assume an empty string will always become `null` or the type's default value.

## 2. Default Values by Java Type

Before examining Jackson configuration, it is necessary to understand Java's default values.

### 2.1. Primitive types

An unassigned primitive field receives Java's default value:

| Primitive type | Default value |
|---|---|
| byte | 0 |
| short | 0 |
| int | 0 |
| long | 0L |
| float | 0.0f |
| double | 0.0d |
| boolean | false |
| char | null character, Unicode code U+0000 |

Example:

~~~java
public class RetryPolicy {

    private int maxRetries;
    private boolean enabled;

    public int getMaxRetries() {
        return maxRetries;
    }

    public boolean isEnabled() {
        return enabled;
    }
}
~~~

If Jackson creates the object using a no-arg constructor and JSON lacks the two fields above, they retain Java's default values: `maxRetries` is `0` and `enabled` is `false`.

However, Java's default values are not necessarily business default values. For example, default retries might be `3` attempts, whereas `0` means disabling retries. Declare business defaults explicitly.

### 2.2. Reference types

An unassigned reference-type field receives `null`:

~~~java
public class UserProfile {

    private Integer age;
    private String displayName;
    private List<String> roles;
}
~~~

If the object is created using a no-arg constructor and JSON lacks those fields, their initial values are `null`.

Wrapper types such as `Integer`, `Long`, and `Boolean` differ from primitives:

| Primitive | Wrapper | Ability to represent null |
|---|---|---|
| int | Integer | `Integer` can be `null` |
| long | Long | `Long` can be `null` |
| boolean | Boolean | `Boolean` can be `null` |
| double | Double | `Double` can be `null` |

If you need to distinguish "not provided" from the value `0` or `false`, wrappers are usually more suitable than primitives. However, a wrapper only stores `null`; after deserialization, it still may not distinguish a missing field from a field explicitly sent as `null` if both result in `null`.

### 2.3. Field initializers

Java allows declaring initializers:

~~~java
public class SearchOptions {

    private int page = 0;
    private int size = 20;
    private boolean includeArchived = false;
    private String language = "vi";
    private List<String> tags = new ArrayList<>();
}
~~~

With a no-arg constructor and setter/field-based binding:

- Missing fields usually keep their initialized values.
- Fields present with `null` may overwrite initialized values, depending on type and configuration.
- Fields with values are assigned according to the input.

Example:

| JSON | page | size | language |
|---|---:|---:|---|
| {} | 0 | 20 | vi |
| {"size": 50} | 0 | 50 | vi |
| {"size": null} | 0 | `0` or error depending on type/configuration | vi |
| {"language": null} | 0 | 20 | null |
| {"language": ""} | 0 | 20 | empty string if no other coercion applies |

For primitive `int`, JSON `null` by default is typically converted to the default value `0` if `FAIL_ON_NULL_FOR_PRIMITIVES` is not enabled. With `Integer`, `null` can be assigned directly.

## 3. Impact of Object Creation Strategy

The same JSON can produce different results depending on whether Jackson uses a no-arg constructor, a parameterized constructor, or a builder.

### 3.1. No-arg constructor and setters

~~~java
public class UserSettings {

    private String language = "vi";
    private int pageSize = 20;

    public UserSettings() {
    }

    public String getLanguage() {
        return language;
    }

    public void setLanguage(String language) {
        this.language = language;
    }

    public int getPageSize() {
        return pageSize;
    }

    public void setPageSize(int pageSize) {
        this.pageSize = pageSize;
    }
}
~~~

When JSON does not contain `language` or `pageSize`, the initialized values are retained because Jackson does not need to call setters for missing properties.

If JSON sends `language: null`, the setter is invoked with `null` and the value `"vi"` is replaced. If `pageSize` is a primitive `int` and JSON sends `null`, behavior depends on `FAIL_ON_NULL_FOR_PRIMITIVES`.

This is a simple way to provide defaults for missing fields, though you still need a separate decision for explicit `null`.

### 3.2. Property-based creator

With a parameterized constructor annotated with `@JsonCreator`, Jackson must collect creator property values before calling the constructor.

~~~java
public class UserSettings {

    private final String language;
    private final int pageSize;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public UserSettings(
        @JsonProperty("language") String language,
        @JsonProperty("pageSize") int pageSize
    ) {
        this.language = language;
        this.pageSize = pageSize;
    }
}
~~~

If a field is missing, Jackson must supply a value for the creator parameter. Reference parameters may receive `null`; primitive parameters may receive default values if no corresponding strict feature is enabled. Field initializers do not automatically replace constructor parameter values.

If you want business defaults:

~~~java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public UserSettings(
    @JsonProperty("language") String language,
    @JsonProperty("pageSize") Integer pageSize
) {
    this.language = language == null ? "vi" : language;
    this.pageSize = pageSize == null ? 20 : pageSize;
}
~~~

The approach above merges missing and explicit `null` into the same policy: both use the default. If the contract needs to distinguish the two states, you must keep separate presence information, such as reading a `JsonNode` or using a wrapper type representing state.

### 3.3. Builder

Builders typically hold defaults in builder fields:

~~~java
@JsonDeserialize(builder = SearchOptions.Builder.class)
public class SearchOptions {

    private final int page;
    private final int size;
    private final String language;

    private SearchOptions(Builder builder) {
        this.page = builder.page;
        this.size = builder.size;
        this.language = builder.language;
    }

    @JsonPOJOBuilder(withPrefix = "")
    public static class Builder {
        private int page = 0;
        private int size = 20;
        private String language = "vi";

        public Builder page(int page) {
            this.page = page;
            return this;
        }

        public Builder size(int size) {
            this.size = size;
            return this;
        }

        public Builder language(String language) {
            this.language = language;
            return this;
        }

        public SearchOptions build() {
            return new SearchOptions(this);
        }
    }
}
~~~

If a property is missing, the corresponding builder method is not called and the builder's default is kept. If the property is present with `null`, the method may be called with `null` and overwrite the default. Explicit `null` can be controlled using `@JsonSetter` on builder methods.

Builders should be designed alongside a missing/null policy; do not assume that simply having defaults in the builder guarantees every `null` case keeps the default.

## 4. FAIL_ON_NULL_FOR_PRIMITIVES

Jackson 2.x has `DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES`. This feature controls how JSON `null` is handled when the target is a primitive type.

By default, this feature is disabled. Therefore, JSON `null` can be converted to the primitive's default value, such as `int` becoming `0` and `boolean` becoming `false`.

Example:

~~~java
public record PaymentRequest(int amount, boolean confirmed) {}
~~~

JSON:

~~~json
{
  "amount": null,
  "confirmed": null
}
~~~

Under default settings, Jackson can convert `null` into `0` and `false`. If this is required data, this outcome can hide client errors.

Enable the feature:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
    .build();
~~~

Then explicit `null` for a primitive will cause a mapping error instead of silently becoming `0` or `false`.

Distinguish:

- A missing field in a POJO using a no-arg constructor can keep the field initializer or Java default because no assignment occurs.
- An explicit `null` field for a primitive is affected by `FAIL_ON_NULL_FOR_PRIMITIVES`.
- A missing creator parameter also relates to `FAIL_ON_MISSING_CREATOR_PROPERTIES`.

Do not enable the feature and assume it also catches every missing field. The two states must be tested separately.

## 5. FAIL_ON_MISSING_CREATOR_PROPERTIES and FAIL_ON_NULL_CREATOR_PROPERTIES

When using property-based constructors/factories, Jackson provides two important features to control creator parameters.

| Feature | Meaning |
|---|---|
| FAIL_ON_MISSING_CREATOR_PROPERTIES | Reports an error when a creator property is missing |
| FAIL_ON_NULL_CREATOR_PROPERTIES | Reports an error when a creator property has a `null` value |

Example:

~~~java
public record CreateUserRequest(
    String username,
    String email
) {
    @JsonCreator
    public CreateUserRequest(
        @JsonProperty("username") String username,
        @JsonProperty("email") String email
    ) {
        this.username = username;
        this.email = email;
    }
}
~~~

You can configure:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
    .enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES)
    .build();
~~~

With this configuration:

- JSON missing `username` or `email` will be rejected.
- JSON with `username: null` or `email: null` is also rejected.

This is a strict policy for creator properties. It fits data-creation requests where required fields must have values.

However, enabling features on a shared mapper can affect other creators. If an API has optional fields, use an appropriate mapper/reader or design DTOs and creators that explicitly express optionality.

### 5.1. @JsonProperty(required = true)

You can mark a creator property as required:

~~~java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public CreateUserRequest(
    @JsonProperty(value = "username", required = true) String username,
    @JsonProperty(value = "email", required = true) String email
) {
    this.username = username;
    this.email = email;
}
~~~

The `required` attribute primarily matters in metadata and during property-based creator processing. Do not treat it as a replacement for all validation. Verify behavior against your actual Jackson version and configuration, and still validate empty values, formats, and business rules.

## 6. @JsonSetter and Nulls: Handling Explicit Null per Property

`@JsonSetter` allows defining how Jackson handles `null` for a property. The `nulls` attribute takes values of the `Nulls` enum.

| Nulls | Behavior |
|---|---|
| SET | Assigns `null` by default |
| SKIP | Skips assignment when input is `null` |
| FAIL | Throws an error when input is `null` |
| AS_EMPTY | Uses the empty value provided by the deserializer |
| DEFAULT | Uses the default policy of Jackson/context |

### 6.1. SKIP: keep initialized value when JSON sends null

~~~java
public class UserPreferences {

    private String language = "vi";

    @JsonSetter(value = "language", nulls = Nulls.SKIP)
    public void setLanguage(String language) {
        this.language = language;
    }

    public String getLanguage() {
        return language;
    }
}
~~~

With JSON:

~~~json
{
  "language": null
}
~~~

The setter is skipped, so the initialized value `"vi"` is retained.

`SKIP` is useful when `null` means "do not update the property". However, for creation APIs, that meaning may differ from the desired contract. Use it only when semantics are clearly defined.

### 6.2. FAIL: reject null

~~~java
public class CreateUserRequest {

    private String email;

    @JsonSetter(value = "email", nulls = Nulls.FAIL)
    public void setEmail(String email) {
        this.email = email;
    }
}
~~~

If JSON has `email: null`, Jackson reports an error instead of assigning `null`. If `email` is completely missing, the setter is not invoked; that does not automatically mean missing is also rejected. To catch missing fields, use post-binding validation or an appropriate required mechanism.

### 6.3. AS_EMPTY: convert null to an empty value

~~~java
public class SearchRequest {

    private List<String> tags;

    @JsonSetter(value = "tags", nulls = Nulls.AS_EMPTY)
    public void setTags(List<String> tags) {
        this.tags = tags;
    }
}
~~~

When `tags` receives `null`, Jackson asks the target type's deserializer to provide an empty value. For collections, the result is usually an empty collection.

`AS_EMPTY` is not synonymous with an arbitrary business default. It uses the deserializer's definition of an empty value. If you need a specific default such as `pageSize = 20` or `language = "vi"`, set the default in a constructor, builder, or setter.

### 6.4. DEFAULT and global policy

`Nulls.DEFAULT` lets Jackson use the default handling configured at a higher level or according to the deserializer's default behavior.

You can configure a default setter null policy at the `ObjectMapper` level:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .defaultSetterInfo(JsonSetter.Value.forValueNulls(Nulls.SKIP))
    .build();
~~~

This configuration broadly affects property binding. A field that needs explicit `null` to carry a specific meaning could have its behavior changed unless it has a matching annotation override.

Therefore, prefer global policies only when the application genuinely has a shared convention. Exceptions should be clearly documented on the DTO/property and covered by tests.

## 7. Null in Collection Elements and Map Values

`null` of the property itself differs from `null` inside a collection or Map.

Example:

~~~json
{
  "tags": ["java", null, "jackson"],
  "attributes": {
    "color": "blue",
    "note": null
  }
}
~~~

`tags` is not `null`; it is a `List` containing one `null` element. `attributes` is not `null`; it is a `Map` containing one `null` value.

`@JsonSetter` supports `contentNulls` to control `null` inside containers:

~~~java
public class CatalogItem {

    private List<String> tags = new ArrayList<>();

    @JsonSetter(
        value = "tags",
        nulls = Nulls.AS_EMPTY,
        contentNulls = Nulls.SKIP
    )
    public void setTags(List<String> tags) {
        this.tags = tags;
    }
}
~~~

In the example:

- If all of `tags` is `null`, `AS_EMPTY` requests the empty value of `List`.
- If an element inside `tags` is `null`, `contentNulls = SKIP` skips the `null` element during deserialization.

You can use `contentNulls = FAIL` if every element must have a value:

~~~java
@JsonSetter(
    value = "tags",
    nulls = Nulls.AS_EMPTY,
    contentNulls = Nulls.FAIL
)
public void setTags(List<String> tags) {
    this.tags = tags;
}
~~~

For `Map`, `contentNulls` controls Map values. If you need to control keys, look into key deserializers; keys are not the same concept as content values.

## 8. Default Values for Constructors and Factory Methods

When Jackson uses a property-based creator, the object's field initializers do not automatically resolve every missing/null case because values are passed directly into constructor parameters.

You can set defaults inside the creator:

~~~java
public record SearchRequest(String keyword, Integer pageSize) {

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public SearchRequest(
        @JsonProperty("keyword") String keyword,
        @JsonProperty("pageSize") Integer pageSize
    ) {
        this.keyword = keyword;
        this.pageSize = pageSize == null ? 20 : pageSize;
    }
}
~~~

This example treats missing and `null` for `pageSize` as the same default state `20`. If they must be distinguished, presence must be read separately.

For factory methods, the same principle applies:

~~~java
public static SearchRequest fromJson(
    String keyword,
    Integer pageSize
) {
    int effectivePageSize = pageSize == null ? 20 : pageSize;
    return new SearchRequest(keyword, effectivePageSize);
}
~~~

Keep default logic simple and deterministic. Do not call databases or external services inside constructors/factories just to look up default values; that belongs in the business layer.

## 9. Can Optional Solve Missing and Null?

`Optional<T>` represents a value that may or may not exist, but it does not always preserve all three states:

- Field absent from JSON.
- Field present with `null`.
- Field present with a concrete value.

When using Jackson 2, `Jdk8Module` supports `Optional`. However, how missing properties are handled still depends on the binding path: setter/field, creator, or builder. In some cases, missing does not call the setter so the field initializer is retained; in creators, a missing parameter is processed as an absent value passed to the creator. Therefore, do not assume `Optional` automatically preserves the distinction between missing and explicit `null`.

If a `PATCH` API requires these semantics:

| Input | Update meaning |
|---|---|
| Missing field | Keep current value |
| Field with `null` | Clear current value |
| Field with value | Assign new value |

then plain `Optional<T>` is usually insufficient to express three states. You can use `JsonNode` to check `has(field)` and `isNull()`, or use a dedicated presence wrapper type.

Example with `JsonNode`:

~~~java
JsonNode patch = mapper.readTree(json);

if (!patch.has("displayName")) {
    // Do not update displayName.
} else if (patch.get("displayName").isNull()) {
    // Clear displayName per PATCH semantics.
} else {
    String value = patch.get("displayName").asText();
    // Update displayName.
}
~~~

This clearly expresses the differences among missing, `null`, and value. For large APIs, this logic can be encapsulated into a `PatchField<T>` data type or use a presence wrapper library approved by the project.

## 10. Empty Strings and Coercion

An empty string is not JSON `null`:

~~~json
{
  "age": "",
  "name": ""
}
~~~

When the target is `String`, an empty string is usually kept as `""`. When the target is a number or another type, Jackson may apply coercion depending on the logical type and configuration.

Jackson 2.12+ has `CoercionConfig` to control input shapes such as `EmptyString`, `EmptyArray`, and `EmptyObject`.

Example rejecting empty strings when the target is an integer type:

~~~java
ObjectMapper mapper = JsonMapper.builder().build();

mapper.coercionConfigFor(LogicalType.Integer)
    .setCoercion(CoercionInputShape.EmptyString, CoercionAction.Fail);
~~~

You can choose another behavior such as `AsNull`, `AsEmpty`, or `TryConvert` depending on the logical type and contract. Do not apply a broad coercion policy across all data types without testing.

Distinguish:

- Empty string: a string of length 0.
- Whitespace string: a string containing spaces/tabs, requiring separate normalization if the contract requires it.
- Null: JSON `null` value.
- Missing: absent property.
- Empty collection/object: a container present with no elements/properties.

## 11. @JsonProperty(defaultValue) Does Not Automatically Set Defaults for Databind

`@JsonProperty` has a `defaultValue` attribute to describe a default value in metadata. However, Jackson Databind does not automatically use this value to assign defaults to properties during deserialization in the way many people easily imagine.

Example:

~~~java
public class SearchRequest {

    @JsonProperty(value = "pageSize", defaultValue = "20")
    private Integer pageSize;
}
~~~

Do not expect JSON missing `pageSize` to automatically receive `20` solely from `defaultValue`. Set default values using field initializers, constructors, builders, or appropriate mapping logic.

`defaultValue` can be useful for introspection tools or schema/documentation generation, but does not replace executable default logic.

Similarly, `@JsonInclude(Include.NON_NULL)` primarily controls serialization: whether `null` fields are included in JSON output. It does not dictate how Jackson handles `null` fields when reading JSON.

## 12. Designing Policies by DTO Type

DTOs can be categorized by purpose:

~~~text
API request DTO
  -> input requirements, validation, clear missing/null handling

API response DTO
  -> contains only allowed public fields, stable format

Partner DTO
  -> accurately reflects partner contract

Persistence document
  -> serves internal storage/restoration

Patch DTO / presence model
  -> preserves distinction among missing, null, and value
~~~

Do not reuse one DTO across every boundary if semantics differ. For example, a `null` field in a creation request may be rejected; a `null` field in `PATCH` may mean clearing data; a `null` field in a response may be omitted from JSON. These three cases should not be forced into a single configuration.

## 13. Testing Defaults by Type and Configuration

Write tests using an input matrix rather than testing only a single normal payload.

Example class:

~~~java
public class RetrySettings {

    private int maxRetries = 3;
    private Integer delaySeconds = 5;
    private String strategy = "fixed";

    public int getMaxRetries() {
        return maxRetries;
    }

    public void setMaxRetries(int maxRetries) {
        this.maxRetries = maxRetries;
    }

    public Integer getDelaySeconds() {
        return delaySeconds;
    }

    public void setDelaySeconds(Integer delaySeconds) {
        this.delaySeconds = delaySeconds;
    }

    public String getStrategy() {
        return strategy;
    }

    public void setStrategy(String strategy) {
        this.strategy = strategy;
    }
}
~~~

Missing test:

~~~java
RetrySettings settings = mapper.readValue("{}", RetrySettings.class);

assertEquals(3, settings.getMaxRetries());
assertEquals(5, settings.getDelaySeconds());
assertEquals("fixed", settings.getStrategy());
~~~

Explicit `null` test:

~~~java
RetrySettings settings = mapper.readValue(
    """
    {
      "maxRetries": null,
      "delaySeconds": null,
      "strategy": null
    }
    """,
    RetrySettings.class
);
~~~

Results must be verified according to the configuration:

- `maxRetries` is primitive `int`: by default `null` may become `0`; strict primitive mode will report an error.
- `delaySeconds` is `Integer`: `null` is assigned directly if there is no other null policy.
- `strategy` is `String`: `null` is assigned directly if there is no other null policy.

If `strategy` has `@JsonSetter(nulls = Nulls.SKIP)`, explicit `null` keeps `"fixed"`. If `nulls = Nulls.FAIL`, deserialization fails. Tests should prove the exact chosen behavior.

A test matrix should include at least:

| Type | Missing | Explicit null | Empty |
|---|---|---|---|
| int | Field initializer/`0` or creator policy | `0` or error per feature | Coercion per configuration |
| Integer | Field initializer/`null` or creator policy | `null` or error per null policy | Coercion per configuration |
| String | Field initializer/`null` | `null`, skip, fail, or empty per policy | `""` or coercion |
| List<T> | Field initializer/`null` or creator policy | `null`, empty, or fail | `[]` is an empty collection |
| Map<K,V> | Field initializer/`null` or creator policy | `null`, empty, or fail | `{}` is an empty map |
| Optional<T> | Depends on binding path/module | Usually becomes empty per module, must test | Not synonymous with missing |
| Creator parameter | Missing creator feature | Null creator feature | Coercion per target type |

## 14. Default Value Decision Flow

~~~text
Receive JSON
   |
   v
Is property present?
   |
   +-- No --> Missing policy
   |
   +-- Yes
        |
        v
   Is value null?
        |
        +-- Yes --> Null policy
        |
        +-- No
             |
             v
        Is value empty?
             |
             +-- Yes --> Empty/coercion policy
             |
             +-- No --> Parse and validate value
~~~

After identifying the input state, consider the object creation strategy:

- No-arg constructor: missing usually does not call the setter, so field initializers can be retained.
- Property-based creator: missing/null are passed as input arguments per features and parameter types.
- Builder: missing can preserve builder defaults; explicit `null` can call builder setters with `null`.
- Record: canonical constructor receives components; defaults must be handled in constructor/creator if the contract requires them.

## 15. Design Principles to Keep

1. Do not treat missing, `null`, and empty as a single state.
2. Choose primitives when `null` has no meaning; choose wrappers when `null` must be represented.
3. Set business defaults explicitly; do not rely on Java's default `0`/`false` if they have a different meaning.
4. Use `@JsonSetter(nulls = ...)` for explicit `null` on appropriate properties.
5. Use `contentNulls` to control `null` inside `List`/`Map`.
6. Use `FAIL_ON_NULL_FOR_PRIMITIVES` when `null` for primitives must be rejected.
7. Use `FAIL_ON_MISSING_CREATOR_PROPERTIES` and `FAIL_ON_NULL_CREATOR_PROPERTIES` for strict creators when the contract requires it.
8. Do not expect `@JsonProperty(defaultValue)` to automatically assign defaults on deserialization.
9. Do not use `@JsonInclude` to control input `null`; this annotation primarily affects output.
10. If `PATCH` needs to distinguish missing/null/value, use a presence model or `JsonNode`.
11. Write separate tests for missing fields, `null`, empty values, and wrong-typed values.
12. Scope policies by DTO/contract; avoid a single permissive mapper for the entire application.

By understanding the meaning of default values across types and configurations, applications avoid silent bugs such as `null` turning into `0`, missing fields being mistaken for `null`, or `PATCH` data failing to clear properly. The JSON contract should determine the semantics first; Jackson merely enforces those semantics via creators, annotations, and mapper configuration.
