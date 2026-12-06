# Handling Null in Elements of Arrays, Collections, and Maps

In JSON, `null` can appear at multiple levels: in place of an entire property, as an element of an array or collection, or as the value of a key in an object. These positions carry different meanings. When using Jackson, you must distinguish **container null** from **content null**, and also distinguish a `null` value from an absent property or key.

The following three payloads are not equivalent:

```json
{}
```

```json
{ "tags": null }
```

```json
{ "tags": ["java", null, "jackson"] }
```

The first case has no `tags` property. The second case has the property, but the entire collection is `null`. The third case has a collection with three elements, in which the second element is `null`. How these states are handled affects the deserialized data, validation, and the JSON serialized back out.

## 1. Container Null and Content Null

A container is a structure holding multiple values, such as an array, `List`, `Set`, or `Map`. There are two levels of `null`:

- **Container null:** the array, collection, or map itself is `null`.
- **Content null:** the container exists, but one or more elements/values inside it are `null`.

| JSON | Meaning | Common Java state |
|---|---|---|
| Missing property `items` | Property is absent | Field keeps its initialized or default value. |
| `"items": null` | Entire container is `null` | `items == null` by default. |
| `"items": []` | Empty container | Collection/array exists with no elements. |
| `"items": [null]` | One content `null` | One `null` element if the target type allows it. |
| `"items": ["A", null]` | Valid values interspersed with `null` | Container has two elements; the second element is `null`. |

For `Map`, you must distinguish `null` in values from `null` in keys:

```json
{
  "attributes": {
    "color": "blue",
    "comment": null
  }
}
```

Here `comment` is a string key with a `null` value. JSON objects use string property names; `"null"` is a four-character key, not a Java `null` key.

## 2. Default Behavior with Arrays and Collections

Jackson typically preserves `null` inside arrays or collections if the element type is a reference type and no configuration removes `null`.

```java
public class BatchRequest {
    private String[] codes;
    private List<String> labels;

    public String[] getCodes() { return codes; }
    public void setCodes(String[] codes) { this.codes = codes; }
    public List<String> getLabels() { return labels; }
    public void setLabels(List<String> labels) { this.labels = labels; }
}
```

Reading JSON:

```java
String json = """
    {
      "codes": ["A1", null, "A3"],
      "labels": ["primary", null, "archived"]
    }
    """;

BatchRequest request = mapper.readValue(json, BatchRequest.class);

System.out.println(request.getCodes().length);  // 3
System.out.println(request.getCodes()[1]);      // null
System.out.println(request.getLabels().size()); // 3
System.out.println(request.getLabels().get(1)); // null
```

For reference element types such as `String`, `User`, `Integer`, or DTOs, `null` can be kept directly. Collections do not automatically discard `null` merely because an element holds no data.

### 2.1. Element position can carry meaning

JSON arrays are ordered and positional. If `null` is preserved, the element at index 1 remains `null` and the third element remains at index 2. `List` also preserves order and can contain `null` depending on the implementation.

```java
List<String> names = Arrays.asList("An", null, "Bình");
String[] values = {"A", null, "C"};
```

If configured to skip `null`, the collection becomes shorter and the indices of subsequent elements shift. For lists of coordinates, data columns, or ordered slots, do not skip `null` if position carries business meaning.

### 2.2. Container null differs from an empty container

```json
{ "labels": null }
```

```json
{ "labels": [] }
```

The first payload usually makes the property `null`; the second payload creates an empty collection. An API can use this difference to represent "no list provided", "clear the list", or "provided a list with zero elements".

If the field is initialized:

```java
public class SearchRequest {
    private List<String> tags = new ArrayList<>();
}
```

When the property is missing and Jackson does not call the setter, the initialized value can remain an empty list. When the JSON has `"tags": null`, default behavior typically assigns `null`. This can be changed using `@JsonSetter(nulls = ...)`.

## 3. Primitive Arrays and Wrapper Arrays

Java arrays can hold primitives or reference types. Primitives cannot store `null`; wrappers can:

| Java Type | Can hold null? | JSON `[1, null, 3]` |
|---|---|---|
| `int[]` | No | `null` may be coerced to the default value if strict checking is not enabled. |
| `Integer[]` | Yes | Preserves `null` at the second position. |
| `boolean[]` | No | `null` may become `false` if coerced. |
| `Boolean[]` | Yes | Preserves `null` at the corresponding position. |
| `long[]` | No | `null` may become `0L` if coerced. |
| `Long[]` | Yes | Preserves `null` at the corresponding position. |

Example:

```java
public class NumberBatch {
    private int[] primitiveValues;
    private Integer[] wrapperValues;

    public int[] getPrimitiveValues() { return primitiveValues; }
    public void setPrimitiveValues(int[] values) { primitiveValues = values; }
    public Integer[] getWrapperValues() { return wrapperValues; }
    public void setWrapperValues(Integer[] values) { wrapperValues = values; }
}
```

```json
{
  "primitiveValues": [1, null, 3],
  "wrapperValues": [1, null, 3]
}
```

With common default Jackson settings, `null` for a primitive can be converted to its default value because `DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES` is disabled by default. This loses the distinction between `null` and `0`/`false`.

If you need to reject `null` for primitives:

```java
ObjectMapper mapper = new ObjectMapper()
    .enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES);

ObjectReader strictReader = mapper.readerFor(NumberBatch.class)
    .with(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES);
```

When this feature is enabled, `null` at a position bound to a primitive causes a mapping error instead of silently becoming the default value. If `null` is a valid state, use a wrapper such as `Integer[]`, `Boolean[]`, or `List<Integer>`.

## 4. Null in Map: Values and Keys

A Java `Map` is usually mapped to a JSON object. Property names become keys; property values are deserialized into values according to the generic type.

```java
public class Settings {
    private Map<String, String> attributes;

    public Map<String, String> getAttributes() { return attributes; }
    public void setAttributes(Map<String, String> attributes) {
        this.attributes = attributes;
    }
}
```

```json
{
  "attributes": {
    "theme": "dark",
    "description": null
  }
}
```

Result:

```java
Settings settings = mapper.readValue(json, Settings.class);

settings.getAttributes().containsKey("description"); // true
settings.getAttributes().get("description");         // null
settings.getAttributes().get("missing");             // null
```

Calling `get` alone is not enough to distinguish an existing key with a `null` value from a missing key. Use `containsKey` when you need to tell the difference.

### 4.1. Null value differs from an absent key

```json
{ "description": null }
```

```json
{}
```

With `Map<String, String>`, the first object creates an entry with key `description` and value `null`; the second object creates no entry. This distinction is useful for patch documents and data synchronization: a missing key can mean "no change", while a key with `null` can mean "delete value".

### 4.2. JSON objects do not have null keys

JSON objects have no syntax for a `null` key:

```json
{
  "null": "literal key",
  "": "empty key"
}
```

The first key is the string `"null"`; the second key is the empty string. Both are different from Java `null`.

When serializing a `Map` with a `null` key, Jackson normally cannot represent that key as a JSON object under default configuration and raises an error because a `null` key has no valid property name. If business logic requires nullable keys, represent the map as an array of key/value pairs:

```json
[
  { "key": null, "value": "unknown" },
  { "key": "region", "value": "south" }
]
```

The corresponding Java model can be `List<EntryDto>` where `key` and `value` are reference types. Do not use the string `"null"` as a substitute if you need to distinguish `null` from the literal key `"null"`.

### 4.3. Map values as objects or collections

```json
{
  "users": {
    "u1": { "name": "An" },
    "u2": null,
    "u3": { "name": "Bình" }
  }
}
```

With `Map<String, User>`, entry `u2` has a `null` value. With a map containing collections:

```json
{
  "groups": {
    "admins": ["u1", null, "u3"],
    "guests": null
  }
}
```

The map value `guests` is `null` (a `null` child container), whereas the `admins` list has one content `null`. Configuration must be placed on the exact property/container you intend to control.

## 5. JsonSetter: Property Null and Content Null

`@JsonSetter` controls `null` during deserialization. Two attributes must be distinguished:

- `nulls`: handles `null` for the property/container itself.
- `contentNulls`: handles `null` inside the container, such as collection/array elements or `Map` values.

`Nulls` options:

| Value | Meaning |
|---|---|
| `Nulls.SET` | Assigns `null` to the property/content if the target type allows it. |
| `Nulls.SKIP` | Skips `null`; for properties, leaves the property untouched; for content, omits the corresponding element/entry. |
| `Nulls.FAIL` | Throws a mapping error when `null` is encountered. |
| `Nulls.AS_EMPTY` | Uses the empty value defined by the target type's deserializer. |
| `Nulls.DEFAULT` | Uses Jackson's default policy. |

`contentNulls` has been available since Jackson 2.9. For older versions, check the available API and consider a custom deserializer.

### 5.1. Allowing a null container while rejecting null elements

```java
public class TagRequest {
    @JsonSetter(nulls = Nulls.SET, contentNulls = Nulls.FAIL)
    private List<String> tags;

    public List<String> getTags() { return tags; }
    public void setTags(List<String> tags) { this.tags = tags; }
}
```

| JSON | Result |
|---|---|
| `{}` | Property is missing; retains initialized/default state. |
| `{"tags": null}` | `tags` is assigned `null`. |
| `{"tags": []}` | Empty collection. |
| `{"tags": ["a", "b"]}` | Deserialized successfully. |
| `{"tags": ["a", null]}` | Error due to `contentNulls = Nulls.FAIL`. |

An API may allow omitting or nulling the entire list while disallowing valueless elements.

### 5.2. Skipping null elements in a List

```java
public class SearchRequest {
    @JsonSetter(contentNulls = Nulls.SKIP)
    private List<String> tags = new ArrayList<>();

    public List<String> getTags() { return tags; }
    public void setTags(List<String> tags) { this.tags = tags; }
}
```

With JSON:

```json
{ "tags": ["java", null, "jackson", null] }
```

`null` values are skipped when building the collection, so the result only contains `java` and `jackson`. Element count and indices change. Use this approach only when `null` means "no item" and position has no meaning.

### 5.3. Skipping null values in a Map

```java
public class MetadataRequest {
    @JsonSetter(contentNulls = Nulls.SKIP)
    private Map<String, String> metadata = new LinkedHashMap<>();

    public Map<String, String> getMetadata() { return metadata; }
    public void setMetadata(Map<String, String> metadata) {
        this.metadata = metadata;
    }
}
```

With JSON:

```json
{
  "metadata": {
    "source": "web",
    "comment": null,
    "region": "south"
  }
}
```

`contentNulls = Nulls.SKIP` skips the `comment` entry. The resulting `Map` does not contain that key. If you need to distinguish "key sent with `null`" from "key not sent", do not use the skip policy.

### 5.4. Skipping both property null and content null

```java
public class PatchRequest {
    @JsonSetter(
        nulls = Nulls.SKIP,
        contentNulls = Nulls.SKIP
    )
    private List<String> labels = new ArrayList<>();
}
```

- If JSON has no `labels`, the field keeps its initialized collection.
- If JSON has `"labels": null`, the property is skipped so the current collection is not set to `null`.
- If JSON has `"labels": ["a", null, "b"]`, the `null` element is skipped.

This configuration is useful for some patch/update DTOs, but must be clearly documented because clients sending `null` will not clear data as many might expect.

### 5.5. Converting null to an empty value with AS_EMPTY

`Nulls.AS_EMPTY` asks Jackson to use the empty value provided by the corresponding type's deserializer.

```java
public class DisplayRequest {
    @JsonSetter(nulls = Nulls.AS_EMPTY)
    private List<String> labels;

    @JsonSetter(contentNulls = Nulls.AS_EMPTY)
    private List<String> aliases;
}
```

For `labels`, a `null` for the entire property is converted to the collection deserializer's empty value. For `aliases`, `null` in each element is converted to the element deserializer's empty value; for `String`, the empty value is typically an empty string.

Do not assume `AS_EMPTY` always produces the same result for every type. The empty value depends on the deserializer; custom deserializers can define their own empty values. If business logic strictly requires `new ArrayList<>()`, `0`, `""`, or a specific sentinel object, verify with a test for that type.

### 5.6. Nulls.DEFAULT

`Nulls.DEFAULT` tells Jackson to use the default null policy at the property/content level:

```java
@JsonSetter(
    nulls = Nulls.DEFAULT,
    contentNulls = Nulls.FAIL
)
private List<String> tags;
```

In this example, `null` for the entire list follows the default configuration, while `null` for elements is rejected. Defaults for primitives, wrappers, and containers are not the same.

## 6. Applying Null Policies to Arrays

`contentNulls` also works for array properties:

```java
public class CodeRequest {
    @JsonSetter(contentNulls = Nulls.FAIL)
    private String[] codes;

    public String[] getCodes() { return codes; }
    public void setCodes(String[] codes) { this.codes = codes; }
}
```

If a JSON element is `null`, Jackson reports an error instead of creating an array containing `null`. With `Nulls.SKIP`, `null` elements are dropped from the created content; the resulting array may be shorter than the input array. If position matters, `FAIL` is usually clearer than `SKIP`.

For primitive arrays, consider both `contentNulls` and `FAIL_ON_NULL_FOR_PRIMITIVES`. `int[]` cannot store `null`; if `null` must be rejected, enable the strict primitive feature or use an appropriate content null policy and test against your Jackson version. If `null` must be preserved as a state, use `Integer[]`.

## 7. Configuring Null for Maps

Example of a Map with two policies:

```java
public class ConfigRequest {
    // Map may be null; null values inside are rejected.
    @JsonSetter(nulls = Nulls.SET, contentNulls = Nulls.FAIL)
    private Map<String, String> requiredValues;

    // Null Map becomes empty Map; null values inside are skipped.
    @JsonSetter(nulls = Nulls.AS_EMPTY, contentNulls = Nulls.SKIP)
    private Map<String, String> optionalValues;
}
```

`nulls` handles the entire Map; `contentNulls` handles each value. It does not apply to keys because JSON object property names are read via a key deserializer and there is no `null` value token in the key position.

If keys have a Java type other than `String`, Jackson uses a key deserializer to convert property names into the key type. For example, `Map<Integer, String>` can accept property name `"10"` and convert it to integer `10`. Entry `null` values are still governed by the content null policy.

## 8. Null, Missing Properties, and Initial Values

For a collection property, there are at least four states:

| Input state | Possible meaning in API |
|---|---|
| Missing property | Client did not mention it; in `PATCH`, may mean keep unchanged. |
| Property with `null` value | Client actively clears or sets the property to `null`. |
| Property is an empty collection | Client supplies a set with zero elements. |
| Property has `null` elements | A specific element has no value. |

Example DTO initializing a collection:

```java
public class UpdateProfileRequest {
    private List<String> interests = new ArrayList<>();

    public List<String> getInterests() { return interests; }
    public void setInterests(List<String> interests) {
        this.interests = interests;
    }
}
```

With default configuration:

- JSON `{}` normally leaves the initialized empty list intact.
- JSON `{"interests": null}` normally calls the setter with `null`.
- JSON `{"interests": []}` assigns an empty list from the input.
- JSON `{"interests": [null]}` assigns a list containing one `null` element.

If `Nulls.SKIP` is used on the property, explicit `null` does not update the property; if `Nulls.AS_EMPTY` is used, explicit `null` becomes an empty value. Choose the policy based on API semantics, especially for `PATCH` or data synchronization.

### 8.1. Constructor-based DTOs and creator properties

With immutable DTOs constructed via a constructor or record, Jackson must determine parameter values when a property is missing or `null`. Behavior depends on the creator, parameter types, annotations, and relevant `DeserializationFeature` settings.

```java
public record TeamRequest(
    String name,
    List<String> members
) {}
```

JSON with `"members": null` differs from JSON without `members`, yet both can lead to a `null` value in the record if no additional configuration is present. If creator properties must be required to appear or must not be `null`, consider `FAIL_ON_MISSING_CREATOR_PROPERTIES` and `FAIL_ON_NULL_CREATOR_PROPERTIES` according to your contract and Jackson version.

Do not enable these features globally if some endpoints legitimately allow missing/null properties. You can create a dedicated `ObjectReader` or apply validation suited to each DTO.

## 9. Null During Serialization: Omit Property or Omit Content?

`@JsonSetter` controls input; `@JsonInclude` controls what is written out to JSON.

- `value`: condition for including the property itself in JSON.
- `content`: condition for including values inside a Map, Collection, or array in JSON.

Example:

```java
public class Response {
    @JsonInclude(JsonInclude.Include.NON_NULL)
    private List<String> labels;

    @JsonInclude(content = JsonInclude.Include.NON_NULL)
    private Map<String, String> metadata;
}
```

For `labels`, if the entire list is `null` the property is omitted; setting `value` alone does not mean all `null` elements inside the list are removed. For `metadata`, `content = NON_NULL` instructs Jackson to omit entries with `null` values when serializing.

Both can be combined:

```java
@JsonInclude(
    value = JsonInclude.Include.NON_NULL,
    content = JsonInclude.Include.NON_NULL
)
private List<String> tags;
```

Then a `null` property is omitted and `null` content is filtered according to content inclusion. For arrays/collections, removing `null` can change the count or positions of elements in JSON; use only when the contract permits. Test the output of the exact container type and Jackson version in use.

### 9.1. Inclusion at class or mapper level

```java
@JsonInclude(
    value = JsonInclude.Include.NON_NULL,
    content = JsonInclude.Include.NON_NULL
)
public class ApiResponse {
    private List<String> tags;
    private Map<String, String> metadata;
}
```

Or configure general inclusion for properties:

```java
ObjectMapper mapper = new ObjectMapper()
    .setSerializationInclusion(JsonInclude.Include.NON_NULL);
```

`setSerializationInclusion` sets general property inclusion. If a separate policy is needed for content, use `@JsonInclude(content = ...)` or an appropriate config override. Do not assume omitting `null` properties automatically removes all `null` values inside collections/maps.

### 9.2. Map null values and Map null keys during serialization

```java
Map<String, String> values = new LinkedHashMap<>();
values.put("a", "one");
values.put("b", null);
```

With default configuration, Jackson can serialize this as:

```json
{
  "a": "one",
  "b": null
}
```

If content inclusion is `NON_NULL`, entry `b` can be omitted:

```json
{
  "a": "one"
}
```

`null` keys are a different case. JSON objects require string property names; Jackson's default key serializer normally rejects `null` keys. If you need to represent `null` keys, convert the Map into an array of `{ "key": ..., "value": ... }` objects or define an intentional key serializer while accepting that the output uses a string representation rather than a true `null` key.

## 10. Custom Deserializer for Content

If elements have a custom type and require dedicated mapping rules, you can use `@JsonDeserialize(contentUsing = ...)`:

```java
public class MeasurementRequest {
    @JsonDeserialize(contentUsing = MeasurementDeserializer.class)
    private List<Measurement> measurements;
}
```

The custom deserializer handles how non-null values are converted into `Measurement`. The container/content null policy still needs to be defined separately, for example via `@JsonSetter(contentNulls = Nulls.FAIL)`. If the custom deserializer needs special `null` or empty values, methods such as `getNullValue(...)` or `getEmptyValue(...)` can be overridden depending on the Jackson version's API.

Do not assume Jackson always calls `deserialize()` for JSON `null` tokens. Jackson has its own null provider mechanism; `null` is often handled on a separate path rather than through normal value deserialization logic.

## 11. Validating Null Elements

Jackson focuses on parsing and mapping. It does not automatically enforce all business rules for every element of a collection or map.

If the application uses Jakarta Bean Validation, constraints can be declared on the container and type arguments:

```java
public class RegistrationRequest {
    @NotNull
    private List<@NotNull String> emails;

    private Map<@NotNull String, @NotNull UserRequest> users;
}
```

- `@NotNull` on `emails` requires the collection not to be `null`.
- `@NotNull` on `String` requires each email element not to be `null`.
- For Map, key/value constraints can be declared via type-use annotations depending on the validation provider and configuration.

For constraints to be enforced, the application must invoke Bean Validation or use a framework that validates requests automatically. Merely declaring annotations does not make `ObjectMapper` run validation by itself.

If you want to reject `null` immediately during deserialization, `contentNulls = Nulls.FAIL` detects the error at the JSON boundary. If you want to collect multiple business errors and return a unified validation response, you can keep `null` and run the validator after mapping.

## 12. Generic Types and Null Content

When reading a collection or Map directly from JSON, generic element/value type information must be preserved. If only a raw type is passed, Jackson may produce generic types like `Map` or `List` with map/object values instead of the desired DTO type.

```java
List<User> users = mapper.readValue(
    jsonArray,
    new TypeReference<List<User>>() {}
);

Map<String, User> userMap = mapper.readValue(
    jsonObject,
    new TypeReference<Map<String, User>>() {}
);
```

`null` is still handled according to its content position:

```json
[
  { "id": 1, "name": "An" },
  null,
  { "id": 3, "name": "Bình" }
]
```

With `List<User>`, the second element can be `null`. If it must be rejected, place the content null policy on the property or appropriate reader/type configuration. `TypeReference` only preserves generic type information; it does not automatically apply validation or strip `null`.

## 13. Choosing the Configuration Scope

| Scope | How to configure | When appropriate |
|---|---|---|
| One property | `@JsonSetter(nulls = ..., contentNulls = ...)` | One field has specific semantics. |
| One DTO/endpoint | `ObjectReader` with appropriate features or mix-ins | One read site has its own policy. |
| One Java type on mapper | Type-based config override | Multiple properties of the same type need consistent defaults. |
| Entire application | `ObjectMapper` feature/configuration | Policy applies uniformly to all flows. |

`FAIL_ON_NULL_FOR_PRIMITIVES` is a mapper/reader-level feature. `@JsonSetter(contentNulls = Nulls.FAIL)` is a policy attached to a single property. Avoid enabling strict mode globally if APIs have different contracts.

When using a shared `ObjectMapper`, finish configuring it before serving requests. For per-endpoint differences, create separate `ObjectReader` instances instead of mutating the mapper between requests.

## 14. Common Misconceptions

### 14.1. NON_NULL is not SKIP

`@JsonInclude(content = NON_NULL)` affects serialization: `null` content is not written to JSON under the inclusion policy. `@JsonSetter(contentNulls = SKIP)` affects deserialization: `null` content in JSON is not placed into the Java object.

### 14.2. Null is not an empty string

```json
{ "items": [null, ""] }
```

The first element is JSON `null`; the second element is a string of length 0. If `Nulls.AS_EMPTY` is used for `String` content, `null` can become an empty string per the `String` deserializer's empty value. If `Nulls.SET` is kept, the two states remain distinct.

### 14.3. Null is not 0 or false

For primitives, `null` may be coerced to the default value if `FAIL_ON_NULL_FOR_PRIMITIVES` is not enabled. Use wrappers when `null` must be preserved, or enable the strict feature to detect contract-violating payloads.

### 14.4. Map.get(key) == null does not prove the key is missing

A value can be `null` while the key still exists. Use `containsKey` to distinguish them, especially when the `Map` represents a patch or inherited configuration.

### 14.5. Removing null from an array can alter positions

If `contentNulls = SKIP` or content inclusion is used to remove `null`, the array can shrink. If element position corresponds to an ID, coordinate, or data column, reject `null` or use objects with named fields instead of silently dropping elements.

## 15. Comprehensive Example for List, Array, and Map

```java
public class ImportRequest {
    // List may be null; if the list exists, null elements are disallowed.
    @JsonSetter(nulls = Nulls.SET, contentNulls = Nulls.FAIL)
    private List<String> names;

    // Skip null elements; positions and count may change.
    @JsonSetter(contentNulls = Nulls.SKIP)
    private Integer[] scores;

    // Skip entries with null values.
    @JsonSetter(contentNulls = Nulls.SKIP)
    private Map<String, String> metadata;

    public List<String> getNames() { return names; }
    public void setNames(List<String> names) { this.names = names; }
    public Integer[] getScores() { return scores; }
    public void setScores(Integer[] scores) { this.scores = scores; }
    public Map<String, String> getMetadata() { return metadata; }
    public void setMetadata(Map<String, String> metadata) {
        this.metadata = metadata;
    }
}
```

Input:

```json
{
  "names": ["An", null, "Bình"],
  "scores": [10, null, 30],
  "metadata": {
    "source": "csv",
    "comment": null,
    "region": "south"
  }
}
```

Results according to the policies:

- `names` causes an error because `null` content is rejected.
- If `names` is fixed to `["An", "Bình"]`, the list is created with two elements.
- `scores` only retains two values `10` and `30` because `null` is skipped.
- `metadata` does not contain the `comment` entry because its `null` value is skipped.

To test each policy, separate tests by property rather than using a single payload with multiple errors at once. That way, when a case fails, you can clearly identify which policy produced the result.

## 16. Policy Selection Guide

| Business requirement | Suggested policy |
|---|---|
| Element `null` is valid data and positions must be preserved | Use reference types and default `SET`. |
| `null` elements are not allowed | `contentNulls = Nulls.FAIL`. |
| `null` means the element does not exist | `contentNulls = Nulls.SKIP`, if index/size changes are acceptable. |
| `null` elements must be replaced with an empty value | `contentNulls = Nulls.AS_EMPTY`; check the deserializer's empty value. |
| `null` for the entire collection must remain `null` | `nulls = Nulls.SET`. |
| `null` for the entire collection must become an empty collection | `nulls = Nulls.AS_EMPTY`. |
| `null` property must not alter the existing value | `nulls = Nulls.SKIP`. |
| `null` for a primitive must be rejected | `FAIL_ON_NULL_FOR_PRIMITIVES` or an appropriate property/content policy. |
| Map entries with `null` values must be preserved | Do not skip content; use `containsKey` to distinguish missing keys. |
| Map entries with `null` values must be omitted on serialization | `@JsonInclude(content = Include.NON_NULL)`. |
| Business logic requires nullable Map keys | Represent as an array of key/value objects. |

When designing an API, describe separately the semantics of missing properties, `null` properties, empty containers, and `null` elements. Then choose the Java type and corresponding Jackson configuration. Do not use a single universal null policy for every container if their business meanings differ.

## 17. Key Takeaways

- `null` for an entire array/collection/Map differs from `null` for an element or Map value.
- A missing property differs from a property present with `null`; an empty collection differs from a collection with one `null` element.
- Reference types such as `String`, `Integer`, DTOs, and `List<T>` can hold `null` content; primitives cannot.
- `FAIL_ON_NULL_FOR_PRIMITIVES` helps reject `null` when mapping to primitives instead of using default values.
- In a JSON Map, property names are string keys; `"null"` is not a Java `null` key.
- `@JsonSetter(nulls = ...)` controls property `null`; `contentNulls = ...` controls `null` inside containers.
- `Nulls.SET`, `SKIP`, `FAIL`, `AS_EMPTY`, and `DEFAULT` have different semantics; `AS_EMPTY` depends on the deserializer.
- `contentNulls = SKIP` can change the size/indices of arrays/collections or drop entries in Maps.
- `@JsonInclude(value = ..., content = ...)` controls serialization, not deserialization policies.
- Use `containsKey` to distinguish a missing Map key from a present key with a `null` value.
- Jackson mapping does not replace Bean Validation; element validation must be enforced explicitly.
- Null configuration should be placed at the property, reader, or mapper scope appropriate to the data contract.

When handling `null` in containers, clearly determine which layer `null` sits at and what it means in the JSON contract. A proper configuration preserves needed information, rejects invalid data, or skips values according to defined rules. Distinguishing container null, content null, and missing properties helps applications avoid silent data loss and makes deserialization/serialization behavior more consistent.
