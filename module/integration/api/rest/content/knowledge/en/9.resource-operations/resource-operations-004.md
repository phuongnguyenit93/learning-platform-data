# Full Replacement and Partial Update

> **Module:** INTEGRATION_API_REST — designing REST APIs based on resources, URIs, HTTP methods, and status codes with clear data contracts; practicing pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and API testing with Java/Spring or equivalent technologies.  
> **Chapter:** Resource Operations.  
> **Topic:** Distinguishing **full replacement** with `PUT` from **partial update** with `PATCH`; building APIs with consistent semantics, concurrency protection, and testability.

## 1. Practical problem: updating a product

A store manages a product resource:

```http
GET /api/products/42 HTTP/1.1
Host: api.example.com
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-42-v7"

{
  "id": 42,
  "name": "Mechanical Keyboard",
  "description": "Standard edition",
  "price": 1200000,
  "active": true
}
```

There are two different needs:

1. An administrator wants to **reset the entire editable state** of the product to a new representation: name, description, price, and active status.
2. An administrator only wants to **change the price** from 1,200,000 to 1,150,000, leaving all other fields untouched.

These two needs look similar in terms of submitted data, yet they carry different HTTP semantics. If both share a single "update whichever fields were sent" mechanism, clients can accidentally wipe out data, miss updates, or overwrite another user's changes.

**Lesson objectives:**

- Choose `PUT` when replacing resource state per contract, and `PATCH` when applying a set of changes.
- Understand accurately the meanings of **omitted fields**, fields with value `null`, and non-editable fields.
- Distinguish `PUT` **idempotency** from the content-dependent idempotency of `PATCH`.
- Design optimistic concurrency using **ETag** and `If-Match`, returning `412 Precondition Failed` on stale versions.
- Properly use media types `application/json-patch+json` and `application/merge-patch+json`, or clearly specify semantics if using a custom PATCH format.
- Choose status codes, enforce field-level permissions, write OpenAPI contracts, and test Java/Spring APIs.

## 2. Core concepts: resource, representation, and mutation

A **resource** is a logical object identified by a URI, such as `/api/products/42`. A **representation** is data portraying the resource's state at access time, such as the JSON returned by `GET`.

Not every field returned by GET is editable by clients. Fields like `id`, `createdAt`, `version`, calculated totals, or system statuses may be **server-managed**. Therefore, "full replacement" in an API must be understood in terms of the **input representation contract**: the client supplies the full **replaceable** state, while the server controls system-managed attributes.

For example, suppose the product edit contract allows changing `name`, `description`, `price`, and `active`, while forbidding changes to `id` and `version`.

| Attribute | GET response | PUT request | PATCH request |
|---|---|---|---|
| `id` | Present | Identified by URI; cannot be altered | Not editable |
| `name` | Present | Required when replacing | Send only if changing |
| `description` | Optional | Per contract: may be omitted to clear/default | Requires explicit rules for omitted vs. `null` |
| `price` | Present | Required | Send only if changing |
| `active` | Present | Required | Send only if changing |
| `version` or ETag | May be exposed | Client does not choose new version | Used in update precondition to prevent lost data |

**There is no universal HTTP rule that a missing JSON field in `PUT` always becomes `null`.** That is a resource-model and data-contract decision. For APIs requiring a full representation, omitting a required field makes the request invalid; for optional fields, the server must state whether omission clears them, resets them to defaults, or keeps a specific state. Crucially, `PUT` must not silently turn into "only update the fields the client sent" when the documentation promises full replacement.

## 3. PUT: replacing the state of the target resource

### 3.1. Semantics and examples

`PUT` asks the server to **create or replace the state of the resource at the target URI** with the state defined by the request representation. The server may enforce business rules, map to an internal model, and manage system-generated fields.

```http
PUT /api/products/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-Match: "product-42-v7"

{
  "name": "TKL Mechanical Keyboard",
  "description": "87-key version",
  "price": 1150000,
  "active": true
}
```

Assuming the resource exists, permissions are valid, and the ETag matches, the server replaces **the entire set of replaceable attributes** per the request, saves the new state, and can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-42-v8"

{
  "id": 42,
  "name": "TKL Mechanical Keyboard",
  "description": "87-key version",
  "price": 1150000,
  "active": true
}
```

Or if returning a body is unnecessary:

```http
HTTP/1.1 204 No Content
ETag: "product-42-v8"
```

Both are valid results when **replacing an existing resource**. If the endpoint **allows creating resources at a specified URI** and the first PUT actually creates it, the proper response is **`201 Created`**. In many APIs with server-assigned IDs, `PUT /api/products/{id}` only permits updates and returns `404 Not Found` when the ID does not exist; that is a valid contract and must be documented.

### 3.2. PUT is idempotent, but what does that mean?

An **idempotent** method has the same *intended effect on server state* whether the client sends the identical request **once or multiple times**. `PUT` is idempotent under HTTP semantics:

```text
PUT /products/42  {name: "A", price: 100}
PUT /products/42  {name: "A", price: 100}
PUT /products/42  {name: "A", price: 100}

Intended target state after each request: name = "A", price = 100
```

This does **not** require every call to receive the **same status code**, forbid writing audit logs or incrementing network counters, or guarantee clients never see errors. For example, the first PUT with `If-Match: "v7"` may succeed and advance the ETag to `"v8"`; resending the exact request with `If-Match: "v7"` may receive `412`, yet the second attempt does not overwrite the newer version. The intended effect on the resource remains idempotent.

Always bumping the revision when receiving the same payload even though business state has not changed can cause unnecessary cache invalidation and conflicts; consider skipping the write when the new representation is genuinely identical to the current one.

### 3.3. Mistakes with PUT

**Wrong semantics if the contract is full replacement:**

```http
PUT /api/products/42 HTTP/1.1
Content-Type: application/json

{"price": 1150000}
```

If `name` and `active` are required fields of the replacement representation, this request is incomplete; the server should return a validation error per contract (typically `400` or `422`), **not** silently preserve the remaining fields like PATCH.

Also avoid using PUT to "apply an incremental price change" like `price = price + 10000`; that behaves non-idempotently on retries and fits a dedicated operation or a more clearly specified PATCH.

## 4. PATCH: applying a set of changes to a resource

`PATCH` asks the server to apply **a set of changes described in the request** to the current state of the resource. The request is not necessarily a full representation; **how changes are interpreted depends on the media type and contract**.

Example changing only `price`:

```http
PATCH /api/products/42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "product-42-v7"

{"price": 1150000}
```

If applied successfully per contract, only the price changes; `name`, `description`, and `active` remain intact.

### 4.1. Is PATCH idempotent?

HTTP **does not guarantee that every PATCH is idempotent**. This property depends on the kind of change operations:

| Change set | Resending same payload | Idempotent? |
|---|---|---|
| `{"price":1150000}` via JSON Merge Patch | Sets price to 1150000 each time | Usually yes, excluding side effects outside the described state |
| JSON Patch `replace /price 1150000` | Sets the same value after each success | Can be idempotent if the path remains valid and other state does not cause failure |
| JSON Patch `add /tags/- "sale"` | Appends one element each time | **Not** idempotent |
| Business operation "increment quantity by 1" | Adds 1 each time | **Not** idempotent |

Both PUT and PATCH can use `If-Match` or an idempotency key when needed. **ETag and idempotency keys solve two different problems**: ETag protects against **overwriting a stale version**; an idempotency key identifies **a client's retried processing intent** to prevent duplicate effects, especially when PATCH performs non-idempotent operations.

### 4.2. PATCH requires atomicity

When a PATCH contains multiple changes, the server must **apply all of them or none** to the resource. Never persist half the changes and report partial success. Concurrent readers must never observe a partially patched representation.

Example updating price and status:

```json
[
  {"op": "replace", "path": "/price", "value": 1150000},
  {"op": "replace", "path": "/active", "value": false}
]
```

If the second operation violates a business rule, the server must keep both the original price and status of the resource while returning an error. When persisting across multiple tables, the service needs an appropriate transaction or atomic handling across the defined consistency boundary. In distributed workflows lacking cross-service ACID, never claim a single PATCH automatically makes cross-service changes an atomic transaction.

## 5. Two standard PATCH formats

HTTP PATCH specifies the method, **not a default rule for how JSON must be applied**. Two common formats are:

- **JSON Patch** — `application/json-patch+json`, a list of operations per RFC 6902.
- **JSON Merge Patch** — `application/merge-patch+json`, an object carrying additions/replacements/removals per RFC 7396.

### 5.1. JSON Merge Patch: JSON-like, fewer operations

Original state:

```json
{
  "name": "Mechanical Keyboard",
  "description": "Standard edition",
  "price": 1200000,
  "active": true,
  "tags": ["keyboard", "mechanical"]
}
```

Request:

```http
PATCH /api/products/42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "product-42-v7"

{
  "price": 1150000,
  "description": null,
  "tags": ["keyboard", "sale"]
}
```

Logical result after application:

```json
{
  "name": "Mechanical Keyboard",
  "price": 1150000,
  "active": true,
  "tags": ["keyboard", "sale"]
}
```

**Core rules:**

- **Omitted** fields in the patch are kept as-is.
- **Non-`null`** values are added or replaced. If a value is an object and the target is also an object, the merge algorithm recurses into child members.
- A **`null` value in the patch means removing the member** from the target object, **not "setting the member to JSON null."**
- **Arrays are replaced as whole values**, not appended element by element.
- A non-object patch can replace the entire target per RFC; many resource APIs with object schemas actively restrict accepted patch shapes to preserve invariants.

**Important consequence:** if the domain must distinguish between "field present with JSON null" and "field removed," Merge Patch is unsuitable for setting `null` in that sense. Use JSON Patch, another format with clear semantics, or a dedicated endpoint.

Example removing an element from `tags` via Merge Patch: the client must send **the entire new array**. When multiple users edit the array concurrently, the risk of lost updates is high without `If-Match`.

### 5.2. JSON Patch: explicit list of operations

```http
PATCH /api/products/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json
If-Match: "product-42-v7"

[
  {"op": "test", "path": "/price", "value": 1200000},
  {"op": "replace", "path": "/price", "value": 1150000},
  {"op": "add", "path": "/tags/-", "value": "sale"}
]
```

Common operations:

| `op` | Effect | Notes |
|---|---|---|
| `add` | Adds/sets a value at a path | Can append to the end of an array using `/-` |
| `remove` | Deletes the value at a path | Target path must exist per JSON Patch rules |
| `replace` | Replaces an existing value | Does not auto-create missing paths |
| `move` | Moves value from `from` to `path` | Must validate both paths and schema constraints |
| `copy` | Copies value from `from` to `path` | Must protect non-writable fields |
| `test` | Asserts value at path equals expected | When test fails, none of the remaining steps are applied |

Paths follow **JSON Pointer** syntax: `/price`, `/tags/0`, `/details/weight`. Within member names, `~` is encoded as `~0` and `/` as `~1`; never split paths simply by slash while ignoring escaping rules.

For example, to update `description` specifically to **JSON null**, use:

```json
[
  {"op": "replace", "path": "/description", "value": null}
]
```

This operation differs from **removing the member** via `{"op":"remove","path":"/description"}`, provided the schema and API contract allow retaining `null` as a valid state.

### 5.3. Comparing the two formats

| Criterion | JSON Merge Patch | JSON Patch |
|---|---|---|
| Body shape | JSON structured near target state | Array of operations |
| Changing a few simple fields | Easy to read, concise | Slightly more verbose |
| Removing a field | Set field to `null` in patch | `remove` |
| Setting a field to JSON null | Cannot express directly if retaining null member | `replace`/`add` with `value: null` |
| Updating a single array element | Usually must replace whole array | Operates by path/index |
| Pre-write value check | Typically external `If-Match` | Supports `test` in body; still recommended to use `If-Match` |
| Idempotency | Usually fine for setting fields to fixed values | Depends on each operation and state |
| Main risks | Null/member deletion, overwriting entire arrays, nested objects | Missing paths, index drift, invalid operation sequences |

**Do not use `Content-Type: application/json` and silently assume clients understand the format as RFC 6902 or RFC 7396.** If choosing a custom PATCH format with `application/json`, the API must clearly define how omitted fields, `null`, arrays, and field restrictions are interpreted in OpenAPI and contract tests. For easier cross-system interoperability, prefer a standard media type suited to your needs.

### 5.4. Advertising supported PATCH formats

The server can return `Accept-Patch`, for example when a client calls OPTIONS:

```http
OPTIONS /api/products/42 HTTP/1.1
Host: api.example.com
```

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, PUT, PATCH, OPTIONS
Accept-Patch: application/merge-patch+json, application/json-patch+json
```

`Accept-Patch` announces **supported patch formats**. Advertise only media types the endpoint actually handles. `Allow` should reflect methods permitted by the resource and system authentication policy.

## 6. PUT, PATCH, and API selection

| Need | Method / format to consider | Reason |
|---|---|---|
| Sync full editable info from a form with complete payload | `PUT /products/42` | Clear desired state after the request |
| Change one attribute while preserving others | `PATCH` with Merge Patch | Simple, clear omitted-field semantics |
| Ordered array operations requiring pre-write value checks | `PATCH` with JSON Patch | Explicit operations, `test`, and granular paths |
| "Increment quantity by 1" | Dedicated operation contract or clearly defined PATCH | May not be idempotent; needs retry control |
| Add resource to collection, server assigns ID | `POST /products` | Server determines the new URI |
| Create/replace at a known URI, client allowed to decide URI | `PUT /products/client-key` | PUT can create new resources with `201` |
| Delete a resource | `DELETE /products/42` | Resource deletion semantics |
| Read a resource | `GET /products/42` | Safe method, requests no state change |

An endpoint should not give `PUT` and `PATCH` **identical** semantics just to please every client. That muddies the contract and increases risk when frontends change how forms are submitted.

## 7. Lost updates and optimistic concurrency with ETag

### 7.1. Lost update bug

Two admins read the product at revision 7:

```mermaid
sequenceDiagram
    participant A as Admin A
    participant S as REST API
    participant B as Admin B
    A->>S: GET /products/42
    S-->>A: 200 ETag "v7"
    B->>S: GET /products/42
    S-->>B: 200 ETag "v7"
    A->>S: PUT change price + If-Match "v7"
    S-->>A: 200/204 ETag "v8"
    B->>S: PATCH change description + If-Match "v7"
    S-->>B: 412 Precondition Failed
    Note over B,S: B must fetch new version, review changes, and retry safely
```

If B omits the version condition, B's update can overwrite A's fresh data, especially when a client sends a stale full representation via PUT. With a PATCH changing only `description`, the chance of losing `price` edits may be smaller if the service updates field-by-field, yet conflicts on the same field and cross-field invariants remain; PATCH cannot be assumed to eliminate lost updates on its own.

### 7.2. How to use If-Match

Server returns a strong ETag:

```http
HTTP/1.1 200 OK
ETag: "product-42-v7"
Content-Type: application/json

{"id":42,"name":"Mechanical Keyboard","price":1200000,"active":true}
```

When writing, the client sends:

```http
PATCH /api/products/42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "product-42-v7"

{"price":1150000}
```

The server must check the precondition **within the same consistency boundary as the write**. If the current revision is 8, return:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Precondition Failed",
  "status": 412,
  "detail": "Resource has been updated; please reload the latest version."
}
```

The client fetches the current version via GET, merges changes per business rules, and resends with the new ETag if the user confirms. Do not automatically retry stale writes with the new ETag if doing so risks erasing someone else's changes.

**Notes on ETag:**

- `If-Match` uses **strong comparison**. Weak ETags like `W/"..."` are weak and **do not match** `If-Match` under these rules.
- ETags can be derived from revisions, representation hashes, or another reliable mechanism; strong validators must truly match the representation properties, leak no sensitive data, and stay consistent across nodes.
- `If-None-Match` on GET/HEAD usually serves revalidation (can return 304); on PUT/PATCH when the condition fails, **never return 304**—return `412` as appropriate under HTTP preconditions.
- If an API requires clients to send a precondition to prevent lost updates, missing preconditions can return **`428 Precondition Required`**. This must be documented in the contract.

### 7.3. Version comparison must be atomic

**Not safe enough:**

```text
current = repository.findById(id)
if current.version == requestedVersion:
    repository.save(changedEntity)
```

Between reading and saving, another transaction can update the same record. Use persistence-layer optimistic locking (`@Version` in JPA), database compare-and-swap, or a conditional write `UPDATE ... WHERE id=? AND version=?`. If zero rows update because the version changed, return the appropriate precondition error.

Transaction pattern:

```sql
UPDATE products
SET name = :name,
    description = :description,
    price = :price,
    active = :active,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
```

If affected row count is 0, distinguish missing resources from stale versions and map to `404` or `412` per conditions/contract. For constraints spanning multiple tables, transaction choices and isolation levels must enforce business invariants rather than merely checking one column.

## 8. Data validation and authorization on updates

### 8.1. Required and optional fields

Suppose the PUT contract requires:

```json
{
  "name": "TKL Mechanical Keyboard",
  "description": "87-key version",
  "price": 1150000,
  "active": true
}
```

Specify explicitly:

- `name`: cannot be blank.
- `price`: must be a valid number per currency/business rules; non-negative.
- `active`: must have a boolean value, including `false`.
- `description`: whether empty/null/omitted is allowed or cleared, following one clear rule.
- `id`, `createdAt`, `version`, `ownerTenantId`: server-managed, cannot be updated arbitrarily.

For PATCH, validation must evaluate **the final state after patching**, in addition to checking individual operations. For instance, changing only `price` when a business rule requires `active=true` products to have a positive price. If the standalone payload looks valid but the resulting state violates rules, reject the entire request **with no partial changes**.

### 8.2. Mass assignment / over-posting

A common vulnerability is accepting JSON and mapping all properties straight onto a JPA entity:

```json
{
  "price": 100,
  "ownerTenantId": "other-tenant",
  "adminApproved": true
}
```

If the DTO or mapper allows writing `ownerTenantId` or `adminApproved`, users can modify unauthorized data. **Never bind raw requests directly to entities.** Use DTOs/commands with an explicit allowlist of editable fields, apply resource- and field-level authorization, and keep server-managed fields out of the request.

With JSON Patch, check not only `op`/`path` syntax; both `move` and `copy` can read/write sensitive fields via `from` and `path`. With Merge Patch, restrict nested objects as well, disallowing arbitrary JSON injections to alter `role`, `tenantId`, or `approvalStatus`.

### 8.3. Differences among 401, 403, and 404

- **`401 Unauthorized`:** authentication required or credentials invalid per authentication scheme.
- **`403 Forbidden`:** identity known, but lacks permission for the operation.
- **`404 Not Found`:** resource does not exist; some policies use 404 to avoid disclosing the existence of forbidden resources.
  
Check authentication and permissions **before writing**; do not leak version numbers or owner names in error messages when the caller lacks read access.

## 9. Response status codes: a consistent contract

| Outcome | PUT | PATCH | Notes |
|---|---|---|---|
| Updated and representation returned | `200 OK` | `200 OK` | Body included per contract |
| Updated, no body returned | `204 No Content` | `204 No Content` | No JSON body |
| Created at permitted target URI | `201 Created` | Uncommon; PATCH may create under format/contract conditions | Use only when actually creating; can include `Location` |
| Absent or not found in permitted scope | `404 Not Found` | `404 Not Found` | Some APIs do not support creation via PUT/PATCH |
| Malformed JSON body / patch syntax | `400 Bad Request` | `400 Bad Request` | E.g., missing brace, invalid operation |
| Value fails content rules | `422 Unprocessable Content` (or 400 per contract) | `422 Unprocessable Content` | Body parses, yet violates schema/domain |
| Conflicts with business state | `409 Conflict` | `409 Conflict` | E.g., business status disallows transition |
| `If-Match` mismatch | `412 Precondition Failed` | `412 Precondition Failed` | Optimistic concurrency |
| Required condition omitted from request | `428 Precondition Required` | `428 Precondition Required` | Lost-update protection policy |
| Unsupported media type | `415 Unsupported Media Type` | `415 Unsupported Media Type` | PATCH must distinguish body formats |
| Insufficient permissions | `401`/`403` | `401`/`403` | Depends on identity and policy |
| Unexpected server error | `500` or `503` by cause | `500` or `503` | Do not swallow errors and return 200 |

**`204` has no body.** If returning new version info, place ETag in the response header. When returning `200`, body and header must reflect the exact same version; never return a new body with an old ETag.

Error template using **Problem Details**:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-product",
  "title": "Validation failed",
  "status": 422,
  "detail": "Product price must be greater than or equal to 0.",
  "instance": "/api/products/42",
  "errors": [{"field": "price", "message": "must be non-negative"}]
}
```

Extensions like `errors` are an API-specific contract choice. Never return stack traces or sensitive data in responses.

## 10. Design with Java/Spring Boot

The example uses Spring MVC and Jakarta Validation. The goal is demonstrating **request boundaries**, **PUT/PATCH semantics**, **ETags**, and separating business rules from the HTTP layer. Persistence layer and security configuration are assumed to exist.

### 10.1. DTOs for PUT

```java
import java.math.BigDecimal;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record ProductReplaceRequest(
        @NotBlank String name,
        String description,
        @NotNull @DecimalMin("0.00") BigDecimal price,
        @NotNull Boolean active
) {}

public record ProductResponse(
        long id,
        String name,
        String description,
        BigDecimal price,
        boolean active,
        long version
) {}
```

**Why use `Boolean` instead of `boolean` in the request?** Primitive `boolean` defaults to `false` when omitted in many binding frameworks, losing the ability to distinguish "client forgot" from "client intentionally set false." `@NotNull Boolean` detects missing required fields.

### 10.2. PUT and PATCH controller with clear contracts

The example API below supports:

- `PUT`: **full replacement** with `application/json`; resource must exist.
- `PATCH`: **selective editing** via a **custom PATCH format** using `application/json`, where omitted fields stay unchanged and `description: null` clears the description. This is **not** JSON Merge Patch / RFC 7396.
- Both require `If-Match` with a strong ETag to protect concurrent updates.

```java
import com.fasterxml.jackson.databind.JsonNode;
import jakarta.validation.Valid;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/products")
public class ProductWriteController {
    private final ProductCommandService service;

    public ProductWriteController(ProductCommandService service) {
        this.service = service;
    }

    @PutMapping(path = "/{id}", consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<ProductResponse> replace(
            @PathVariable long id,
            @RequestHeader(name = "If-Match", required = false) String ifMatch,
            @Valid @RequestBody ProductReplaceRequest body) {

        // Service checks auth + If-Match + validation and persists atomically.
        ProductResponse saved = service.replaceExisting(id, ifMatch, body);
        return ResponseEntity.ok()
                .eTag("\"product-" + saved.id() + "-v" + saved.version() + "\"")
                .body(saved);
    }

    @PatchMapping(path = "/{id}", consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<ProductResponse> updateFields(
            @PathVariable long id,
            @RequestHeader(name = "If-Match", required = false) String ifMatch,
            @RequestBody JsonNode changes) {

        // This request is a custom partial update: omitted field = keep unchanged.
        // Service must whitelist fields and distinguish missing from null.
        ProductResponse saved = service.updateAllowedFields(id, ifMatch, changes);
        return ResponseEntity.ok()
                .eTag("\"product-" + saved.id() + "-v" + saved.version() + "\"")
                .body(saved);
    }
}
```

**Must be implemented in `ProductCommandService`:**

1. Authenticate user and authorize access to the product/tenant, including field-level edit rights.
2. Check `If-Match`: if missing per policy → `428`; if mismatched against current strong ETag → `412`. Avoid naive string equality when validator lists or formatting variations are possible.
3. Read state and write inside a transaction with optimistic locking (`@Version` or compare-and-swap).
4. For PUT: validate all required attributes, specify handling of `description`, **replace all allowed attributes**.
5. For custom PATCH: allow only `name`, `description`, `price`, `active`; check `changes.isObject()`, reject unsupported fields; distinguish `changes.has("price")` from missing field. `description` may be null per contract; null `price`/`name`/`active` must be rejected.
6. Validate final state, apply all changes in one transaction; on failure, never write partially.
7. Map exceptions cleanly to `400/404/409/412/415/422/428` and appropriate Problem Details.
8. Generate strong ETags matching the actual representation and consistent across all instances.

This is **HTTP-boundary illustrative code**, not a standalone runnable Spring Boot service. `ProductCommandService`, persistence, security, and exception handlers must be implemented and tested in a real application. Using `application/json` for custom PATCH is a deliberate design choice that must be documented; if the API claims support for `application/merge-patch+json` or `application/json-patch+json`, the service must implement **the full** semantics of that format and the controller must declare the matching `consumes` type.

### 10.3. Common pitfalls when handling PATCH with Jackson

JSON example:

```json
{"name": "New Keyboard", "description": null}
```

- `changes.has("name")` is true; `changes.get("name").asText()` gets the value, though you must verify the node is a string and non-blank.
- `changes.has("description")` is true even when the node is `NullNode`; `changes.get("description").isNull()` shows the client requested clearing/nulling under the **custom contract**.
- `changes.has("active")` is false, so **preserve** active. Calling `changes.path("active").asBoolean()` directly and persisting it would accidentally set it to false.
- Unknown fields like `ownerTenantId` should be explicitly rejected rather than auto-mapped onto an entity.
- If PATCH contains nested objects or arrays, support only transformations defined by the contract; do not assume Jackson `updateValue` implements RFC 7396/6902 automatically.

## 11. OpenAPI: expressing each method's semantics

In the contract, document **the full PUT request body**, **the specific meaning of PATCH**, precondition headers, and status codes.

```yaml
openapi: 3.0.3
info:
  title: Product API
  version: 1.0.0
paths:
  /api/products/{id}:
    put:
      summary: Replace all editable product attributes
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: integer, format: int64}
        - name: If-Match
          in: header
          required: true
          description: Strong ETag of the version to replace
          schema: {type: string}
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [name, price, active]
              additionalProperties: false
              properties:
                name: {type: string, minLength: 1}
                description: {type: string, nullable: true}
                price: {type: number, minimum: 0}
                active: {type: boolean}
      responses:
        '200':
          description: Replaced and returned new state
          headers:
            ETag:
              schema: {type: string}
        '404':
          description: Resource does not exist
        '412':
          description: If-Match mismatch
        '422':
          description: Validation failed
        '428':
          description: Missing required precondition
    patch:
      summary: Partial update with custom JSON contract
      description: >
        Omitted fields remain unchanged; null description clears description.
        Only name, description, price, and active fields are updatable.
        This is not JSON Merge Patch.
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: integer, format: int64}
        - name: If-Match
          in: header
          required: true
          schema: {type: string}
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              minProperties: 1
              additionalProperties: false
              properties:
                name: {type: string, minLength: 1}
                description: {type: string, nullable: true}
                price: {type: number, minimum: 0}
                active: {type: boolean}
      responses:
        '200':
          description: Updated and returned new state
          headers:
            ETag:
              schema: {type: string}
        '400':
          description: Malformed JSON
        '404':
          description: Resource does not exist
        '409':
          description: Business conflict
        '412':
          description: If-Match mismatch
        '415':
          description: Unsupported media type
        '422':
          description: Invalid final state
        '428':
          description: Missing required precondition
```

This OpenAPI snippet serves the **custom PATCH in the Section 10 controller**. To support RFC 7396/6902, replace or add the appropriate media types and properly formatted example schemas/bodies. Never advertise both standards if the backend actually maps only an arbitrary object.

For public APIs, also document `401`, `403`, Problem Details media types, security schemes, and `404` per resource-hiding policy. Those details depend on actual authentication configuration.

## 12. API testing strategy

### 12.1. Contract test table

| Test ID | Scenario | Expectation |
|---|---|---|
| T-PUT-01 | Full PUT, current If-Match | 200/204, data reflects replacement, new ETag |
| T-PUT-02 | PUT missing required field `active` | Validation error; state unchanged |
| T-PUT-03 | Repeated PUT with identical state | Target state stays consistent; no duplicate business side effects |
| T-PUT-04 | PUT on non-existent ID, update-only API | 404; does not auto-create |
| T-PATCH-01 | PATCH with `price` only | Price changes, other fields preserved |
| T-PATCH-02 | PATCH `description: null` under custom contract | Description cleared; other fields preserved |
| T-PATCH-03 | PATCH empty object or unknown field | Rejected per contract; never silently alters sensitive fields |
| T-PATCH-04 | JSON Merge Patch with array | Replaces whole array; does not implicitly append |
| T-PATCH-05 | JSON Patch with invalid operation in the middle | No changes committed |
| T-PATCH-06 | JSON Patch `add /tags/-` sent twice | Repeat behavior evaluated and controlled |
| T-CONC-01 | Two clients with same stale ETag | One update succeeds; stale update returns 412 |
| T-CONC-02 | Missing If-Match when required by API | 428 |
| T-SEC-01 | PATCH `ownerTenantId` / `adminApproved` | Rejected; no privilege escalation or ownership change |
| T-SEC-02 | Different-tenant user attempts edit | 403 or 404 per policy; state unchanged |
| T-STATUS-01 | `204 No Content` | Empty body; no disguised JSON returned |
| T-MEDIA-01 | Send `application/json-patch+json` to custom `application/json` endpoint | 415 per contract |
| T-CACHE-01 | GET after update | Body, ETag, and validators all reflect new version |

### 12.2. MockMvc: testing PUT/PATCH and preconditions

The following snippets **assume** a Spring Boot test context seeded with product `42` at version 7, configured controller/service, and error handlers returning matching statuses; they are not evidence of executed test runs.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class ProductWriteContractTest {
    @Autowired
    MockMvc mvc;

    @Test
    void putReplacesAllEditableFields() throws Exception {
        mvc.perform(put("/api/products/42")
                .header(HttpHeaders.IF_MATCH, "\"product-42-v7\"")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"name":"TKL Keyboard","description":"87 keys",
                     "price":1150000,"active":false}
                    """))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.name").value("TKL Keyboard"))
            .andExpect(jsonPath("$.active").value(false))
            .andExpect(header().exists(HttpHeaders.ETAG));
    }

    @Test
    void patchOnlyChangesPrice() throws Exception {
        mvc.perform(patch("/api/products/42")
                .header(HttpHeaders.IF_MATCH, "\"product-42-v7\"")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"price\":1150000}"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.price").value(1150000))
            .andExpect(jsonPath("$.name").value("Mechanical Keyboard"));
    }

    @Test
    void staleIfMatchIsRejected() throws Exception {
        mvc.perform(patch("/api/products/42")
                .header(HttpHeaders.IF_MATCH, "\"product-42-v6\"")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"price\":1150000}"))
            .andExpect(status().isPreconditionFailed());
    }
}
```

In real projects, each test needs **independent fixtures** or DB rollback/reset so test execution order does not affect ETags/versions. To verify lost-update protection, add multi-transaction concurrency tests against persistence, because sequential MockMvc tests do not prove concurrent updates are atomic.

### 12.3. Testing RFC 6902/7396 in the patch handler

If the server supports JSON Patch, verify at least:

- A failing `test` causes **the entire patch to be rejected**, leaving zero prior side effects.
- `remove` on a non-existent path fails properly.
- `replace` does not auto-create missing paths.
- `add` to `/tags/-` modifies the array in order.
- `move`/`copy` cannot access forbidden fields.
- Parser handles JSON Pointer escaping `~0` and `~1` accurately.

If supporting Merge Patch, verify:

- Omitted fields remain unchanged.
- Members sent as `null` are deleted.
- Nested objects merge per RFC semantics.
- Arrays are replaced **in full**.
- Non-object root patches are accepted/rejected per **contract** with clear messages.
- The entire resulting state is validated before commit.

## 13. Guided practice exercises

### Exercise A — Distinguishing PUT and PATCH

Initial resource:

```json
{
  "id": 42,
  "name": "Wireless Mouse",
  "description": "Black edition",
  "price": 500000,
  "active": true
}
```

Analyze two requests:

**Request 1:**

```http
PUT /api/products/42 HTTP/1.1
Content-Type: application/json

{"price":480000}
```

**Request 2:**

```http
PATCH /api/products/42 HTTP/1.1
Content-Type: application/merge-patch+json

{"price":480000}
```

Questions:

1. If the PUT contract requires `name`, `price`, and `active`, how must Request 1 be handled?
2. Which fields must Request 2 preserve?
3. If PATCH sends `{"description":null}`, what is the logical result?
4. To **keep the description member with JSON null**, which patch format is more suitable?

### Exercise B — ETag and lost updates

Two clients fetch the same `ETag: "product-42-v7"`. A issues PUT to rename and succeeds. B sends PATCH to update price while still holding `If-Match: "product-42-v7"`.

Describe:

1. Status code returned to B.
2. Why automatically swapping B's ETag to v8 and retrying can be dangerous.
3. Database mechanisms needed to prevent two transactions from passing the version check together.
4. When B's update can be merged safely after reading v8 without losing A's change.

### Exercise C — Handling arrays with both PATCH formats

Existing resource:

```json
{"tags":["new","sale"],"metadata":{"color":"black","warrantyMonths":12}}
```

Prompt: only add tag `"featured"` and change `metadata.color` to `"white"`.

Write:

- A **JSON Patch** request using `add /tags/-` and `replace /metadata/color`.
- A **JSON Merge Patch** request with the full new `tags` value and nested `metadata` object.
- Analyze what happens if the client sends each request twice and if someone else concurrently added a tag.

### Exercise D — Java/Spring API design

Build `PUT /api/products/{id}` and `PATCH /api/products/{id}` meeting these criteria:

1. PUT requires complete `name`, `price`, `active`; PATCH updates only sent fields.
2. No client may directly modify `id`, `ownerTenantId`, or `version`.
3. Both use ETag/`If-Match` and enforce optimistic locking inside a transaction.
4. Tests verify PUT missing fields is rejected; PATCH changes only one field; stale ETag returns 412; concurrent edits do not lose updates.
5. OpenAPI clearly describes media types, `200/204/404/412/415/422/428`, request schemas, and error conditions.

**Evaluation tip:** do not inspect only status codes. Re-fetch the resource with GET, assert unrelated fields, new ETag, database state, audit logs, and confirm other tenants' data remained untouched.

## 14. Review checklist for update API designs

- [ ] PUT is implemented as true contractual state replacement; omitted fields are handled unambiguously.
- [ ] PATCH defines the exact change shape and supported media types.
- [ ] If using JSON Merge Patch, `null` deletes members and arrays are replaced in full.
- [ ] If using JSON Patch, all operations and JSON Pointers are handled accurately, and the entire patch is atomic.
- [ ] Server-managed and sensitive fields cannot be modified via mass assignment.
- [ ] AuthN/AuthZ, tenant isolation, and field-level permissions are verified before writing.
- [ ] Validation covers both the request and **the final state** after update.
- [ ] ETag/`If-Match` is used when protecting against lost updates; check + write is atomic.
- [ ] Idempotency of PUT and each PATCH operation is accounted for on client retries.
- [ ] Statuses 200/204/201 (if applicable), 404, 409, 412, 415, 422, 428 follow a clear contract.
- [ ] Response body and ETag reflect the exact same version; 204 carries no body.
- [ ] OpenAPI documents full request schemas, headers, content types, and response statuses.
- [ ] Tests cover complete/incomplete PUT, omitted/null/array PATCH, stale versions, concurrent updates, and access control.
- [ ] Rollback behavior when a multi-step patch fails is specified and tested.

## 15. Summary

**`PUT` represents the target replacement state**, whereas **`PATCH` represents changes to apply to the current state**. PUT has idempotent semantics; PATCH may or may not be idempotent depending on operations and patch contents. JSON Merge Patch uses an object where omitted fields are kept and `null` deletes; JSON Patch uses an explicit list of operations such as `add`, `remove`, `replace`, and `test`.

In real-world REST APIs, the harder part beyond picking the method name is **accurately defining editable data boundaries, controlling concurrent updates, ensuring atomic changes, returning meaningful statuses, and writing tests to prove them**. A clear PUT/PATCH contract lets clients update accurately without losing data or bypassing permissions.
