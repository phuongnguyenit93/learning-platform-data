# Handling Single-Element Arrays and Single Values by Policy

In JSON, a single value and an array containing a single element are two different structures:

```json
"urgent"
```

```json
["urgent"]
```

Similarly, a single object and an array containing one object also differ:

```json
{"id": 10, "name": "An"}
```

```json
[{"id": 10, "name": "An"}]
```

Some APIs or data sources are inconsistent: sometimes sending a single value, and other times sending a one-element array. Jackson provides policies to accept or produce these shapes. Choose the policy based on the data contract, define its scope of application, and understand the impact when arrays are empty or have multiple elements.

The examples in this article use Jackson 2.x with the `com.fasterxml.jackson` package. The features presented are common Databind configurations; if a project uses a different version, check the Javadoc for that exact version before applying.

## 1. Distinguishing Four Input Structures

Before configuring the mapper, identify what JSON is actually being sent:

| JSON | Structure | Example Java target |
|---|---|---|
| `"urgent"` | Single string value | `String` |
| `["urgent"]` | One-element array | `List<String>` or `String[]` |
| `[]` | Empty array | Empty collection |
| `null` | JSON null value | Java null reference, if permitted |

A one-element array is not a scalar. Having an element count of one does not change its JSON type. Likewise, `[]` is not `null`, and the empty string `""` is not an empty array.

By default, Jackson maintains this type boundary:

- Java collections/arrays are read from JSON arrays.
- Scalar properties are read from JSON scalars.
- A JSON array does not automatically become a scalar object just because the array contains only one element.
- A JSON scalar does not automatically become a one-element collection.

If an API specifies a fixed shape, preserve that shape. Flexible features should only be enabled when the system needs compatibility with real-world data sources.

## 2. Accepting a Single Value as a One-Element Collection

A common scenario is an API declaring a list, yet occasionally sending a single value when the list has only one element.

Example DTO:

```java
public class SearchRequest {
    private List<String> tags;

    public List<String> getTags() {
        return tags;
    }

    public void setTags(List<String> tags) {
        this.tags = tags;
    }
}
```

JSON following the standard contract:

```json
{
  "tags": ["urgent"]
}
```

However, a client might send:

```json
{
  "tags": "urgent"
}
```

Without configuration, Jackson normally throws an error because it is trying to map a string into `List<String>`. You can allow scalars to become one-element collections using `ACCEPT_SINGLE_VALUE_AS_ARRAY`:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY);

SearchRequest request = mapper.readValue(json, SearchRequest.class);
System.out.println(request.getTags()); // [urgent]
```

This feature applies during collection or array deserialization: when encountering a single value where a collection is expected, Jackson treats it as a collection containing exactly one element.

### 2.1. Applying only to a single property with `@JsonFormat`

If only a few fields need compatibility with scalar input, enabling the feature across the entire mapper is unnecessary. You can use `@JsonFormat` directly on the property:

```java
import com.fasterxml.jackson.annotation.JsonFormat;

public class SearchRequest {
    @JsonFormat(with = JsonFormat.Feature.ACCEPT_SINGLE_VALUE_AS_ARRAY)
    private List<String> tags;

    private List<String> categories;

    public List<String> getTags() {
        return tags;
    }

    public void setTags(List<String> tags) {
        this.tags = tags;
    }

    public List<String> getCategories() {
        return categories;
    }

    public void setCategories(List<String> categories) {
        this.categories = categories;
    }
}
```

In this example, `tags` accepts both a single string and an array; `categories` continues to follow standard collection structure. This approach is appropriate when a specific partner sends inconsistent data while other fields must maintain a strict contract.

### 2.2. Collections still need full element type declarations

`ACCEPT_SINGLE_VALUE_AS_ARRAY` resolves the difference between a scalar and a collection. It does not replace generic element type information.

When reading a list directly:

```java
import com.fasterxml.jackson.core.type.TypeReference;

List<User> users = mapper.readValue(
        json,
        new TypeReference<List<User>>() {}
);
```

If the JSON is a single object instead of an array, `ACCEPT_SINGLE_VALUE_AS_ARRAY` can allow that object to become a one-element list, with the element deserialized into `User`. If you pass `List.class`, Jackson lacks enough information to know that elements must be `User`.

## 3. Accepting a One-Element Array as a Scalar Value

The reverse direction can also happen: an API defines a scalar field, yet a data source wraps the value inside an array containing exactly one element.

Example Java target:

```java
public class UserResponse {
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

JSON per contract:

```json
{
  "displayName": "An"
}
```

An inconsistent data source might send:

```json
{
  "displayName": ["An"]
}
```

To allow an array with exactly one element to be read as a scalar, Jackson provides `UNWRAP_SINGLE_VALUE_ARRAYS`:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
mapper.enable(DeserializationFeature.UNWRAP_SINGLE_VALUE_ARRAYS);

UserResponse response = mapper.readValue(json, UserResponse.class);
System.out.println(response.getDisplayName()); // An
```

This feature differs from `ACCEPT_SINGLE_VALUE_AS_ARRAY`:

| Feature | Input JSON | Target Java type | Result |
|---|---|---|---|
| `ACCEPT_SINGLE_VALUE_AS_ARRAY` | `"An"` | `List<String>` | List containing `"An"` |
| `UNWRAP_SINGLE_VALUE_ARRAYS` | `["An"]` | `String` | Scalar `"An"` |

The feature names describe two opposite directions. Do not enable one feature expecting it to handle both shapes.

### 3.1. Arrays with more than one element do not automatically pick the first element

`UNWRAP_SINGLE_VALUE_ARRAYS` applies only to arrays with exactly one value. The following example is not a valid input for a scalar target:

```json
{
  "displayName": ["An", "Binh"]
}
```

Jackson throws a mapping error instead of silently picking the first or last element. This is important behavior: dropping elements automatically can cause data loss and hide contract violations.

An empty array is not a single-element array either. Do not assume `[]` will automatically become `null` or a default value when `UNWRAP_SINGLE_VALUE_ARRAYS` is enabled.

## 4. Writing a One-Element Collection as a Scalar

During serialization, Jackson preserves collection types by default. A single-element list is still written as a JSON array:

```java
List<String> tags = List.of("urgent");
String json = mapper.writeValueAsString(tags);
// ["urgent"]
```

If a legacy system's contract requires writing a collection with exactly one element as a scalar, you can enable `WRITE_SINGLE_ELEM_ARRAYS_UNWRAPPED`:

```java
import com.fasterxml.jackson.databind.SerializationFeature;

ObjectMapper mapper = new ObjectMapper();
mapper.enable(SerializationFeature.WRITE_SINGLE_ELEM_ARRAYS_UNWRAPPED);

String one = mapper.writeValueAsString(List.of("urgent"));
// "urgent"

String two = mapper.writeValueAsString(List.of("urgent", "review"));
// ["urgent","review"]

String empty = mapper.writeValueAsString(List.of());
// []
```

This feature unwraps only when the collection/array has exactly one element. An empty collection remains an empty array; a collection with two or more elements remains an array.

### 4.1. Applying per property

You can configure output separately for a property using `@JsonFormat`:

```java
import com.fasterxml.jackson.annotation.JsonFormat;

public class LegacyResponse {
    @JsonFormat(with = JsonFormat.Feature.WRITE_SINGLE_ELEM_ARRAYS_UNWRAPPED)
    private List<String> warnings;

    private List<String> permissions;

    // getters and setters
}
```

`warnings` can be written as a scalar when it has one element; `permissions` continues to be written as an array. Local configuration helps limit the impact on unrelated payloads.

## 5. Do Not Confuse the Three Policies

Jackson has three key features for this scenario:

| Feature | Processing direction | When it takes effect |
|---|---|---|
| `DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY` | Read | JSON scalar into Java collection/array |
| `DeserializationFeature.UNWRAP_SINGLE_VALUE_ARRAYS` | Read | Single-element JSON array into Java scalar |
| `SerializationFeature.WRITE_SINGLE_ELEM_ARRAYS_UNWRAPPED` | Write | Single-element Java collection/array into JSON scalar |

Example data flow:

```text
JSON scalar "urgent"
        |
        | ACCEPT_SINGLE_VALUE_AS_ARRAY
        v
Java List<String> ["urgent"]

JSON array ["urgent"]
        |
        | UNWRAP_SINGLE_VALUE_ARRAYS
        v
Java String "urgent"

Java List<String> ["urgent"]
        |
        | WRITE_SINGLE_ELEM_ARRAYS_UNWRAPPED
        v
JSON scalar "urgent"
```

These three policies can be used individually or combined depending on the contract. Do not enable all of them out of habit, as accepting more shapes makes it harder for the application to detect clients sending incorrect schemas.

## 6. Empty Arrays, `null`, and Empty Strings Are Separate Cases

Single-value features should not be used to infer how empty inputs are handled. Decide the policy explicitly for each case:

| JSON | Meaning | What a collection target typically receives |
|---|---|---|
| `[]` | No elements | Empty collection |
| `["urgent"]` | One element | One-element collection |
| `"urgent"` | One scalar value | Error by default; one-element list if `ACCEPT_SINGLE_VALUE_AS_ARRAY` is enabled |
| `null` | Null value | `null` if allowed; otherwise handled by validation/configuration |
| `""` | Empty string | An empty string if target is String; not synonymous with empty list |

Jackson also has `ACCEPT_EMPTY_ARRAY_AS_NULL_OBJECT` in `DeserializationFeature`. This feature can allow an empty JSON array to be treated as `null` when the target is an eligible POJO/object. It is not a general way to turn every empty collection into null and does not replace `UNWRAP_SINGLE_VALUE_ARRAYS`.

For example:

```java
ObjectMapper mapper = new ObjectMapper()
        .enable(DeserializationFeature.ACCEPT_EMPTY_ARRAY_AS_NULL_OBJECT);

User user = mapper.readValue("[]", User.class);
```

When this policy is enabled, an empty array at an object target position can be read as null. Only enable it when a legacy contract requires that exact behavior. For collection fields, `[]` should normally continue to mean an empty collection.

Similarly, `ACCEPT_EMPTY_STRING_AS_NULL_OBJECT` relates to empty strings and certain object targets; it is not an array policy. Do not merge `[]`, `null`, and `""` into a single "no data" concept if business logic needs to distinguish them.

## 7. Mapper-Wide or Per-Property Configuration?

There are two main configuration levels.

### 7.1. Mapper-wide configuration

```java
ObjectMapper mapper = new ObjectMapper()
        .enable(DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY)
        .enable(DeserializationFeature.UNWRAP_SINGLE_VALUE_ARRAYS)
        .enable(SerializationFeature.WRITE_SINGLE_ELEM_ARRAYS_UNWRAPPED);
```

The advantage is simple and consistent configuration for a data group. The disadvantage is that all matching properties are affected, including DTOs of APIs with strict schemas.

### 7.2. Per-property configuration

```java
public class PartnerPayload {
    @JsonFormat(with = JsonFormat.Feature.ACCEPT_SINGLE_VALUE_AS_ARRAY)
    private List<String> labels;

    @JsonFormat(with = JsonFormat.Feature.WRITE_SINGLE_ELEM_ARRAYS_UNWRAPPED)
    private List<String> legacyCodes;

    // getters and setters
}
```

Per-property configuration fits when only a single field or partner has a special convention. Note that unwrapping a JSON array into a scalar during deserialization is typically controlled via `UNWRAP_SINGLE_VALUE_ARRAYS` at the `DeserializationFeature` level; `@JsonFormat` provides `ACCEPT_SINGLE_VALUE_AS_ARRAY` for scalar-to-collection and `WRITE_SINGLE_ELEM_ARRAYS_UNWRAPPED` for writing.

If DTOs from different partners have different policies, create separate `ObjectReader`/`ObjectWriter` instances or mappers at integration boundaries. Finish configuring these objects before sharing them across threads.

## 8. Combined Example with DTO and Two JSON Sources

Suppose a partner sends a list of `roles`, but occasionally sends a single role as a scalar:

```json
{
  "user_id": 10,
  "roles": "editor"
}
```

or:

```json
{
  "user_id": 10,
  "roles": ["editor", "reviewer"]
}
```

DTO:

```java
import com.fasterxml.jackson.annotation.JsonFormat;
import com.fasterxml.jackson.annotation.JsonProperty;

import java.util.List;

public class PartnerUser {
    @JsonProperty("user_id")
    private long userId;

    @JsonFormat(with = JsonFormat.Feature.ACCEPT_SINGLE_VALUE_AS_ARRAY)
    private List<String> roles;

    public long getUserId() {
        return userId;
    }

    public void setUserId(long userId) {
        this.userId = userId;
    }

    public List<String> getRoles() {
        return roles;
    }

    public void setRoles(List<String> roles) {
        this.roles = roles;
    }
}
```

Deserialize both payloads:

```java
ObjectMapper mapper = new ObjectMapper();

PartnerUser first = mapper.readValue(singleRoleJson, PartnerUser.class);
PartnerUser second = mapper.readValue(multipleRolesJson, PartnerUser.class);

System.out.println(first.getRoles());  // [editor]
System.out.println(second.getRoles()); // [editor, reviewer]
```

Downstream business code always works with `List<String>`, regardless of whether the partner sent a scalar or an array. Even so, the application should still track which sources send non-conforming shapes so contracts can be unified over time.

## 9. Example Testing a One-Element Array into a Scalar

Suppose a legacy system returns `id` as an array even though the domain has only a single ID:

```json
{
  "id": [42]
}
```

DTO:

```java
public class LegacyRecord {
    private long id;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }
}
```

Reading with the unwrap policy:

```java
ObjectMapper mapper = new ObjectMapper()
        .enable(DeserializationFeature.UNWRAP_SINGLE_VALUE_ARRAYS);

LegacyRecord record = mapper.readValue(json, LegacyRecord.class);
System.out.println(record.getId()); // 42
```

If the partner sends `"id": [42, 43]`, Jackson throws an error because it cannot choose a single scalar value. If the business actually allows multiple IDs, the target Java type must be a collection and handled as a list.

## 10. Impact on JSON Output Stability

`WRITE_SINGLE_ELEM_ARRAYS_UNWRAPPED` can cause the same property to change JSON type depending on element count:

| Elements in Java list | JSON when unwrapped is enabled |
|---:|---|
| 0 | `[]` |
| 1 | `"urgent"` |
| 2 | `["urgent", "review"]` |

This produces a type-unstable contract: clients must handle both scalars and arrays for the same field. For newly designed APIs, collections should generally remain JSON arrays even when containing one element. This keeps the schema clear and clients simpler.

Use unwrapped output only when compatibility with an existing contract requires that exact format. When enabled, verify the receiving side's read path: it must accept scalars into collections, typically via `ACCEPT_SINGLE_VALUE_AS_ARRAY`.

## 11. Common Errors

| Symptom | Common cause | Resolution |
|---|---|---|
| Cannot deserialize String from Array | JSON sends `[...]` but target is `String` | If contract allows strictly one element, enable `UNWRAP_SINGLE_VALUE_ARRAYS` |
| Cannot deserialize ArrayList from String | JSON sends scalar but target is `List` | Enable `ACCEPT_SINGLE_VALUE_AS_ARRAY` or fix sender to send proper array |
| Two-element array cannot be read into scalar | `UNWRAP_SINGLE_VALUE_ARRAYS` allows strictly one element | Change target to a collection if business allows multiple values |
| A field accepts scalars unexpectedly | Feature enabled mapper-wide | Move to `@JsonFormat` on the needed property or use a dedicated mapper |
| Output alternates between scalar and array | `WRITE_SINGLE_ELEM_ARRAYS_UNWRAPPED` enabled | Keep array output stable or confirm client accepts both shapes |
| Empty array becomes null | `ACCEPT_EMPTY_ARRAY_AS_NULL_OBJECT` enabled for object target | Revisit empty and null policy; disable feature if unneeded |
| List elements have wrong type | Raw `List.class` or incomplete generic target used | Pass `TypeReference<List<T>>` or `JavaType` |

Do not catch every `JsonMappingException` and default to picking the first element. That conceals malformed input shapes and can silently drop data.

## 12. Testing Policies with Edge Cases

When enabling any of these features, test at least the shapes relevant to the contract:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class SingleValueArrayTest {
    private final ObjectMapper mapper = new ObjectMapper()
            .enable(DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY)
            .enable(DeserializationFeature.UNWRAP_SINGLE_VALUE_ARRAYS);

    @Test
    void acceptsScalarAsOneElementList() throws Exception {
        List<String> values = mapper.readValue(
                "\"urgent\"",
                new com.fasterxml.jackson.core.type.TypeReference<List<String>>() {}
        );
        assertEquals(List.of("urgent"), values);
    }

    @Test
    void unwrapsOneElementArrayToScalar() throws Exception {
        String value = mapper.readValue("[\"urgent\"]", String.class);
        assertEquals("urgent", value);
    }

    @Test
    void rejectsArrayWithMultipleElementsForScalarTarget() {
        assertThrows(Exception.class,
                () -> mapper.readValue("[\"urgent\",\"review\"]", String.class));
    }
}
```

In real tests, replace `assertThrows(Exception.class, ...)` with the specific mapping exception appropriate for the Jackson version in use, such as `JsonMappingException` or a specific subtype. Add tests for `[]`, `null`, empty strings, multi-element collections, and single-element serialization to fully verify the contract.

## 13. Choosing Policies by Data Contract

| Need | Policy to consider |
|---|---|
| One `List<T>` property occasionally receives a scalar | `@JsonFormat(with = ACCEPT_SINGLE_VALUE_AS_ARRAY)` |
| Multiple collections from a legacy source receive scalars | `DeserializationFeature.ACCEPT_SINGLE_VALUE_AS_ARRAY` on a mapper dedicated to that source |
| A scalar property occasionally receives a single-element array | `DeserializationFeature.UNWRAP_SINGLE_VALUE_ARRAYS` on the appropriate reader/mapper |
| Legacy output requires one-element lists as scalars | `WRITE_SINGLE_ELEM_ARRAYS_UNWRAPPED`, preferably scoped per property |
| Object target needs `[]` treated as null | Consider `ACCEPT_EMPTY_ARRAY_AS_NULL_OBJECT` after confirming the contract |
| New API needs unambiguous data types | Keep scalars as scalars and collections always as arrays |

If a data source is inconsistent, treat flexible policies as a compatibility layer at the integration boundary. Internal business logic should receive stable Java types: list fields are always `List<T>`, and single fields are always scalar types. Log or record metrics on off-shape payloads where appropriate so legacy compatibility can be phased out over time.

## 14. Conclusion

Jackson enables separate control over three scenarios: JSON scalars into collections with `ACCEPT_SINGLE_VALUE_AS_ARRAY`, single-element arrays into scalars with `UNWRAP_SINGLE_VALUE_ARRAYS`, and single-element collections written as JSON scalars with `WRITE_SINGLE_ELEM_ARRAYS_UNWRAPPED`. These features operate in different directions; empty arrays, `null`, and empty strings still require separate policies. Apply them at the smallest scope matching the contract, keep data types stable inside business logic, and test both single-element cases and empty/multi-element arrays.
