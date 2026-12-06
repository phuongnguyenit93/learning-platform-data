# Configuring Setter Behavior for Null with JsonSetter

When Jackson reads JSON into a Java object, a property may be absent from the input, may appear with a `null` value, or may have a concrete value. These three cases are not synonymous. In particular, in the JavaBean model, Jackson normally calls the setter when the property is present; if the JSON contains `null`, the setter can receive `null` and overwrite a value initialized in a constructor or field initializer.

The `@JsonSetter` annotation allows controlling how Jackson handles `null` values during deserialization. The two most important attributes are:

- `nulls`: policy for the `null` value of the property itself.
- `contentNulls`: policy for `null` elements inside a container such as an array, collection, or map.

By choosing the right policy, the application can reject `null`, skip the setter, convert `null` to an empty value, or use the default policy. This is especially important for request-receiving APIs, partial update data, and DTOs with initial values.

## 1. Distinguishing Missing Properties from Null-Valued Properties

Consider the DTO:

```java
public class Profile {
    private String nickname = "guest";

    public Profile() {
    }

    public String getNickname() {
        return nickname;
    }

    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
```

There are three inputs to distinguish:

**Case A — missing property:**

```json
{}
```

Jackson does not read the `nickname` property, so the setter is not called. The value `guest` from the field initializer is retained.

**Case B — property present with null:**

```json
{
  "nickname": null
}
```

With the typical default null policy, Jackson calls `setNickname(null)`. The value `guest` is replaced with `null`.

**Case C — property with a value:**

```json
{
  "nickname": "an"
}
```

Jackson calls `setNickname("an")`; the value after deserialization is `an`.

| Input | Is setter called? | Result with the DTO above |
|---|---|---|
| Missing key `nickname` | No | `guest` |
| `"nickname": null` | Yes, by default | `null` |
| `"nickname": "an"` | Yes | `an` |

`@JsonSetter` controls the case where the property is present but has a `null` value. It does not turn a missing property into `null` and does not automatically create a value for a key absent from the JSON.

## 2. @JsonSetter and the Two Attributes nulls/contentNulls

In Jackson 2.x, `@JsonSetter` belongs to the package:

```java
com.fasterxml.jackson.annotation.JsonSetter
```

Null policies via `nulls` and `contentNulls` are supported starting from Jackson 2.9.

You can place the annotation on the setter:

```java
public class Profile {
    private String nickname = "guest";

    @JsonSetter(nulls = Nulls.SKIP)
    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
```

Or place it on the field when the class uses field-based binding:

```java
public class Profile {
    @JsonSetter(nulls = Nulls.SKIP)
    private String nickname = "guest";
}
```

With a JavaBean, placing it on the setter usually clarifies the intent of input handling. If a logical property has a field, getter, and setter, avoid placing conflicting policies on multiple accessors; declare the annotation at the location that clearly represents the deserialization rule.

### 2.1. nulls: null of the property itself

`nulls` controls what happens when the property's JSON value is `null`:

```java
@JsonSetter(nulls = Nulls.SKIP)
public void setNickname(String nickname) {
    this.nickname = nickname;
}
```

Here, Jackson skips the assignment when the input has `"nickname": null`. The setter is not invoked for that `null` value.

### 2.2. contentNulls: null inside a container

`contentNulls` applies to `null` elements inside an array, collection, or map values. It does not control `null` for the container itself.

```java
public class Preferences {
    private List<String> tags = new ArrayList<>();

    @JsonSetter(contentNulls = Nulls.SKIP)
    public void setTags(List<String> tags) {
        this.tags = tags;
    }
}
```

With input:

```json
{
  "tags": ["java", null, "jackson"]
}
```

Jackson skips the `null` element in the list, and the setter receives a list containing `java` and `jackson`.

The two policies can be combined:

```java
@JsonSetter(
        nulls = Nulls.SKIP,
        contentNulls = Nulls.FAIL
)
public void setTags(List<String> tags) {
    this.tags = tags;
}
```

Result:

- If `tags` is `null`, the setter is skipped.
- If `tags` is an array containing a `null` element, deserialization fails.

These are two different levels of control. If you only declare `nulls = Nulls.SKIP`, `null` elements inside the list still follow the default `contentNulls` policy.

## 3. Options of the Nulls Enum

Jackson provides the `Nulls` enum to describe null policies:

| Value | Behavior |
|---|---|
| `Nulls.SET` | Assigns `null` as a normal value; typically calls the setter with `null` |
| `Nulls.SKIP` | Skips assigning the `null` property/element |
| `Nulls.FAIL` | Rejects `null` and raises a mapping error |
| `Nulls.AS_EMPTY` | Uses the empty value provided by the target type's deserializer |
| `Nulls.DEFAULT` | Uses the default policy configured at a higher scope; if no other configuration exists, the default behavior is usually `SET` |

### 3.1. Nulls.SET — assign null

`SET` is the common default choice:

```java
public class UserInput {
    private String displayName = "Anonymous";

    @JsonSetter(nulls = Nulls.SET)
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

With JSON:

```json
{
  "displayName": null
}
```

the setter is called with `null`, so the value `Anonymous` is overwritten.

You can omit writing the `nulls` attribute because `Nulls.DEFAULT` is the annotation's default, and the final default policy is typically equivalent to `SET` if the mapper is not configured otherwise.

### 3.2. Nulls.SKIP — skip when input is null

`SKIP` instructs Jackson not to assign a `null` value to the property:

```java
public class UserInput {
    private String displayName = "Anonymous";

    @JsonSetter(nulls = Nulls.SKIP)
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

When reading:

```json
{
  "displayName": null
}
```

Jackson does not call the setter for this property. The value `Anonymous` is preserved.

`SKIP` is useful when `null` means "do not update the current value". However, this is an API contract decision: if the client needs to clear a value by sending `null`, `SKIP` eliminates the ability to distinguish the intent to clear from the intent to keep unchanged.

### 3.3. Nulls.FAIL — reject null

If a required property must not be `null`, it can be rejected right at the deserialization step:

```java
public class CreateUserRequest {
    private String username;

    @JsonSetter(nulls = Nulls.FAIL)
    public void setUsername(String username) {
        this.username = username;
    }
}
```

Input:

```json
{
  "username": null
}
```

will cause a mapping error instead of calling the setter with `null`. Jackson 2.x typically represents this error with `InvalidNullException` (a kind of `MismatchedInputException`), along with the property path to pinpoint the location.

Note that `FAIL` only handles the case where the key is present and its value is `null`. If the `username` key is completely absent from the JSON, `@JsonSetter(nulls = Nulls.FAIL)` does not automatically treat that as an error. To require the property to appear, use a required-property mechanism or validation suited to the data model.

### 3.4. Nulls.AS_EMPTY — convert null to an empty value

`AS_EMPTY` asks Jackson to use the empty value provided by the target type's deserializer:

```java
public class SearchRequest {
    private String keyword = "default";

    @JsonSetter(nulls = Nulls.AS_EMPTY)
    public void setKeyword(String keyword) {
        this.keyword = keyword;
    }

    public String getKeyword() {
        return keyword;
    }
}
```

With the `String` deserializer, the empty value is typically the empty string `""`. Therefore, the JSON:

```json
{
  "keyword": null
}
```

can cause the setter to receive `""` instead of `null` or keeping `default`.

With collections, the empty value is typically an empty collection; with other types, the empty value depends on the deserializer implementation. Do not assume all types convert to the same value. If the application requires a specific replacement value, use setter logic, a custom deserializer, or an explicit default value.

### 3.5. Nulls.DEFAULT — use the default policy

`DEFAULT` does not mean "keep the Java default value" and does not mean "skip null". It tells Jackson to look up the null policy configured at another scope.

Example:

```java
@JsonSetter(nulls = Nulls.DEFAULT)
public void setNickname(String nickname) {
    this.nickname = nickname;
}
```

If the mapper has a global default of `SKIP`, this property uses the `SKIP` policy. If there is no overriding configuration, the behavior usually falls back to `SET`.

Therefore, `DEFAULT` is useful when a class wants to follow the application's general policy instead of hardcoding a behavior at the property level.

## 4. Controlling Null for Collection and Map Elements

`contentNulls` has the same `Nulls` options, but applies to each element of a container.

### 4.1. Skipping null elements in a List

```java
public class BatchRequest {
    private List<String> labels;

    @JsonSetter(contentNulls = Nulls.SKIP)
    public void setLabels(List<String> labels) {
        this.labels = labels;
    }

    public List<String> getLabels() {
        return labels;
    }
}
```

Input:

```json
{
  "labels": ["new", null, "priority", null]
}
```

The resulting list has two elements:

```text
["new", "priority"]
```

Note: this skips `null` elements inside the container. If the entire `labels` property is `null`, the property's `nulls` policy determines whether the setter is called.

### 4.2. Rejecting null elements

```java
@JsonSetter(contentNulls = Nulls.FAIL)
public void setLabels(List<String> labels) {
    this.labels = labels;
}
```

With input containing a `null` element, Jackson rejects the payload. This is suitable when every element in the collection must have a value.

### 4.3. Converting null elements to an empty value

```java
@JsonSetter(contentNulls = Nulls.AS_EMPTY)
public void setLabels(List<String> labels) {
    this.labels = labels;
}
```

With `List<String>`, a `null` element can become an empty string because the `String` deserializer's empty value is `""`. Illustrative result:

```text
["new", "", "priority"]
```

With elements of complex types, the empty value can differ and depends on the deserializer. Check the exact element type of the container.

### 4.4. Map: contentNulls applies to values

JSON objects map to maps. With `Map<String, String>`, `null` values are governed by `contentNulls`:

```java
public class UserMetadata {
    private Map<String, String> attributes;

    @JsonSetter(contentNulls = Nulls.SKIP)
    public void setAttributes(Map<String, String> attributes) {
        this.attributes = attributes;
    }
}
```

Input:

```json
{
  "attributes": {
    "region": "apac",
    "nickname": null,
    "team": "platform"
  }
}
```

When `SKIP` is applied, the `nickname` entry is omitted; the remaining entries are kept.

`contentNulls` controls values inside the map, not JSON key names. Keys must still be converted according to the corresponding key deserializer.

## 5. Combining nulls and contentNulls

A container property may need separate policies for both the container and its elements:

```java
public class ImportRequest {
    private List<String> tags = new ArrayList<>();

    @JsonSetter(
            nulls = Nulls.SKIP,
            contentNulls = Nulls.FAIL
    )
    public void setTags(List<String> tags) {
        this.tags = tags;
    }

    public List<String> getTags() {
        return tags;
    }
}
```

Behavior:

| JSON input | Result |
|---|---|
| Missing key `tags` | Setter is not called; keeps initialized list |
| `"tags": null` | Setter is skipped; keeps initialized list |
| `"tags": []` | Setter receives an empty list |
| `"tags": ["a", "b"]` | Setter receives a two-element list |
| `"tags": ["a", null]` | Deserialization fails because `null` element is rejected |

This example clearly illustrates the two policy levels. `nulls` only checks the property's value; `contentNulls` only checks the container's content.

## 6. Applying Null Policies at the Mapper Scope

It is not always necessary to repeat `@JsonSetter` on every property. Jackson 2.x allows setting a default setter null policy at the mapper level or configuring overrides by type.

### 6.1. Default setter info for the entire mapper

Example applying `SKIP` for `null` values and `FAIL` for `null` elements in containers:

```java
ObjectMapper mapper = new ObjectMapper();

mapper.setDefaultSetterInfo(
        JsonSetter.Value.construct(Nulls.SKIP, Nulls.FAIL)
);
```

This configuration provides defaults for properties that do not have their own policy. When a property annotation specifies `Nulls.DEFAULT` or does not declare a null policy attribute, Jackson can use the corresponding default value.

This is a broad-impact option. Before enabling it, verify whether `null` has the same meaning across all DTOs. For example, one endpoint uses `null` to clear a field while another endpoint uses `null` to leave it unchanged; a global `SKIP` could break the first endpoint's contract.

### 6.2. Override by data type

Jackson 2.x also supports config overrides by Java type:

```java
ObjectMapper mapper = new ObjectMapper();

mapper.configOverride(String.class)
        .setSetterInfo(JsonSetter.Value.forValueNulls(Nulls.FAIL));
```

The configuration above sets the default policy for `String` properties during deserialization. It is useful when you want every string in a group of models to follow a consistent rule, but you also need to consider the scope of impact: a `String` might be a required field in one DTO yet optional in another.

Prefer property-level annotations when contracts vary per field; only use global or type overrides when it is genuinely a universal rule.

### 6.3. Precedence between annotations and default configuration

It can be understood by the following principle:

1. An explicit policy on the property describes that property's specific behavior.
2. If the property uses `Nulls.DEFAULT` or specifies no policy, Jackson looks up the type override/mapper default configuration.
3. If there is no overriding configuration, Jackson uses databind's default behavior, usually assigning `null`.

When multiple configuration layers exist, test on the actual mapper rather than looking at a single annotation in isolation.

## 7. Null Policy with Primitives and Wrappers

Primitives cannot store `null`, whereas wrappers can:

```java
public class RetryConfig {
    private int maxAttempts = 3;
    private Integer delaySeconds = 10;

    @JsonSetter(nulls = Nulls.SKIP)
    public void setMaxAttempts(int maxAttempts) {
        this.maxAttempts = maxAttempts;
    }

    @JsonSetter(nulls = Nulls.FAIL)
    public void setDelaySeconds(Integer delaySeconds) {
        this.delaySeconds = delaySeconds;
    }
}
```

- For `maxAttempts`, `SKIP` causes the setter not to be called on `null` input, so the value `3` is preserved.
- For `delaySeconds`, `FAIL` rejects `null` instead of assigning `null` to the wrapper.

Without a specific null policy, null behavior for primitives also depends on `DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES`. When this feature is disabled (the default in many Jackson 2.x configurations), `null` for a primitive usually becomes the default value such as `0` or `false`. When enabled, Jackson rejects `null` for primitives.

```java
ObjectMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
        .build();
```

Do not use primitives if the API needs to clearly distinguish three states: omitting the property, sending `null`, and sending a default value such as `0`. A wrapper type or a dedicated update model expresses this meaning better.

## 8. Using JsonSetter in Partial Update APIs

An important use case is updating an existing object. For example, a `PATCH` API wants to keep the old value when the client sends `null`:

```java
public class UserProfile {
    private String displayName;
    private String phone;

    @JsonSetter(nulls = Nulls.SKIP)
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    @JsonSetter(nulls = Nulls.SKIP)
    public void setPhone(String phone) {
        this.phone = phone;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getPhone() {
        return phone;
    }
}
```

You can read JSON to update an existing instance using `readerForUpdating(...)`:

```java
UserProfile existing = loadProfile();

ObjectReader updater = mapper.readerForUpdating(existing);

UserProfile updated = updater.readValue("""
        {
          "displayName": "An",
          "phone": null
        }
        """);
```

With `SKIP`, `displayName` is updated to `An`, while `phone` keeps its current value.

However, this is one specific API convention. In many `PATCH` contracts, the client needs three states:

- Missing key: no change.
- Key present with `null`: clear the value.
- Key present with value: replace with the new value.

If `Nulls.SKIP` is set, the first two states are merged into one. When clear operations must be supported, use `SET` or a patch model that explicitly represents presence/null, and handle the business logic in the service. Do not let annotations accidentally dictate the update semantics of the entire API.

## 9. Limitations and Points to Note

### 9.1. JsonSetter does not replace validation

`Nulls.FAIL` only rejects `null`. It does not verify that a string matches a format, that a number is within a valid range, or that an object satisfies business invariants. For example, `"age": -10` is not `null` but is still invalid if the domain does not allow negative ages.

Use Bean Validation such as `@NotNull`, `@NotBlank`, `@Min`, and business-layer validation for those respective rules. Remember that validation typically runs after Jackson constructs the object; `@JsonSetter(nulls = Nulls.FAIL)` helps reject `null` directly during binding.

### 9.2. JsonSetter applies to property binding, not every null in every context

`nulls` controls property `null`. `contentNulls` controls `null` inside containers. `null` at the JSON root, `null` for constructor creator parameters, or `null` handled by custom deserializers may follow separate processing paths. Do not assume setter annotations cover every `null` context in a document.

### 9.3. Null inside a collection differs from null of the collection

With:

```json
{
  "tags": null
}
```

that is `null` of the `tags` property, controlled by `nulls`.

With:

```json
{
  "tags": ["java", null]
}
```

that is `null` of an element in the list, controlled by `contentNulls`.

The two configurations can differ: for example, a `null` property is skipped while a `null` element fails.

### 9.4. Defaults and configuration depend on version

The mapper configuration API examples in this article target Jackson 2.x. Jackson 3 changes packages and moves mappers/factories to an immutable model, requiring configuration via the corresponding builder API. Annotation null policies remain an important concept, but when upgrading major versions, verify the annotation/databind artifacts and builder API in the version in use.

Do not mix Jackson 2's `com.fasterxml.jackson.databind` classes with Jackson 3's `tools.jackson.databind` in the same code.

## 10. Examples Testing Null Policies

A simple test can confirm that `SKIP` preserves the initial value:

```java
class Preferences {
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

JUnit:

```java
@Test
void shouldKeepInitialValueWhenJsonPropertyIsNull() throws Exception {
    ObjectMapper mapper = new ObjectMapper();

    Preferences preferences = mapper.readValue(
            """
            {"nickname": null}
            """,
            Preferences.class
    );

    assertEquals("guest", preferences.getNickname());
}
```

Test for `FAIL`:

```java
class RequiredInput {
    private String code;

    @JsonSetter(nulls = Nulls.FAIL)
    public void setCode(String code) {
        this.code = code;
    }
}

@Test
void shouldRejectExplicitNull() {
    ObjectMapper mapper = new ObjectMapper();

    assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(
                    """
                    {"code": null}
                    """,
                    RequiredInput.class
            )
    );
}
```

When writing tests, separately check:

- Key absent.
- Key present with `null`.
- Key present with a valid value.
- Container with a `null` value.
- Container with a `null` element.
- Wrong-typed input or validation violations.

Tests should verify the final outcome and the exception contract the application needs, without depending on Jackson calling a specific internal implementation method.

## 11. How to Choose a Policy

| Property requirement | Suggested policy |
|---|---|
| `null` is a valid value and must clear the current value | `Nulls.SET` |
| `null` means keep the current value | `Nulls.SKIP` |
| `null` is invalid input | `Nulls.FAIL` |
| `null` needs to be converted to an empty value for the target type | `Nulls.AS_EMPTY` |
| Property follows the application's general configuration | `Nulls.DEFAULT` |
| Omit `null` elements in a collection/map | `contentNulls = Nulls.SKIP` |
| Reject `null` elements in a collection/map | `contentNulls = Nulls.FAIL` |

There is no single null policy right for every property. Choose based on business meaning and the API contract. For creation requests, `FAIL` may fit required fields; for partial updates, `SKIP` may preserve old data; for ordinary nullable fields, `SET` is usually the desired behavior.

## 12. Conclusion

`@JsonSetter` allows precise control over how Jackson handles `null` during deserialization. `nulls` controls the property's `null` value, while `contentNulls` controls `null` inside a collection, array, or map. The `SET`, `SKIP`, `FAIL`, `AS_EMPTY`, and `DEFAULT` options express different policies instead of leaving null behavior entirely up to defaults.

Distinguish missing keys from `null`-valued keys, and consider primitives, collections, partial updates, and mapper-wide configuration. When the API contract matters, write dedicated tests for each `null` state to ensure Jackson enforces the exact semantics the application intends.

## References

- [Jackson Annotations — JsonSetter](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonSetter.html)
- [Jackson Annotations — Nulls enum](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/Nulls.html)
- [Jackson Databind — ObjectMapper API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ObjectMapper.html)
- [Jackson Databind — Deserialization Features](https://github.com/FasterXML/jackson-databind/wiki/Deserialization-Features)

# Configuring Setter Behavior for Null with JsonSetter

When Jackson reads JSON into a Java object, a property may be absent from the input, may appear with a `null` value, or may have a concrete value. These three cases are not synonymous. In particular, in the JavaBean model, Jackson normally calls the setter when the property is present; if the JSON contains `null`, the setter can receive `null` and overwrite a value initialized in a constructor or field initializer.

The `@JsonSetter` annotation allows controlling how Jackson handles `null` values during deserialization. The two most important attributes are:

- `nulls`: policy for the `null` value of the property itself.
- `contentNulls`: policy for `null` elements inside a container such as an array, collection, or map.

By choosing the right policy, the application can reject `null`, skip the setter, convert `null` to an empty value, or use the default policy. This is especially important for request-receiving APIs, partial update data, and DTOs with initial values.

## 1. Distinguishing Missing Properties from Null-Valued Properties

Consider the DTO:

```java
public class Profile {
    private String nickname = "guest";

    public Profile() {
    }

    public String getNickname() {
        return nickname;
    }

    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
```

There are three inputs to distinguish:

**Case A — missing property:**

```json
{}
```

Jackson does not read the `nickname` property, so the setter is not called. The value `guest` from the field initializer is retained.

**Case B — property present with null:**

```json
{
  "nickname": null
}
```

With the typical default null policy, Jackson calls `setNickname(null)`. The value `guest` is replaced with `null`.

**Case C — property with a value:**

```json
{
  "nickname": "an"
}
```

Jackson calls `setNickname("an")`; the value after deserialization is `an`.

| Input | Is setter called? | Result with the DTO above |
|---|---|---|
| Missing key `nickname` | No | `guest` |
| `"nickname": null` | Yes, by default | `null` |
| `"nickname": "an"` | Yes | `an` |

`@JsonSetter` controls the case where the property is present but has a `null` value. It does not turn a missing property into `null` and does not automatically create a value for a key absent from the JSON.

## 2. @JsonSetter and the Two Attributes nulls/contentNulls

In Jackson 2.x, `@JsonSetter` belongs to the package:

```java
com.fasterxml.jackson.annotation.JsonSetter
```

Null policies via `nulls` and `contentNulls` are supported starting from Jackson 2.9.

You can place the annotation on the setter:

```java
public class Profile {
    private String nickname = "guest";

    @JsonSetter(nulls = Nulls.SKIP)
    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
```

Or place it on the field when the class uses field-based binding:

```java
public class Profile {
    @JsonSetter(nulls = Nulls.SKIP)
    private String nickname = "guest";
}
```

With a JavaBean, placing it on the setter usually clarifies the intent of input handling. If a logical property has a field, getter, and setter, avoid placing conflicting policies on multiple accessors; declare the annotation at the location that clearly represents the deserialization rule.

### 2.1. nulls: null of the property itself

`nulls` controls what happens when the property's JSON value is `null`:

```java
@JsonSetter(nulls = Nulls.SKIP)
public void setNickname(String nickname) {
    this.nickname = nickname;
}
```

Here, Jackson skips the assignment when the input has `"nickname": null`. The setter is not invoked for that `null` value.

### 2.2. contentNulls: null inside a container

`contentNulls` applies to `null` elements inside an array, collection, or map values. It does not control `null` for the container itself.

```java
public class Preferences {
    private List<String> tags = new ArrayList<>();

    @JsonSetter(contentNulls = Nulls.SKIP)
    public void setTags(List<String> tags) {
        this.tags = tags;
    }
}
```

With input:

```json
{
  "tags": ["java", null, "jackson"]
}
```

Jackson skips the `null` element in the list, and the setter receives a list containing `java` and `jackson`.

The two policies can be combined:

```java
@JsonSetter(
        nulls = Nulls.SKIP,
        contentNulls = Nulls.FAIL
)
public void setTags(List<String> tags) {
    this.tags = tags;
}
```

Result:

- If `tags` is `null`, the setter is skipped.
- If `tags` is an array containing a `null` element, deserialization fails.

These are two different levels of control. If you only declare `nulls = Nulls.SKIP`, `null` elements inside the list still follow the default `contentNulls` policy.

## 3. Options of the Nulls Enum

Jackson provides the `Nulls` enum to describe null policies:

| Value | Behavior |
|---|---|
| `Nulls.SET` | Assigns `null` as a normal value; typically calls the setter with `null` |
| `Nulls.SKIP` | Skips assigning the `null` property/element |
| `Nulls.FAIL` | Rejects `null` and raises a mapping error |
| `Nulls.AS_EMPTY` | Uses the empty value provided by the target type's deserializer |
| `Nulls.DEFAULT` | Uses the default policy configured at a higher scope; if no other configuration exists, the default behavior is usually `SET` |

### 3.1. Nulls.SET — assign null

`SET` is the common default choice:

```java
public class UserInput {
    private String displayName = "Anonymous";

    @JsonSetter(nulls = Nulls.SET)
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

With JSON:

```json
{
  "displayName": null
}
```

the setter is called with `null`, so the value `Anonymous` is overwritten.

You can omit writing the `nulls` attribute because `Nulls.DEFAULT` is the annotation's default, and the final default policy is typically equivalent to `SET` if the mapper is not configured otherwise.

### 3.2. Nulls.SKIP — skip when input is null

`SKIP` instructs Jackson not to assign a `null` value to the property:

```java
public class UserInput {
    private String displayName = "Anonymous";

    @JsonSetter(nulls = Nulls.SKIP)
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

When reading:

```json
{
  "displayName": null
}
```

Jackson does not call the setter for this property. The value `Anonymous` is preserved.

`SKIP` is useful when `null` means "do not update the current value". However, this is an API contract decision: if the client needs to clear a value by sending `null`, `SKIP` eliminates the ability to distinguish the intent to clear from the intent to keep unchanged.

### 3.3. Nulls.FAIL — reject null

If a required property must not be `null`, it can be rejected right at the deserialization step:

```java
public class CreateUserRequest {
    private String username;

    @JsonSetter(nulls = Nulls.FAIL)
    public void setUsername(String username) {
        this.username = username;
    }
}
```

Input:

```json
{
  "username": null
}
```

will cause a mapping error instead of calling the setter with `null`. Jackson 2.x typically represents this error with `InvalidNullException` (a kind of `MismatchedInputException`), along with the property path to pinpoint the location.

Note that `FAIL` only handles the case where the key is present and its value is `null`. If the `username` key is completely absent from the JSON, `@JsonSetter(nulls = Nulls.FAIL)` does not automatically treat that as an error. To require the property to appear, use a required-property mechanism or validation suited to the data model.

### 3.4. Nulls.AS_EMPTY — convert null to an empty value

`AS_EMPTY` asks Jackson to use the empty value provided by the target type's deserializer:

```java
public class SearchRequest {
    private String keyword = "default";

    @JsonSetter(nulls = Nulls.AS_EMPTY)
    public void setKeyword(String keyword) {
        this.keyword = keyword;
    }

    public String getKeyword() {
        return keyword;
    }
}
```

With the `String` deserializer, the empty value is typically the empty string `""`. Therefore, the JSON:

```json
{
  "keyword": null
}
```

can cause the setter to receive `""` instead of `null` or keeping `default`.

With collections, the empty value is typically an empty collection; with other types, the empty value depends on the deserializer implementation. Do not assume all types convert to the same value. If the application requires a specific replacement value, use setter logic, a custom deserializer, or an explicit default value.

### 3.5. Nulls.DEFAULT — use the default policy

`DEFAULT` does not mean "keep the Java default value" and does not mean "skip null". It tells Jackson to look up the null policy configured at another scope.

Example:

```java
@JsonSetter(nulls = Nulls.DEFAULT)
public void setNickname(String nickname) {
    this.nickname = nickname;
}
```

If the mapper has a global default of `SKIP`, this property uses the `SKIP` policy. If there is no overriding configuration, the behavior usually falls back to `SET`.

Therefore, `DEFAULT` is useful when a class wants to follow the application's general policy instead of hardcoding a behavior at the property level.

## 4. Controlling Null for Collection and Map Elements

`contentNulls` has the same `Nulls` options, but applies to each element of a container.

### 4.1. Skipping null elements in a List

```java
public class BatchRequest {
    private List<String> labels;

    @JsonSetter(contentNulls = Nulls.SKIP)
    public void setLabels(List<String> labels) {
        this.labels = labels;
    }

    public List<String> getLabels() {
        return labels;
    }
}
```

Input:

```json
{
  "labels": ["new", null, "priority", null]
}
```

The resulting list has two elements:

```text
["new", "priority"]
```

Note: this skips `null` elements inside the container. If the entire `labels` property is `null`, the property's `nulls` policy determines whether the setter is called.

### 4.2. Rejecting null elements

```java
@JsonSetter(contentNulls = Nulls.FAIL)
public void setLabels(List<String> labels) {
    this.labels = labels;
}
```

With input containing a `null` element, Jackson rejects the payload. This is suitable when every element in the collection must have a value.

### 4.3. Converting null elements to an empty value

```java
@JsonSetter(contentNulls = Nulls.AS_EMPTY)
public void setLabels(List<String> labels) {
    this.labels = labels;
}
```

With `List<String>`, a `null` element can become an empty string because the `String` deserializer's empty value is `""`. Illustrative result:

```text
["new", "", "priority"]
```

With elements of complex types, the empty value can differ and depends on the deserializer. Check the exact element type of the container.

### 4.4. Map: contentNulls applies to values

JSON objects map to maps. With `Map<String, String>`, `null` values are governed by `contentNulls`:

```java
public class UserMetadata {
    private Map<String, String> attributes;

    @JsonSetter(contentNulls = Nulls.SKIP)
    public void setAttributes(Map<String, String> attributes) {
        this.attributes = attributes;
    }
}
```

Input:

```json
{
  "attributes": {
    "region": "apac",
    "nickname": null,
    "team": "platform"
  }
}
```

When `SKIP` is applied, the `nickname` entry is omitted; the remaining entries are kept.

`contentNulls` controls values inside the map, not JSON key names. Keys must still be converted according to the corresponding key deserializer.

## 5. Combining nulls and contentNulls

A container property may need separate policies for both the container and its elements:

```java
public class ImportRequest {
    private List<String> tags = new ArrayList<>();

    @JsonSetter(
            nulls = Nulls.SKIP,
            contentNulls = Nulls.FAIL
    )
    public void setTags(List<String> tags) {
        this.tags = tags;
    }

    public List<String> getTags() {
        return tags;
    }
}
```

Behavior:

| JSON input | Result |
|---|---|
| Missing key `tags` | Setter is not called; keeps initialized list |
| `"tags": null` | Setter is skipped; keeps initialized list |
| `"tags": []` | Setter receives an empty list |
| `"tags": ["a", "b"]` | Setter receives a two-element list |
| `"tags": ["a", null]` | Deserialization fails because `null` element is rejected |

This example clearly illustrates the two policy levels. `nulls` only checks the property's value; `contentNulls` only checks the container's content.

## 6. Applying Null Policies at the Mapper Scope

It is not always necessary to repeat `@JsonSetter` on every property. Jackson 2.x allows setting a default setter null policy at the mapper level or configuring overrides by type.

### 6.1. Default setter info for the entire mapper

Example applying `SKIP` for `null` values and `FAIL` for `null` elements in containers:

```java
ObjectMapper mapper = new ObjectMapper();

mapper.setDefaultSetterInfo(
        JsonSetter.Value.construct(Nulls.SKIP, Nulls.FAIL)
);
```

This configuration provides defaults for properties that do not have their own policy. When a property annotation specifies `Nulls.DEFAULT` or does not declare a null policy attribute, Jackson can use the corresponding default value.

This is a broad-impact option. Before enabling it, verify whether `null` has the same meaning across all DTOs. For example, one endpoint uses `null` to clear a field while another endpoint uses `null` to leave it unchanged; a global `SKIP` could break the first endpoint's contract.

### 6.2. Override by data type

Jackson 2.x also supports config overrides by Java type:

```java
ObjectMapper mapper = new ObjectMapper();

mapper.configOverride(String.class)
        .setSetterInfo(JsonSetter.Value.forValueNulls(Nulls.FAIL));
```

The configuration above sets the default policy for `String` properties during deserialization. It is useful when you want every string in a group of models to follow a consistent rule, but you also need to consider the scope of impact: a `String` might be a required field in one DTO yet optional in another.

Prefer property-level annotations when contracts vary per field; only use global or type overrides when it is genuinely a universal rule.

### 6.3. Precedence between annotations and default configuration

It can be understood by the following principle:

1. An explicit policy on the property describes that property's specific behavior.
2. If the property uses `Nulls.DEFAULT` or specifies no policy, Jackson looks up the type override/mapper default configuration.
3. If there is no overriding configuration, Jackson uses databind's default behavior, usually assigning `null`.

When multiple configuration layers exist, test on the actual mapper rather than looking at a single annotation in isolation.

## 7. Null Policy with Primitives and Wrappers

Primitives cannot store `null`, whereas wrappers can:

```java
public class RetryConfig {
    private int maxAttempts = 3;
    private Integer delaySeconds = 10;

    @JsonSetter(nulls = Nulls.SKIP)
    public void setMaxAttempts(int maxAttempts) {
        this.maxAttempts = maxAttempts;
    }

    @JsonSetter(nulls = Nulls.FAIL)
    public void setDelaySeconds(Integer delaySeconds) {
        this.delaySeconds = delaySeconds;
    }
}
```

- For `maxAttempts`, `SKIP` causes the setter not to be called on `null` input, so the value `3` is preserved.
- For `delaySeconds`, `FAIL` rejects `null` instead of assigning `null` to the wrapper.

Without a specific null policy, null behavior for primitives also depends on `DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES`. When this feature is disabled (the default in many Jackson 2.x configurations), `null` for a primitive usually becomes the default value such as `0` or `false`. When enabled, Jackson rejects `null` for primitives.

```java
ObjectMapper mapper = JsonMapper.builder()
        .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
        .build();
```

Do not use primitives if the API needs to clearly distinguish three states: omitting the property, sending `null`, and sending a default value such as `0`. A wrapper type or a dedicated update model expresses this meaning better.

## 8. Using JsonSetter in Partial Update APIs

An important use case is updating an existing object. For example, a `PATCH` API wants to keep the old value when the client sends `null`:

```java
public class UserProfile {
    private String displayName;
    private String phone;

    @JsonSetter(nulls = Nulls.SKIP)
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    @JsonSetter(nulls = Nulls.SKIP)
    public void setPhone(String phone) {
        this.phone = phone;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getPhone() {
        return phone;
    }
}
```

You can read JSON to update an existing instance using `readerForUpdating(...)`:

```java
UserProfile existing = loadProfile();

ObjectReader updater = mapper.readerForUpdating(existing);

UserProfile updated = updater.readValue("""
        {
          "displayName": "An",
          "phone": null
        }
        """);
```

With `SKIP`, `displayName` is updated to `An`, while `phone` keeps its current value.

However, this is one specific API convention. In many `PATCH` contracts, the client needs three states:

- Missing key: no change.
- Key present with `null`: clear the value.
- Key present with value: replace with the new value.

If `Nulls.SKIP` is set, the first two states are merged into one. When clear operations must be supported, use `SET` or a patch model that explicitly represents presence/null, and handle the business logic in the service. Do not let annotations accidentally dictate the update semantics of the entire API.

## 9. Limitations and Points to Note

### 9.1. JsonSetter does not replace validation

`Nulls.FAIL` only rejects `null`. It does not verify that a string matches a format, that a number is within a valid range, or that an object satisfies business invariants. For example, `"age": -10` is not `null` but is still invalid if the domain does not allow negative ages.

Use Bean Validation such as `@NotNull`, `@NotBlank`, `@Min`, and business-layer validation for those respective rules. Remember that validation typically runs after Jackson constructs the object; `@JsonSetter(nulls = Nulls.FAIL)` helps reject `null` directly during binding.

### 9.2. JsonSetter applies to property binding, not every null in every context

`nulls` controls property `null`. `contentNulls` controls `null` inside containers. `null` at the JSON root, `null` for constructor creator parameters, or `null` handled by custom deserializers may follow separate processing paths. Do not assume setter annotations cover every `null` context in a document.

### 9.3. Null inside a collection differs from null of the collection

With:

```json
{
  "tags": null
}
```

that is `null` of the `tags` property, controlled by `nulls`.

With:

```json
{
  "tags": ["java", null]
}
```

that is `null` of an element in the list, controlled by `contentNulls`.

The two configurations can differ: for example, a `null` property is skipped while a `null` element fails.

### 9.4. Defaults and configuration depend on version

The mapper configuration API examples in this article target Jackson 2.x. Jackson 3 changes packages and moves mappers/factories to an immutable model, requiring configuration via the corresponding builder API. Annotation null policies remain an important concept, but when upgrading major versions, verify the annotation/databind artifacts and builder API in the version in use.

Do not mix Jackson 2's `com.fasterxml.jackson.databind` classes with Jackson 3's `tools.jackson.databind` in the same code.

## 10. Examples Testing Null Policies

A simple test can confirm that `SKIP` preserves the initial value:

```java
class Preferences {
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

JUnit:

```java
@Test
void shouldKeepInitialValueWhenJsonPropertyIsNull() throws Exception {
    ObjectMapper mapper = new ObjectMapper();

    Preferences preferences = mapper.readValue(
            """
            {"nickname": null}
            """,
            Preferences.class
    );

    assertEquals("guest", preferences.getNickname());
}
```

Test for `FAIL`:

```java
class RequiredInput {
    private String code;

    @JsonSetter(nulls = Nulls.FAIL)
    public void setCode(String code) {
        this.code = code;
    }
}

@Test
void shouldRejectExplicitNull() {
    ObjectMapper mapper = new ObjectMapper();

    assertThrows(
            JsonMappingException.class,
            () -> mapper.readValue(
                    """
                    {"code": null}
                    """,
                    RequiredInput.class
            )
    );
}
```

When writing tests, separately check:

- Key absent.
- Key present with `null`.
- Key present with a valid value.
- Container with a `null` value.
- Container with a `null` element.
- Wrong-typed input or validation violations.

Tests should verify the final outcome and the exception contract the application needs, without depending on Jackson calling a specific internal implementation method.

## 11. How to Choose a Policy

| Property requirement | Suggested policy |
|---|---|
| `null` is a valid value and must clear the current value | `Nulls.SET` |
| `null` means keep the current value | `Nulls.SKIP` |
| `null` is invalid input | `Nulls.FAIL` |
| `null` needs to be converted to an empty value for the target type | `Nulls.AS_EMPTY` |
| Property follows the application's general configuration | `Nulls.DEFAULT` |
| Omit `null` elements in a collection/map | `contentNulls = Nulls.SKIP` |
| Reject `null` elements in a collection/map | `contentNulls = Nulls.FAIL` |

There is no single null policy right for every property. Choose based on business meaning and the API contract. For creation requests, `FAIL` may fit required fields; for partial updates, `SKIP` may preserve old data; for ordinary nullable fields, `SET` is usually the desired behavior.

## 12. Conclusion

`@JsonSetter` allows precise control over how Jackson handles `null` during deserialization. `nulls` controls the property's `null` value, while `contentNulls` controls `null` inside a collection, array, or map. The `SET`, `SKIP`, `FAIL`, `AS_EMPTY`, and `DEFAULT` options express different policies instead of leaving null behavior entirely up to defaults.

Distinguish missing keys from `null`-valued keys, and consider primitives, collections, partial updates, and mapper-wide configuration. When the API contract matters, write dedicated tests for each `null` state to ensure Jackson enforces the exact semantics the application intends.

## References

- [Jackson Annotations — JsonSetter](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonSetter.html)
- [Jackson Annotations — Nulls enum](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/Nulls.html)
- [Jackson Databind — ObjectMapper API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-databind/latest/com/fasterxml/jackson/databind/ObjectMapper.html)
- [Jackson Databind — Deserialization Features](https://github.com/FasterXML/jackson-databind/wiki/Deserialization-Features)
