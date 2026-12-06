# JSON Merge Patch: null semantics and array replacement

> **Chapter:** HTTP Methods  
> **Module:** `INTEGRATION_API_REST` — designing REST APIs around resources, URIs, HTTP methods, and status codes; building clear data contracts, API testing, pagination, caching, idempotency, OpenAPI, authentication, authorization, and error handling with Java/Spring or equivalent technologies.

When a client only wants to change a few attributes of a resource, sending a full new representation with `PUT` can cause unintended updates, especially if data changed since the last read. `PATCH` lets you send a document describing changes. A popular format is **JSON Merge Patch**, specified in **RFC 7396** and using the media type **`application/merge-patch+json`**.

The two most important rules of JSON Merge Patch are:

- **`null` on a property of a patch object means delete the corresponding property from the target object.** It does not mean "assign the JSON value null."
- **An array in a patch replaces the entire existing array value at that position.** JSON Merge Patch has no syntax to insert, delete, or edit an individual element by index.

This is a lesson about **update contract semantics**. Misunderstanding these two rules can cause clients to delete fields unintentionally, lose array items, or leave actual data diverging from what the UI shows.

## 1. Learning objectives

After studying this lesson, you can:

1. Distinguish `PATCH`, `PUT`, JSON Merge Patch, and JSON Patch by purpose and media type.
2. Accurately predict the outcome of JSON Merge Patch for absent fields, `null`, primitive values, nested objects, and arrays.
3. Explain why JSON Merge Patch is unsuitable when you need to **assign JSON null** to a property or update individual elements of an array.
4. Design a `PATCH` endpoint with authentication, field-level authorization, version precondition checks, validation, and clear error messages.
5. Implement the basic Merge Patch algorithm in Java/Jackson and identify the limits of mapping JSON to DTOs/entities.
6. Build test cases for nested objects, deletion, array replacement, lost updates, ETags, and HTTP status codes.
7. Choose an appropriate update format when requirements grow beyond Merge Patch.

## 2. Placing JSON Merge Patch in proper REST and HTTP context

`PATCH` is the **HTTP method** used to request applying a set of changes to a resource. **JSON Merge Patch** is **one request body format** for expressing those changes. `PATCH` is not synonymous with JSON Merge Patch: the `PATCH` method can also carry JSON Patch or another format if the API supports and clearly documents it.

Example:

```http
PATCH /products/p-42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
Accept: application/json
If-Match: "v7"

{
  "name": "750 ml Insulated Bottle",
  "description": null,
  "tags": ["outdoor", "new"]
}
```

The meaning of this body depends on **the format declared in `Content-Type`**. Under JSON Merge Patch:

- `name` receives the new string.
- `description` is **removed from the JSON object**, if currently present.
- `tags` is replaced with **the exact two-element array** sent.
- Other properties absent from the patch remain intact, unless the server has business rules that modify them.

`If-Match` protects against overwriting data that changed while the client was working; a later section analyzes this in detail.

### Brief comparison

| Mechanism | Method / media type | How it expresses intent | Notable points |
| --- | --- | --- | --- |
| **PUT** | `PUT`, usually `application/json` | Sends the requested representation replacing the resource's state at the URI per API contract. | Typically used when the client sends the complete replaceable state; the server may still manage non-client-writable metadata. |
| **JSON Merge Patch** | `PATCH`, `application/merge-patch+json` | Sends a JSON structure resembling the resource, fields to change, and `null` to delete. | Concise for objects; cannot express assigning `null` to a property or editing individual array items. |
| **JSON Patch** | `PATCH`, `application/json-patch+json` | Sends an operation list such as `add`, `remove`, `replace`, `test` with JSON Pointers. | Can target array elements, but requires careful handling of operation order and indices. |
| **Business endpoint** | E.g., `POST /orders/{id}/cancel` | Sends a domain-meaningful command instead of a generic JSON structure. | Fits actions with invariants, side effects, or complex workflows. |

Which format is "better" depends on the resource and contract. Do not use JSON Merge Patch just for short payloads if data requires editing individual elements or distinguishing "delete field" from "set field to null."

## 3. Core algorithm of RFC 7396

You can think of JSON Merge Patch as a function **`MergePatch(target, patch)`** taking a target JSON value and a patch document, returning a new JSON value.

Pseudocode closely matching the algorithm in RFC 7396:

```text
MergePatch(Target, Patch):
    if Patch is an Object:
        if Target is not an Object:
            Target = {}

        for each Name / Value pair in Patch:
            if Value is null:
                if Name exists in Target:
                    remove the Name / Value pair from Target
            else:
                Target[Name] = MergePatch(Target[Name], Value)

        return Target

    else:
        return Patch
```

Three branches to remember:

1. **Patch is an object:** iterate each property name; `null` deletes, while any other value recurses onto the corresponding property.
2. **Patch is not an object** — such as a number, string, boolean, array, or JSON `null` at the **root** — replaces the **entire target** with that patch value.
3. **Patch is an object while target is not an object:** target at that position is first treated as an empty object `{}`, and then the patch properties are processed.

This is a **JSON-structure** transformation; it does not yet include authentication, business constraints, database storage, or HTTP transactions. An API may reject a syntactically valid Merge Patch result if it produces an invalid resource.

### A minimal example

**Target before update:**

```json
{
  "name": "Headphones",
  "description": "Wireless",
  "stock": 12
}
```

**Patch:**

```json
{
  "name": "Bluetooth Headphones",
  "description": null
}
```

**Merge Patch result:**

```json
{
  "name": "Bluetooth Headphones",
  "stock": 12
}
```

`description` **no longer appears**. `stock` is preserved because it was absent from the patch.

## 4. Three states to distinguish: absent, null, and concrete values

In JSON, a property that **does not exist** differs from a property **whose value is `null`**. When JSON becomes a Merge Patch document, their meanings matter especially.

Suppose target is:

```json
{
  "nickname": "Mai",
  "bio": "Loves Java",
  "active": true
}
```

| Patch content | Interpretation | Resulting outcome |
| --- | --- | --- |
| `{}` | Requests no field changes. | Everything preserved. |
| `{"bio": "Learning REST"}` | Sets `bio` to the new string. | `bio` = `"Learning REST"`. |
| `{"bio": ""}` | Sets `bio` to empty string. | `bio` exists with value `""`. |
| `{"bio": null}` | Deletes `bio` property. | `bio` is no longer in the resulting object. |
| `{"active": false}` | Sets `active` to boolean false. | `active` = `false`, not treated as missing. |
| `{"nickname": null}` | Deletes `nickname`. | Object no longer has `nickname`. |
| `{"unknown": null}` | Requests deleting a nonexistent name. | Algorithmically, produces no change on target. |

**Never use logic like "a field with false/0/empty string counts as not sent."** Those are valid JSON values, distinct from `null` and distinct from absent.

### Why can't Merge Patch "assign null" to a property?

Suppose the resource permits:

```json
{
  "middleName": null
}
```

The client sends:

```json
{
  "middleName": null
}
```

Under Merge Patch, the result is **`{}`**, because the patch requests **deleting** `middleName`. Likewise, if target had `"middleName": "An"`, the patch above also deletes that property. There is no way in JSON Merge Patch to express "keep property `middleName` and set its JSON value to `null`" at the field level.

If an API **strictly distinguishes** an absent property from a property whose value is `null`, consider **JSON Patch**:

```http
PATCH /profiles/u-17 HTTP/1.1
Content-Type: application/json-patch+json

[
  {
    "op": "replace",
    "path": "/middleName",
    "value": null
  }
]
```

`replace` requires the target path to exist under JSON Patch rules; if not yet present, consider `add`. `remove` in JSON Patch expresses deleting the field:

```json
[
  { "op": "remove", "path": "/middleName" }
]
```

**Data-modeling note:** if the system defines "delete property" and "store database NULL" as the same business meaning, that is a server-side mapping choice. Do not cite database equivalence to claim the two JSON states "absent" and "null" are the same.

## 5. Array replacement: whole array, never element-by-element

JSON Merge Patch recurses into **objects**, but **does not recurse into arrays**. When a patch property's value is an array, the new array **replaces the entire value** at the target.

Target:

```json
{
  "tags": ["java", "spring", "rest"],
  "images": [
    { "id": 1, "url": "/one.png" },
    { "id": 2, "url": "/two.png" }
  ]
}
```

Patch:

```json
{
  "tags": ["java", "api"],
  "images": [
    { "id": 2, "url": "/two-new.png" }
  ]
}
```

Result:

```json
{
  "tags": ["java", "api"],
  "images": [
    { "id": 2, "url": "/two-new.png" }
  ]
}
```

`"spring"` and `"rest"` in `tags` disappear. Image item `id = 1` also disappears. **There is no lookup of image objects by `id`, no index-based merge, and no automatic append.**

### Four distinct meanings for an array field

Given target `{"roles": ["reader", "editor"]}`:

| Patch | Result | Meaning |
| --- | --- | --- |
| `{}` | `{"roles": ["reader", "editor"]}` | Leave `roles` unchanged. |
| `{"roles": ["admin"]}` | `{"roles": ["admin"]}` | Replace entire list with one element. |
| `{"roles": []}` | `{"roles": []}` | Keep field but set to an empty array. |
| `{"roles": null}` | `{}` | Remove the `roles` property completely. |

"Deleting the `roles` field" and "setting `roles` to an empty array" can carry different business semantics. For instance, omitting `roles` may fail validation, whereas `roles: []` means the account holds no roles.

### Is JSON null inside an array deleted?

No. Because an array is a value replaced as a whole, elements inside the array **are not processed under the object property-deletion rule**.

```text
Target: {"points": [1, 2, 3]}
Patch:  {"points": [null, 5]}
Result: {"points": [null, 5]}
```

`null` at the first position is an **element of the new array**. The "`null` means delete" rule applies only to name–value pairs inside **objects being merged**.

### Why does array replacement easily cause lost updates?

Two users read the same resource:

1. Clients A and B both see `tags = ["java", "rest"]`.
2. B adds `"spring"` and updates the list to `["java", "rest", "spring"]`.
3. A wants to remove `"rest"`, sending patch `{"tags": ["java"]}` based on stale data.
4. Without version control, A's request replaces the entire array and accidentally **deletes `"spring"` that B just added**.

This is a **lost update** bug. Therefore, replace-style array updates should pair with **ETag and `If-Match`** or an equivalent storage-layer compare-and-swap mechanism.

When business logic frequently adds/removes single independent items, consider membership endpoints like `PUT /projects/{id}/members/{userId}`, `DELETE /projects/{id}/members/{userId}`, or JSON Patch with suitable preconditions instead of always resending the whole old array.

## 6. Recursive merging with nested objects

Arrays are replaced wholesale, whereas nested objects are **merged field by field**.

Target:

```json
{
  "profile": {
    "displayName": "An",
    "contact": {
      "email": "an@example.test",
      "phone": "0900000000"
    },
    "settings": {
      "theme": "light",
      "notifications": true
    }
  }
}
```

Patch:

```json
{
  "profile": {
    "contact": {
      "phone": null
    },
    "settings": {
      "theme": "dark"
    }
  }
}
```

Result:

```json
{
  "profile": {
    "displayName": "An",
    "contact": {
      "email": "an@example.test"
    },
    "settings": {
      "theme": "dark",
      "notifications": true
    }
  }
}
```

`displayName`, `email`, and `notifications` remain unchanged. `phone` is deleted; `theme` gets the new value.

### Deleting a whole object vs. deleting a field inside it

| Target | Patch | Result |
| --- | --- | --- |
| `{"contact":{"email":"a","phone":"b"}}` | `{"contact":{"phone":null}}` | `{"contact":{"email":"a"}}` |
| `{"contact":{"email":"a","phone":"b"}}` | `{"contact":null}` | `{}` |
| `{"contact":{"email":"a"}}` | `{"contact":{}}` | Preserves `contact.email` |
| `{"contact":"old"}` | `{"contact":{"email":"a"}}` | `{"contact":{"email":"a"}}` |
| `{"contact":null}` | `{"contact":{"phone":null}}` | `{"contact":{}}` |

The last row often surprises people: `contact` in target is not an object. The algorithm creates an empty object to merge into, and then `"phone": null` finds no matching key to delete. The result is **`"contact": {}`**, not `"contact": null` and not omitting `contact`.

### When a value changes type

JSON Merge Patch does not force a field to keep its previous type:

```text
Target: {"limits": {"daily": 100, "monthly": 1000}}
Patch:  {"limits": 50}
Result: {"limits": 50}
```

Here the `limits` object is replaced by a number. This is a valid **algorithmic** outcome, yet very likely **invalid under the resource schema**. The server must validate types, values, and business constraints after merging and before persisting.

## 7. Patching at the document root: not only objects

In practice, many APIs accept only root objects for resources like products, user profiles, or orders. However, **the RFC 7396 algorithm applies to any valid JSON value**.

| Target | Root patch | Algorithmic result |
| --- | --- | --- |
| `{"a":1}` | `{"b":2}` | `{"a":1,"b":2}` |
| `{"a":1}` | `[]` | `[]` |
| `{"a":1}` | `null` | `null` |
| `{"a":1}` | `"deleted"` | `"deleted"` |
| `["red","blue"]` | `{"a":1}` | `{"a":1}` |
| `{"a":1}` | `{}` | `{"a":1}` |

**Distinguish two null cases:**

- Patch `{"a": null}`: deletes **property `a`** of the root object.
- Patch `null` alone: **replaces the entire JSON document** with the JSON value `null`.

A REST API requiring the root resource to be an object may return an error for bodies `null`, `[]`, or `"text"`. That is an **API contract constraint**, not a reason to alter the Merge Patch algorithm to silently treat a root `null` patch as "delete the whole resource." Deleting a resource is usually designed with the `DELETE` method per API contract.

## 8. End-to-end example: updating a product

Suppose `GET /products/p-42` returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-42-v7"

{
  "id": "p-42",
  "name": "Insulated Bottle",
  "description": "Stainless steel bottle",
  "price": 350000,
  "tags": ["outdoor", "sale"],
  "attributes": {
    "color": "blue",
    "capacityMl": 750
  },
  "status": "ACTIVE"
}
```

The client wants to rename it, delete the description, replace the tags, and change only the color:

```http
PATCH /products/p-42 HTTP/1.1
Content-Type: application/merge-patch+json
Accept: application/json
If-Match: "product-42-v7"

{
  "name": "750 ml Insulated Bottle",
  "description": null,
  "tags": ["outdoor", "new"],
  "attributes": {
    "color": "black"
  }
}
```

**Expected JSON result under the merge operation**:

```json
{
  "id": "p-42",
  "name": "750 ml Insulated Bottle",
  "price": 350000,
  "tags": ["outdoor", "new"],
  "attributes": {
    "color": "black",
    "capacityMl": 750
  },
  "status": "ACTIVE"
}
```

Key takeaways from this example:

- `description` disappears completely rather than remaining present with JSON `null`.
- `tags` replaces the whole array. The `"sale"` tag is not automatically retained.
- `attributes` is an object, so `capacityMl` stays `750`.
- `id`, `price`, and `status` stay unchanged because the patch did not mention them.
- If `description` were a required resource property, the server must **reject** this result instead of saving a resource violating an invariant.
- The server must verify the caller has permission to edit `name`, `description`, `tags`, and `attributes.color`; Merge Patch **does not provide authorization automatically**.

On success, the API can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-42-v8"

{
  "id": "p-42",
  "name": "750 ml Insulated Bottle",
  "price": 350000,
  "tags": ["outdoor", "new"],
  "attributes": {
    "color": "black",
    "capacityMl": 750
  },
  "status": "ACTIVE"
}
```

Or return `204 No Content` if the contract returns no body; when using `204`, a new ETag may be included if appropriate and no response body may be sent.

## 9. Concurrency: ETag, If-Match, and atomic updates

JSON Merge Patch **does not automatically solve** race conditions. If two clients read the same version, both can build valid patches yet the later change overwrites the earlier one. Arrays are the clearest example.

### Optimistic concurrency flow

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as REST API
    participant D as Database
    A->>S: GET /products/p-42
    S-->>A: 200 + ETag "v7" + tags [a,b]
    B->>S: GET /products/p-42
    S-->>B: 200 + ETag "v7" + tags [a,b]
    B->>S: PATCH tags [a,b,c], If-Match "v7"
    S->>D: Conditional update v7
    D-->>S: Success, version v8
    S-->>B: 200 + ETag "v8"
    A->>S: PATCH tags [a], If-Match "v7"
    S->>D: Check version v7
    D-->>S: Mismatch, currently v8
    S-->>A: 412 Precondition Failed
    A->>S: Re-GET and decide how to merge
```

`If-Match` checks a **precondition** before updating. Strong ETags are used with strong comparison for `If-Match`; do not confuse them with authentication tokens or resource ownership. When the version has changed, return `412 Precondition Failed` instead of silently overwriting.

If an API **requires** sending a precondition, missing `If-Match` can return `428 Precondition Required` per server policy. Version checking must be implemented **atomically alongside data writing** (e.g., version-column compare-and-swap or a transaction with appropriate locking). A "read ETag → check → unlocked write" pattern still has a race between checking and saving.

### Is PATCH idempotent?

The `PATCH` method **is not guaranteed by HTTP to be idempotent in all cases**. However, **pure JSON Merge Patch operations** are often idempotent on the same resource representation: applying the same patch once or multiple times yields the same final JSON structure, because fields are replaced or deleted.

Yet real endpoints may update `updatedAt`, create audit events, or trigger side effects on every call; thus you cannot deduce from the merge operation alone that every HTTP response and side effect are identical. With `If-Match`, **resending the same request after the first succeeds** may return `412` because the ETag changed. Clients should re-read the resource to determine state rather than assuming `412` proves the prior operation failed.

### PATCH transactions

Under HTTP PATCH semantics, the server must apply **the entire set of changes atomically**, never allowing clients to observe a partially updated state. For resources spanning multiple tables or calling external services, design appropriate transactions, outboxes, idempotency, or workflows; an in-memory JSON merge succeeding does not mean the whole system updated atomically.

## 10. Implementing the JSON Merge Patch algorithm with Java/Jackson

The example below illustrates **only the JSON transformation**; it is intentionally separated from database persistence and REST logic so RFC 7396 rules can be tested cleanly.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.util.Iterator;
import java.util.Map;

public final class MergePatchUtil {
    private MergePatchUtil() {}

    public static JsonNode apply(JsonNode target, JsonNode patch) {
        if (patch == null) {
            throw new IllegalArgumentException("Patch must be a JSON node");
        }

        // For JSON null at the root, patch must be NullNode, not Java null.
        if (!patch.isObject()) {
            // Array, string, number, boolean, or JSON null:
            // replaces the entire target at the current location.
            return patch.deepCopy();
        }

        ObjectNode result = (target != null && target.isObject())
                ? ((ObjectNode) target).deepCopy()
                : JsonNodeFactory.instance.objectNode();

        Iterator<Map.Entry<String, JsonNode>> fields = patch.fields();
        while (fields.hasNext()) {
            Map.Entry<String, JsonNode> field = fields.next();
            String name = field.getKey();
            JsonNode value = field.getValue();

            if (value.isNull()) {
                result.remove(name);
            } else {
                JsonNode merged = apply(result.get(name), value);
                result.set(name, merged);
            }
        }
        return result;
    }
}
```

Example invocation:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

JsonNode before = mapper.readTree(
    "{\"tags\":[\"java\",\"spring\"],\"profile\":{\"city\":\"Hue\",\"age\":20}}"
);

JsonNode patch = mapper.readTree(
    "{\"tags\":[\"api\"],\"profile\":{\"city\":null}}"
);

JsonNode after = MergePatchUtil.apply(before, patch);
// {"tags":["api"],"profile":{"age":20}}
```

**Points to check when using:**

- `JsonNode` distinguishes **absent properties**, `NullNode`, and valid values like `false`/`0`/`[]`.
- `deepCopy()` avoids unexpectedly mutating the original `target` in the example. Immutable value nodes can be reused per Jackson's mechanics.
- When target is not an object and patch is an object, the algorithm creates `{}` before merging.
- This is a **pure transformation function**, lacking body size/depth limits, recursion protection, schema validation, authorization, or transactions.
- Merging into a Java DTO usually makes **absent fields and null fields indistinguishable**, because both can become `null` in the object. Therefore, **never simulate Merge Patch by "deserializing the request into a DTO and copying non-null fields"**: that approach breaks both deletion and values like false, 0, and empty arrays.

In real applications, use a tested RFC 7396 library rather than writing your own. Regardless of library, the server must still enforce schema validation, field edit permissions, and post-merge invariants.

## 11. Designing a PATCH endpoint with Spring

A Spring endpoint must declare media types and update boundaries clearly. Below is an **illustrative controller skeleton**; service methods express business responsibilities rather than built-in Spring library APIs.

```java
@RestController
@RequestMapping("/products")
class ProductPatchController {
    private final ProductService productService;

    ProductPatchController(ProductService productService) {
        this.productService = productService;
    }

    @PatchMapping(
        path = "/{id}",
        consumes = "application/merge-patch+json",
        produces = "application/json"
    )
    ResponseEntity<JsonNode> patchProduct(
            @PathVariable String id,
            @RequestHeader(value = "If-Match", required = false)
            String ifMatch,
            @RequestBody JsonNode patch) {

        if (ifMatch == null || ifMatch.isBlank()) {
            return ResponseEntity.status(428).build();
        }

        if (!patch.isObject()) {
            return ResponseEntity.unprocessableEntity().build();
        }

        // Service operation must run inside an appropriate transaction:
        // read + version compare + permission check + merge + validate + save.
        PatchResult updated =
                productService.patchWithVersionCheck(id, ifMatch, patch);

        return ResponseEntity.ok()
                .eTag(updated.etag())
                .body(updated.representation());
    }
}
```

In the snippet above, `ProductService` and `PatchResult` are **application-defined types**; the snippet focuses on illustrating the controller contract, not a complete standalone application.

Recommended service flow:

```text
PATCH /products/{id}
  1. Authenticate caller and verify tenant-scoped resource access.
  2. Enforce Content-Length and JSON depth limits; parse matching media type.
  3. Verify If-Match and version under transaction/CAS.
  4. Verify permitted paths/fields for update
     (id, ownerId, createdAt, permissions... may be read-only).
  5. Retrieve current representation; apply MergePatch.
  6. Validate schema + field constraints + business invariants.
  7. Persist atomically and increment version; handle side effects via outbox if needed.
  8. Return 200 + resource + new ETag, or 204 per contract.
```

Step ordering may vary slightly with storage design, but **never skip re-checking the version at commit**. If a patch deletes a required field, never accept it silently and wait for an error on a subsequent GET.

### Common HTTP response table

| Scenario | Suitable status code | Notes |
| --- | --- | --- |
| Merged and saved successfully, returning new representation. | **200 OK** | May include new ETag. |
| Merged and saved successfully, no body returned. | **204 No Content** | No response body. |
| Malformed JSON, unreadable request. | **400 Bad Request** | Provide input error without leaking sensitive info. |
| Unsupported media type. | **415 Unsupported Media Type** | E.g., API supports only Merge Patch while client sent JSON Patch. |
| Resource does not exist or existence must not be disclosed. | **404 Not Found** | Matches API security strategy. |
| Lacks permission to update resource or field. | **403 Forbidden** | When API indicates caller is authenticated but unauthorized. |
| Resource state conflicts with a valid operation. | **409 Conflict** | E.g., cannot change a finalized order back to unpaid. |
| `If-Match` does not match current ETag. | **412 Precondition Failed** | Prevents lost updates. |
| Server requires `If-Match` and client omitted it. | **428 Precondition Required** | Enforced by endpoint policy. |
| Valid JSON violating schema or semantic constraints. | **422 Unprocessable Content** | E.g., deleting required field or invalid value type; policy must be consistent. |

An API may also use `400` for many validation errors per its published contract; what matters is **consistency and distinguishing parse errors, version preconditions, and business conflicts**.

### Returning errors per contract

`application/problem+json` format can be used for errors:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-merge-patch",
  "title": "Patch invalid under product rules",
  "status": 422,
  "detail": "Cannot delete required property 'name'.",
  "instance": "/products/p-42"
}
```

`type` here is an example URI, not a normative reference. Avoid exposing full sensitive request contents, stack traces, keys, or other tenants' data in responses or logs.

## 12. OpenAPI: explicitly state that null means deletion

OpenAPI should specify the exact media type and **document that `null` means deletion**; marking it merely "nullable" without explanation can lead clients to think `null` is a value to persist.

Minimal **OpenAPI 3.1** example:

```yaml
openapi: 3.1.0
info:
  title: Product API
  version: 1.0.0
paths:
  /products/{id}:
    patch:
      summary: Partially update a product with JSON Merge Patch
      description: >
        Absent fields remain unchanged. null removes the property from the JSON object.
        Arrays are replaced as a whole. Some fields are read-only.
      parameters:
        - in: path
          name: id
          required: true
          schema:
            type: string
        - in: header
          name: If-Match
          required: true
          description: Strong ETag of the most recently read version.
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              additionalProperties: false
              properties:
                name:
                  type: string
                description:
                  type: [string, "null"]
                  description: null means delete description.
                tags:
                  type: [array, "null"]
                  items:
                    type: string
                  description: >
                    array replaces all of tags;
                    null removes the tags property if business rules allow.
      responses:
        "200":
          description: Updated successfully; returns resource and new ETag.
        "412":
          description: If-Match does not match version.
        "415":
          description: Media type not supported.
        "422":
          description: Patch violates schema or business constraints.
        "428":
          description: Required If-Match precondition missing.
```

**Note:** the example defines `name` as `string`, meaning the server forbids deleting that required field; `description` and `tags` can use `null` to delete **if** business rules allow. OpenAPI 3.1 uses `type: [string, "null"]` per JSON Schema; expressing nullability in OpenAPI 3.0 differs.

The patch schema **differs** from the returned resource schema. A resource requires `name`, whereas the patch cannot require every client to always send `name` because its purpose is partial updates. Separately document which fields are editable, deletion conditions, valid values, and error responses. For sensitive data or role-based permissions, schemas never replace server-side authorization checks.

## 13. Security and business consistency

JSON matching the resource's shape can lead developers to accidentally let clients modify **disallowed fields**. Merge Patch knows nothing about users or business rules.

### Multi-level permission checks

- **Resource:** is the caller allowed to edit product `p-42` in their tenant?
- **Field:** are they allowed to edit `price`, `roles`, `ownerId`, `status`, or only `name`/`description`?
- **Nested field:** if allowed to edit `profile`, may they delete `profile.security` via `{"profile":{"security":null}}`?
- **Type/shape:** may they replace a `settings` object with a string or delete `tags`?
- **Lifecycle:** may they edit completed order data, or transition into an unrecoverable state?

**Do not merely filter fields after merging** if side effects or writes already happened earlier. Check intent, schema, and update permissions before committing, and verify the final representation violates no invariants.

### Other risks

| Risk | Mitigation |
| --- | --- |
| **Mass assignment** via nested objects | Allowlist patchable fields, block read-only fields, inspect nested JSON Pointers/paths. |
| **Oversized or overly deep payloads** | Cap body size, nesting depth, and parser cost; set suitable timeouts/quotas. |
| **Lost updates** when multiple clients edit arrays | Use ETag/If-Match and storage-layer compare-and-swap. |
| **Deleting required data via `null`** | Schema + validation + post-merge business checks. |
| **Data exposure via errors/logs** | Never log patches containing PII/tokens; redact sensitive info and restrict log access. |
| **Confusing empty array with deleting field** | Document the difference between `[]` and `null` in contracts and tests. |
| **Non-atomic writes to dependent systems** | Transactions/outbox, idempotency, retry handling, and reconciliation. |

Roles/permissions are especially sensitive: never let a general profile endpoint modify user roles just because `roles` appears in the JSON response.

## 14. Required test cases for Merge Patch

Below is a test matrix for **pure JSON structure**. Do not confuse algorithmic results with the server necessarily accepting the final resource.

| # | Target | Patch | JSON result per RFC 7396 |
| --- | --- | --- | --- |
| 1 | `{"a":1,"b":2}` | `{"a":3}` | `{"a":3,"b":2}` |
| 2 | `{"a":1,"b":2}` | `{"a":null}` | `{"b":2}` |
| 3 | `{"a":null}` | `{"a":null}` | `{}` |
| 4 | `{}` | `{"a":null}` | `{}` |
| 5 | `{"tags":["a","b"]}` | `{"tags":["c"]}` | `{"tags":["c"]}` |
| 6 | `{"tags":["a"]}` | `{"tags":[]}` | `{"tags":[]}` |
| 7 | `{"tags":["a"]}` | `{"tags":null}` | `{}` |
| 8 | `{"tags":[1,2]}` | `{"tags":[null]}` | `{"tags":[null]}` |
| 9 | `{"addr":{"city":"Hue","zip":"01"}}` | `{"addr":{"city":"Ha Noi"}}` | `{"addr":{"city":"Ha Noi","zip":"01"}}` |
| 10 | `{"a":3}` | `{"a":{"x":1}}` | `{"a":{"x":1}}` |
| 11 | `{"a":{"b":1}}` | `{"a":4}` | `{"a":4}` |
| 12 | `{"meta":null}` | `{"meta":{"flag":null}}` | `{"meta":{}}` |
| 13 | `{"a":1}` | `[]` | `[]` |
| 14 | `{"a":1}` | `null` | `null` |
| 15 | `["a","b"]` | `{"x":1}` | `{"x":1}` |
| 16 | `{"x":true,"y":0}` | `{"x":false,"y":0}` | `{"x":false,"y":0}` |

A unit test suite for `MergePatchUtil.apply` should verify all cases above and confirm that **the input target is not mutated**. Property-based testing can also verify properties:

- Applying an empty object patch `{}` to an object target leaves target unchanged.
- Reapplying the same pure patch to its output produces an equivalent JSON representation.
- An array in a patch always replaces the entire existing value.
- Fields absent from a patch remain unchanged, unless a parent patch replaces the whole value with a non-object type.
- Algorithm output is independent of object field ordering under JSON semantics.

### HTTP integration and business testing

Pure JSON cases alone are not enough. Add these cases:

| Test | Expected outcome |
| --- | --- |
| Valid PATCH with `application/merge-patch+json`, valid ETag, permitted fields. | `200`/`204`, resource matches merge, new ETag. |
| Malformed JSON body. | `400`, no changes persisted. |
| Sending `application/json-patch+json` when endpoint supports only Merge Patch. | `415`. |
| Omitting `If-Match` when endpoint requires it. | `428` per contract. |
| Sending stale ETag after another client edited an array. | `412`, no lost update. |
| Using `null` to delete a required field. | `422` or published validation code; invalid state not persisted. |
| Caller unauthorized to edit `roles`/`ownerId`. | `403` or matching policy response; data unchanged. |
| Sending empty array `[]` to replace list. | Array becomes empty if contract permits; field is not deleted. |
| Sending root JSON `null` to an object-only API. | Rejected per contract, e.g., `422`; does not delete whole resource. |
| Server error while processing multi-field change. | No half-updated state saved; no duplicate side effects. |
| Retrying same patch after timeout response. | No duplicate side effects; version/re-read handled to determine state. |

With Java/Spring, use `MockMvc` or HTTP integration tests to verify headers, content types, statuses, bodies, versions, and transactions. Unit tests of the algorithm do not replace security, validation, and concurrency testing.

## 15. Common misconceptions

| Misconception | Fact |
| --- | --- |
| "`{"x":null}` means store `x` as JSON null." | In Merge Patch, it **deletes field `x`** from the target object. |
| "Omitting a field is the same as sending `null`." | An absent field requests no change; `null` requests deletion. |
| "Sending an object inside an array merges by `id`." | Arrays are replaced wholesale, never matched by `id`. |
| "`{"tags": []}` deletes the `tags` property." | It keeps the property with an **empty array**. `null` deletes the property. |
| "`null` inside an array also deletes elements." | Null elements are retained in the replacement array. |
| "JSON Merge Patch only patches root objects." | RFC 7396 handles non-object root values too; APIs may restrict them due to resource schemas. |
| "Using `PATCH` alone prevents lost updates." | Preconditions/versions or suitable concurrency strategies are required. |
| "PATCH is always idempotent." | HTTP PATCH has no such guarantee; pure merge semantics and app side effects must be evaluated separately. |
| "Deserializing into a DTO and copying non-`null` fields is Merge Patch." | That loses delete intents and breaks on null/absent distinctions and types. |
| "Once merged, it is ready to save." | Authn/authz, validation, domain constraints, version control, and transactions are still needed. |
| "The resource schema alone works for patch." | Patch schemas must express optional fields, null/deletion, and edit permissions distinct from the resource. |

## 16. Practice exercise: predicting results and designing an API

### Part A — Applying Merge Patch by hand

Initial resource:

```json
{
  "id": "u-17",
  "displayName": "An",
  "bio": "Java developer",
  "roles": ["reader", "editor"],
  "preferences": {
    "theme": "light",
    "alerts": true,
    "dailyDigest": false
  },
  "manager": null
}
```

Patch:

```json
{
  "bio": null,
  "roles": ["admin"],
  "preferences": {
    "theme": "dark",
    "alerts": null
  },
  "manager": {
    "email": null
  }
}
```

**Questions:**

1. What is the JSON result per the **RFC 7396 algorithm**?
2. Which properties are deleted, and which are preserved?
3. Will `roles` become `["reader","editor","admin"]`? Why or why not?
4. Is the resulting `manager` `null`, absent, or `{}`? Explain.
5. If `roles` is admin-only and the caller lacks admin permission, what should the HTTP response be? May the server save the `preferences` update first and then return an error?

### Part B — Preventing conflicting overwrites

Two clients read `tags = ["api", "java"]` with ETag `"v12"`. Client B sends patch `{"tags":["api","java","spring"]}` and saves `"v13"`. Client A sends patch `{"tags":["java"]}` based on the stale version.

Write:

1. Client A's request with properly formatted `If-Match`.
2. Expected status when the server sees the current ETag is `"v13"`.
3. What Client A must do if it still wants to remove `"api"` while **keeping** `"spring"` added by B.
4. If "remove a single tag" is very frequent, what endpoint/patch styles should the API consider?

### Part C — Designing a contract

Design `PATCH /products/{id}` for fields `name` (required), `description` (deletable), `tags` (can be set to empty array but **field cannot be deleted**), and `attributes.color` (editable). Document:

- Request media type, If-Match, and success response.
- Which payloads are valid and which must be rejected.
- Rules for `null` and arrays.
- Error contract for wrong media type, stale ETag, deleting a required field, and lacking edit permission.
- At least eight test cases, including a nested-object case and a concurrency case.

## 17. Reference solutions

### Part A — Pure merge result

```json
{
  "id": "u-17",
  "displayName": "An",
  "roles": ["admin"],
  "preferences": {
    "theme": "dark",
    "dailyDigest": false
  },
  "manager": {}
}
```

**Explanation:**

- `bio` is deleted because the patch contains `"bio": null`.
- `roles` is replaced **as a whole array** with `["admin"]`; the two old roles are not retained.
- `preferences.theme` changes to `"dark"`; `alerts` is deleted; `dailyDigest` remains `false`.
- `manager` was initially JSON `null`. Since the `manager` patch is an object, the algorithm treats target at that slot as `{}`, and `"email": null` finds no field to delete. Thus `manager` becomes `{}`.
- `id` and `displayName` were absent from the patch and remain unchanged.

**An algorithmic result does not mean the server must accept it.** If the caller lacks permission to edit `roles`, the server must reject the request per policy (typically `403 Forbidden` if authenticated without permission), and **must not persist a partial update to `preferences`** before returning the error. Rejecting before merging or before committing preserves atomicity.

### Part B — Avoiding lost updates

Client A sends:

```http
PATCH /products/p-42 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "v12"

{"tags":["java"]}
```

The server sees the resource is already `"v13"` and returns `412 Precondition Failed`. A re-reads `["api", "java", "spring"]`, confirms the "remove api" intent still applies, and builds patch `{"tags":["java","spring"]}` with `If-Match: "v13"`. If clients frequently edit individual elements, consider **JSON Patch** or a **tag management endpoint**; concurrent edge cases must still be handled per contract.

### Part C — Suggested contract

- `name` cannot be deleted via `null`; since `name` must always exist, validate the post-merge result.
- `description: null` deletes the property and is accepted if optional.
- `tags: []` is accepted to empty the list; `tags: null` is rejected because it removes a required field.
- `attributes: {"color": "black"}` updates the color and preserves other attributes.
- `id`, `ownerId`, or read-only fields do not appear in the patch schema and must be blocked server-side.
- `If-Match` is required to prevent lost updates; version updates must be atomic.
- Return `200` with updated body and new ETag or `204` with no representation, along with clear error statuses.

## 18. Checklist for real projects

- [ ] API explicitly advertises `PATCH` + `application/merge-patch+json`; never confused with JSON Patch.
- [ ] Documentation explains absent fields, `null` fields, empty arrays, and concrete values.
- [ ] Property deletion behavior and its mapping to database/resource representations are decided.
- [ ] If storing actual **JSON null** on a field is required, a format/contract supporting it is chosen.
- [ ] If editing array elements individually is required, dedicated operations are defined or full-array replacement is accepted.
- [ ] Concurrency control uses ETag/`If-Match` or an equivalent write-layer solution.
- [ ] Read-only fields, nested fields, and role/tenant authorization are checked; mass assignment is blocked.
- [ ] Schema, types, and business rules are validated **after** merging and before persisting.
- [ ] PATCH runs atomically, leaving no partially updated resource when validation or persistence fails.
- [ ] Payload size and JSON depth limits, structured errors, and safe logging are in place.
- [ ] OpenAPI defines a dedicated patch schema and documents `null` as deletion.
- [ ] Unit tests for the algorithm, HTTP integration tests, concurrency tests, and key business tests exist.

**Key takeaway:** in JSON Merge Patch, **missing field = leave untouched**, **field with `null` = delete property**, **field with array = replace entire array**. These three rules must align across clients, OpenAPI, services, and tests; the rest of REST design ensures the operation is safe, authorized, and loses no data under concurrent updates.

## Authoritative references

- **RFC 7396 — JSON Merge Patch:** defines the algorithm, `application/merge-patch+json` media type, and normative examples. https://www.rfc-editor.org/rfc/rfc7396
- **RFC 5789 — PATCH Method for HTTP:** `PATCH` method semantics, atomicity, and capability discovery. https://www.rfc-editor.org/rfc/rfc5789
- **RFC 6902 — JavaScript Object Notation (JSON) Patch:** operation-list format for `add`/`remove`/`replace`/`move`/`copy`/`test`. https://www.rfc-editor.org/rfc/rfc6902
- **RFC 9110 — HTTP Semantics:** HTTP methods, ETag, `If-Match`, and related status codes. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs:** `application/problem+json` structure for API errors. https://www.rfc-editor.org/rfc/rfc9457
