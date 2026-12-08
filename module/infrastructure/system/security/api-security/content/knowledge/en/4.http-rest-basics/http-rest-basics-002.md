# Using GET, POST, PUT, PATCH, and DELETE with Proper Semantics

An HTTP method describes the client's intent toward the resource represented by an endpoint. When designing a REST API, choosing the right `GET`, `POST`, `PUT`, `PATCH`, or `DELETE` helps clients understand how to use the endpoint, enables proxies and caches to handle requests consistently, and allows the server to apply proper authentication, authorization, validation, and duplicate-submission controls.

In API Security, HTTP semantics are also part of the security boundary. A read endpoint must not silently mutate business state; update permissions must not be granted just because a user can view a resource; and data submitted by a client in a request must not automatically populate every property of a resource. Methods must therefore be understood in terms of both the HTTP contract and business semantics, rather than merely as different names for CRUD operations.

After this lesson, the reader will be able to:

- Explain the purpose and properties of the five methods commonly used in REST APIs.
- Select the appropriate method for reading, creating, replacing, partially updating, and deleting resources.
- Distinguish between safety (safe), repeatability without changing business outcomes (idempotent), and cacheability.
- Design requests, responses, status codes, and error handling appropriate for each method.
- Apply authorization, validation, duplicate-submission prevention, and concurrency update controls to endpoints.

## 1. HTTP Methods Are Part of the API Contract

A URI should identify a resource or collection of resources, while the method describes what action the client wants to perform on that resource. For example, `/orders/42` represents the order with identifier `42`; the method determines whether the request wants to read, replace, modify, or delete that order.

| Request | Intended Meaning |
|---|---|
| `GET /orders/42` | Retrieve a representation of order 42 |
| `POST /orders` | Submit a request to create a new order in the orders collection |
| `PUT /orders/42` | Create or replace the representation at the order 42 URI, per the API contract |
| `PATCH /orders/42` | Apply the changes described in the patch document to order 42 |
| `DELETE /orders/42` | Request removal or deletion of order 42 from managed resources |

REST does not require every system to expose an exact set of endpoints for every method, but endpoints should maintain consistent semantics. Use nouns for resources such as `/orders`, `/users/17`, and `/products/sku-1`, and use methods to express operations. Specialized business actions such as approving an order, issuing a refund, or locking an account can be modeled as dedicated sub-resources or commands, provided the contract is explicit and enforces corresponding authorization checks.

Do not choose a method solely based on a function name in code. For example, an endpoint like `/orders/42/cancel` might be designed as a `POST` command because it requests a business state transition; if the system instead represents cancellation as updating a resource status attribute, `PATCH` could be used. What matters is that the contract clearly specifies the outcome, validity conditions, retryability, and required permissions.

## 2. Three Essential Properties: Safe, Idempotent, and Cacheable

HTTP methods carry protocol properties that help clients and HTTP infrastructure handle requests properly.

### 2.1. Safe — Does Not Request a Resource State Change

A method is considered *safe* when the client only requests to read or observe a resource without asking the server to perform a business state change. `GET` is safe. `HEAD` is also safe, even though it is not among the five primary methods covered in this lesson.

Safe does not mean the server performs zero internal activity. Writing access logs, incrementing monitoring counters, or updating caches are not client-requested business mutations. However, `GET` must never be used to transfer funds, delete data, send emails, place orders, or modify account states. Such operations could be accidentally triggered by crawlers, browser prefetching, proxies, or monitoring tools that assume they are only reading data.

### 2.2. Idempotent — Repeated Requests Produce the Same Business Effect

A method is *idempotent* if executing the same request once or multiple times produces the same intended effect on server resource state. `GET`, `PUT`, and `DELETE` are idempotent under HTTP semantics. `POST` is not guaranteed to be idempotent, and `PATCH` is not idempotent by default.

Idempotent does not mean every response must be identical. For instance, the first `DELETE /orders/42` may return `204 No Content`, while a subsequent one may return `404 Not Found`; the final state is still that the resource no longer exists. Similarly, a repeated `PUT` may return responses with different timestamps or metadata, yet the target representation remains set to the exact value requested.

Idempotency is critical when a client does not know whether a request reached the server. If a connection drops after sending, the client may need to retry. For non-idempotent operations such as initiating a payment or submitting an order creation command, a duplicate-processing safeguard such as an idempotency key is required.

### 2.3. Cacheable — Responses Can Be Stored for Reuse

`GET` is the method most commonly cached. Actual cacheability also depends on status codes, headers such as `Cache-Control`, `ETag`, `Last-Modified`, and `Vary`, cache configuration, and data sensitivity. `POST` is only cacheable under specific conditions and is far less common. Responses containing private data should never be cached by default.

| Method | Safe | Idempotent | Caching Under HTTP Semantics |
|---|---|---|---|
| `GET` | Yes | Yes | Cacheable |
| `POST` | No | Not guaranteed | Only under specific conditions |
| `PUT` | No | Yes | PUT responses are not cached |
| `PATCH` | No | Not guaranteed | PATCH responses are not cached by default; may have specific conditions |
| `DELETE` | No | Yes | DELETE responses are not cached |

These properties describe method semantics, not a guarantee that every implementation is automatically secure. The application must still authenticate, authorize, and validate data on every request.

## 3. GET — Reading a Resource Representation

`GET` asks the server to return the current representation of a resource or collection of resources. For example:

```http
GET /api/orders/42 HTTP/1.1
Host: shop.example.com
Accept: application/json
Authorization: Bearer <access-token>
```

A successful response typically looks like:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "42",
  "status": "PROCESSING",
  "total": 1250000,
  "currency": "VND"
}
```

### 3.1. Using GET for Queries, Filtering, and Pagination

Filtering, sorting, and pagination parameters are normally placed in the query string:

```http
GET /api/orders?status=PROCESSING&page=0&size=20&sort=createdAt,desc
```

The query string should express read conditions and enforce reasonable bounds. The server must limit `size`, the number of filter criteria, query complexity, and execution time to prevent a single read request from exhausting resources. For large or rapidly changing datasets, cursor pagination can be more stable than offset pagination.

GET should not use a request body to pass filters. GET body semantics are not consistently supported across intermediaries. If a query is complex enough to require a body, consider designing a search endpoint using `POST` with an explicitly documented read-only contract, or simplify the query criteria.

### 3.2. GET Must Remain Safe

Do not use GET for actions that modify business state. The following designs are dangerous:

```http
GET /api/orders/42/cancel
GET /api/users/17/enable
GET /api/payments/99/refund
```

These URLs can be triggered unintentionally by crawlers, link previews, browser prefetching, or scanning tools. Use an appropriate unsafe method instead, such as `POST` for a cancel/refund command or `PATCH` when updating a status representation per contract.

### 3.3. Protecting GET Data

GET still requires authentication and authorization. A caller with `order:read` permission must still only see orders within their scope. Object-level authorization must be enforced for every ID, including IDs in query parameters or nested paths.

Do not put access tokens, API keys, or secrets in URLs because URLs frequently appear in browser history, access logs, proxy logs, and analytics systems. Query parameters may contain personal or sensitive data; if URL sharing is not required, consider using the request body of an appropriate search endpoint or another mechanism.

For private responses, set cache headers explicitly—for example, `Cache-Control: private, no-store` when no cached copies should be stored. `ETag` and `If-None-Match` can be used to support caching or conditional reads for cacheable data. When the representation has not changed, the server can return `304 Not Modified` without resending the body.

Common status codes:

- `200 OK`: Read succeeded and a representation is included in the response.
- `206 Partial Content`: Returns part of the content via range requests, commonly used for file downloads.
- `304 Not Modified`: Representation unchanged per cache validators; no response body.
- `401 Unauthorized`: Missing or invalid authentication credentials.
- `403 Forbidden`: Authenticated, but access is denied by policy.
- `404 Not Found`: Resource does not exist, or the system intentionally conceals the existence of resources the caller cannot access.

## 4. POST — Submitting Data for Processing or Creating a Resource

`POST` asks the target resource to process the enclosed payload according to the semantics defined by that resource. A common use is submitting data to create a new resource in a collection:

```http
POST /api/orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access-token>

{
  "items": [
    { "productId": "P-100", "quantity": 2 }
  ],
  "deliveryAddressId": "ADDR-8"
}
```

If order creation succeeds, the server typically returns `201 Created`, a `Location` header pointing to the new resource, and optionally the representation:

```http
HTTP/1.1 201 Created
Location: /api/orders/42
Content-Type: application/json

{
  "id": "42",
  "status": "CREATED",
  "total": 1250000
}
```

### 4.1. POST Is Not Only for Creation

POST is also appropriate when sending a processing request to a resource, such as running a complex search, generating a report, or executing a business command. In such cases, clearly document what input the endpoint accepts, what effects it produces, and where results can be retrieved. For long-running tasks, you can return `202 Accepted` along with a task status URL; `202` only indicates that the request was accepted for processing, not that the work has completed.

### 4.2. POST Is Usually Not Idempotent: Preventing Duplicate Creation

If a client sends `POST /orders` twice, the server might create two orders. Automatic retries after a timeout can therefore produce duplicate records or transactions.

For critical operations, the API can support an `Idempotency-Key`:

```http
POST /api/payments HTTP/1.1
Idempotency-Key: 8c7e0b7d-5e9f-4c1d-9a9a-5a12b9f43a01
Content-Type: application/json

{
  "orderId": "42",
  "amount": 1250000,
  "currency": "VND"
}
```

The server stores the processing result associated with the key for a retention window and ensures that repeated requests with the same key do not trigger duplicate side effects. The design must define key scoping by caller/tenant, retention TTL, concurrent request handling, and behavior when the same key is sent with a different payload. An idempotency key does not replace authentication, authorization, or transaction validation.

### 4.3. Controlling Data and Permissions on POST

Do not bind the entire JSON payload directly to an entity and save it. Only accept fields the client is allowed to provide. For example, the client may submit `productId`, `quantity`, and `deliveryAddressId`; the server determines `customerId`, authoritative pricing, initial status, and tenant from trusted context.

Authorization must check both the creation permission and any referenced objects. A user might have `order:create` permission but must not be allowed to place an order on behalf of another customer or use a delivery address belonging to a different account. Validate pricing, inventory, quantity limits, and product status on the server side.

Common status codes:

- `201 Created`: Resource created successfully.
- `202 Accepted`: Request accepted for asynchronous processing; result not yet complete.
- `200 OK`: Processed successfully with a result representation.
- `204 No Content`: Processed successfully with no body returned.
- `400 Bad Request`: Malformed request syntax or data invalid per contract.
- `401 Unauthorized` / `403 Forbidden`: Authentication or authorization failed.
- `409 Conflict`: Conflicts with current state or business constraints.
- `422 Unprocessable Content`: Syntax and media type are understood, but content cannot be processed per the API's content/business rules.
- `429 Too Many Requests`: Rate limit or quota exceeded.

## 5. PUT — Creating or Replacing a Representation at the Target URI

`PUT` asks the server to create or replace the state of the resource identified by the target URI with the representation provided in the request, according to the API contract. For example:

```http
PUT /api/users/17/preferences HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "language": "vi",
  "timeZone": "Asia/Ho_Chi_Minh",
  "marketingEmails": false
}
```

In this example, the request supplies the complete representation of the preferences resource. If a field managed by the representation is omitted, the API must explicitly define whether that means a default value, null/empty, or a validation error—do not leave the client guessing.

### 5.1. PUT Typically Replaces the Entire Representation

Unlike PATCH, PUT generally expresses setting the resource's representation to the submitted content. If a client only intends to change one field, sending a PUT with a body missing the remaining fields can cause those fields to be cleared or reset to defaults. This is a common cause of data loss when clients treat PUT like a partial update.

Some APIs use PUT to create a resource at a client-chosen URI if the resource does not yet exist and policy permits it. When URIs are allocated by the server, POST to a collection is usually more natural. Whichever approach is chosen, responses and behavior when the resource already exists versus when it does not must be documented.

### 5.2. PUT Is Idempotent

Sending the same PUT multiple times must bring the target resource to the same desired state. For example, sending a PUT with the same preferences representation twice must not create two preference resources or repeat a business side effect such as sending two emails.

PUT is not safe because it requests a state change. A PUT endpoint still requires update authorization and full validation. Idempotency also does not remove the need to handle conflicts when multiple clients update the same resource concurrently.

### 5.3. Controlling Concurrent Updates with Preconditions

Suppose two clients both read the preferences version with ETag `"v7"`. Client A updates the language, and Client B updates the time zone. If both write the full representation without version checks, the later request can overwrite the earlier request's changes.

Clients can send `If-Match` so that the update only applies if the representation is still the version they read:

```http
PUT /api/users/17/preferences HTTP/1.1
If-Match: "v7"
Content-Type: application/json

{
  "language": "vi",
  "timeZone": "Asia/Ho_Chi_Minh",
  "marketingEmails": false
}
```

If the ETag no longer matches, the server returns `412 Precondition Failed` so the client can fetch the latest version and resolve the conflict. `409 Conflict` can be used for other business conflicts. Condition checking and data writing must be executed safely against race conditions.

Common status codes:

- `200 OK`: Replaced successfully and representation returned.
- `204 No Content`: Replaced successfully, no body returned.
- `201 Created`: New resource created at the target URI.
- `400 Bad Request` / `422 Unprocessable Content`: Invalid representation.
- `401 Unauthorized` / `403 Forbidden`: Insufficient authentication or update permission.
- `404 Not Found`: Target resource does not exist and the API does not support creation via PUT.
- `409 Conflict`: Conflicts with state or business rules.
- `412 Precondition Failed`: Precondition such as `If-Match` not satisfied.

## 6. PATCH — Applying Partial Changes

`PATCH` asks the server to apply a set of modifications to an existing resource. Unlike PUT, a PATCH body typically describes the changes to be made rather than the entire representation.

For example, the client only wants to change the delivery note:

```http
PATCH /api/orders/42 HTTP/1.1
Content-Type: application/merge-patch+json
Authorization: Bearer <access-token>

{
  "deliveryNote": "Deliver to reception desk"
}
```

The API must clearly publish which patch formats it supports. Two common formats are:

- **JSON Merge Patch** (`application/merge-patch+json`, RFC 7396): the object in the body is merged into the target; properties with a `null` value typically mean deleting the property. Arrays are normally replaced in full rather than merged element by element.
- **JSON Patch** (`application/json-patch+json`, RFC 6902): an ordered list of operations such as `add`, `remove`, `replace`, `move`, `copy`, and `test`, each specifying a path within the JSON document.

JSON Patch example:

```http
PATCH /api/users/17/preferences HTTP/1.1
Content-Type: application/json-patch+json

[
  { "op": "replace", "path": "/language", "value": "vi" },
  { "op": "replace", "path": "/marketingEmails", "value": false }
]
```

Do not accept arbitrary patch documents and apply them directly to entities. The server must allowlist modifiable paths/properties, validate types and values, verify per-property permissions, and reject fields such as `ownerId`, `tenantId`, `role`, `price`, or `approvalStatus` if the caller lacks specific privileges.

### 6.1. PATCH Is Not Idempotent by Default

A patch like `replace /status = "CANCELLED"` can be idempotent if executing it multiple times leaves the resource in the same state. Conversely, a patch that increments a quantity by one or appends an element to an array can produce a different effect each time it is sent. Therefore, you cannot assume every PATCH is safe to retry.

For patches that need protection against duplicate updates or conflicts, use an idempotency key per an explicit contract along with `If-Match`/ETag preconditions. The server should specify that patches are applied atomically: if one operation in a patch document fails, it must not leave behind a half-applied state unless the contract explicitly defines another mechanism.

### 6.2. PATCH and Business Rule Validation

Validation is not limited to checking individual fields in isolation. For example, changing `deliveryAddressId` must verify that the address belongs to the user; changing `quantity` must check inventory; transitioning `status` must follow the order's state machine. A field value can be type-valid yet invalid in the resource's current state.

Common status codes:

- `200 OK`: Updated successfully and new representation returned.
- `204 No Content`: Updated successfully, no body returned.
- `400 Bad Request` / `422 Unprocessable Content`: Invalid patch document or field values.
- `404 Not Found`: Target resource does not exist or is concealed per policy.
- `409 Conflict`: Patch conflicts with current state or business rules.
- `412 Precondition Failed`: Version precondition such as `If-Match` not satisfied.
- `415 Unsupported Media Type`: Patch format not supported.

## 7. DELETE — Requesting Resource Removal

`DELETE` asks the server to remove the association between the target URI and its current functionality, according to the system's resource model. For example:

```http
DELETE /api/orders/42 HTTP/1.1
Host: shop.example.com
Authorization: Bearer <access-token>
```

Business deletion does not necessarily mean immediate physical removal from the database. Systems may use soft deletes, mark items as cancelled, hide them from collections, or move them into an archival/retention workflow. The API should accurately reflect the outcome and ensure other endpoints do not continue granting access to deleted resources in violation of policy.

### 7.1. DELETE Is Idempotent

Sending the same DELETE multiple times must produce the same final effect: the resource is no longer available at that URI. Responses may differ between the first and subsequent calls. For example, the first call may return `204 No Content` and the next `404 Not Found`; this does not break idempotency.

DELETE is not safe because it requests a state change. Never perform deletions via GET. DELETE typically does not require a request body; the meaning of a body in DELETE is not consistently supported by intermediaries. If multiple conditions or a complex set of IDs must be passed, consider designing a command/batch endpoint using POST with a clear contract.

### 7.2. Authorization and Deletion Rules

Delete permissions typically carry greater impact than read permissions. Check both functional and object-level permissions; verify the caller belongs to the right tenant/owner; and check dependencies, state, retention, and audit requirements. For financial data or data subject to regulatory retention, deletion may need to be prohibited or turned into a controlled anonymization/archival workflow.

To prevent accidentally deleting a newer version, you can require `If-Match` with an ETag. If the resource changed since the client read it, return `412 Precondition Failed`. For asynchronous deletions or incomplete jobs, `202 Accepted` may be appropriate; for completed deletions with no body, `204 No Content` is commonly used; `200 OK` fits when returning a representation or processing result.

Common status codes:

- `204 No Content`: Deleted successfully, no body.
- `200 OK`: Deleted successfully and result/representation returned.
- `202 Accepted`: Deletion request accepted, processing not yet complete.
- `404 Not Found`: Resource does not exist or is not disclosed.
- `409 Conflict`: Cannot delete due to state or business constraints.
- `412 Precondition Failed`: Version precondition not satisfied.

## 8. Choosing Methods for Common Scenarios

The table below provides common design recommendations. Final decisions should be based on the actual resource model and business contract.

| Requirement | Usually Appropriate Method | Rationale |
|---|---|---|
| Read a single order | `GET /orders/{id}` | Retrieves a representation only |
| List orders with filters | `GET /orders?...` | Queries a collection; supports caching/pagination |
| Create a new order with a server-assigned ID | `POST /orders` | Collection handles creation and assigns a new URI |
| Create/set a representation at a client-known URI | `PUT /users/{id}/preferences` | Target and representation are explicitly specified |
| Replace all preferences data | `PUT /users/{id}/preferences` | Sets the target representation to the submitted content |
| Change only the delivery note | `PATCH /orders/{id}` | Applies a partial modification |
| Delete a saved address | `DELETE /addresses/{id}` | Requests removal of the resource at the URI |
| Submit a refund command | `POST /orders/{id}/refunds` | Creates a new business request/transaction; typically needs duplicate prevention |
| Complex search with a large body | `POST /orders/search` | Used when query strings are unsuitable; contract must state it causes no business state changes |

A common design mistake is using `POST` for every operation because controllers are easy to write, or using `PUT` for every update because a save endpoint already exists. That approach loses safe/idempotent semantics, makes it hard for clients to retry properly, and obscures security policies. Choose methods according to the effect requested by the client.

## 9. Consistent Status Codes, Headers, and Errors

The method specifies the type of operation; the status code describes the processing outcome. An API should use consistent status codes so clients can decide whether to display results, retry, or ask the user to resolve a conflict.

| Status | Typical Meaning |
|---|---|
| `200 OK` | Request succeeded; typically includes a response body |
| `201 Created` | Resource created successfully; should provide `Location` when appropriate |
| `202 Accepted` | Accepted for processing, not yet complete |
| `204 No Content` | Succeeded, no response body |
| `304 Not Modified` | Conditional GET; representation unchanged |
| `400 Bad Request` | Invalid request syntax or structure |
| `401 Unauthorized` | Missing or invalid authentication credentials; may include `WWW-Authenticate` |
| `403 Forbidden` | Authenticated, but lacking permission to perform the action |
| `404 Not Found` | Resource not found or intentionally concealed |
| `405 Method Not Allowed` | URI exists, but does not support that method; should return `Allow` |
| `409 Conflict` | Conflicts with current state or business constraints |
| `412 Precondition Failed` | Request condition such as `If-Match` not satisfied |
| `415 Unsupported Media Type` | Content-Type or patch format not supported |
| `422 Unprocessable Content` | Content understood, but does not meet processing rules |
| `429 Too Many Requests` | Rate limit exceeded; may include `Retry-After` |
| `500 Internal Server Error` | Unexpected server-side error; do not disclose internal details |

Important headers:

- `Content-Type`: Format of the representation or patch document in the request/response.
- `Accept`: Response formats the client can process.
- `Location`: URI of a newly created resource or task/status resource to access next.
- `ETag`: Version tag of a representation, supporting caching and conditional updates.
- `If-Match`: Requires processing only if the current version matches; useful for preventing concurrent overwrites.
- `If-None-Match`: Commonly used with GET to check whether a representation has changed.
- `Cache-Control`: Controls response caching.
- `Allow`: Lists supported methods when returning `405 Method Not Allowed`.
- `Retry-After`: Suggests when to retry, commonly used with `429` or certain temporary responses.

Never return stack traces, SQL statements, secrets, tokens, or another user's data in error responses. A unified error structure such as `type`, `title`, `status`, `detail`, and `instance` per Problem Details (RFC 9457) can be used, but `detail` should only contain information safe for the client.

## 10. Combining Methods with API Security

Choosing the right method is only the first step. Each endpoint must also enforce a security policy matching its impact.

### 10.1. Separate Permissions per Method

Read and write permissions must be separated. For example, `order:read` does not automatically grant `order:update` or `order:delete`. `POST /orders` requires order creation permission; `POST /orders/{id}/refunds` requires refund permission; `PATCH /orders/{id}` requires permission to modify allowed fields. Permissions must be checked on the server on every request rather than relying on the client hiding action buttons.

### 10.2. Object- and Property-Level Authorization

For any method accepting an ID, verify that the caller has permission on that specific object and tenant. Do not allow users to swap IDs in the URL to access someone else's data (BOLA/IDOR). For PUT/PATCH/POST, use request DTOs and field allowlists to prevent mass assignment; for GET, use response DTOs to avoid returning internal attributes. For DELETE, check state and dependencies before deleting.

### 10.3. Do Not Use GET to Bypass CSRF Protection

State-changing operations must use unsafe methods. If authentication relies on cookies, mutating methods such as POST, PUT, PATCH, and DELETE need CSRF protection suited to the architecture. `SameSite` is a supporting layer—do not assume tokens or origin checks are unnecessary in all cases. GET must remain safe so that prefetching and crawlers do not cause data mutations.

### 10.4. Guarding Against Retries and Race Conditions

POST for critical transactions should use an idempotency key or unique request identifier mechanism. PUT and DELETE are semantically idempotent but still require permission checks and version preconditions. PATCH must specify which operations are repeatable and how simultaneous updates are handled. Use ETag/`If-Match`, optimistic locking, or appropriate synchronization to avoid lost updates and invalid state transitions.

### 10.5. Support Only Necessary Methods

Endpoints should declare supported methods. Requests using disallowed methods must return `405 Method Not Allowed` and an `Allow` header where appropriate. Do not broadly enable methods the application does not use. If method override via headers or form fields is supported by a proxy or framework, understand the full request path and ensure the authentication layer, WAF, router, and application all interpret the same method.

## 11. Design Example for an Order Endpoint Group

Suppose a sales system supports reading, creating, editing notes, and cancelling orders. A contract could be designed as follows:

| Endpoint | Request Body | Primary Outcome | Suggested Permissions |
|---|---|---|---|
| `GET /orders/{id}` | None needed | `200` with order representation | `order:read` + permission on the order |
| `POST /orders` | Products, quantities, address | `201` + `Location` | `order:create` + permission on address/products |
| `PUT /orders/{id}` | Full replaceable representation | `200` or `204` | `order:replace` + permission on the order |
| `PATCH /orders/{id}` | Patch document for allowed fields | `200` or `204` | `order:update` + property/state permissions |
| `DELETE /orders/{id}` | Usually none needed | `204`, `202`, or documented result | `order:delete` + permission on the order + deletion conditions |
| `POST /orders/{id}/cancellations` | Cancellation reason if needed | `201` or `202` | `order:cancel` + state conditions |

Condensed Spring Boot controller example illustrating separation of methods and request models:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    @GetMapping("/{id}")
    @PreAuthorize("hasAuthority('order:read')")
    OrderResponse get(@PathVariable UUID id) {
        return orderService.getVisibleOrder(id);
    }

    @PostMapping
    @PreAuthorize("hasAuthority('order:create')")
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderResponse created = orderService.create(request);
        URI location = URI.create("/api/orders/" + created.id());
        return ResponseEntity.created(location).body(created);
    }

    @PatchMapping(path = "/{id}",
            consumes = "application/merge-patch+json")
    @PreAuthorize("hasAuthority('order:update')")
    ResponseEntity<OrderResponse> patch(
            @PathVariable UUID id,
            @RequestBody UpdateOrderNoteRequest request) {
        return ResponseEntity.ok(orderService.updateAllowedFields(id, request));
    }

    @DeleteMapping("/{id}")
    @PreAuthorize("hasAuthority('order:delete')")
    ResponseEntity<Void> delete(@PathVariable UUID id) {
        orderService.deleteIfAllowed(id);
        return ResponseEntity.noContent().build();
    }
}
```

This example illustrates controller structure; methods inside `orderService` must still verify permissions on the object, tenant, properties, and business state. The `@PreAuthorize` annotation only checks functional permissions and does not by itself prove the caller has access to a specific order. PATCH handling must also parse the exact media type and apply patches according to the published contract.

## 12. Endpoint Review Checklist

When reviewing an endpoint, verify the following questions:

- [ ] The URI clearly represents a resource or collection.
- [ ] The HTTP method accurately reflects the intent and business impact.
- [ ] GET only reads and does not trigger business state changes.
- [ ] PUT has a clear representation-replacement contract; PATCH specifies the patch format and the meaning of `null` or missing fields.
- [ ] POST defines retry handling and duplicate-creation prevention if its effect must not repeat.
- [ ] DELETE clearly documents logical/physical deletion, deletion conditions, and responses.
- [ ] Request DTOs accept only client-permitted fields; responses do not expose internal attributes.
- [ ] Authentication and separate functional permissions exist per method.
- [ ] Authorization checks are enforced on object, tenant, property, and business state.
- [ ] Validation covers size, type, value range, and data relationships.
- [ ] Concurrent updates are handled appropriately, e.g., via ETag/`If-Match` or optimistic locking.
- [ ] Status codes and headers are consistent; `405` includes `Allow` where appropriate.
- [ ] Caching is configured according to response sensitivity.
- [ ] Rate limits, quotas, and resource bounds match the endpoint's impact.
- [ ] Logs/audits are sufficient for investigation without recording tokens or unnecessary sensitive data.

## Conclusion

`GET` is for reading; `POST` submits data for processing or creates a resource; `PUT` sets the representation at the target URI; `PATCH` applies partial modifications; and `DELETE` requests resource removal. Properly understanding safe, idempotent, and cacheable semantics enables clients to retry, cache, and handle errors accurately. When methods are paired with authentication, function/object/property-level authorization, validation, and concurrency controls, the API gains a clearer contract and avoids many security flaws caused by inconsistent endpoint usage.
