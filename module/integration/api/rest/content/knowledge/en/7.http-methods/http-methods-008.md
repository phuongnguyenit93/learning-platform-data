# JSON Patch: add, remove, replace, move, copy, and test

## 1. JSON Patch in REST API design

A course management screen lets administrators edit tuition fees, insert a tag, remove the summary, and rename a metadata attribute. If a client only sends a plain JSON object, the server still needs custom conventions to interpret deleting attributes, inserting elements, or reordering arrays.

JSON Patch describes changes as an ordered list of operations. Over HTTP, the client sends that list to the resource's URI using the `PATCH` method and media type `application/json-patch+json`. JSON Patch is a content format for PATCH; the PATCH method does not require every API to use this format. See [RFC 6902, Sections 1–3](https://www.rfc-editor.org/rfc/rfc6902.html#section-3).

In the `INTEGRATION_API_REST` module, this lesson connects JSON operations with the REST contract: the URI identifies the resource, the HTTP method defines the interaction mode, and the patch document describes how to transform the JSON representation. The server remains responsible for authentication, authorization, concurrent update control, business validation, and persistence.

After this lesson, learners can:

- Use the six operations `add`, `remove`, `replace`, `move`, `copy`, and `test`.
- Address data with JSON Pointer, including property names containing `/` or `~`.
- Predict the result of operation sequences on objects and arrays.
- Design a PATCH endpoint with atomicity, version preconditions, and clear errors.
- Partition responsibilities when implementing in Java/Spring or equivalent technologies.

## 2. Structure of a patch document

A patch document is **a JSON array**. Each element is an object describing one operation:

```json
[
  { "op": "test", "path": "/status", "value": "DRAFT" },
  { "op": "replace", "path": "/fee", "value": 950000 }
]
```

Read as: "If the current status is `DRAFT`, replace the fee with `950000`." This is not yet the post-update resource.

| Field | Role | Operations using it |
| --- | --- | --- |
| `op` | Operation name, case-sensitive | All six operations |
| `path` | JSON Pointer to target location | All six operations |
| `value` | JSON value to add, replace, or compare | `add`, `replace`, `test` |
| `from` | JSON Pointer to source location | `move`, `copy` |

`value` may be a string, number, boolean, object, array, or `null`. Having `"value": null` differs from omitting the `value` field. Names like `Replace`, `delete`, or `increment` are not standard JSON Patch operations.

The order of elements in the array determines execution order. Field order inside an operation object does not determine meaning. Fields undefined for an operation are ignored by a JSON Patch processor; do not use fields like `"mustBeOwner": true` in place of server-side permission checks. Structural rules are in [RFC 6902, Sections 3–4](https://www.rfc-editor.org/rfc/rfc6902.html#section-4).

The payload below is merely a JSON object, not a JSON Patch:

```json
{
  "title": "Practical REST API"
}
```

An API needs a different contract to interpret this object. Do not send it with `Content-Type: application/json-patch+json`.

## 3. Addressing data with JSON Pointer

### 3.1. Paths pointing into a JSON representation

Suppose a resource currently has the representation:

```json
{
  "id": "rest-101",
  "title": "REST API Fundamentals",
  "fee": 1200000,
  "status": "DRAFT",
  "tags": ["java", "http"],
  "summary": null,
  "contact": {
    "email": "teacher@example.test"
  },
  "metadata": {
    "legacyCode": "REST-101",
    "a/b": "slash",
    "m~n": "tilde"
  }
}
```

| Pointer | Referenced location |
| --- | --- |
| `""` | Entire document, i.e., root |
| `/title` | The `title` property |
| `/contact/email` | The `email` property inside `contact` |
| `/tags/0` | First element of `tags` |
| `/metadata/a~1b` | Property whose actual name is `a/b` |
| `/metadata/m~0n` | Property whose actual name is `m~n` |

Each token is separated by `/`. Inside property names, encode `~` as `~0`, then `/` as `~1`. When decoding, process `~1` before `~0`. For example, the literal name `x~1y` is represented by the token `x~01y`. These rules are defined in [RFC 6901, Sections 3–5](https://www.rfc-editor.org/rfc/rfc6901.html#section-3).

A Pointer is not a filesystem path, JSONPath, or Java property name. `/contact/email` is valid; `$.contact.email` is not a JSON Pointer. Inside patch documents, use the string pointer form, not the URI fragment `#/contact/email`.

### 3.2. Boundaries to distinguish

- The empty string `""` selects root. The string `"/"` selects a property with an empty-string name in an object.
- Array indices start at `0`. Token `01` is not a valid array index.
- Numeric tokens in an object remain property names. `/metadata/0` can select key `"0"` if `metadata` is an object.
- The final token `-` in an array addition target denotes the position after the last element. `/tags/-` works with `add`; no existing element sits there for `remove`, `replace`, or `test`.
- Pointer does not look up elements by ID. `/items/42` selects index `42` if `items` is an array; it does not find an object with `id` equal to `42`.

For collections whose order changes frequently, a sub-resource API such as `/courses/rest-101/lessons/lesson-42` can fit better than forcing clients to track array indices. That is an application resource design choice.

## 4. Six operations and concrete outcomes

The small examples below are independent unless explicitly noted as a consecutive sequence.

### 4.1. `add`: add a property or insert an element

Starting from:

```json
{
  "title": "REST API Fundamentals",
  "tags": ["java", "http"]
}
```

Apply:

```json
[
  { "op": "add", "path": "/subtitle", "value": "Designing HTTP Contracts" },
  { "op": "add", "path": "/tags/1", "value": "rest" }
]
```

Result:

```json
{
  "title": "REST API Fundamentals",
  "subtitle": "Designing HTTP Contracts",
  "tags": ["java", "rest", "http"]
}
```

On an object, `add` creates the property if absent, but replaces the value if the property already exists. Thus `add /title` can change the current title; it does not guarantee "create only."

On an array, `add /tags/1` inserts before the element currently at index `1`, shifting trailing elements right. For an array of length `n`, valid insertion indices are `0..n`; `n` means append at the end. Writing `/tags/-` also appends at the end.

The parent object or array must exist. If the document is `{}`, `add /contact/email` fails because `contact` does not exist yet. You can add the whole parent object first:

```json
[
  {
    "op": "add",
    "path": "/contact",
    "value": { "email": "teacher@example.test" }
  }
]
```

If `contact` already exists, the example above replaces the entire `contact` value; it does not merge child properties. The client contract must distinguish creating an object from updating one field of an existing object.

### 4.2. `remove`: remove an existing location

Starting from:

```json
{
  "summary": null,
  "tags": ["java", "rest", "http"]
}
```

Apply:

```json
[
  { "op": "remove", "path": "/summary" },
  { "op": "remove", "path": "/tags/1" }
]
```

Result:

```json
{
  "tags": ["java", "http"]
}
```

`summary` has been removed from the object and no longer exists with value `null`. Element `http` shifts from index `2` to index `1`.

Removing a nonexistent property is an error. Do not silently turn `remove` into "remove if present" while still calling it standard JSON Patch semantics. Clients should rely on the snapshot they read or use a different contract suited to the update intent.

### 4.3. `replace`: replace an existing value

Starting from:

```json
{
  "fee": 1200000,
  "tags": ["java", "http"]
}
```

Apply:

```json
[
  { "op": "replace", "path": "/fee", "value": 950000 },
  { "op": "replace", "path": "/tags/0", "value": "spring" }
]
```

Result:

```json
{
  "fee": 950000,
  "tags": ["spring", "http"]
}
```

The target of `replace` must already exist. This operation does not create missing properties. On an array, it replaces the element at the index rather than inserting, so array length stays unchanged.

Replacing an entire object replaces the full value at that location:

```json
[
  {
    "op": "replace",
    "path": "/contact",
    "value": { "email": "support@example.test" }
  }
]
```

If the old `contact` also had `phone`, the `phone` field is not preserved automatically. To change only email, target `/contact/email` when that field already exists.

### 4.4. `move`: take source value, remove source, then add at target

Starting from:

```json
{
  "metadata": {
    "legacyCode": "REST-101"
  }
}
```

Apply:

```json
[
  {
    "op": "move",
    "from": "/metadata/legacyCode",
    "path": "/metadata/externalCode"
  }
]
```

Result:

```json
{
  "metadata": {
    "externalCode": "REST-101"
  }
}
```

`from` must exist. The target uses `add` rules, so it can create a new key or overwrite an existing object key. Do not use `value` to specify moved content; the value comes from the source.

The easiest pitfall is moving within the same array. Suppose we have:

```json
{
  "steps": ["A", "B", "C", "D"]
}
```

Apply:

```json
[
  { "op": "move", "from": "/steps/1", "path": "/steps/3" }
]
```

After taking `B` and removing the source, the intermediate array is `["A", "C", "D"]`. Inserting `B` at index `3` of the intermediate array yields `["A", "C", "D", "B"]`. Do not calculate the target index as if the source were still in the array.

You cannot move a node into one of its own descendants. Moving `/contact` to `/contact/backup` is an error. When checking this rule, compare pointer tokens; `/a` and `/ab` are two different keys.

### 4.5. `copy`: add a copy of source value at target

Starting from:

```json
{
  "contact": {
    "email": "teacher@example.test"
  }
}
```

Apply:

```json
[
  { "op": "copy", "from": "/contact", "path": "/supportContact" },
  {
    "op": "replace",
    "path": "/supportContact/email",
    "value": "support@example.test"
  }
]
```

Result:

```json
{
  "contact": {
    "email": "teacher@example.test"
  },
  "supportContact": {
    "email": "support@example.test"
  }
}
```

The source remains intact. Editing the copy does not mutate the source like two Java variables referencing the same mutable object. If implementing manually on a mutable JSON tree, avoid sharing nodes so later operations do not accidentally edit both places.

The source must exist and the target uses `add` rules. Therefore `copy` into an array inserts an element; `copy` to an existing object key replaces the value at that key. The source path must also pass read authorization.

### 4.6. `test`: check value at the moment the operation executes

Starting from:

```json
{
  "status": "DRAFT",
  "fee": 1200000
}
```

Apply:

```json
[
  { "op": "test", "path": "/status", "value": "DRAFT" },
  { "op": "replace", "path": "/fee", "value": 950000 }
]
```

`test` does not alter data. Only if it succeeds do later operations proceed. If status is `PUBLISHED`, the patch fails. A missing target also does not count as matching `null`.

Comparison compares JSON values, not serialized JSON strings:

| Two values compared | Outcome |
| --- | --- |
| `950000` and `"950000"` | Different types, not equal |
| `1` and `1.0` | Equal as numeric values |
| `null` and `null` | Equal |
| `false` and `0` | Different types, not equal |
| `["java", "rest"]` and `["rest", "java"]` | Not equal because array order differs |
| `{"a":1,"b":2}` and `{"b":2,"a":1}` | Equal despite different object key order |

For strings, do not automatically fold case or normalize Unicode to treat them as equal. For monetary amounts, the application still must specify currency units, valid ranges, and numeric representation; `test` does not replace domain financial rules.

## 5. Execution order determines meaning

Each operation receives the document produced by the preceding operation. The server must not group operations of the same kind and reorder them to optimize.

Initial example:

```json
{
  "tags": ["java", "rest", "spring", "http"]
}
```

The following patch removes `java`, then removes `spring`:

```json
[
  { "op": "remove", "path": "/tags/0" },
  { "op": "remove", "path": "/tags/1" }
]
```

After the first removal, the array is `["rest", "spring", "http"]`. The second removal acts on `spring` at index `1`. The final result is `["rest", "http"]`.

If the intent is to remove elements originally at indices `0` and `1`, they can be removed in descending order: index `1`, then index `0`. This holds only when operations are generated from the same snapshot with no intervening index-shifting operations.

`test` also observes state at its position in the sequence:

```json
[
  { "op": "replace", "path": "/fee", "value": 950000 },
  { "op": "test", "path": "/fee", "value": 950000 }
]
```

The snippet above verifies the newly replaced result, not what the initial fee was. To guard an assumption about the old fee, place the corresponding `test` before `replace`.

## 6. Complete example on the course resource

Use the initial resource from Section 3. The client performs six operations in a single interaction:

```http
PATCH /courses/rest-101 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json-patch+json
Accept: application/json
If-Match: "course-rest-101-r7"

[
  { "op": "test", "path": "/status", "value": "DRAFT" },
  { "op": "add", "path": "/tags/1", "value": "rest" },
  { "op": "remove", "path": "/summary" },
  { "op": "replace", "path": "/fee", "value": 950000 },
  { "op": "copy", "from": "/contact", "path": "/supportContact" },
  {
    "op": "move",
    "from": "/metadata/legacyCode",
    "path": "/metadata/externalCode"
  }
]
```

Assuming the caller is authorized, the version matches, and the data is valid, the post-update representation is:

```json
{
  "id": "rest-101",
  "title": "REST API Fundamentals",
  "fee": 950000,
  "status": "DRAFT",
  "tags": ["java", "rest", "http"],
  "contact": {
    "email": "teacher@example.test"
  },
  "metadata": {
    "externalCode": "REST-101",
    "a/b": "slash",
    "m~n": "tilde"
  },
  "supportContact": {
    "email": "teacher@example.test"
  }
}
```

The server may return `200 OK` with the new representation and new ETag. If the contract returns no body, it can use:

```http
HTTP/1.1 204 No Content
ETag: "course-rest-101-r8"
```

The `204` response contains no JSON body. The ETag in the example is server-issued; clients preserve quotation marks verbatim when resending it in `If-Match`.

## 7. Atomicity, concurrent updates, and retries

### 7.1. Never persist partial success

Suppose the document has `fee = 1200000`. The following patch fails on the second operation:

```json
[
  { "op": "replace", "path": "/fee", "value": 950000 },
  { "op": "remove", "path": "/missingField" }
]
```

Persisted data must still keep fee `1200000`. Returning an error while leaving fee at `950000` violates the atomicity of HTTP PATCH. The requirement to apply all changes or none is stated in [RFC 5789, Section 2](https://www.rfc-editor.org/rfc/rfc5789.html#section-2).

One implementation approach is to apply the patch to an in-memory copy of the JSON tree, validate the result, and only then write inside a transaction. If multiple related tables must change, the transaction must span all of those changes. Do not send emails or call external systems after each individual operation; for side effects outside the database, write outbox events in the same transaction for post-commit processing.

A JSON Patch library transforms JSON. It does not automatically provide database transactions for the application.

### 7.2. `test` and `If-Match` protect two kinds of conditions

`test /status = DRAFT` expresses a condition on one value inside the document. If someone else only edits `title`, this condition can still pass even though the resource version changed.

`If-Match` checks the representation's validator. When it does not match, the server normally returns `412 Precondition Failed` and performs no changes. `If-Match` uses strong comparison; a weak ETag like `W/"..."` does not match under this comparison. See [RFC 9110, Section 13.1.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1).

Typical flow:

1. Client GETs the resource and receives an ETag, e.g., `"course-rest-101-r7"`.
2. Client builds a patch from the read data and sends it with the matching `If-Match`.
3. Server verifies permissions, checks preconditions, and applies the patch against the exact snapshot.
4. Server saves with a lock or version condition to prevent another request from interleaving between read and write.
5. Server returns the result with a new ETag.

Checking the ETag in the controller and blindly overwriting the database afterward still has a race condition. A storage-layer mechanism is needed, such as version-based optimistic locking or `UPDATE ... WHERE revision = :expectedRevision`. When zero rows are updated due to a version conflict, the entire update must fail.

Do not infer from a transaction annotation alone that all concurrent requests are serialized. Understand the actual isolation level, locks, and version-checking mechanism.

### 7.3. PATCH is not inherently idempotent

Consider the same request sent twice:

| Operation | Risk when re-executed on modified state |
| --- | --- |
| `add /tags/- = "rest"` | Tag gets appended again |
| `add /tags/0 = "rest"` | Inserts element and shifts indices again |
| `remove /tags/0` | Second call may delete a different element |
| `move /steps/0` to `/steps/2` | Order continues changing |
| `replace /fee = 950000` | This assignment alone keeps the same value if target still exists |

Do not conclude an entire endpoint is idempotent just because the current patch happens to contain one `replace`. Consider the full operation sequence, concurrent updates, and business effects.

When a request using an old ETag succeeded once, resending it typically fails the version precondition. That prevents duplicate application against the newer version, but does not by itself tell the client whether the prior request committed. On timeout, the client should re-read and reconcile state. An idempotency key mechanism is meaningful only when the API genuinely defines how results are stored and replayed.

## 8. HTTP contract and actionable errors

### 8.1. Advertising formats and supported scope

The server can advertise:

```http
HTTP/1.1 204 No Content
Allow: GET, PATCH, OPTIONS
Accept-Patch: application/json-patch+json
```

`Allow` describes methods; `Accept-Patch` describes supported patch formats. The `Accept-Patch` mechanism is described in [RFC 5789, Section 3.1](https://www.rfc-editor.org/rfc/rfc5789.html#section-3.1).

The endpoint contract should also state clearly:

- Whether the resource must exist or creation is supported. This lesson's example only updates existing courses.
- Which paths and operations callers are permitted to use.
- Whether `If-Match` is required; limits on body size and operation count.
- Which properties may be absent, accept `null`, or must be retained.
- Whether `200` with resource or `204` without body is returned on success.

### 8.2. An error mapping table for the illustrative API

The table below is the design contract for the example; other libraries and APIs may choose different mappings for patch application errors:

| Scenario | Example API HTTP status |
| --- | --- |
| Malformed JSON, body not an array, missing required fields, invalid `op`, or invalid pointer syntax | `400 Bad Request` |
| Lacks valid authentication credentials | `401 Unauthorized` |
| Authenticated but forbidden to edit resource or path | `403 Forbidden` |
| Course resource not found for URI | `404 Not Found` |
| `test` mismatch, source absent, or required target missing | `409 Conflict` |
| `If-Match` evaluated and mismatched | `412 Precondition Failed` |
| Body exceeds published limit | `413 Content Too Large` |
| Patch format not supported by endpoint | `415 Unsupported Media Type` |
| Patch result violates schema or business rules, e.g., negative fee | `422 Unprocessable Content` |
| Endpoint requires precondition and request omitted `If-Match` | `428 Precondition Required` |

`428` indicates the server requires conditional requests, per [RFC 6585, Section 3](https://www.rfc-editor.org/rfc/rfc6585.html#section-3). Requiring `If-Match` is the choice of this lesson's endpoint.

A `test` failure in the body does not automatically equate to `412`. Code `412` is tied to preconditions in HTTP headers; condition failures inside the patch may be defined as `409` as done here. Choosing `409` vs. `422` for patch application errors must be documented consistently.

Example of an application-defined error body:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "JSON_PATCH_TEST_FAILED",
  "message": "Update precondition is no longer satisfied.",
  "operationIndex": 0,
  "path": "/status"
}
```

`operationIndex` in this contract is `0`-based. Return only information the caller is authorized to know; do not embed current values of sensitive fields. The error body above is the API's custom schema, not a required part of JSON Patch.

## 9. Implementation separation in Java/Spring

### 9.1. Controller accepting the right media type

This is a Spring MVC architectural illustration using Jackson 2. Types `CoursePatchService` and `PatchResult` belong to the application; the snippet is not a standalone runnable app. Projects using another Jackson generation need the corresponding adapter and JSON tree types.

```java
import com.fasterxml.jackson.databind.JsonNode;
import java.security.Principal;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/courses")
public class CoursePatchController {
    private final CoursePatchService service;

    public CoursePatchController(CoursePatchService service) {
        this.service = service;
    }

    @PatchMapping(
        path = "/{id}",
        consumes = "application/json-patch+json",
        produces = "application/json"
    )
    public ResponseEntity<JsonNode> patch(
            @PathVariable("id") String id,
            @RequestHeader(name = "If-Match", required = false) String ifMatch,
            @RequestBody JsonNode patchDocument,
            Principal principal) {

        PatchResult result = service.apply(
            id, ifMatch, patchDocument, principal.getName()
        );

        return ResponseEntity.ok()
            .header("ETag", result.etagHeaderValue())
            .body(result.representation());
    }
}
```

The example assumes Spring Security already enforces authentication before invoking the controller. The service turns a missing `If-Match` into `428` per contract; `required = false` keeps the framework's default missing-header error from overriding application policy. `etagHeaderValue()` returns the full header value, including quotation marks.

`@PatchMapping` selects HTTP PATCH; `consumes` selects the input media type. This annotation does not automatically apply the six operations to an entity. See [Spring documentation on PatchMapping](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/bind/annotation/PatchMapping.html).

### 9.2. Service managing snapshot, patch, and commit

The pseudocode below illustrates responsibilities, not built-in APIs of Spring or any specific library:

```text
apply(courseId, ifMatch, patchDocument, actor):
    verify actor has access to the course
    require and parse If-Match per HTTP syntax
    validate body is a valid patch document within bounds

    begin transaction
        load course and current revision
        verify If-Match against the corresponding representation
        build JSON projection for the PATCH contract
        create working copy

        for each operation in order:
            check permissions on involved pointers
            apply operation via JSON Patch processor
            if failed: stop and abort entire update

        validate schema and business rules of final result
        verify actual changes stay within permitted scope
        explicitly map modified fields into domain model
        save conditionally where revision still equals read revision
        if version conflict: abort transaction
        build representation and ETag for new revision
    commit transaction

    return result after commit succeeds
```

If an error occurs only at flush or commit time, the response must not be treated as successful before handling that error. Keep proper transaction boundaries between service and controller.

The JSON projection must be stable and documented in the contract. Do not serialize an entire JPA entity with lazy relationships, internal fields, or sensitive data and let clients patch arbitrarily. If the representation used for PATCH differs from GET's representation, the API must explain where clients obtain the corresponding structure and validator.

### 9.3. Integrating a JSON Patch processor

Use an RFC 6902 implementation library instead of writing the entire engine yourself. The application adapter should clarify:

- Whether the engine returns a new JSON tree or mutates the input tree in place.
- How structural errors, missing pointers, and `test` failures are distinguished.
- Whether numeric comparison in `test` follows JSON Patch semantics or depends on Java JSON tree number types.
- How object/array `copy`, pointer escaping, and same-array `move` are handled.
- Resource limits and compatibility with the project's Java/Jackson versions.

Do not bind the patch straight into an entity as a substitute for a JSON Patch processor. Nor does `@Valid` on the operation list verify that the final resulting resource remains valid.

## 10. Authorizing by actual effect

Permission to update a course does not mean permission to change every field in JSON. An instructor may edit `title`, `fee`, `tags`, `summary`, `contact`, and some metadata, but not `id`, owner, or reconciled revenue.

| Operation | Permissions to check |
| --- | --- |
| `add`, `replace`, `remove` | Write/delete effect at target and any replaced subfields |
| `copy` | Read permission on source and write permission on target |
| `move` | Read/delete permission on source and write permission on target |
| `test` | Permission to observe value at target, preventing data probing via true/false outcomes |

Cases requiring explicit handling:

1. **Replacing parent object:** blocking `/metadata/protectedFlag` while allowing replacement of all `/metadata` creates a bypass. Affected child fields must be checked.
2. **Replacing root:** `add` or `replace` at `path: ""` can replace the entire document. An endpoint may forbid this via authorization policy; an empty pointer remains syntactically valid.
3. **Reading sensitive source:** `copy /internalSecret` to `/publicNote` can leak data if only the target is checked.
4. **Raw string prefix check:** `startsWith("/contact")` can confuse `/contactSecret` with a child of `/contact`. Parse pointers into tokens.
5. **Shifting indices:** a sequence of array operations changes which item sits at a given index. If permissions attach to individual items, check against the working state at operation execution time.

Beyond request body size, cap operation count, JSON tree depth, and output size. Multiple `copy` operations can amplify data far beyond the input body size. Concrete limits must match needs and be published to clients.

With `remove`, absent data after patching must map to a meaningful persistence change. A DTO treating "field missing" and "field equals null" as the same state can lose the client's intent. The contract must specify which fields can be removed versus set to `null`; mappers must preserve that required distinction.

## 11. Scenarios to test when implementing the endpoint

These scenarios are for API builders; actual results must be verified against the engine and storage layer your project selects.

| Group | Data or operation | What to prove |
| --- | --- | --- |
| Object | `add` to new key and existing key | Creates or replaces value per contract |
| Array | `add` at `0`, `n`, `-`, `n+1` | Inserts correctly; out of bounds rejected |
| Existence condition | `replace` or `remove` missing field | Does not silently create or ignore |
| Null | `test` field equals `null`; `test` absent field | Two cases are distinguished |
| Escaping | Keys `a/b`, `m~n`, `x~1y` | Targets exact actual field |
| Move | Move within same array; move parent into child | Indices accurate; invalid move blocked |
| Copy | Copy object then edit copy | Source is not mutated along with copy |
| Test | Number vs. string, object with reordered keys, reordered array | Compares by JSON value and type |
| Order | Two consecutive removals on same array | Each operation sees the prior result |
| Atomicity | First operation succeeds, second fails | Database retains original state |
| Concurrency | Two requests read same revision then PATCH together | No lost update overwrite; conflict reported clearly |
| Authorization | Forbidden path, parent object replacement, forbidden copy source | Cannot bypass permissions via patch structure |
| HTTP | Wrong media type, missing `If-Match`, stale ETag, `204` success | Status and body match contract |

Atomicity tests must re-read persisted data, not merely assert HTTP status. Concurrency tests must set up both requests observing the same version; running two requests sequentially does not prove race-condition prevention.

In OpenAPI, document the request body as `application/json-patch+json` with an array-of-operations schema containing branches requiring `value` or `from`. Include examples, the `If-Match` header, operation limits, editable paths, and error schemas. Do not use the full resource schema as the request schema for JSON Patch.

## 12. Choosing JSON Patch and avoiding misconceptions

JSON Patch fits when clients need to express operations on specific locations: inserting/removing array items, moving data, copying values, and placing `test` guards within a sequence of changes. For simple forms, an update DTO with a clear contract can be easier to use. For actions like publishing a course, the application may need a contract expressing publication alongside its business conditions.

A small patch can still cause sweeping changes: one operation replacing root replaces everything; one `remove` operation can wipe an entire collection. Always evaluate impact, permissions, and final outcome.

Misconceptions to correct:

- `add` does not always mean create-only: on an existing object key, it replaces the value.
- `replace` is not upsert: the target location must already exist.
- `remove` is not setting `null`: it deletes the location.
- `move` in an array resolves the target after the source has been removed.
- `copy` does not create a live link between source and target.
- `test` does not lock the database and does not by itself protect the entire resource version.
- Accepting JSON with `@RequestBody` does not mean Spring handles JSON Patch.
- HTTP PATCH requires atomic persistence, disallowing partial success.

When designing an endpoint, move from update intent to pointers and operations, then to permissions, version preconditions, output validation, and atomic commit. This chain of responsibilities turns JSON Patch into a reliably usable REST contract.
