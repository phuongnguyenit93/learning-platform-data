# Distinguishing Missing Properties, Nulls, and Empty Values

In JSON, a property can be absent, present with a `null` value, or present with an empty value such as an empty string, an empty array, or an empty object. These states look similar at a glance, but they carry different meanings for the API contract and for how Jackson constructs Java objects.

For example, the following three payloads are not equivalent:

~~~json
{}
~~~

~~~json
{ "nickname": null }
~~~

~~~json
{ "nickname": "" }
~~~

- The first payload does not send the `nickname` property.
- The second payload sends the `nickname` property, and its value is `null`.
- The third payload sends a zero-length string.

If the application uses all three states to decide how to update data, distinguishing them is mandatory. If the application only needs to know whether `nickname` has content, multiple states can be normalized to the same result, but that must be a deliberate decision.

Jackson maps these JSON states to Java types based on the target type, constructors, initializers, annotations, and configuration. Understanding each layer helps avoid accidentally turning missing data into default values or losing the meaning of partial updates.

## 1. Frequently Confused States

Consider the `tags` property of a request:

| JSON | Data-level meaning |
|---|---|
| Missing `tags` property | The producer did not provide `tags` information. |
| "tags": null | The producer provided `tags`, but the value is explicitly specified as `null`. |
| "tags": "" | A string exists, but has no characters. |
| "tags": [] | A list exists, but has no elements. |
| "tags": {} | An object exists, but has no child properties. |
| "tags": ["java"] | A list with one element. |

Other values also need to be distinguished:

- `0` is a valid number, not a missing value.
- `false` is a valid boolean value, not a missing value.
- A string containing only whitespace is not the same as an empty string.
- An array with a `null` element is not the same as an empty array.
- An object with a property whose value is `null` is not the same as an empty object.

Example:

~~~json
{
  "enabled": false,
  "retryCount": 0,
  "description": "",
  "tags": [],
  "metadata": {},
  "aliases": [null]
}
~~~

All of the properties above are present. If code only checks truthy/falsy or only checks for non-null values, it can accidentally discard valid data such as `false` and `0`.

## 2. JSON Has Fewer Data Types Than Java

JSON distinguishes object, array, string, number, boolean, and null. JSON does not have a separate type to represent the "property not sent" state; absence is represented by omitting the name/value pair from the object.

Java additionally has primitive types, reference types, collections, `Optional`, and domain types. When Jackson deserializes, an absent state does not automatically become a special Java object. The result depends on the target type and how the object is constructed.

| Java Type | When property is missing | When JSON sends null |
|---|---|---|
| String | Usually `null` if there is no other initializer. | Usually `null`. |
| Integer, Long, Boolean | Usually `null` if there is no other initializer. | Usually `null`. |
| int, long, boolean | Default value of the primitive type if there is no other creator/default: `0` or `false`. | May be converted to the default value depending on configuration; can be rejected with the appropriate feature. |
| List, Map | Usually `null` if there is no other initializer. | Usually `null`. |
| String with a field initializer | The initial value may be retained if the property is not assigned. | May be overwritten with `null` when the setter/property is processed. |
| Optional<T> | With a module supporting `Optional`, usually becomes `Optional.empty()`. | Usually also becomes `Optional.empty()`; the distinction cannot be preserved using plain `Optional` alone. |

This table describes common behavior with bean binding. Constructor-based binding, creator properties, custom deserializers, and Jackson configuration can change the result. When missing and null states have different business meanings, do not guess from the default table; explicitly define the binding approach and test it.

## 3. Missing Properties When Deserializing a POJO

With a Java bean that has a no-arg constructor and setters, Jackson typically only calls setters for the properties present in the JSON.

~~~java
public class ProfileRequest {
    private String nickname = "guest";
    private int age = 18;

    public ProfileRequest() {
    }

    public String getNickname() {
        return nickname;
    }

    public void setNickname(String nickname) {
        this.nickname = nickname;
    }

    public int getAge() {
        return age;
    }

    public void setAge(int age) {
        this.age = age;
    }
}
~~~

When reading:

~~~json
{}
~~~

Jackson creates the object using the no-arg constructor. Because the JSON does not contain `nickname` and `age`, the corresponding setters are not called. The field initializers may be retained: `nickname` is `"guest"` and `age` is `18`.

This is useful behavior when the application wants to provide defaults for omitted properties. However, it can also hide the fact that the producer forgot to send a required field.

If the fields do not have initializers:

~~~java
private String nickname;
private int age;
~~~

then the state after reading an empty object is usually `nickname` equal to `null` and `age` equal to `0`.

Therefore, the value of a missing property is not determined solely by JSON. It also depends on how the class initializes its state.

## 4. Present Properties with Null

With the same bean above, the payload:

~~~json
{
  "nickname": null,
  "age": null
}
~~~

differs from an empty object. Jackson sees the two properties and handles the `null` values for them.

For `nickname` of type `String`, the value is usually assigned as `null`, overwriting the initial value `"guest"`. For `age` of type `int`, Java cannot store `null`. Jackson can convert `null` to the primitive type's default value under the default configuration, or reject it if the appropriate feature is enabled.

You can require rejecting `null` for primitive types:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES)
    .build();
~~~

When this feature is enabled, JSON sending `null` to an `int` or `boolean` property will cause a deserialization error instead of silently converting to `0` or `false`.

The feature above handles `null` into primitives. It does not mean every missing primitive will be rejected. To control missing properties, you need to consider creator binding, validation, or a dedicated mechanism.

## 5. Distinguishing Null from Empty Values

An empty string is still a `String` value:

~~~json
{ "nickname": "" }
~~~

An empty list is still a `List`:

~~~json
{ "tags": [] }
~~~

An empty object is still an object:

~~~json
{ "preferences": {} }
~~~

These values usually deserialize into an empty `String`, an empty collection, or an object whose properties were not provided. They do not automatically turn into `null`.

Business rules may distinguish:

- `nickname` `null`: the user has not specified a nickname or requests to clear the nickname.
- empty `nickname`: the user sent a string without entering any characters.
- whitespace-only `nickname`: contains characters, but no meaningful content.
- empty `tags`: the user wants the current tag list to become a list with no elements.
- `tags` `null`: the user did not provide a usable value or wants to clear the list, depending on the contract.

There is no single universal meaning for null or empty across all APIs. The contract must specify their meanings.

## 6. Controlling Null with @JsonSetter

Jackson provides the `@JsonSetter` annotation to specify how `null` values are handled when assigning a property. The `nulls` attribute lets you choose a policy:

| Nulls | Behavior |
|---|---|
| SET | Assigns `null` following normal behavior. |
| SKIP | Skips the assignment when the input is `null`. |
| FAIL | Throws an error when the input is `null`. |
| AS_EMPTY | Uses the empty value provided by that type's deserializer. |
| DEFAULT | Uses the configuration's default policy. |

For example, if `null` means keeping the initial value, you can use `SKIP` on the setter:

~~~java
public class ProfileRequest {
    private String nickname = "guest";

    public String getNickname() {
        return nickname;
    }

    @JsonSetter(value = "nickname", nulls = Nulls.SKIP)
    public void setNickname(String nickname) {
        this.nickname = nickname;
    }
}
~~~

With the payload:

~~~json
{ "nickname": null }
~~~

the setter is skipped according to the `SKIP` policy, so `nickname` retains its initial value `"guest"`.

If `null` must be rejected:

~~~java
@JsonSetter(value = "nickname", nulls = Nulls.FAIL)
public void setNickname(String nickname) {
    this.nickname = nickname;
}
~~~

If a `null` collection needs to be converted into an empty collection, you can use `AS_EMPTY`:

~~~java
public class SearchRequest {
    private List<String> tags = new ArrayList<>();

    @JsonSetter(value = "tags", nulls = Nulls.AS_EMPTY)
    public void setTags(List<String> tags) {
        this.tags = tags;
    }

    public List<String> getTags() {
        return tags;
    }
}
~~~

`AS_EMPTY` behavior depends on the empty value provided by the deserializer. For common collections, the result is usually an empty collection. Check the specific type being used if the empty value has special semantics.

Note that `SKIP` on a setter/field is a useful approach for mutable beans. With a constructor creator, parameters are collected before the constructor is called; do not assume `SKIP` will preserve field initializer values the way it does with setters. For creator properties, use the features that control missing/null creators and test directly.

## 7. Collection Null and Null Inside a Collection

Jackson distinguishes a `null` for the entire container from a `null` for individual elements.

Example:

~~~json
{
  "tags": null,
  "aliases": ["linh", null, "minh"]
}
~~~

- `tags` is `null`: the entire collection property has the value `null`.
- `aliases` is an array with three elements, in which the second element is `null`.

`@JsonSetter` supports two attributes:

- `nulls`: handles `null` for the property itself.
- `contentNulls`: handles `null` for individual elements inside a collection, map, or applicable container.

Example:

~~~java
public class ProfileRequest {
    private List<String> tags;

    @JsonSetter(
        value = "tags",
        nulls = Nulls.AS_EMPTY,
        contentNulls = Nulls.FAIL
    )
    public void setTags(List<String> tags) {
        this.tags = tags;
    }

    public List<String> getTags() {
        return tags;
    }
}
~~~

With this configuration, a `null` `tags` can be converted into an empty collection, while a `null` element inside the array is rejected.

If the business logic allows `null` elements, do not enable `FAIL` mechanically. For example, a list containing `null` elements may be valid data in a legacy contract, even though new API designs should generally avoid this hard-to-handle data shape.

## 8. Controlling Required Properties in Constructors

With constructor-based binding, Jackson must collect values before invoking the constructor. Missing fields and `null` fields need to be controlled separately.

You can mark creator properties as required:

~~~java
public record CreateUserRequest(
    @JsonProperty(value = "username", required = true)
    String username,
    @JsonProperty(value = "email", required = true)
    String email
) {}
~~~

The `FAIL_ON_MISSING_CREATOR_PROPERTIES` configuration requires that creator properties not be missing:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
    .build();
~~~

To reject creator properties with a `null` value, you can enable:

~~~java
ObjectMapper strictMapper = JsonMapper.builder()
    .enable(DeserializationFeature.FAIL_ON_MISSING_CREATOR_PROPERTIES)
    .enable(DeserializationFeature.FAIL_ON_NULL_CREATOR_PROPERTIES)
    .build();
~~~

The two features have different meanings:

- `FAIL_ON_MISSING_CREATOR_PROPERTIES` rejects creator properties that are absent.
- `FAIL_ON_NULL_CREATOR_PROPERTIES` rejects creator properties that are provided with a `null` value.

When you only need to control one parameter or one type, you can create an `ObjectReader` with dedicated features instead of enabling them globally. After deserialization, business validation is still needed for `username`, `email`, and other conditions.

You should not treat `@JsonProperty(required = true)` as a general-purpose validation mechanism for every field of a mutable bean. The `required` attribute is primarily meaningful for creator properties; for beans with setters, use validation or appropriate deserialization policies.

## 9. Checking State with JsonNode

When you need to accurately distinguish a non-existent property from a property with a `null` value, Jackson's tree model is very useful.

~~~java
JsonNode root = mapper.readTree(json);

JsonNode nickname = root.get("nickname");

if (nickname == null) {
    // Property does not exist.
} else if (nickname.isNull()) {
    // Property is present with JSON null.
} else if (nickname.isTextual() && nickname.asText().isEmpty()) {
    // Property is present with an empty string.
}
~~~

You can use `path`:

~~~java
JsonNode nickname = root.path("nickname");

if (nickname.isMissingNode()) {
    // Property is missing.
} else if (nickname.isNull()) {
    // Property exists and has a null value.
}
~~~

The two APIs have a difference:

- `get("nickname")` returns Java `null` when the property does not exist; if the property is present with JSON `null`, it returns `NullNode`.
- `path("nickname")` returns `MissingNode` when the property does not exist; if the property is present with JSON `null`, it returns `NullNode`.

Utility methods:

| API | Meaning |
|---|---|
| has("nickname") | `true` if the property exists, even when the value is JSON `null`. |
| hasNonNull("nickname") | `true` if the property exists and is not JSON `null`. |
| get("nickname") | Returns the node or Java `null` if the property does not exist. |
| path("nickname") | Returns the node or `MissingNode` if the property does not exist. |
| isMissingNode() | Checks whether the node represents a non-existent property. |
| isNull() | Checks whether the node is JSON `null`. |

You should not use `asText()` alone to distinguish states. Some node-to-String conversions can return an empty string or fallback value for missing/null nodes, causing the original state information to be lost.

## 10. Distinguishing Missing and Null in Partial Update APIs

The most significant difference usually appears in `PATCH` APIs or partial update operations.

Suppose the current profile is:

~~~json
{
  "displayName": "Linh",
  "nickname": "L"
}
~~~

The client sends:

~~~json
{
  "displayName": "Linh Nguyen"
}
~~~

If the contract specifies that a missing property means no change, `nickname` must remain unchanged.

If the client sends:

~~~json
{
  "nickname": null
}
~~~

the contract may specify clearing `nickname`.

If the client sends:

~~~json
{
  "nickname": ""
}
~~~

the contract may specify setting `nickname` to an empty string, or rejecting it as invalid. The meaning cannot be inferred from JSON alone.

The problem is that a regular Java DTO with nullable fields typically does not preserve the distinction between a missing property and an explicit `null` property after deserialization. Both can become `null`.

There are several ways to model this:

### Using the tree model to check presence

For `PATCH` requests with a small number of fields or needing special logic, you can read into a `JsonNode`, check `has`/`hasNonNull`, and then apply changes intentionally.

~~~java
JsonNode patch = mapper.readTree(requestBody);

if (patch.has("nickname")) {
    JsonNode value = patch.get("nickname");

    if (value.isNull()) {
        profile.clearNickname();
    } else {
        profile.changeNickname(value.asText());
    }
}
~~~

This snippet distinguishes a non-existent property from a present property. If `value` is an object or array instead of a string, you need to check the node type before calling `asText` and return an appropriate validation error.

### Using a three-state wrapper

OpenAPI's `jackson-databind-nullable` library provides `JsonNullable` to distinguish `undefined` from explicit `null` and a concrete value. Conceptual model:

- `JsonNullable.undefined()`: the property is absent.
- `JsonNullable.of(null)`: the property is present with `null`.
- `JsonNullable.of(value)`: the property is present with a value.

Usage requires adding the corresponding dependency and registering `JsonNullableModule` according to the library version's documentation:

~~~java
public class ProfilePatchRequest {
    private JsonNullable<String> nickname = JsonNullable.undefined();

    public JsonNullable<String> getNickname() {
        return nickname;
    }

    public void setNickname(JsonNullable<String> nickname) {
        this.nickname = nickname;
    }
}
~~~

When applying this, carefully verify how the module handles missing properties, `null`, and serialization. Do not simply replace `String` with `Optional<String>` and expect three states; plain `Optional` only has empty or present and usually merges missing and `null` during deserialization.

### Using JSON Merge Patch or JSON Patch conventions

If the API adopts JSON Merge Patch, `null` in a patch object means deleting the property according to that format's rules. This differs from a regular JSON DTO where `null` is just a value. If the API needs to explicitly represent delete, replace, and add operations, JSON Patch or a dedicated command contract can be used.

Do not mix `PATCH` semantics into every request DTO. `POST`/`PUT`/`PATCH` may have different presence rules; document them clearly in the contract and test each operation.

## 11. Controlling Null and Empty Data During Serialization

These states also need to be considered on the JSON output side.

Jackson provides `@JsonInclude` to decide which properties are included in the output:

~~~java
@JsonInclude(JsonInclude.Include.NON_NULL)
public record ProfileResponse(
    String nickname,
    List<String> tags
) {}
~~~

With `NON_NULL`, properties with a `null` value are omitted during serialization. For example, a Java object with a `null` `nickname` can be written as:

~~~json
{
  "tags": []
}
~~~

To exclude common empty values as well, you can use `NON_EMPTY`:

~~~java
@JsonInclude(JsonInclude.Include.NON_EMPTY)
public record ProfileResponse(
    String nickname,
    List<String> tags,
    Map<String, String> metadata
) {}
~~~

`NON_EMPTY` can omit empty strings, empty collections, empty maps, and empty values as defined by the type. Thus, it has a broader scope than `NON_NULL`.

Some common options:

| Include | General behavior |
|---|---|
| ALWAYS | Always includes the property, even when `null`. |
| NON_NULL | Omits properties with a `null` value. |
| NON_ABSENT | Omits `null` values and absent values of types supporting the absent concept, such as `Optional`. |
| NON_EMPTY | Omits `null` and empty values according to Jackson's rules. |
| NON_DEFAULT | Omits values considered default according to the configuration context. |

Remember that `@JsonInclude` only controls serialization. It does not make a property required during deserialization, nor does it preserve presence state lost during reading.

If the contract requires always emitting `tags` as an empty array when there are no elements, do not use `NON_EMPTY` for that property. Conversely, if `null` and empty both mean there is no content, `NON_EMPTY` may be appropriate.

## 12. Validation Should Run After Understanding Presence

Jackson is responsible for parsing and binding. Bean Validation or business logic is responsible for evaluating whether values are valid.

Example:

~~~java
public record CreateProfileRequest(
    @NotBlank String displayName,
    @NotNull List<@NotBlank String> tags
) {}
~~~

- `@NotNull` checks that the value is not `null`.
- `@NotBlank` checks that the string is not `null`, not empty, and has non-whitespace characters.
- For collections, `@NotEmpty` can be used if the collection is required to have at least one element.
- Constraints on collection elements validate each element, not just the container.

However, if a field has an initializer, a missing property can retain that value and pass validation. If the contract requires the client to send the field, presence must be checked in creator binding or a tree/wrapper model, rather than relying solely on `@NotNull`.

With a constructor creator, you can use required properties and `FAIL_ON_MISSING_CREATOR_PROPERTIES`. For explicit `null`, use `FAIL_ON_NULL_CREATOR_PROPERTIES` or an appropriate null policy. Then run Bean Validation for constraints such as length, format, and value range.

## 13. Contract Design Checklist per Property

When adding a property to a request or response, clearly determine:

1. Is the property required to be present?
2. If present, is `null` allowed?
3. Is an empty string valid?
4. Is an empty collection different from `null`?
5. Does a missing property mean default, no change, or an error?
6. Does an explicit `null` mean no value, clear value, or an error?
7. During serialization, should `null` and empty values be included in the output?
8. Is it necessary to distinguish presence to support `PATCH` or partial updates?

These answers must be consistent across producer, consumer, DTO, Jackson configuration, and validation. A single annotation cannot define the entire contract.

## Conclusion

Missing properties, `null`, and empty values are three distinct states at the JSON level. Jackson can map them to different Java results depending on the target type, field initializer, creator, annotations, and configuration features.

Define the meaning of each state clearly in the contract. Use `@JsonSetter` to control explicit `null`, creator features to control required properties, `JsonNode` or a three-state wrapper when presence needs to be preserved for `PATCH`, and `@JsonInclude` to decide how `null`/empty values are written to JSON. Test missing, `null`, empty, `0`, and `false` cases separately to avoid data loss or unintentionally changing operation semantics.
