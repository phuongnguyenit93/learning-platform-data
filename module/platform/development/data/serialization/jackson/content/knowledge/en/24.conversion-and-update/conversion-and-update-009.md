# Distinguishing Object Updates from JSON Patch or Merge Patch Protocols

When an API receives a payload containing only partial data, the application needs to decide how to apply that partial data onto the existing state. Jackson can read JSON into an existing object, but this operation is purely a data-binding mechanism. It does not define a standard update protocol, does not fully express add/remove/replace operations, and does not automatically resolve all rules for null, arrays, or atomicity.

JSON Patch and JSON Merge Patch are two patch formats standardized by RFCs. They explicitly describe how to modify a JSON document. Jackson can work with them via `JsonNode` and supporting libraries, and then map the result back to a DTO.

Three layers must be distinguished:

- **Jackson object updates:** applying JSON properties onto an existing Java object.
- **JSON Patch (RFC 6902):** describing a sequence of specific operations such as add, remove, replace, move, copy, and test.
- **JSON Merge Patch (RFC 7396):** describing a partial object to merge; null means deleting a property and arrays are replaced wholesale.

## 1. Updating an existing object with Jackson

Jackson Databind can read JSON into an existing instance using `ObjectReader.readerForUpdating(...)`.

Example:

~~~java
ObjectMapper mapper = new ObjectMapper();

User user = new User();
user.setName("An");
user.setEmail("an@example.com");
user.setActive(true);

String updateJson = """
    {
      "name": "Bình"
    }
    """;

mapper.readerForUpdating(user).readValue(updateJson);
~~~

After updating, the object retains the state:

~~~text
name   = "Bình"
email  = "an@example.com"
active = true
~~~

Properties absent from JSON are usually not reassigned, so existing values remain. Present properties are processed by Jackson according to deserializers, setters/fields, and related configuration.

This is a convenient approach for certain DTO or bean update cases. However, it is neither JSON Patch nor Merge Patch. The payload is simply a regular JSON object; it cannot explicitly represent move, copy, test, or deleting a property under patch standards.

### 1.1. ObjectReader and updateValue

Two APIs are commonly seen:

~~~java
mapper.readerForUpdating(existing).readValue(json);
~~~

and:

~~~java
mapper.updateValue(existing, overrides);
~~~

`readerForUpdating` reads JSON text into the target instance. `updateValue` applies data from another object onto the target instance via databind machinery. Both depend on Jackson's update rules and specific data types.

Example `updateValue` with a Map:

~~~java
Map<String, Object> changes = Map.of("name", "Bình");

User updated = mapper.updateValue(user, changes);
~~~

These APIs do not provide model-independent patch semantics. Update behavior for nested POJOs, Maps, and Collections still depends on property merge configuration.

### 1.2. Jackson update is not an HTTP PATCH protocol

HTTP PATCH specifies the HTTP method used to apply a set of changes to a resource. HTTP itself does not mandate that the body be JSON Patch or JSON Merge Patch; the media type and API contract determine the patch format.

Example:

~~~http
PATCH /users/42
Content-Type: application/merge-patch+json
~~~

The body can be a Merge Patch. If using JSON Patch, the Content-Type is usually:

~~~http
Content-Type: application/json-patch+json
~~~

An API can also accept a dedicated update DTO as plain JSON. In that case, it is an application-defined update contract, not automatically RFC 6902 or RFC 7396.

## 2. @JsonMerge controls property merging

By default, when updating an object, a nested property may be replaced via standard deserialization. The `@JsonMerge` annotation tells Jackson to merge new content into the existing value for the annotated property.

Example:

~~~java
import com.fasterxml.jackson.annotation.JsonMerge;

public class User {
    private String name;

    @JsonMerge
    private Address address;

    // Getters/setters
}
~~~

Suppose the current object has:

~~~json
{
  "name": "An",
  "address": {
    "city": "Hanoi",
    "street": "Le Loi"
  }
}
~~~

Update payload:

~~~json
{
  "address": {
    "city": "Da Nang"
  }
}
~~~

When the `address` property is configured for merge, Jackson can update city inside the existing Address and keep street. Without suitable merge behavior, the nested property may be instantiated/replaced by the deserializer instead of updating deeply as expected.

`@JsonMerge` is a property-level data binding rule. It does not turn a JSON body into a standard patch protocol and does not add operations like move/copy/test.

### 2.1. Merging Maps and Collections differs from merging objects

For Maps, merging usually updates or adds entries by key; old entries absent from the payload are preserved.

For Collections like List, merge behavior usually appends incoming elements to the existing collection. It does not understand that the second element in JSON is an instruction to replace the element at index 1. Exact handling also depends on the collection type and deserializer.

Illustrative example:

~~~java
public class Preferences {
    @JsonMerge
    private Map<String, String> labels;

    @JsonMerge
    private List<String> tags;

    // Getters/setters
}
~~~

If the entire List needs to be replaced, use replacement semantics or assign a new collection. If an exact element at an index must be modified, JSON Patch provides the `replace` operation with a path to that index.

## 3. Three concepts: null, missing property, and deleting a property

This is the most important difference between regular object updates and Merge Patch.

Suppose an object has a `nickname` property.

| Payload | Regular object update | JSON Merge Patch |
|---|---|---|
| No `nickname` key | Usually keeps current value | Keeps current value |
| `"nickname": null` | Usually assigns null, depending on null policy | Deletes the `nickname` property |
| `"nickname": "An"` | Assigns string "An" | Assigns string "An" |

In Jackson, incoming null can be controlled via `@JsonSetter(nulls = ...)` or null-handling config. Example:

~~~java
@JsonSetter(nulls = Nulls.SKIP)
public void setNickname(String nickname) {
    this.nickname = nickname;
}
~~~

With `Nulls.SKIP`, Jackson skips assignment when the property appears with value null. This is an option for bean updates when null should mean "do not change". It is still not equivalent to Merge Patch, where null in a patch object means deleting the member.

A Java field of type String can only hold null or a string; it does not remember whether the property was omitted or explicitly sent as null. If you need to distinguish three states in a custom update DTO, use a wrapper/presence model or inspect the JSON tree before binding.

## 4. What is JSON Patch (RFC 6902)?

JSON Patch represents changes as a JSON array of ordered operations. Each operation specifies an action and a location in the JSON document.

Standard media type:

~~~text
application/json-patch+json
~~~

Example initial resource:

~~~json
{
  "name": "An",
  "tags": ["java", "jackson"],
  "active": true
}
~~~

Patch:

~~~json
[
  { "op": "replace", "path": "/name", "value": "Bình" },
  { "op": "add", "path": "/tags/-", "value": "json" },
  { "op": "remove", "path": "/active" }
]
~~~

Result:

~~~json
{
  "name": "Bình",
  "tags": ["java", "jackson", "json"]
}
~~~

Each operation is applied sequentially to the result of the previous operation. `path` uses JSON Pointer to locate positions in the document.

### 4.1. Six operations of JSON Patch

| Operation | Effect | Common fields |
|---|---|---|
| `add` | Add member or insert array element | `op`, `path`, `value` |
| `remove` | Delete member or array element | `op`, `path` |
| `replace` | Replace value at an existing path | `op`, `path`, `value` |
| `move` | Move value from source path to target path | `op`, `from`, `path` |
| `copy` | Copy value from source path to target path | `op`, `from`, `path` |
| `test` | Verify value at path equals expected value | `op`, `path`, `value` |

### 4.2. add

Adds a property to an object:

~~~json
[
  {
    "op": "add",
    "path": "/email",
    "value": "an@example.com"
  }
]
~~~

For an object, if the member already exists, `add` replaces that member's value. For an array, `add` inserts the element at the specified index and shifts subsequent elements to the right. Use `-` at the end of the path to append to the end of an array.

### 4.3. remove

Deletes a member:

~~~json
[
  {
    "op": "remove",
    "path": "/email"
  }
]
~~~

The path must point to an existing value. For an array, deletes the element at the index and shifts subsequent elements to the left.

### 4.4. replace

Replaces an existing value:

~~~json
[
  {
    "op": "replace",
    "path": "/profile/city",
    "value": "Da Nang"
  }
]
~~~

Unlike add, replace requires the target path to already exist. This helps detect cases where a client attempts to modify a property that the resource does not have.

### 4.5. move

Moves a value from a source location to a target location:

~~~json
[
  {
    "op": "move",
    "from": "/profile/oldName",
    "path": "/profile/name"
  }
]
~~~

Semantically, move is equivalent to removing at `from` and adding at `path`. The source path must exist. Per the RFC, a value must not be moved into one of its own descendants.

### 4.6. copy

Copies a value from a source location:

~~~json
[
  {
    "op": "copy",
    "from": "/profile/name",
    "path": "/displayName"
  }
]
~~~

The value at `from` is copied to `path`; the source remains intact.

### 4.7. test

Checks a precondition before proceeding:

~~~json
[
  {
    "op": "test",
    "path": "/status",
    "value": "DRAFT"
  },
  {
    "op": "replace",
    "path": "/status",
    "value": "SUBMITTED"
  }
]
~~~

If test fails, the patch is not considered successfully applied. The test operation is useful for checking an expected state, but it does not replace HTTP/database concurrency control mechanisms.

## 5. JSON Pointer and paths in JSON Patch

Paths in JSON Patch follow JSON Pointer (RFC 6901). They start with `/` for each segment.

Examples:

| Path | Meaning |
|---|---|
| `/name` | Property name at root |
| `/profile/city` | Property city inside profile |
| `/items/0` | First element of the items array |
| `/items/-` | End of array when using add |
| `/a~1b` | Property named `a/b` |
| `/m~0n` | Property named `m~n` |

Inside a segment, `~` must be escaped as `~0`, and `/` must be escaped as `~1`. When constructing paths from dynamic property names, do not concatenate strings directly while ignoring escaping rules.

Paths also must be validated against business permissions. For example, a client may be allowed to edit `/profile/displayName`, but not `/role`, `/ownerId`, or `/billing/status`.

## 6. What is JSON Merge Patch (RFC 7396)?

JSON Merge Patch represents the partial data to merge into a resource. It usually has a shape closely resembling the target object, rather than an array of operations.

Standard media type:

~~~text
application/merge-patch+json
~~~

Initial resource:

~~~json
{
  "name": "An",
  "email": "an@example.com",
  "profile": {
    "city": "Hanoi",
    "language": "vi"
  },
  "tags": ["java", "jackson"]
}
~~~

Merge Patch:

~~~json
{
  "name": "Bình",
  "email": null,
  "profile": {
    "city": "Da Nang"
  },
  "tags": ["json"]
}
~~~

Result:

~~~json
{
  "name": "Bình",
  "profile": {
    "city": "Da Nang",
    "language": "vi"
  },
  "tags": ["json"]
}
~~~

Rules:

- Properties absent from the patch are preserved.
- Properties with non-null values are added or replaced.
- Properties with null values are removed from the target object.
- If a patch member is an object, merge recursively into the target object.
- Arrays are replaced wholesale, not merged index by index.
- If the patch at root is a scalar, array, or null, the entire target is replaced with that value.

### 6.1. Null in Merge Patch means deletion

This is an easy point to confuse: in a Merge Patch object, null is reserved for deleting a member.

For example:

~~~json
{
  "middleName": null
}
~~~

means deleting the `middleName` member, not setting its value to JSON null.

If business rules need to distinguish "delete field" from "set field to null", Merge Patch cannot express both meanings directly within the same object patch. You can use JSON Patch `replace` with value null to set null, and `remove` to delete; or design an update DTO with explicit presence/operations.

### 6.2. Arrays in Merge Patch are replaced completely

Suppose a resource has:

~~~json
{
  "tags": ["java", "jackson", "spring"]
}
~~~

Patch:

~~~json
{
  "tags": ["json"]
}
~~~

Result:

~~~json
{
  "tags": ["json"]
}
~~~

Merge Patch does not append `json` and does not replace just element index 0. The entire array is replaced.

If you need to modify an exact array element, add/remove by index, or test values before modifying, JSON Patch is a better fit.

## 7. Comparison table of the three update approaches

| Criterion | Jackson object update | JSON Patch | JSON Merge Patch |
|---|---|---|---|
| Input format | Regular JSON object or Java overrides | Array of operations | Object patch or any JSON value |
| Protocol standardization | Follows model and Jackson config | RFC 6902 | RFC 7396 |
| Specifying change location | Via DTO properties | JSON Pointer path | Nested object structure |
| Deleting a property | Needs custom rules/application logic | `remove` operation | Member with value null |
| Setting a property to JSON null | Possible via null handling | `replace`/`add` with value null | Cannot be directly expressed in an object patch since null means delete |
| Array operations | Follows deserializer/merge config | `add`/`remove`/`replace`/`move`/`copy` by index | Replaces entire array |
| Precondition checks | Write custom validation | Has `test` operation | No test operation |
| Moving/copying members | Write custom logic | Has `move`/`copy` | Not available |
| Best fit | Simple DTO updates | Precise changes, multi-step operations | Simple partial object updates |

No single format fits every API. Choose based on the semantics clients need to express.

## 8. Applying JSON Patch with Jackson JsonNode

Jackson Core/Databind provides `JsonParser`, `JsonGenerator`, and `JsonNode`, but standard databind APIs do not turn a JSON array into RFC 6902 execution on their own. You can use a Jackson-compatible JSON Patch library or another standard implementation.

For example, with the `json-patch` library from the java-json-tools ecosystem, the API typically looks like:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.github.fge.jsonpatch.JsonPatch;

ObjectMapper mapper = new ObjectMapper();

JsonNode target = mapper.readTree("""
    {
      "name": "An",
      "active": true
    }
    """);

JsonNode patchDocument = mapper.readTree("""
    [
      { "op": "replace", "path": "/name", "value": "Bình" },
      { "op": "remove", "path": "/active" }
    ]
    """);

JsonPatch patch = JsonPatch.fromJson(patchDocument);

// Work on a copy so we only commit after the patch succeeds.
JsonNode candidate = target.deepCopy();
JsonNode patched = patch.apply(candidate);
~~~

Package names and APIs may differ across implementations/versions. Choose a library supporting RFC 6902, verify compatibility with your Jackson version, and confirm supported operations per contract.

After patching the tree successfully, you can bind back to a DTO:

~~~java
User updated = mapper.treeToValue(patched, User.class);
~~~

With immutable DTOs, this step instantiates a new object via creators. With ORM-managed entities, validate the result and update the entity inside the application transaction rather than letting clients directly overwrite every entity field.

### 8.1. Do not modify stored state before the patch is valid

A multi-operation patch can succeed on the first operation and fail on a later one. Therefore, apply the patch onto a copy of the JSON tree, verify the result, bind/validate, and only then persist state to the database.

~~~text
Current JSON
     |
     v
Create candidate copy
     |
     v
Apply operations sequentially
     |
     +---- error ----> Discard candidate, keep resource unchanged
     |
     v
Bind to DTO/domain model
     |
     v
Validate business rules & permissions
     |
     +---- error ----> Do not commit
     |
     v
Save within transaction
~~~

This prevents leaving a stored resource partially updated when a patch fails mid-way.

## 9. Applying JSON Merge Patch with JsonNode

Use a proven RFC 7396 implementation. If implementing manually, strictly follow the RFC's recursion, null, and array rules.

An illustrative function for merge semantics:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.util.Iterator;
import java.util.Map;

public static JsonNode applyMergePatch(
        JsonNode target,
        JsonNode patch) {

    // Non-object patch: replace entire target.
    if (!patch.isObject()) {
        return patch.deepCopy();
    }

    // When patch is an object but target is not an object,
    // start from an empty object.
    ObjectNode result = target != null && target.isObject()
        ? ((ObjectNode) target).deepCopy()
        : JsonNodeFactory.instance.objectNode();

    Iterator<Map.Entry<String, JsonNode>> fields = patch.fields();

    while (fields.hasNext()) {
        Map.Entry<String, JsonNode> field = fields.next();
        String name = field.getKey();
        JsonNode patchValue = field.getValue();

        if (patchValue.isNull()) {
            result.remove(name);
        } else {
            JsonNode currentValue = result.get(name);
            result.set(
                name,
                applyMergePatch(currentValue, patchValue)
            );
        }
    }

    return result;
}
~~~

Usage example:

~~~java
JsonNode target = mapper.readTree("""
    {
      "name": "An",
      "profile": {
        "city": "Hanoi",
        "language": "vi"
      }
    }
    """);

JsonNode patch = mapper.readTree("""
    {
      "name": "Bình",
      "profile": {
        "city": "Da Nang"
      }
    }
    """);

JsonNode result = applyMergePatch(target, patch);
~~~

The result retains `profile.language` because the patch did not mention it.

This is code illustrating core semantics, not a complete production library. In real applications, test all RFC edge cases, size/depth limits, error handling, media types, and transactions. Whenever possible, prefer a maintained and tested RFC 7396 implementation.

## 10. Converting patch results to DTOs and validating

Patches should be applied to the resource's JSON representation, and only then converted to the Java type used by the application.

Example:

~~~java
JsonNode currentTree = mapper.valueToTree(existingUser);
JsonNode candidateTree = applyMergePatch(currentTree, mergePatchTree);

User candidate = mapper.treeToValue(candidateTree, User.class);

validate(candidate);
repository.save(candidate);
~~~

This flow works when the DTO can be reconstructed from a JSON tree. For entities with ORM relationships, proxies, lazy fields, or complex domain logic, do not serialize the entire entity and deserialize it back as a default update strategy. Instead, map permitted changes into the aggregate/domain object via business logic.

Separate the steps clearly:

1. Locate the current resource and verify access permissions.
2. Convert the resource to an appropriate representation.
3. Apply the patch onto the candidate.
4. Check permitted paths/fields.
5. Bind or map the candidate to the target type.
6. Run business validation.
7. Persist within a transaction if all steps succeed.

## 11. Controlling permissions and editable paths

JSON Patch lets clients specify paths directly. This is powerful, but can create vulnerabilities if the API allows modifying any path.

For example, a client might attempt:

~~~json
[
  {
    "op": "replace",
    "path": "/role",
    "value": "ADMIN"
  }
]
~~~

If `role` is a field only administrators may change, do not apply the patch simply because its syntax is valid.

Define a path allowlist per user/role and business context. In particular, check:

- IDs, owner IDs, and tenant IDs.
- Roles, permissions, and approval statuses.
- Audit fields such as createdAt/createdBy.
- Server-computed fields.
- Object relationships clients are not allowed to assign arbitrarily.

For `move` and `copy`, validate both `from` and `path`. For `test`, take care not to leak sensitive values through success/failure outcomes.

JSON Merge Patch has no explicit path operations, yet still requires a field allowlist and deep object inspection. Do not allow clients to overwrite sensitive fields simply because those fields appear in the JSON.

## 12. Concurrency and conditional updates

A patch may be constructed based on a resource state the client read earlier. If another client updated the resource in the meantime, a stale patch can overwrite or lose newer changes.

HTTP APIs commonly use ETag and the `If-Match` condition:

~~~http
GET /users/42
~~~

Response:

~~~http
ETag: "v17"
~~~

When sending a patch:

~~~http
PATCH /users/42
If-Match: "v17"
Content-Type: application/json-patch+json
~~~

The server only applies the patch if the resource is still at the matching version. If it has changed, return an appropriate precondition error, typically `412 Precondition Failed`.

JSON Patch's `test` operation can check a specific value, but does not replace whole-resource version control. ETag/version columns detect concurrent updates across the resource or transaction scope.

## 13. Choosing JSON Patch or Merge Patch?

Use **JSON Patch** when:

- Precise addition, deletion, and replacement of individual properties are needed.
- Array elements need editing by index.
- Data needs moving/copying between paths.
- Preconditions must be tested before applying changes.
- Clients need to express multiple sequential operations in one request.

Use **JSON Merge Patch** when:

- The update payload closely mirrors the resource object shape.
- Only certain properties need updating while unsent ones stay intact.
- Deleting fields by sending null is appropriate.
- Arrays are replaced completely whenever sent.
- Move, copy, or test operations are unnecessary.

Use **Jackson object update** when:

- The API uses a simple application-defined update DTO.
- An interoperable RFC patch format is not required.
- Absent/null and merge behavior can be cleanly controlled via DTOs, setters, and `@JsonMerge`.
- Update logic is handled in the service/domain layer.

## 14. Common mistakes

**Assuming readerForUpdating is JSON Patch.** It only updates objects per databind rules. It does not understand operation arrays or JSON Pointer.

**Assuming null always means delete.** With Jackson object updates, null is normally assigned according to null policy. Only Merge Patch defines null members in an object patch as deletion.

**Assuming @JsonMerge automatically creates RFC semantics.** The annotation controls Jackson property merging; it does not provide add/remove/test operations or patch media types.

**Assuming Merge Patch updates array elements individually.** RFC 7396 replaces the entire array.

**Using JSON Patch without controlling paths.** A syntactically valid patch can still alter fields a client is not permitted to change.

**Applying patches directly to stored entities.** If a mid-way operation fails or validation fails, partial state may be left behind. Apply onto a candidate and commit in a transaction.

**Failing to distinguish absent and null in update DTOs.** A null Java field cannot tell by itself whether the client omitted the field or sent null; use a presence model if business rules need the distinction.

**Neglecting concurrency control.** Patches built against stale reads can overwrite recent updates. Use ETag/If-Match or version-based optimistic locking.

## 15. Takeaways

- Jackson's `readerForUpdating` and `updateValue` are databind object update mechanisms, not standard patch protocols.
- `@JsonMerge` controls merging of nested properties; Map, Collection, and POJO behaviors differ.
- JSON Patch (RFC 6902) is an operation array consisting of add, remove, replace, move, copy, and test; paths use JSON Pointer.
- JSON Merge Patch (RFC 7396) is a partial JSON structure merged recursively; null in an object patch deletes members and arrays are replaced wholesale.
- Merge Patch cannot directly express setting an object member to JSON null; JSON Patch can use add/replace with value null.
- Jackson's tree model can serve as an intermediate representation; use an appropriate RFC implementation or implement Merge Patch with thorough tests.
- Apply patches onto a candidate, check paths, bind, validate, and only then commit.
- Enforce field modification permissions and concurrency control via allowlists, ETag/If-Match, or optimistic locking.
