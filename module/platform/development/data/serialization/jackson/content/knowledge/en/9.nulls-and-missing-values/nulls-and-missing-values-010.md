# Preserving the Difference Between Not Provided and Requesting Value Removal

When an API receives a data update request, a property can appear in three distinct states:

1. **Not sent in JSON:** the client did not mention that property; normally the server keeps the current value unchanged.
2. **Sent with a `null` value:** the client explicitly sent that the property has no value; depending on the contract, the server may have to delete it or set the current value to `null`.
3. **Sent with a concrete value:** the server replaces the current value with the new value.

These three states are critical for partial update APIs, especially `PATCH`. If the Java model only has a regular field, the two cases "not sent" and "sent `null`" are often merged into one. When that happens, the server cannot tell whether the client wants to keep the existing data or actively delete it.

In Jackson, DTOs and JSON reading must be designed to preserve this distinction. You can use setters that track presence, `JsonNode` to inspect the input structure, or a three-state wrapper type such as `JsonNullable<T>`. For APIs that need to describe explicit update operations, JSON Merge Patch or JSON Patch can also be used according to their contracts.

## 1. Why Are Null and Missing Fields Not the Same?

Suppose the current user profile has:

```json
{
  "displayName": "Lan",
  "phoneNumber": "0900000000",
  "bio": "Loves Java"
}
```

The client wants to change the display name while keeping the phone number and bio unchanged. It can send:

```json
{
  "displayName": "Lan Nguyen"
}
```

The `phoneNumber` and `bio` fields do not appear. In a partial update, the meaning is usually to leave those two fields unchanged.

If the client wants to clear the bio, it can send:

```json
{
  "bio": null
}
```

If the client wants to change the phone number:

```json
{
  "phoneNumber": "0912345678"
}
```

Thus, the server needs to understand:

| JSON | Common update meaning |
|---|---|
| Missing key `bio` | Keep current `bio` |
| `"bio": null` | Clear `bio` or set `bio` to `null` |
| `"bio": "New content"` | Replace `bio` with new content |
| `"bio": ""` | Set `bio` to empty string, if the contract allows |

The empty string value `""` is not synonymous with `null`. It is a string value of length 0. Similarly, empty array `[]`, empty object `{}`, number `0`, and boolean `false` are all concrete values, not missing fields.

## 2. Why Do Ordinary DTOs Lose Information?

A simple request DTO can be declared as follows:

```java
public class UpdateProfileRequest {
    private String displayName;
    private String bio;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getBio() {
        return bio;
    }

    public void setBio(String bio) {
        this.bio = bio;
    }
}
```

If Jackson reads JSON:

```json
{}
```

then the setter is not called for `bio`; the field keeps its default value `null`.

If Jackson reads:

```json
{"bio": null}
```

then under normal null handling, the setter is called with argument `null`; the field also has the value `null`.

After deserialization, both cases can yield:

```java
request.getBio() == null
```

The DTO no longer holds enough information to tell whether the client omitted the key or sent the key with `null`. If the update code uses the condition:

```java
if (request.getBio() != null) {
    profile.setBio(request.getBio());
}
```

then a new string is updated, but the client cannot request clearing `bio` with `null`. If replaced by:

```java
profile.setBio(request.getBio());
```

then a missing field can also unintentionally erase `bio`. Neither approach can fully represent all three states.

## 3. Approach 1: Tracking Presence via Setters

A simple approach is adding a flag indicating whether the property appeared in JSON. Jackson only calls the setter when the property is provided; therefore, the setter can mark `provided = true` even when the received value is `null`.

```java
import com.fasterxml.jackson.annotation.JsonSetter;

public class UpdateProfileRequest {
    private boolean bioProvided;
    private String bio;

    @JsonSetter("bio")
    public void setBio(String bio) {
        this.bioProvided = true;
        this.bio = bio;
    }

    public boolean isBioProvided() {
        return bioProvided;
    }

    public String getBio() {
        return bio;
    }
}
```

Result:

| Input JSON | `isBioProvided()` | `getBio()` | Interpretation |
|---|---:|---|---|
| `{}` | `false` | `null` | Do not update |
| `{"bio": null}` | `true` | `null` | Request to clear or set `null` |
| `{"bio": "Java"}` | `true` | `"Java"` | Replace with new value |
| `{"bio": ""}` | `true` | `""` | Replace with empty string |

In this approach, `bioProvided` defaults to `false`. If the `bio` key is absent from JSON, Jackson does not call the setter so the flag remains `false`. If the key is present with `null`, the setter is called and the flag becomes `true`.

### 3.1. Applying the three states to update logic

The application service can distinguish the three cases:

```java
public void updateProfile(
        UserProfile profile,
        UpdateProfileRequest request) {

    if (request.isBioProvided()) {
        if (request.getBio() == null) {
            profile.clearBio();
        } else {
            profile.changeBio(request.getBio());
        }
    }
}
```

Here:

- `bio` not sent: neither `clearBio()` nor `changeBio()` is called.
- `bio: null` sent: `clearBio()` is called.
- String sent: `changeBio()` is called with the new value.

`clearBio()` and `changeBio()` are domain model behaviors. The DTO only holds what the client sent; the service orchestrates the request; the domain model executes changes according to application rules.

If many properties need updating, each property can have a corresponding flag. However, a DTO with too many flags becomes verbose and error-prone. When the field count is large, consider a shared wrapper type or a library dedicated to supporting the `undefined` state.

### 3.2. Things to watch out for with setter tracking

- Use wrapper types such as `Integer`, `Boolean` for nullable data; do not use `int` or `boolean` if you need to distinguish missing from default values.
- Ensure Jackson actually uses the annotated setter. If field visibility, creators, or access configuration changes, verify how the property is discovered.
- Do not configure `Nulls.SKIP` for this property if explicit `null` must be recognized, because the setter may not be called when the JSON value is `null`.
- If using a constructor or builder to create the DTO, you need a corresponding way to track presence; a flag in a setter only works when the setter is actually invoked.
- Do not reuse the same request DTO across multiple deserializations if presence state is not reset.

## 4. Approach 2: Inspecting Directly with JsonNode

If the request structure is dynamic or only a few fields need checking, you can read the JSON into a `JsonNode` and check the presence of each key.

```java
JsonNode root = mapper.readTree(json);

if (!root.has("bio")) {
    // Not provided: keep bio unchanged.
} else {
    JsonNode bioNode = root.get("bio");

    if (bioNode.isNull()) {
        // Explicit null provided: clear bio.
    } else if (bioNode.isTextual()) {
        // String present: replace bio with bioNode.asText().
    } else {
        throw new IllegalArgumentException("bio must be a string or null");
    }
}
```

The two methods `has` and `hasNonNull` have different meanings:

| Method | Key absent | Key present with JSON null | Key present with non-null value |
|---|---|---|---|
| `has("bio")` | `false` | `true` | `true` |
| `hasNonNull("bio")` | `false` | `false` | `true` |

Therefore, if you need to distinguish "not sent" from "sent `null`", use `has()` and then check `isNull()`. If you only use `hasNonNull()`, missing and `null` collapse into one again.

`path("bio")` returns `MissingNode` when the key does not exist, whereas `get("bio")` returns Java `null` when there is no key. Both can be used if the state is checked properly, though `has()` usually expresses intent clearly when handling partial updates.

The Tree Model fits when requests have dynamic structures, require checking many conditional keys, or need to preserve unknown JSON fragments. If the DTO already has a stable structure and only needs to distinguish presence for a few fields, setter tracking is usually easier to integrate.

## 5. Approach 3: Using JsonNullable to Represent undefined, null, and value

When many DTOs need to represent three-valued update states, a wrapper type such as `JsonNullable<T>` can make code clearer. This type is commonly used with OpenAPI Tools' `jackson-databind-nullable` library.

Three main states:

| State | Meaning |
|---|---|
| `JsonNullable.undefined()` | Property not provided |
| `JsonNullable.of(null)` | Property explicitly provided with `null` |
| `JsonNullable.of(value)` | Property provided with a concrete value |

Example DTO:

```java
import org.openapitools.jackson.nullable.JsonNullable;

public class UpdateProfileRequest {
    private JsonNullable<String> bio = JsonNullable.undefined();

    public JsonNullable<String> getBio() {
        return bio;
    }

    public void setBio(JsonNullable<String> bio) {
        this.bio = bio;
    }
}
```

For Jackson to handle this type, add the corresponding dependency and register `JsonNullableModule`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.openapitools.jackson.nullable.JsonNullableModule;

ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new JsonNullableModule());
```

The Maven dependency usually looks like:

```xml
<dependency>
    <groupId>org.openapitools</groupId>
    <artifactId>jackson-databind-nullable</artifactId>
    <version>${jackson-databind-nullable.version}</version>
</dependency>
```

Manage the version via your project's dependency management rather than copying an arbitrary version. The module must be compatible with the Jackson version in use.

When updating:

```java
JsonNullable<String> bio = request.getBio();

if (bio != null && bio.isPresent()) {
    String value = bio.orElse(null);
    if (value == null) {
        profile.clearBio();
    } else {
        profile.changeBio(value);
    }
}
```

`isPresent()` indicates whether the wrapper holds a provided value. `orElse(null)` can return `null` if the state is `JsonNullable.of(null)`. Check that the wrapper itself is non-null in case the DTO is constructed manually or deserialization configuration behaves unexpectedly.

With the module properly registered, a missing property can remain `undefined`, JSON `null` becomes present with `null`, and a concrete value becomes present with the value. Write tests against your exact library version and application configuration to verify this behavior.

## 6. Why Optional Usually Does Not Solve All Three States

`Optional<T>` is useful for representing a result that may or may not have a value in Java code, but it is not automatically a three-state model for partial updates.

If an `Optional<String>` property is read from JSON, handling depends on Jackson modules and configuration. In many typical mappings, both a missing field and a `null`-valued field can become `Optional.empty()`. When that happens, the application still does not know whether the client actively requested deletion.

If the contract needs three states, choose a model with explicit presence state such as:

- A `provided` flag alongside the value in the DTO.
- `JsonNode` with `has()`/`isNull()` checks.
- `JsonNullable<T>` with its corresponding module.
- An application-defined `FieldUpdate<T>` type.

Do not pick `Optional` merely because the name sounds like an optional field. Test exactly how Jackson maps missing and `null` fields in the version you use.

## 7. Distinguishing Null from Jackson's Nulls Rules

Jackson has `@JsonSetter` and `Nulls` to specify how `null` values are handled during deserialization:

```java
import com.fasterxml.jackson.annotation.JsonSetter;
import com.fasterxml.jackson.annotation.Nulls;

public class SettingsRequest {
    @JsonSetter(nulls = Nulls.SKIP)
    private String language;
}
```

Some options:

| Value | Behavior when JSON has null |
|---|---|
| `Nulls.SET` | Assigns `null` to the property (common default behavior) |
| `Nulls.SKIP` | Skips assigning `null`; keeps current/default value |
| `Nulls.FAIL` | Reports an error when encountering `null` |
| `Nulls.AS_EMPTY` | Uses the empty value defined by the target type if supported |
| `Nulls.DEFAULT` | Uses the default policy applied to the property/context |

These options handle **null values present in JSON**. They do not synthesize information telling whether a property was missing. For example, `Nulls.SKIP` can be useful when you want `null` not to overwrite an initialized value, yet it also discards the "client sent `null`" signal if the application needs to treat `null` as a removal request.

Especially for partial updates, do not enable `Nulls.SKIP` on every field and expect to still distinguish three states. Determine the meaning of `null` in the contract before choosing a policy.

`@JsonInclude` also does not solve presence on the read side. `NON_NULL` or `NON_EMPTY` primarily decides which properties are written to JSON during serialization; they do not tell which fields the client sent in a request.

## 8. JSON Merge Patch and the Meaning of Null

One way to standardize partial updates at the HTTP layer is JSON Merge Patch per RFC 7396. Requests use the media type:

```text
application/merge-patch+json
```

In JSON Merge Patch:

- Members absent from the patch retain their corresponding values in the target document.
- Members with a `null` value request removing that member from the target document.
- Objects are merged recursively.
- Arrays are replaced as a whole value, not merged element-by-element by index.
- A patch is a top-level object in the typical merge patch model; a non-object value can replace the entire target document.

Example current document:

```json
{
  "displayName": "Lan",
  "bio": "Loves Java",
  "address": {
    "city": "Ho Chi Minh City",
    "district": "District 3"
  },
  "tags": ["java", "backend"]
}
```

Patch:

```json
{
  "bio": null,
  "address": {
    "district": "District 1"
  },
  "tags": ["java", "cloud"]
}
```

After applying the merge patch:

```json
{
  "displayName": "Lan",
  "address": {
    "city": "Ho Chi Minh City",
    "district": "District 1"
  },
  "tags": ["java", "cloud"]
}
```

`displayName` is kept unchanged because the patch does not mention it. `bio` is removed from the document because the patch sets it to `null`. `address.district` is updated, while `address.city` is kept unchanged due to recursive merging. `tags` is replaced entirely by the new array.

Important note: in Merge Patch, `null` means deleting the member. If an API needs to distinguish "store JSON `null`" from "delete member", Merge Patch is not sufficient to express both meanings independently. Choose a different patch format or design dedicated update commands.

Jackson provides JSON parsing and manipulation tools, but does not automatically turn every `application/merge-patch+json` request into a business-correct update. The application must implement the merge patch algorithm properly or use a dedicated library, then map the result onto the domain model with clear policies.

## 9. JSON Patch: Describing Explicit Update Operations

JSON Patch per RFC 6902 represents updates as an array of operations. The media type is:

```text
application/json-patch+json
```

Common operations:

| Operation | Meaning |
|---|---|
| `add` | Adds a value at a path; for objects, can add or replace a member |
| `remove` | Removes the value at a path |
| `replace` | Replaces the value at an existing path |
| `move` | Moves a value from one path to another |
| `copy` | Copies a value from one path to another |
| `test` | Tests whether the value at a path equals an expected value |

Example:

```json
[
  {"op": "replace", "path": "/displayName", "value": "Lan Nguyen"},
  {"op": "remove", "path": "/bio"},
  {"op": "add", "path": "/tags/-", "value": "jackson"}
]
```

Each operation explicitly specifies an action. `remove` expresses an explicit deletion request, whereas `replace` provides a new value. This avoids inferring actions solely from field presence or absence.

However, JSON Patch can target nested paths or array positions. The server must restrict allowed paths and operations. Do not let clients arbitrarily modify internal properties such as `role`, `balance`, `ownerId`, or administrative state merely because JSON Patch can express them.

When applying a patch, you should:

1. Verify the caller has permission to update the resource.
2. Allow only paths/operations on the API's whitelist.
3. Check `test` conditions or version/ETag if concurrent update protection is needed.
4. Apply the patch on an appropriate representation or translate into typed commands.
5. Run validation and domain rules before saving.
6. Persist results transactionally and handle patch failures atomically per the contract.

## 10. Applying Three States to Database Updates

Suppose a `user_profile` table has a `bio` column. The API receives `UpdateProfileRequest` with `bioProvided` and `bio`.

Update rules can be expressed as:

```text
bioProvided = false
    -> do not include the bio column in the UPDATE statement

bioProvided = true, bio = null
    -> update column bio = NULL

bioProvided = true, bio = "content"
    -> update column bio = "content"
```

This differs from an SQL statement that always writes `bio = :bio` when `:bio` is `null`, because that SQL could erase data even when the client did not send the `bio` field.

Example in the application layer:

```java
if (request.isBioProvided()) {
    profile.setBio(request.getBio());
}
```

If `setBio(null)` is allowed to clear, the two states are preserved properly. If domain methods need a clearer distinction:

```java
if (request.isBioProvided()) {
    if (request.getBio() == null) {
        profile.clearBio();
    } else {
        profile.changeBio(request.getBio());
    }
}
```

When using JPA, mutate the entity only if the field was provided. When using dynamic SQL, add a column to `SET` only if the presence flag is `true`. When using static update statements, pass an extra flag or conditional expression to distinguish keeping unchanged from setting `NULL`. Storage logic must not lose the request's three-state meaning.

## 11. Updating Collections and Nested Objects

Complex data types require clearer semantics.

Example request:

```json
{
  "tags": []
}
```

An empty array usually means replacing the `tags` list with an empty list. It differs from:

```json
{}
```

In a partial update, an omitted `tags` field usually means keeping the current list.

And:

```json
{"tags": null}
```

may mean clearing the entire list, setting the list to `null`, or invalid input; the API must specify clearly. Do not infer meaning solely from the Java type `List<T>`.

Nested objects can also have two common policies:

- **Full object replacement:** if `address` is sent, the entire address is replaced with the new object.
- **Recursive update:** only fields appearing inside `address` change.

These two policies produce different results. If recursive merging is needed, JSON Merge Patch can be applied. If using DTO setter tracking, track presence on both the parent object and child fields, and clearly specify whether `address: null` deletes the entire address or leaves it unchanged.

## 12. Validation and Data Protection

Distinguishing missing from `null` does not mean accepting any value. After determining the update state, the application must still verify:

- Whether the caller is authorized to update that property.
- Whether the new value has the right type and lies within the valid domain.
- Whether `null` is allowed by business rules.
- Whether an empty string is valid or must be rejected.
- Whether a collection exceeds maximum element limits.
- Whether a nested object is valid and belongs to the resource being updated.
- Whether the caller has permission to clear or change that property.

Do not let Jackson decide access permissions. Annotations such as `@JsonProperty(access = WRITE_ONLY)` only control JSON mapping direction, not authorization. A client without permission to modify `role` must still be rejected at the application layer even if the JSON parser can read that field.

## 13. Testing Property States

With setter tracking, test at least three cases:

```java
class UpdateProfileRequestTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void missingBioMeansNotProvided() throws Exception {
        UpdateProfileRequest request = mapper.readValue(
            "{}", UpdateProfileRequest.class);

        assertFalse(request.isBioProvided());
        assertNull(request.getBio());
    }

    @Test
    void explicitNullMeansProvidedAndNull() throws Exception {
        UpdateProfileRequest request = mapper.readValue(
            "{\"bio\":null}", UpdateProfileRequest.class);

        assertTrue(request.isBioProvided());
        assertNull(request.getBio());
    }

    @Test
    void concreteValueMeansProvidedAndHasValue() throws Exception {
        UpdateProfileRequest request = mapper.readValue(
            "{\"bio\":\"Java\"}", UpdateProfileRequest.class);

        assertTrue(request.isBioProvided());
        assertEquals("Java", request.getBio());
    }
}
```

These tests assume the property is mapped by Jackson via the setter and the default null policy allows calling the setter with `null`. If `@JsonSetter(nulls = Nulls.SKIP)` or another null configuration is set, the outcome will change. Test against the actual mapper used by the application.

With `JsonNode`, test `has("bio")` for both explicit `null` and missing cases. With `JsonNullable`, separately test `undefined`, present-`null`, and present-value after registering `JsonNullableModule`.

## 14. Choosing the Right Representation

| Scenario | Suitable approach |
|---|---|
| Only need to rename a JSON key relative to a Java field | `@JsonProperty` |
| Accept old names when reading while emitting only the new name | `@JsonProperty` combined with `@JsonAlias` |
| Updating a few fields, only a small number of properties need missing/null distinction | Setter tracking with presence flags |
| Dynamic payloads, needing to inspect many conditional keys | `JsonNode` and `has()`/`isNull()` |
| Many DTOs needing to represent undefined/null/value | `JsonNullable<T>` and its corresponding module |
| API needing explicit path-based update operations | JSON Patch |
| API wanting RFC 7396 object merge semantics | JSON Merge Patch |

Do not use `@JsonProperty` as a catch-all solution for partial update problems. That annotation primarily defines property names and metadata. It does not automatically remember that a field was missing in JSON. When three states must be distinguished, choose a data model that preserves presence information.

## 15. Conclusion

In partial update APIs, "not provided", "provided `null`", and "provided a value" carry three distinct meanings. Ordinary DTOs with nullable fields often collapse the first two states into `null`, leaving the server unable to tell whether to keep existing data or delete it.

Choose the representation matching the contract: setter tracking for simple DTOs, `JsonNode` for dynamic payloads, `JsonNullable<T>` when a reusable three-state type is needed, or JSON Merge Patch/JSON Patch when standardizing the update protocol. After mapping, translate the state into clear application actions: skip, clear, or replace. Finally, validation and authorization must still be enforced at the application/domain layer before persisting data.
