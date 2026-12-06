# Designing Updates That Distinguish Missing Properties from Null

When receiving an update request, an application often needs to know what the client wants to do with each property. There are three fundamental states:

1. Property **absent** from JSON: the client did not ask to change that property.
2. Property present with value **`null`**: the client explicitly sent null; depending on the contract, this may mean clearing the current value or rejecting the update.
3. Property present with a **concrete value**: the client requests replacing the current value.

These three states are not equivalent. If a DTO only has ordinary Java fields, Jackson may leave a field as `null` both when the property is missing and when JSON sends an explicit `null`. When a service cannot distinguish the two cases, a PATCH operation can easily delete data accidentally, ignore a clear request, or overwrite values with unwanted defaults.

To design updates accurately, you must clearly choose API semantics, preserve presence state in a DTO or `JsonNode`, convert the request into a command expressing a concrete operation, and then apply it to the domain/persistence layer. Jackson offers multiple ways to represent presence; no single annotation fully defines PATCH semantics on its own.

This lesson uses Jackson 2.x, Java 17, Spring Boot 3, and JUnit 5 in examples. Specific APIs and helper libraries may vary depending on your project's versions.

## 1. Why Must `null` and Missing Fields Be Distinguished?

Suppose the database stores a profile:

```json
{
  "id": 17,
  "displayName": "An Nguyen",
  "phone": "0900000001",
  "bio": "Backend developer"
}
```

The client sends a request updating only the display name:

```json
{
  "displayName": "An N."
}
```

`phone` and `bio` are absent. Typically, that means keeping both stored values unchanged.

If the client wants to clear the phone number, the request might be:

```json
{
  "phone": null
}
```

Here `phone` is present and has the value `null`. If the contract permits clearing the phone number with null, the service must remove the old value.

If the client sends:

```json
{
  "phone": ""
}
```

this is a fourth state: an empty string. The API must decide whether empty strings are allowed, trimmed to null, or carry a distinct meaning. Do not automatically conflate absent, null, and empty string.

| JSON Request | Common Meaning in PATCH |
|---|---|
| `phone` absent | Keep current phone number unchanged |
| `"phone": null` | Clear phone number, or reject if field is non-nullable |
| `"phone": ""` | Set empty string if allowed by contract; may be rejected by validation |
| `"phone": "0900000002"` | Replace with new value |

These semantics are defined by the API. A protocol such as JSON Merge Patch has its own rules for `null`; a custom PATCH endpoint may specify otherwise. Publish the rules before choosing a binding approach.

## 2. What Happens with an Ordinary Java DTO?

A simple DTO:

```java
public class UpdateProfileRequest {
    private String displayName;
    private String phone;

    // getters and setters
}
```

With JSON:

```json
{}
```

Jackson creates an object where both `displayName` and `phone` can be Java `null`.

With JSON:

```json
{"phone": null}
```

`phone` can also be Java `null`. If the service only checks:

```java
if (request.getPhone() == null) {
    // Unknown whether field was missing or client sent null.
}
```

then presence information has already been lost.

### 2.1. Primitives Have Another Problem

Do not use primitives to represent PATCH fields that can be missing:

```java
public class UpdateSettingsRequest {
    private boolean notificationsEnabled;
    private int pageSize;
}
```

When a field is missing, primitives keep default values `false` or `0`. The service cannot tell whether the client actively asked to disable notifications or set page size to `0`.

Switch to wrappers:

```java
public class UpdateSettingsRequest {
    private Boolean notificationsEnabled;
    private Integer pageSize;
}
```

Wrappers help distinguish some missing/null cases from default values, yet still fail to distinguish missing fields from explicit `null` when both become Java `null`. To retain all three states, a dedicated presence representation is needed.

## 3. Choose Endpoint Semantics Before Writing DTOs

PATCH is an HTTP method allowing partial updates to a resource, but HTTP does not mandate that all PATCH endpoints use the same patch document format. Two popular standards are JSON Merge Patch and JSON Patch; alternatively, an application can define a custom partial-update request DTO.

| API Style | How Changes Are Represented | Meaning of `null` |
|---|---|---|
| Custom PATCH DTO | Present field means update | Defined by API; may clear or reject |
| JSON Merge Patch | Object containing only members to change | `null` requests removing the member from target |
| JSON Patch | Array of operations `add`, `remove`, `replace`, `test`, ... | Removal is represented by `remove`; `null` is a value if allowed by operation |

Do not slap on `@PatchMapping` and assume every `null` means delete. Clearly document the endpoint's media type and semantics.

## 4. Approach 1: Using `JsonNode` to Check Field Presence

When requests have flexible structures or require exact absent/null distinction, `JsonNode` is the most direct approach. Jackson's tree model preserves the distinction between:

- Non-existent field: `get(field)` returns Java `null`; `path(field)` returns `MissingNode`.
- Field present with JSON null: node is `NullNode`.
- Field present with value: node has corresponding string/number/boolean/object/array type.

Example:

```java
JsonNode body = mapper.readTree(json);

if (!body.has("phone")) {
    // Field not sent: keep unchanged.
} else {
    JsonNode phoneNode = body.get("phone");
    if (phoneNode.isNull()) {
        // Explicit null sent: clear or reject per contract.
    } else if (phoneNode.isTextual()) {
        // Sent with string value.
        String phone = phoneNode.textValue();
    } else {
        throw new InvalidPatchException("phone must be a string or null");
    }
}
```

`has("phone")` returns `true` when the field exists even if its value is JSON null. `hasNonNull("phone")` only returns `true` if the field exists and is not null. Therefore, never use `hasNonNull()` to check presence when explicit null needs to be recognized.

### 4.1. Distinguishing `get()`, `path()`, `has()`, and `hasNonNull()`

| API | Missing Field | Explicit Null Field | Field with Value |
|---|---|---|---|
| `get("x")` | Java `null` | `NullNode` | Corresponding node |
| `path("x")` | `MissingNode` | `NullNode` | Corresponding node |
| `has("x")` | `false` | `true` | `true` |
| `hasNonNull("x")` | `false` | `false` | `true` |

Example using `path()`:

```java
JsonNode value = body.path("phone");

if (value.isMissingNode()) {
    // Absent.
} else if (value.isNull()) {
    // Explicit JSON null.
} else {
    // Present value.
}
```

`path()` is convenient because it does not return Java `null` when a field is missing. However, always check `isMissingNode()` before calling accessors that may return defaults like `asText()` or `asInt()`; otherwise, a missing field could silently turn into an empty string or `0`.

### 4.2. Validating Root and Node Types

A PATCH object usually requires the JSON root to be an object:

```java
if (body == null || !body.isObject()) {
    throw new InvalidPatchException("Patch document must be a JSON object");
}
```

Then validate the field allowlist and node types:

```java
Set<String> allowedFields = Set.of("displayName", "phone", "bio");

body.fieldNames().forEachRemaining(field -> {
    if (!allowedFields.contains(field)) {
        throw new InvalidPatchException("Unknown field: " + field);
    }
});
```

Do not bind an arbitrary `JsonNode` directly onto a database entity. The tree model only preserves JSON structure; it does not automatically ensure fields are updatable, data types are right, or the caller has permission to modify the resource.

## 5. Converting `JsonNode` into an Explicit Patch Command

Do not pass an arbitrary `JsonNode` to a domain service and have it inspect fields itself. An adapter layer can convert the tree into a command expressing explicit operations.

Example representing string operations:

```java
public sealed interface FieldChange<T>
        permits FieldChange.Unchanged, FieldChange.Clear, FieldChange.SetValue {

    record Unchanged<T>() implements FieldChange<T> {}
    record Clear<T>() implements FieldChange<T> {}
    record SetValue<T>(T value) implements FieldChange<T> {}

    static <T> FieldChange<T> unchanged() {
        return new Unchanged<>();
    }

    static <T> FieldChange<T> clear() {
        return new Clear<>();
    }

    static <T> FieldChange<T> set(T value) {
        return new SetValue<>(value);
    }
}
```

Command:

```java
public record UpdateProfileCommand(
        FieldChange<String> displayName,
        FieldChange<String> phone,
        FieldChange<String> bio) {
}
```

Mapper from tree to command:

```java
private FieldChange<String> readStringChange(JsonNode body, String field) {
    if (!body.has(field)) {
        return FieldChange.unchanged();
    }

    JsonNode node = body.get(field);
    if (node.isNull()) {
        return FieldChange.clear();
    }
    if (!node.isTextual()) {
        throw new InvalidPatchException(field + " must be a string or null");
    }

    return FieldChange.set(node.textValue());
}
```

Creating the command:

```java
UpdateProfileCommand command = new UpdateProfileCommand(
        readStringChange(body, "displayName"),
        readStringChange(body, "phone"),
        readStringChange(body, "bio"));
```

The domain service does not need to know whether JSON had the field or not. It receives one of three operations: leave unchanged, clear, or set value.

### 5.1. Applying the Command to an Aggregate

```java
public void apply(UpdateProfileCommand command) {
    applyDisplayName(command.displayName());
    applyPhone(command.phone());
    applyBio(command.bio());
}

private void applyDisplayName(FieldChange<String> change) {
    if (change instanceof FieldChange.Clear<?>) {
        throw new DomainValidationException("displayName cannot be cleared");
    }
    if (change instanceof FieldChange.SetValue<?> value) {
        rename((String) value.value());
    }
}

private void applyPhone(FieldChange<String> change) {
    if (change instanceof FieldChange.Clear<?>) {
        clearPhone();
    } else if (change instanceof FieldChange.SetValue<?> value) {
        setPhone((String) value.value());
    }
}

private void applyBio(FieldChange<String> change) {
    if (change instanceof FieldChange.Clear<?>) {
        clearBio();
    } else if (change instanceof FieldChange.SetValue<?> value) {
        setBio((String) value.value());
    }
}
```

The `instanceof` patterns in this example work with Java 17 and above. The goal is for the domain to handle operations explicitly and reject clearing required fields.

## 6. Approach 2: Setter DTO with Presence Flags

For a mutable DTO class with a fixed structure, you can maintain a `provided` flag. Jackson does not invoke setters for missing properties; when a property appears with `null`, the setter is invoked according to standard null policies. Thus, the setter can record presence.

```java
public class UpdateProfileRequest {
    private boolean displayNameProvided;
    private String displayName;

    private boolean phoneProvided;
    private String phone;

    @JsonSetter(value = "displayName", nulls = Nulls.SET)
    public void setDisplayName(String displayName) {
        this.displayNameProvided = true;
        this.displayName = displayName;
    }

    @JsonSetter(value = "phone", nulls = Nulls.SET)
    public void setPhone(String phone) {
        this.phoneProvided = true;
        this.phone = phone;
    }

    public boolean isDisplayNameProvided() {
        return displayNameProvided;
    }

    public String getDisplayName() {
        return displayName;
    }

    public boolean isPhoneProvided() {
        return phoneProvided;
    }

    public String getPhone() {
        return phone;
    }
}
```

When reading:

```java
UpdateProfileRequest request = mapper.readValue(json, UpdateProfileRequest.class);

if (!request.isPhoneProvided()) {
    // Do not update phone.
} else if (request.getPhone() == null) {
    // Explicit null: clear or reject.
} else {
    // Set new value.
}
```

`Nulls.SET` indicates that explicit JSON `null` is converted to Java `null` and the setter is invoked. If `Nulls.SKIP` were used, Jackson could skip the setter on `null`; the `provided` flag would not be set and explicit `null` would be conflated with absent. Only use `SKIP` when the contract intentionally treats `null` as omitted.

### 6.1. Pros and Limitations of Presence Flags

Pros:

- No need to parse JSON twice.
- DTO retains clear Java types.
- Easy integration with controller `@RequestBody` and Bean Validation.
- Distinguishes absent/null/value per field.

Limitations:

- Requires one flag per field with PATCH semantics.
- Requires Jackson to invoke setters; direct field access or creator-based binding can change behavior.
- Care must be taken with Lombok or code generation so setters do not bypass the flag.
- Presence flags must default to `false` for each new request object.
- If a DTO is reused or mutated after binding, flag states can become confusing.

This approach suits small, fixed DTOs. With many fields or generic patch APIs, `JsonNode` or tri-state wrappers may be easier to manage.

### 6.2. Why Can't Records Automatically Track Presence?

A record has a canonical constructor taking all components. When Jackson binds a record, missing fields and explicit nulls can both become `null` unless there is a separate component expressing presence. There are no setters to flip a flag as in the mutable DTO above.

If you want to use records for PATCH, use `JsonNullable<T>`, a tri-state wrapper with an appropriate deserializer, or receive `JsonNode` and transform it into a command record. Do not add a boolean `provided` field assuming the constructor will automatically know which fields were present without a specific binding mechanism supplying that information.

## 7. Approach 3: Using `JsonNullable<T>`

OpenAPI's `jackson-databind-nullable` library provides `JsonNullable<T>` to represent a value that may either be unsent or sent as null/value.

Maven dependency (choose a version compatible with your project's Jackson/Spring versions):

```xml
<dependency>
    <groupId>org.openapitools</groupId>
    <artifactId>jackson-databind-nullable</artifactId>
    <version>${jackson-databind-nullable.version}</version>
</dependency>
```

Register the module:

```java
ObjectMapper mapper = new ObjectMapper()
        .registerModule(new JsonNullableModule());
```

A bean-style DTO defaults to `undefined` so missing fields retain their unsent state:

```java
public class UpdateProfileRequest {
    private JsonNullable<String> displayName = JsonNullable.undefined();
    private JsonNullable<String> phone = JsonNullable.undefined();

    public JsonNullable<String> getDisplayName() {
        return displayName;
    }

    public void setDisplayName(JsonNullable<String> displayName) {
        this.displayName = displayName;
    }

    public JsonNullable<String> getPhone() {
        return phone;
    }

    public void setPhone(JsonNullable<String> phone) {
        this.phone = phone;
    }
}
```

Semantics:

| JSON | `JsonNullable<T>` |
|---|---|
| Missing field | `undefined()` / `isPresent() == false` |
| Explicit null field | Present with null value |
| Field with value | Present with value |

Handling example:

```java
if (!request.getPhone().isPresent()) {
    // Do not update.
} else if (request.getPhone().get() == null) {
    // Explicit null: clear or reject.
} else {
    // New value.
    profile.setPhone(request.getPhone().get());
}
```

`JsonNullable` is not like `java.util.Optional`. `Optional.empty()` typically conflates absent and null; `JsonNullable` is designed to additionally preserve the undefined state. Register `JsonNullableModule` and test all three inputs in your exact Jackson version. With records, verify the library's constructor/default semantics; when in doubt, use a class with fields initialized to `undefined()` or a tested custom creator.

### 7.1. Don't Forget to Initialize `undefined()`

If a wrapper field is initialized to Java `null`, some binding paths may fail to preserve the undefined state as desired. Use the `JsonNullable.undefined()` default per library guidance.

Example:

```java
private JsonNullable<String> phone = JsonNullable.undefined();
```

Tests must prove:

- `{}` produces an undefined wrapper.
- `{"phone":null}` produces a present-null wrapper.
- `{"phone":"0900000002"}` produces a present-value wrapper.

Do not just test `isPresent()` on two cases; verify the null value itself as well.

## 8. Approach 4: Custom Tri-State Wrapper

If you do not want an extra dependency, you can create an internal type like `PatchField<T>`:

```java
public sealed interface PatchField<T>
        permits PatchField.Absent, PatchField.NullValue, PatchField.Value {

    record Absent<T>() implements PatchField<T> {}
    record NullValue<T>() implements PatchField<T> {}
    record Value<T>(T value) implements PatchField<T> {}
}
```

However, for Jackson to automatically bind this generic wrapper, deserializers/creators and null handling must be designed carefully. Explicit JSON `null` typically goes through the null value provider rather than `deserialize()`; a custom deserializer must override `getNullValue()` or property null policies to produce `NullValue`. For missing fields, Jackson does not automatically call setters/creator components to produce `Absent` unless the DTO initializes defaults or the creator has a presence mechanism.

Thus, a homegrown wrapper does not solve the problem by itself. It only helps once a tested binding adapter exists. For most applications, `JsonNode`, setter presence flags, or `JsonNullable<T>` are simpler choices.

## 9. `@JsonSetter` and Null Handling

Jackson lets you control explicit `null` handling per property using `@JsonSetter` and `Nulls`:

| `Nulls` | General Behavior on Explicit Null |
|---|---|
| `SET` | Assigns `null` through setter/field/creator property per binding path |
| `SKIP` | Skips `null`; usually does not update the property |
| `FAIL` | Throws an error when input has `null` |
| `AS_EMPTY` | Uses the empty value provided by the deserializer/type |
| `DEFAULT` | Uses the mapper/property default null policy |

Example rejecting null:

```java
@JsonSetter(value = "displayName", nulls = Nulls.FAIL)
public void setDisplayName(String displayName) {
    this.displayName = displayName;
}
```

Example skipping explicit null:

```java
@JsonSetter(value = "phone", nulls = Nulls.SKIP)
public void setPhone(String phone) {
    this.phone = phone;
}
```

Note: `SKIP` means `null` is not applied to the property; it does not provide a flag for the service to know the client sent `null`. If absent and explicit null must be distinguished, do not use `SKIP` on that property unless the contract defines `null` as identical to absent.

`Nulls.AS_EMPTY` also alters semantics: `null` can become an empty string, empty collection, or deserializer empty value. Only use it when the contract requires that exact behavior; do not use it to avoid handling nulls in the service.

## 10. Distinguishing Missing, Null, and Empty Across Data Types

Strings are not the only type with presence issues:

| Field Type | Absent | Explicit Null | Empty / Special Value |
|---|---|---|---|
| `String` | Unchanged | Clear or reject | `""` is empty string |
| `Integer` | Unchanged | Clear or reject | `0` is valid zero if contract allows |
| `Boolean` | Unchanged | Clear or reject | `false` is a concrete value |
| `List<T>` | Unchanged | Clear list or reject | `[]` replaces list with empty |
| `Map<K,V>` | Unchanged | Clear map or reject | `{}` is empty map |
| Nested object | Unchanged | Clear object or reject | `{}` may be an empty object patch |
| Date/time | Unchanged | Clear or reject | A specific date is a value |

Notably, `false`, `0`, `[]`, and `{}` are not `null`. Never use conditions like `if (value)` or `if (list.isEmpty())` to decide whether a field was sent. Presence must be tracked separately.

## 11. Updating Nested Objects: Replace or Merge?

Suppose a profile has an address:

```json
{
  "address": {
    "street": "1 Main Street",
    "city": "Hanoi",
    "postalCode": "100000"
  }
}
```

Client sends:

```json
{
  "address": {
    "city": "Da Nang"
  }
}
```

Semantics must be decided:

- **Replace:** replace the whole address with the new object; `street` and `postalCode` are dropped or become null.
- **Merge:** update only `city`, keeping `street` and `postalCode`.

This is an API decision. A normal DTO deserializing `address` into a new object does not automatically know to merge into the existing address.

With patch semantics, a nested command can be used:

```java
public record AddressPatch(
        FieldChange<String> street,
        FieldChange<String> city,
        FieldChange<String> postalCode) {
}

public record ProfilePatch(
        FieldChange<AddressPatch> address) {
}
```

If `address` is absent, keep unchanged. If `null`, remove the entire address per contract. If an object, merge each field according to its own semantics. This is explicit, though it requires mapping and validation code for the nested tree.

## 12. Collections in PATCH: Replace, Append, or Element-Wise?

For collections, JSON:

```json
{"roles": []}
```

may mean clearing all roles. Yet if `roles` is missing, it means keep unchanged. If `roles` is explicit `null`, the API may reject or clear the collection per contract.

Do not assume a list in PATCH will be appended. Most DTO bindings replace the collection with the submitted list. If individual element additions/removals are needed, design explicit operations:

```json
{
  "addRoles": ["editor"],
  "removeRoles": ["viewer"]
}
```

Or use JSON Patch path operations. Avoid inferring operations from empty lists or nulls if the contract does not specify them.

## 13. JSON Merge Patch (RFC 7396)

JSON Merge Patch is a standard format for partial updates. Media type:

```http
Content-Type: application/merge-patch+json
```

Basic rules:

- Member absent in patch: keep member in target unchanged.
- Member present with non-null value: add or replace value.
- Member present with `null`: remove member from target.
- If value is an object, recursively merge into the corresponding object.
- Arrays are replaced as a whole value, not merged element-by-element.

Target:

```json
{
  "name": "An",
  "phone": "0900000001",
  "address": {
    "city": "Hanoi",
    "street": "Main"
  },
  "roles": ["user", "editor"]
}
```

Merge patch:

```json
{
  "phone": null,
  "address": {
    "city": "Da Nang"
  },
  "roles": []
}
```

Result per RFC 7396:

```json
{
  "name": "An",
  "address": {
    "city": "Da Nang",
    "street": "Main"
  },
  "roles": []
}
```

`phone` is removed; `address.city` is replaced while `address.street` stays intact; `roles` is replaced with an empty array.

### 13.1. Applying Merge Patch with the Tree Model

A merge algorithm can be implemented on `ObjectNode`:

```java
public ObjectNode applyMergePatch(ObjectNode target, ObjectNode patch) {
    ObjectNode result = target.deepCopy();

    patch.fields().forEachRemaining(entry -> {
        String field = entry.getKey();
        JsonNode patchValue = entry.getValue();

        if (patchValue.isNull()) {
            result.remove(field);
        } else if (patchValue.isObject()) {
            JsonNode current = result.get(field);
            ObjectNode currentObject = current != null && current.isObject()
                    ? (ObjectNode) current
                    : mapper.createObjectNode();

            result.set(field, applyMergePatch(
                    currentObject, (ObjectNode) patchValue));
        } else {
            result.set(field, patchValue.deepCopy());
        }
    });

    return result;
}
```

This illustrates object targets and object patches. A full RFC implementation must handle non-object patch roots: per RFC 7396, a non-object patch replaces the entire target. Also handle non-object initial targets, depth/size limits, and post-merge validation.

After merging, bind into an allowlisted DTO/update model:

```java
ObjectNode merged = applyMergePatch(currentTree, patchTree);
Profile replacement = mapper.treeToValue(merged, Profile.class);
```

Do not bind the result directly onto sensitive entities without checking field allowlists and authorization. If the target tree is constructed from an entity, serialize only the fields clients are allowed to patch.

### 13.2. Merge Patch Has a Limitation Regarding Null

In JSON Merge Patch, `null` is reserved for deleting a member. Therefore, it cannot clearly express "set an existing member to JSON null" as a regular value. If the domain must store `null` as a meaningful value distinct from deletion, choose JSON Patch or a custom PATCH DTO with explicit tri-state semantics.

### 13.3. Do Not Confuse `@JsonMerge` with JSON Merge Patch

`@JsonMerge` is a Jackson annotation controlling how Databind merges input content into an existing property value for certain object/collection/map types. It does not implement full RFC 7396:

- Does not define HTTP media types.
- Does not provide absent/null semantics for all fields.
- Does not handle root patches and member deletion per the full RFC.
- Merge behavior can vary by property type and null handling.

If the API advertises `application/merge-patch+json`, implement or use a library conforming to RFC 7396 and test the standard cases. Do not simply add `@JsonMerge` and claim the endpoint is JSON Merge Patch.

## 14. JSON Patch (RFC 6902)

JSON Patch describes changes as a list of operations. Media type:

```http
Content-Type: application/json-patch+json
```

Example:

```json
[
  {"op": "replace", "path": "/displayName", "value": "An N."},
  {"op": "remove", "path": "/phone"},
  {"op": "add", "path": "/roles/-", "value": "editor"}
]
```

The `remove` operation represents deleting a field; `null` does not need to carry deletion semantics. `replace` sets a value; `add` adds a value; `test` asserts a condition; `move` and `copy` manipulate paths.

JSON Patch is useful when you need to update an exact collection element or deep path. In return, the API must control allowed paths, valid operations, indexes, per-field permissions, and operation order.

Never apply an arbitrary JSON Patch onto sensitive entities or object graphs. A path like `/admin` or `/ownerId` must not be allowed just because a patch library can update it. Use a DTO/tree allowlist or validate paths before applying.

## 15. Does `readerForUpdating()` Solve Absent/Null?

Jackson has an API for updating an existing object:

```java
mapper.readerForUpdating(existingProfile).readValue(json);
```

With a mutable bean, absent properties are generally not assigned, so current values may be preserved. Properties present with `null` may be set to `null` per null policies. This can be useful for some simple update cases.

However, `readerForUpdating()` does not fully define a PATCH contract:

- Does not automatically check which fields the caller is permitted to update.
- Does not distinguish all domain absent/null/empty semantics.
- Does not guarantee nested objects merge as the API expects.
- Does not provide remove/add/test operations for collections.
- Does not automatically apply Bean Validation or business invariants after updating.
- May mutate the object before hitting an error on a later field, depending on the binding path; it should not be treated as transactional.

If using this API, test the existing object before/after, null policy, nested merges, collections, and failure behavior. For aggregates requiring invariants or authorization, it is usually better to parse into a patch command and apply through a domain method.

## 16. Do Not Use `@JsonMerge` as a General PATCH Mechanism

Example:

```java
public class Profile {
    @JsonMerge
    private Address address;
}
```

The annotation can tell Jackson to merge input into an existing `address` object instead of completely replacing the property. It helps in certain update/merge configurations, yet does not solve every state:

- Absent fields typically have no input to merge.
- Explicit nulls depend on null handling.
- Collections have distinct semantics.
- Removing nested members does not equate to RFC 7396 in all cases.
- Business authorization and validation must still be performed separately.

Read the `@JsonMerge` documentation for your Jackson version and write tests per property type. If the contract is JSON Merge Patch, implement RFC semantics; if the contract is internal bean merging, document how null/collections are handled.

## 17. Applying Patches to Persistence in a Controlled Way

After converting the request into a command, the service can update only submitted fields:

```java
@Transactional
public Profile updateProfile(UserId userId, UpdateProfileCommand command) {
    Profile profile = repository.findByUserId(userId)
            .orElseThrow(ProfileNotFoundException::new);

    profile.apply(command);

    return repository.save(profile);
}
```

With JPA dirty checking, only changed properties may be written depending on configuration/entity mapping; however, do not rely on SQL update behavior to decide absent/null semantics. Semantics must be resolved in the command/domain layer prior to persistence.

### 17.1. Dynamic SQL Updates

If using SQL/JDBC, avoid an update statement that unconditionally assigns every column from a DTO:

```sql
UPDATE profile
SET display_name = ?, phone = ?, bio = ?
WHERE id = ?
```

If absent fields were turned into `null`, this statement could unintentionally erase data. You can:

- Generate SQL updating only submitted columns.
- Use a statement with dedicated presence flags per field.
- Load the entity, apply the command, and save.

Example SQL with flags:

```sql
UPDATE profile
SET phone = CASE WHEN :phoneProvided THEN :phone ELSE phone END,
    bio   = CASE WHEN :bioProvided   THEN :bio   ELSE bio   END
WHERE id = :id
```

Here `phoneProvided = true` and `phone = NULL` means set null; `phoneProvided = false` means keep unchanged. This expresses tri-state cleanly, though it requires proper boolean and SQL null type binding per JDBC/database.

Never use `COALESCE(:phone, phone)` when explicit null must clear the value, because `COALESCE` treats null as "keep the old value" and breaks the clear operation.

### 17.2. Avoid Updating Entire Entities with Untrusted Data

Never deserialize PATCH directly into a JPA entity and call `save()` without controlling fields. Clients could send `ownerId`, `role`, `status`, `createdAt`, or version fields. DTO allowlists and domain methods prevent mass assignment.

## 18. Validation When Only Some Fields Are Present

Validation for create and update usually differs. For create, `displayName` may be required. For PATCH, an absent field is valid because no change was requested; yet if the field appears as an empty string, it may be rejected.

Do not mechanically put `@NotNull` on all PATCH DTO fields, because absent fields may evaluate to `null` after binding and reject valid requests.

Validation can be performed per operation:

```java
if (request.isDisplayNameProvided()) {
    if (request.getDisplayName() == null || request.getDisplayName().isBlank()) {
        throw new RequestValidationException("displayName cannot be cleared or blank");
    }
}

if (request.isPhoneProvided() && request.getPhone() != null) {
    if (!PHONE_PATTERN.matcher(request.getPhone()).matches()) {
        throw new RequestValidationException("phone has invalid format");
    }
}
```

Validation runs on submitted values, while domain validation runs after applying the patch onto the aggregate. For instance, one field might be valid alone yet produce an invalid combination after updating.

## 19. Post-Merge Validation Against Current State

A PATCH sending only `startDate` could push the start date past the existing `endDate`. Validating the new field in isolation is not enough.

Workflow:

1. Load the current aggregate.
2. Verify the caller has permission to update the aggregate.
3. Validate the field allowlist and data types.
4. Apply patch operations to the aggregate/command.
5. Validate invariants on the post-update state.
6. Persist within a transaction.

Example:

```java
booking.apply(patch);
booking.validateDateRange();
repository.save(booking);
```

If validation fails, the transaction must roll back or the aggregate must not be persisted. With mutable objects managed by a persistence context, pay attention to transaction rollback and in-memory state after exceptions.

## 20. Nested Validation and Cleared Fields

When patching nested objects, determine validation based on:

- Submitted fields and their individual values.
- The object after merging with current state.
- Invariants between parent and child.

For example, if the client sends only `address.city`, the service keeps existing `street` and `postalCode` and validates the complete address. If the client sends `address: null` to clear the address, the domain may reject it if the profile requires an address.

Do not validate a partial nested DTO as if it were a complete object. An `AddressPatch` can be valid even when `street` is absent; only after applying it to the full `Address` should required checks on `street` run.

## 21. Multi-Field Updates and Atomicity

A patch document can modify multiple fields. If updating one field succeeds and the next fails, the resource should not be saved in a half-updated state.

Design:

- Parse and validate the entire structure before mutating entities.
- Convert into an immutable command.
- Verify authorization for every required field/operation.
- Apply changes inside a transaction.
- Validate final invariants.
- Commit once.

If a custom patch handler mutates the target directly while parsing, an error on the last field can leave a partially mutated object in memory. Parse the patch into a command/tree first and apply only after binding succeeds.

## 22. Concurrency: PATCH Can Overwrite Someone Else's Update

Suppose two clients simultaneously read profile version 5:

- Client A updates `phone`.
- Client B updates `bio`.

If each client sends the whole old object and the server replaces the resource, the later request can overwrite the earlier change. PATCH reduces the number of sent fields, yet does not automatically prevent lost updates.

Optimistic locking with `@Version` in JPA can be used:

```java
@Entity
public class ProfileEntity {
    @Id
    private Long id;

    @Version
    private long version;

    // fields...
}
```

Or use HTTP conditional requests with `ETag`/`If-Match`. The server only applies the patch if the resource is still at the version the client read; otherwise, it returns `412 Precondition Failed` per contract.

Do not treat a patch document as atomic if the service executes multiple updates without proper transactions/locking.

## 23. Protecting Field Allowlists and Update Permissions

Presence tracking is not authorization. A client can send a field that exists in the DTO yet is not allowed to be changed in the current state.

Example:

```json
{
  "displayName": "An",
  "role": "ADMIN",
  "ownerId": 999
}
```

If the DTO lacks `role` or `ownerId` and the mapper enables strict unknown-property handling, the request is rejected. If the contract ignores unknown fields, ensure sensitive fields cannot bind through an open map.

Even patchable fields may need individual authorization. For instance, a user can edit `displayName` but cannot edit `emailVerified`. Check permissions in the application/domain service based on the authenticated actor, never based on a `role` field sent in the request.

## 24. Spring MVC Endpoint for a Custom PATCH DTO

Example controller accepting a DTO with setter presence:

```java
@RestController
@RequestMapping("/profiles")
public class ProfileController {
    private final ProfileService profileService;

    public ProfileController(ProfileService profileService) {
        this.profileService = profileService;
    }

    @PatchMapping(path = "/me", consumes = MediaType.APPLICATION_JSON_VALUE)
    public ProfileResponse patch(
            @Valid @RequestBody UpdateProfileRequest request,
            Principal principal) {
        return profileService.patch(principal.getName(), request);
    }
}
```

Here the endpoint defines a custom PATCH using `application/json`. If conforming to JSON Merge Patch or JSON Patch, use the corresponding media type and a standard-compliant implementation rather than using a custom DTO while advertising a standard media type.

`@Valid` does not automatically understand absent/null semantics. Constraints must be written to validate only submitted fields, or a custom service/validator must check presence flags before validating.

## 25. Spring MVC Endpoint Receiving JSON Merge Patch via `JsonNode`

```java
@PatchMapping(
        path = "/{id}",
        consumes = "application/merge-patch+json")
public ProfileResponse mergePatch(
        @PathVariable long id,
        @RequestBody JsonNode patch,
        Principal principal) {
    return profileService.applyMergePatch(id, principal.getName(), patch);
}
```

The service should:

1. Load the current resource.
2. Convert the patchable representation into a tree.
3. Apply RFC 7396 semantics.
4. Check the field allowlist and authorization.
5. Bind the result into an update model/DTO.
6. Validate invariants and persist transactionally.

Do not expose every entity property directly in the tree. Create a `ProfilePatchDocument` or tree representation containing only public fields.

## 26. Testing the Three States with Jackson

This is the minimum test set required for each partial-update field:

| Input | Expected Presence | Expected Value/Operation |
|---|---|---|
| `{}` | Absent | Unchanged |
| `{"phone":null}` | Present | Clear or reject per contract |
| `{"phone":"0900000002"}` | Present | Set value |
| `{"phone":""}` | Present | Empty string or validation error |
| `{"phone":false}` | Present | Mapping/type error |
| `{"phone":[]}` | Present | Mapping/type error |

Do not test only one happy path with a value. PATCH bugs frequently surface on explicit null, `false`/zero/empty, and nested objects.

## 27. Unit Tests for Setter Presence DTOs

```java
class UpdateProfileRequestTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void missingPhoneIsNotProvided() throws Exception {
        UpdateProfileRequest request = mapper.readValue("{}", UpdateProfileRequest.class);

        assertFalse(request.isPhoneProvided());
        assertNull(request.getPhone());
    }

    @Test
    void explicitNullPhoneIsProvidedAndNull() throws Exception {
        UpdateProfileRequest request = mapper.readValue(
                "{\"phone\":null}", UpdateProfileRequest.class);

        assertTrue(request.isPhoneProvided());
        assertNull(request.getPhone());
    }

    @Test
    void phoneValueIsProvided() throws Exception {
        UpdateProfileRequest request = mapper.readValue(
                "{\"phone\":\"0900000002\"}", UpdateProfileRequest.class);

        assertTrue(request.isPhoneProvided());
        assertEquals("0900000002", request.getPhone());
    }
}
```

These three tests prove the presence flag distinguishes absent from explicit null. If `Nulls.SET` is replaced with `Nulls.SKIP`, the explicit null test fails as expected under the different semantics.

## 28. Unit Tests for `JsonNode`

```java
class PatchNodePresenceTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void distinguishesMissingAndExplicitNull() throws Exception {
        JsonNode missing = mapper.readTree("{}");
        JsonNode explicitNull = mapper.readTree("{\"phone\":null}");

        assertFalse(missing.has("phone"));
        assertTrue(explicitNull.has("phone"));
        assertFalse(explicitNull.hasNonNull("phone"));
        assertTrue(explicitNull.get("phone").isNull());
    }
}
```

Add tests for `false`, `0`, `[]`, and `{}` to ensure code does not mistake falsy/empty values for absent.

## 29. Unit Tests for `JsonNullable`

When using `JsonNullableModule`, test all three states:

```java
@Test
void preservesUndefinedNullAndValue() throws Exception {
    ObjectMapper mapper = new ObjectMapper()
            .registerModule(new JsonNullableModule());

    UpdateProfileRequest absent = mapper.readValue("{}", UpdateProfileRequest.class);
    UpdateProfileRequest explicitNull = mapper.readValue(
            "{\"phone\":null}", UpdateProfileRequest.class);
    UpdateProfileRequest value = mapper.readValue(
            "{\"phone\":\"0900000002\"}", UpdateProfileRequest.class);

    assertFalse(absent.getPhone().isPresent());
    assertTrue(explicitNull.getPhone().isPresent());
    assertNull(explicitNull.getPhone().get());
    assertTrue(value.getPhone().isPresent());
    assertEquals("0900000002", value.getPhone().get());
}
```

The DTO bean in this example initializes `JsonNullable.undefined()` and lets Jackson bind through setters. Verify that your module version preserves these semantics on the default constructor/setter path with these three tests; do not leave wrapper fields defaulting to Java `null`.

## 30. Service Test: Absent Unchanged, Null Clears, Value Replaces

```java
@Test
void appliesPatchAccordingToPresence() {
    Profile profile = new Profile("An", "0900000001", "Backend developer");

    UpdateProfileCommand command = new UpdateProfileCommand(
            FieldChange.unchanged(),
            FieldChange.clear(),
            FieldChange.set("Platform engineer"));

    profile.apply(command);

    assertEquals("An", profile.getDisplayName());
    assertNull(profile.getPhone());
    assertEquals("Platform engineer", profile.getBio());
}
```

This domain test does not need Jackson. It verifies the command applies properly and decouples transport mapping from domain behavior.

## 31. HTTP Integration Tests

Mapper unit tests do not prove Spring controllers, converters, and validation work together properly. Use `MockMvc`/`WebTestClient` to check:

- PATCH omitting a field preserves its current value.
- PATCH sending null clears a nullable field.
- PATCH sending null for a required field returns a validation error.
- PATCH sending an empty string obeys policy.
- Wrong token type returns 400.
- Unknown fields are rejected or ignored per contract.
- Unsupported request media type returns 415.
- Caller lacking permission to update a field is rejected.
- Concurrent updates handle ETag/version properly.

Example:

```java
mockMvc.perform(patch("/profiles/me")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"phone\":null}"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.phone").doesNotExist());
```

Response assertions depend on the output contract. If the API returns the property as `null` rather than omitting it, use `isEmptyOrNullString()` or parse the JSON tree to verify exact semantics.

## 32. Testing JSON Merge Patch per RFC 7396

Test these cases:

1. Empty patch object does not alter target.
2. Absent fields stay unchanged.
3. Null fields are deleted.
4. Nested objects merge recursively.
5. Arrays replace completely.
6. Scalar values replace targets.
7. Non-object patch roots replace targets per RFC.
8. Non-existent target fields are added when patch has values.
9. Unknown/protected paths are rejected at the application policy layer.

Nested test example:

```java
@Test
void mergePatchKeepsUnmentionedNestedMembers() throws Exception {
    ObjectNode target = (ObjectNode) mapper.readTree("""
            {"address":{"city":"Hanoi","street":"Main"}}
            """);
    ObjectNode patch = (ObjectNode) mapper.readTree("""
            {"address":{"city":"Da Nang"}}
            """);

    ObjectNode result = applyMergePatch(target, patch);

    assertEquals("Da Nang", result.path("address").path("city").asText());
    assertEquals("Main", result.path("address").path("street").asText());
}
```

If using a merge patch library instead of writing your own, run an equivalent test suite and verify edge cases of the implementation.

## 33. Testing JSON Patch Operations and Path Allowlists

For JSON Patch, verify:

- `replace` targets existing paths and values match expected types.
- `remove` only applies to removable fields.
- `add` cannot add administrative fields.
- `move`/`copy` stay within permitted resource boundaries.
- `test` evaluates properly.
- Escaped paths/pointer tokens decode correctly.
- Operation counts and document sizes are bounded.
- Failed operations do not leave resources partially updated.

Specifically, paths are client-supplied data. Use an allowlist or actor/resource policy; do not allow updating arbitrary JSON Pointers just because the patch library can execute them.

## 34. Avoid Using `@JsonInclude` to Solve Input Presence

`@JsonInclude` controls whether properties are written to JSON during serialization. Example:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
private String phone;
```

This may omit `phone` from output when the Java value is `null`. It does not create absent/null states during deserialization.

If the response needs to explicitly indicate a field was cleared or is hidden, design a dedicated response DTO/representation. Do not rely on output inclusion policies to infer request presence.

## 35. Avoid Conflating Absent and Null via Defaults/Coercion

Certain configurations can skip explicit null, turn it into empty, or assign defaults. For example:

- `Nulls.SKIP` skips the setter on null input.
- `Nulls.AS_EMPTY` uses an empty value.
- Primitives keep `0`/`false` when missing.
- Custom setters might replace null with defaults.
- `@JsonSetter(defaultValue = "...")` or custom creators may add default semantics.

These options can suit certain DTOs, yet must be considered part of the contract. If PATCH requires three states, do not let configuration merge them before the application layer can distinguish them.

## 36. Common Mistakes When Designing PATCH

| Mistake | Consequence | Fix |
|---|---|---|
| Using plain nullable DTO fields | Absent and explicit null both become Java `null` | Presence flag, `JsonNode`, or `JsonNullable` |
| Using primitives for optional fields | Absent becomes `0`/`false` | Use wrappers and track presence separately |
| Using `hasNonNull()` to check if field was sent | Explicit null treated as absent | Use `has()` or `isMissingNode()` |
| Using `Nulls.SKIP` while expecting null awareness | Setter not invoked, presence flag stays false | Use `Nulls.SET` or appropriate policy |
| Treating empty string/list as absent | Loses clear/empty update requests | Check presence independently of value |
| Deserializing directly into entity | Mass assignment and overwriting sensitive fields | Allowlisted DTOs and commands |
| Calling `readerForUpdating()` and treating it as RFC PATCH | Lacks remove/nested/authorization semantics | Define protocol and test thoroughly |
| Using `@JsonMerge` as JSON Merge Patch | Null/array/root behavior mismatches RFC | Implement/use compliant RFC 7396 |
| Validating partial DTO like create DTO | Absent fields rejected or invariants missed | Validate submitted fields and post-merge state |
| Mutating entity during parsing | Mid-way failure leaves partial state | Parse command first, apply in transaction later |
| Using `COALESCE` to keep old columns | Cannot represent explicit null to clear | Presence flags in SQL or dynamic updates |
| Missing optimistic locking | Lost updates on concurrent PATCHes | Version/ETag/`If-Match` |
| Not checking JSON Patch paths | Unauthorized field edits | Path allowlist and authorization |

## 37. Implementing a PATCH Endpoint

1. Choose semantics: custom DTO, JSON Merge Patch, or JSON Patch.
2. Choose the media type matching the published semantics.
3. List allowed and disallowed updatable fields.
4. Define the meanings of absent, null, empty, zero, false, and empty collections.
5. Choose how to preserve presence: `JsonNode`, setter flags, `JsonNullable`, or a bound wrapper.
6. Parse and validate types/field allowlists before modifying entities.
7. Convert into an immutable command describing unchanged/clear/set or equivalent operations.
8. Authenticate the actor and check permissions per resource/field as needed.
9. Apply the patch within a transaction; never mutate while still parsing.
10. Validate fields and invariants on the post-update state.
11. Persist with optimistic locking/ETag if required.
12. Return responses according to an output contract independent of input null policies.
13. Test absent/null/value/empty, nested objects, collections, errors, authorization, and concurrency.

## 38. Testing Checklist

- [ ] `{}` leaves every field unchanged.
- [ ] Explicit `null` is distinguished from absent.
- [ ] New values apply accurately.
- [ ] Empty string/list/object have defined semantics.
- [ ] `false` and `0` are not treated as absent.
- [ ] Wrong JSON token types are rejected.
- [ ] Unknown/protected fields are handled per allowlist.
- [ ] Nested objects have clear replace or merge semantics.
- [ ] Collections have clear replace/append/remove semantics.
- [ ] Required fields cannot be cleared improperly.
- [ ] Validation runs on post-patch state.
- [ ] Mid-way failures do not persist partial state.
- [ ] `readerForUpdating()`/`@JsonMerge`, if used, are tested per type.
- [ ] JSON Merge Patch complies with RFC 7396 if endpoint advertises that media type.
- [ ] JSON Patch restricts operations and paths.
- [ ] Authorization and mass assignment are tested.
- [ ] Concurrency is protected by version/ETag when required.
- [ ] Response serialization preserves required return semantics.

## 39. Key Takeaways

An update request must preserve the difference between an unsent property, a property sent with `null`, and a property sent with a value. Plain nullable DTOs typically fail to retain all three states; primitives can even turn missing fields into `0` or `false`. You can use `JsonNode` with `has()`/`isMissingNode()`/`isNull()`, a setter DTO with presence flags and `@JsonSetter(nulls = Nulls.SET)`, or `JsonNullable<T>` with its registered module.

After binding, convert the data into an explicit patch command and apply it through a domain service inside a transaction. Distinguish custom PATCH DTOs from JSON Merge Patch and JSON Patch; `@JsonMerge` or `readerForUpdating()` do not implement the full semantics of those standards. Verify field allowlists, authorization, nested/collection behavior, post-update invariants, and optimistic locking. When presence, null policies, and update operations are explicitly defined, the API avoids accidental data deletion or overwrites.
