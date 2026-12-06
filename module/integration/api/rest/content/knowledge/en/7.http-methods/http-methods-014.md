# Choosing methods by semantics rather than handler function names

## 1. Why do function names not determine the HTTP method?

In a REST API, a business operation might be named `getOrder()`, `saveOrder()`, `updateOrder()`, `submitPayment()`, or `cancelOrder()` in source code. However, **controller/service function names are internal implementation details**. When designing an HTTP contract, what must be decided is **what the client is requesting to happen to the resource and system state**.

For example, a function named `getInvoice()` might both fetch data and create a new invoice if none exists yet. That case is no longer a pure read operation; putting `GET /invoices/{id}` on this function can let browsers, link previewers, prefetchers, or crawlers accidentally trigger business logic.

Conversely, a function named `processSearch()` performing a query without mutating state can be exposed as `GET /products?query=java` if inputs fit the URI cleanly. There is no rule forcing `processX` functions to always use `POST`.

**Core principle:** choose the method from **the semantics of the HTTP request** (read, create/process, replace, partial update, delete) and the resource contract; name your functions clearly afterward.

This lesson belongs to the **HTTP Methods** section of the **INTEGRATION_API_REST** module. This knowledge underpins resource-oriented URI design, HTTP status codes, pagination, caching, idempotency, authentication/authorization, OpenAPI, and testing with Java/Spring or equivalent technologies.

### Learning objectives

After studying this lesson, you can:

1. Explain the difference between **handler function names** and **HTTP method semantics** for clients, gateways, proxies, and applications.
2. Choose `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, or `DELETE` from the **desired effect on the resource**.
3. Distinguish **safe**, **idempotent**, and **cacheable**; identify designs that break these properties.
4. Design semantically accurate URIs/responses/headers, including business operations that are not pure CRUD.
5. Verify contracts using request-replay, concurrent-modification, and caching scenarios.

## 2. Start from resources, not from controllers

A resource is a concept the API makes identifiable, such as an order, a refund request, a shopping cart, a shipping address, or a report export job. URIs **identify or select resource sets**; HTTP methods express **interaction intent** toward them.

Examples of resource design:

| Resource or collection | Illustrative URI | Semantics |
|---|---|---|
| Orders collection | `/orders` | Search, list, create order |
| A single order | `/orders/123` | View, replace/update, or delete when business rules permit |
| Order's refund requests collection | `/orders/123/refunds` | View or submit a new refund request |
| A refund request | `/refunds/rf-456` | Check status and processing outcome |
| Report export job | `/report-jobs/job-789` | Inspect background job created by an earlier request |
| Account avatar | `/users/42/avatar` | Read/replace a resource at a specific URI |

These paths are examples, not mandatory naming standards. Prefer stable nouns and understandable collection names; there is no need to embed Java method names into URIs.

Compare:

```text
Design coupled to function names:
POST /getOrder
POST /createOrder
POST /updateOrder
POST /deleteOrder

Design by resources and semantics:
GET    /orders/123
POST   /orders
PUT    /orders/123
PATCH  /orders/123
DELETE /orders/123
```

The second group lists only interactions **that might be supported**. Not every resource must permit every method. For instance, an accounting system may forbid `DELETE` on issued invoices and provide a regulated cancellation workflow instead of erasing historical data.

## 3. Standard semantics of key HTTP methods

| Method | Typical intent | Safe? | Idempotent by method semantics? | Cacheability |
|---|---|---|---|---|
| **GET** | Retrieve resource representation without requesting state change | Yes | Yes | Typically cacheable per metadata and policy |
| **HEAD** | Retrieve metadata like GET without response body | Yes | Yes | Governed by HTTP cache rules |
| **POST** | Request target resource to process representation; often creates child resource or starts task | No | Not guaranteed | Cacheable under specific HTTP conditions, though practical support is limited |
| **PUT** | Create/replace state of resource at known URI with sent representation | No | Yes | PUT responses are not cached like GET responses |
| **PATCH** | Apply change set described in request | No | Not guaranteed; can be designed idempotent | Response cacheable under specific conditions; never assume by default |
| **DELETE** | Request removing association/functionality of target resource per contract | No | Yes | DELETE responses are not cached |
| **OPTIONS** | Query communication capabilities/supported methods, often seen in CORS preflight | Yes | Yes | Depends on context and specific caching mechanisms |

HTTP also defines `TRACE` and `CONNECT` for specialized protocol purposes. They are not typical choices for business REST endpoints.

### What does Safe mean?

A **safe** method indicates the client requests essentially **read-only** behavior. The server may write access logs, metrics, or ancillary internal effects not requested by the client; that does not change the safe intent. However, **creating orders, charging money, sending emails, consuming quota, or cancelling resources upon request** must never be hidden under `GET` or `HEAD`.

Safety matters because clients, browsers, crawlers, link previewers, caches, and proxies may proactively fetch or retry read methods in ways they should not for state-changing requests.

### What does Idempotent mean?

A method is **idempotent** when executing the same request multiple times has the **same intended effect on server state as executing it once**. That **does not require**:

- Returning the same HTTP status code or identical content every time.
- Generating zero logs, metrics, or supporting technical events.
- Preventing other requests from changing state between two calls.

For example, `DELETE /sessions/s1` may return `204 No Content` the first time and `404 Not Found` the second time once the session is gone. Two different responses, yet the desired state "session is no longer active" remains the same.

Conversely, `POST /payments` can create **two distinct transactions** on two identical requests, so it is not inherently idempotent. When business logic requires preventing duplicate transactions, add an idempotency mechanism with a clear contract.

### What does Cacheable mean?

Cacheability depends on **method semantics**, status codes, headers (`Cache-Control`, `ETag`, `Vary`, etc.), privacy policies, and actual cache behavior. Never infer "GET is always cached" or "POST is never cached."

In particular, responses containing personal data require examining private client caches, shared caches, and authentication requirements; misconfigured caching can leak another user's data. Caching `POST` responses carries strict protocol conditions and should not be assumed by default in everyday REST designs.

## 4. Method selection decision tree

```mermaid
flowchart TD
    Q[What does the client want to do with the resource?] --> R{Read information only?}
    R -->|Yes| H{Need metadata only?}
    H -->|Yes| HEAD[HEAD]
    H -->|No| GET[GET]
    R -->|No| D{Request removing resource?}
    D -->|Yes| DELETE[DELETE]
    D -->|No| REP{Client knows target URI and sends full replacement state?}
    REP -->|Yes| PUT[PUT]
    REP -->|No| PART{Client sends a change set for existing resource?}
    PART -->|Yes| PATCH[PATCH]
    PART -->|No| POST[POST to create child resource or execute processing per contract]
```

This diagram is a **design heuristic**, not a substitute for business rules. For example:

- Client knows the target URI but only wants to increment a value by 1: that is an arithmetic mutation, fitting `PATCH` with an operation-defined patch format, or a `POST` for a dedicated business resource. Do not disguise it as `PUT` since a complete target state is not sent.
- Client "deletes" a business record whose history must stay intact: this may be a cancellation or deactivation request, so consider `PATCH`ing status or creating a `POST /.../cancellations` resource instead of assuming `DELETE` always fits.
- A search API with expressions too large or sensitive for query strings may use `POST` to process the query per contract; accept differences in caching/semantics and document why.

**The question to ask is not "what is this function named?" but "what must a compliant HTTP client understand when sending this request?"**

## 5. GET and HEAD: reading data, searching, and metadata

### GET should be a true read operation

Example:

```http
GET /orders/123 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-123-v7"
Cache-Control: private, no-cache

{"id":"123","status":"CONFIRMED","totalMinor":850000}
```

Headers in the example are illustrative; `Cache-Control: private, no-cache` allows storage in private caches while requiring revalidation before reuse, not "forbid storage." If data truly must never be stored, use a policy like `no-store` per security needs.

Read operations also routinely use `GET` with filtering, sorting, or pagination:

```text
GET /orders?status=CONFIRMED&page=2&size=20
GET /products?query=usb-c&sort=price,asc
GET /reports/2026-11?format=csv
```

Page numbers, cursors, filters, and sorts are query parameters; they do not turn `GET` into `POST`. Choose pagination style by data stability and query scale; pagination does not depend on whether code names the function `findAllOrders` or `searchOrders`.

### HEAD for reading metadata without downloading the body

`HEAD /files/manual.pdf` can check whether a resource exists, fetch `Content-Type`, `ETag`, or cache metadata. A `HEAD` response has no body content, even when the corresponding `GET` returns a large file.

Servers should send headers corresponding to `GET` where appropriate. Certain headers dependent on content generation (e.g., length info in some cases) may be omitted per HTTP rules; never assume every system returns byte-identical header sets for `GET` and `HEAD`.

### Avoid state-changing operations via GET

These designs are flawed:

```text
GET /sendVerificationEmail?userId=42
GET /orders/123/cancel
GET /wallet/withdraw?amount=100000
GET /products/9?decreaseStock=1
```

If sending emails, cancelling orders, withdrawing funds, or decreasing stock are effects **requested by the client**, they do not belong in `GET`. Replace them with business resources using `POST`, controlled state updates via `PATCH`, or another mechanism suited to the purpose.

## 6. POST: creating child resources or requesting processing

### Creating resources with server-assigned URIs

`POST /orders` is typically used when the client submits creation data and **the server assigns the identifier**.

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: Bearer <access-token>

{"customerId":"42","items":[{"sku":"A1","quantity":2}]}
```

```http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":"123","status":"PENDING"}
```

`201 Created` indicates one or more resources were created successfully; `Location` typically points to the primary newly created resource. Not every `POST` must create a resource or return `201`: the server may process a request, perform a business update, or launch a background process.

### Non-CRUD business commands

A "partial refund for an order" flow creates a **refund request** with its own ID, status, and history:

```text
POST /orders/123/refunds
GET  /refunds/rf-456
```

A report export job taking several minutes:

```http
POST /report-jobs HTTP/1.1
Content-Type: application/json

{"reportType":"monthly-sales","month":"2026-10"}
```

```http
HTTP/1.1 202 Accepted
Location: /report-jobs/job-789
Content-Type: application/json

{"id":"job-789","status":"QUEUED"}
```

`202 Accepted` means the request was accepted for processing yet **completion is not yet guaranteed**. Clients can track the job resource via `GET /report-jobs/job-789`. Never promise report creation succeeded while the job is still running.

If the business flow is truly **moving a resource to a new state**, consider `PATCH` with concurrency preconditions; if the flow involves events, auditing, asynchronous outcomes, or multi-step orchestration, modeling a **request resource** with `POST` can be clearer.

### Idempotency keys for POST

Real networks experience timeouts and retries. If a client submits a payment, the server processes it, and the response is lost, the client may resend. `POST` does not prevent double execution on its own.

An application contract may require:

```http
POST /payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: checkout-abc-001

{"orderId":"123","amountMinor":850000,"currency":"VND"}
```

Server handlers need rules:

1. Bind business keys to **principal/tenant + operation + idempotency key**, preventing different users from colliding on the same key.
2. Store a hash/canonical structure of the request along with the executed result or in-progress status.
3. On resend with **the same key and valid matching content**, return the outcome matching the original operation per contract without creating a second transaction.
4. On **same key with different content**, return a conflict or key-constraint error per contract; never silently treat it as a different transaction.
5. Specify key retention duration, retry policy, in-flight handling, and crash recovery so side effects do not re-run.

`Idempotency-Key` is a mechanism in the **application contract** that may be standardized or supported differently across APIs; adding the header alone **does not automatically make an operation idempotent**. Durable state storage and proper transaction design are required, especially with external payment gateways.

## 7. PUT: creating or replacing resource state at a specific URI

`PUT` expresses the intent to set the state of the **target resource** to the representation sent by the client. When the application allows creation at client-specified URIs, `PUT` can create an absent resource; when replacing an existing resource, `PUT` usually returns `200 OK` with a body or `204 No Content`. If creating at the target URI, a successful response should return `201 Created`.

Example: a client manages the desired state of device configuration `/devices/d-8/configuration`.

```http
PUT /devices/d-8/configuration HTTP/1.1
Content-Type: application/json
If-Match: "cfg-v3"

{"timezone":"Asia/Ho_Chi_Minh","alertsEnabled":true,"samplingSeconds":60}
```

The contract makes clear this is a **complete description of fields the client is allowed to manage**. Server-generated fields such as `createdAt`, system keys, version numbers, or internal metadata may be outside the client-controlled representation; never erase them arbitrarily when processing `PUT`.

### PUT and idempotency

Sending the same representation to set `alertsEnabled = true` multiple times produces the same desired state. Hence `PUT` carries idempotent semantics.

Conversely:

```text
PUT /counters/visits/increment
{"by":1}
```

This is an **increment** command rather than a state replacement, so it misrepresents `PUT` semantics; repeating the request can increment multiple times. Remodel it as setting a target value with concurrency control, or an appropriate operation resource using `POST`.

### PUT differs from PATCH in "target state" vs. "change set"

- `PUT`: "After this request, the target resource's state should match the representation I sent."
- `PATCH`: "Apply the changes described by this patch document to the target resource."

Never use `PUT` with partial payloads while implicitly defining "update only the sent fields." That leaves clients unsure whether omitted fields get deleted, kept, or defaulted. When only a subset of fields should update, `PATCH` with a clear format and rules is usually easier to understand.

## 8. PATCH: partial changes and contention control

An API updating an account's notification email setting may accept a patch:

```http
PATCH /users/42/preferences HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "prefs-v5"

{"notifications":{"email":false}}
```

**JSON Merge Patch** (`application/merge-patch+json`) expresses changes by JSON structure: supplied fields generally replace/recursively merge, absent fields remain intact, and `null` usually requests deleting the member. Thus, if business rules must distinguish **setting a field to null** from **deleting a field**, consider another patch format or a clearer contract.

**JSON Patch** (`application/json-patch+json`) is a list of operations such as `add`, `remove`, `replace`, `move`, `copy`, and `test`:

```http
PATCH /users/42/preferences HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "prefs-v5"

[
  {"op":"replace","path":"/notifications/email","value":false}
]
```

For operations depending on prior state, repeating the same `PATCH` can yield different results or fail. For instance, `add` into an array position can keep inserting duplicate items if reapplied. **PATCH is not idempotent by default**, even though individual patch requests can be designed with idempotent outcomes.

### Preventing lost updates with ETag/If-Match

Suppose two people read an order at version 7:

1. A edits the shipping address and writes version 8.
2. B resends data read at version 7, accidentally overwriting A's change.

With optimistic concurrency, `GET` responses include `ETag: "order-v7"`. When writing, the client sends `If-Match: "order-v7"`.

- If the server finds the current representation still satisfies the precondition, it applies the change and returns a new ETag.
- If mismatched, the server returns `412 Precondition Failed` per the header precondition, prompting the client to fetch fresh state and resolve the conflict.
- If the server requires conditional update requests and the client omitted the header, it can return `428 Precondition Required`.

Note: **ETag is not necessarily a visible version number**, and `If-Match` usually needs a strong validator suited to preventing lost updates. Atomicity between precondition evaluation and update must be enforced at the storage/transaction layer; checking ETag in the controller and writing afterward without locks/version checks cannot stop race conditions.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as REST API
    participant D as Database
    A->>S: GET /orders/123
    S-->>A: 200, ETag v7
    B->>S: GET /orders/123
    S-->>B: 200, ETag v7
    A->>S: PATCH, If-Match v7
    S->>D: Update atomically if version = 7
    D-->>S: Success, version = 8
    S-->>A: 200, ETag v8
    B->>S: PATCH, If-Match v7
    S->>D: Update atomically if version = 7
    D-->>S: Version mismatch
    S-->>B: 412 Precondition Failed
```

`409 Conflict` also has its own role for **business-state conflicts** such as attempting to cancel an already delivered order. When an `If-Match` precondition no longer holds, `412` expresses that failure more accurately.

## 9. DELETE: requesting resource removal, not necessarily physical erasure

`DELETE /sessions/s-123` expresses that the client requests revoking the association/functionality of the resource at the target URI. The server may physically delete, mark inactive, or enter a deletion workflow per policy; the contract must state the observable effect clients see.

Typical success status codes:

- `204 No Content` when completed and no response body is sent.
- `200 OK` when returning a result representation is desired.
- `202 Accepted` if the deletion request was accepted and will run asynchronously.

After deletion, `GET` on the URI usually returns `404 Not Found` or `410 Gone` if the server wants to signal permanent removal and has grounds to know it; there is no mandatory rule that every deletion returns `410`.

### Idempotency of DELETE

Resending `DELETE /sessions/s-123` must not delete **a different session** or charge extra fees. The second response may differ from the first (`204`, `404`, or another contracted behavior), yet the goal of removing that session is satisfied.

If `deleteOrder(id)` actually **creates another cancellation fee on every call**, that behavior cannot be treated as an idempotent `DELETE`. Separate business semantics and design duplicate-handling protections.

### Do not delete data when business requires an audit trail

In finance, cancelling a transaction/invoice typically needs preserving history, recording reasons, and tracking actors. A resource like:

```text
POST /orders/123/cancellations
{"reason":"CUSTOMER_REQUEST"}

GET /orders/123/cancellations/c-100
```

expresses **a cancellation request** better than `DELETE /orders/123`. Model selection rests on published behavior, auditing, and business state, not on a function named `cancelOrder`.

## 10. Do not equate CRUD operations with HTTP methods mechanically

The CRUD → POST/GET/PUT/DELETE mapping table helps only at an introductory level. Real REST APIs have richer business behavior:

| Client intent | Suggested URI + method | Why? |
|---|---|---|
| View an order | `GET /orders/123` | Retrieve representation, requests no change |
| Find orders by status | `GET /orders?status=PAID` | Retrieve filtered list |
| Create new order, server assigns ID | `POST /orders` | Create child resource under collection |
| Replace entire saved address at fixed URI | `PUT /users/42/shipping-address` | Set target resource state |
| Change only contact phone number | `PATCH /users/42` | Partial change |
| Delete login session | `DELETE /sessions/s-123` | Remove identified resource |
| Submit refund request | `POST /orders/123/refunds` | Create business request with status and ID |
| Create report export job | `POST /report-jobs` | Server creates job, usually background processed |
| Check job status | `GET /report-jobs/job-789` | Read current state |
| Stop subscription by changing status | `PATCH /subscriptions/sub-9` | Partial change if contract permits |
| Create subscription state-change command with workflow/audit | `POST /subscriptions/sub-9/change-requests` | Create change-request resource |

A "set new password" operation may also need checking the old password, tokens, or a dedicated auth flow; a resource URI alone does not solve security concerns.

**URI and method models must clarify the contract**, without necessarily banning every "operation" noun. Processes like `refunds`, `cancellations`, or `report-jobs` make useful resources because they carry their own identifiers, states, and lifecycles.

## 11. Why does picking the wrong method cause real bugs?

### 11.1 Prefetching, crawlers, and caches accidentally trigger side effects

A "Cancel order" button as a hyperlink `GET /orders/123/cancel` can be fetched automatically by link previewers, crawlers, or plugins. If GET actually cancels orders, legitimate client behavior becomes the cause of unintended business mutations.

**Fix:** use unsafe requests for mutations and apply authentication/CSRF checks matching your auth scheme; require explicit confirmation for critical actions when appropriate.

### 11.2 Retries and network failures

HTTP clients, gateways, or SDKs may rely on idempotency to decide automatic retry behavior. A `PUT` designed as "increase balance by 100" can execute repeatedly when responses drop; the method name cannot rescue a broken implementation.

**Fix:** preserve idempotent semantics of `PUT`/`DELETE`; for transactional `POST`, add idempotency keys and durable server-side handling.

### 11.3 Contracts become hard to document

If every endpoint is `POST /executeSomething`, OpenAPI struggles to convey differences between reads and mutations. Caching, conditional requests, per-method monitoring, and client tooling also lose effectiveness.

**Fix:** model resources and HTTP semantics before writing controllers, documenting requests, responses, statuses, and headers explicitly.

### 11.4 Misunderstood authorization

`GET` is not automatically "public," and `POST` is not automatically "safer." Every operation needs user- and resource-level authorization; data mutations need additional business checks.

**Fix:** enforce permissions by resource and action, not just URL prefixes or HTTP methods. A user permitted to view an order is not necessarily permitted to edit, delete, or refund it.

### 11.5 Uncontrolled concurrent updates

Two valid `PUT` or `PATCH` calls can still overwrite each other when clients hold stale snapshots. Idempotency differs from concurrency control.

**Fix:** use ETag/`If-Match`, optimistic locking, or equivalent consistency controls at the storage layer.

## 12. Status codes, headers, and methods must work together

| Scenario | Common response | Notes |
|---|---|---|
| `GET` finds resource | `200 OK` + body | May include ETag/Cache-Control |
| `GET` with matching `If-None-Match` | `304 Not Modified` | No response body; permits using cached representation |
| `HEAD` succeeds | `200 OK`, no body | Headers describe resource |
| `POST` creates resource synchronously | `201 Created` + `Location` | Resource created; may return representation |
| `POST` accepts background processing | `202 Accepted` | Needs instructions to track outcome |
| `PUT` creates new resource at target URI | `201 Created` | When contract permits creation |
| `PUT` replaces existing resource | `200 OK` or `204 No Content` | Depends on returning a body |
| `PATCH` updates successfully | `200 OK` or `204 No Content` | Depends on returning a body |
| `DELETE` completes, no body | `204 No Content` | Do not return body with 204 |
| Resource URI does not exist | `404 Not Found` | Can use 410 when known permanently gone |
| Method unsupported by endpoint | `405 Method Not Allowed` + `Allow` | Distinguish from 404 of nonexistent URI |
| Payload media type unsupported | `415 Unsupported Media Type` | E.g., sending JSON Merge Patch to JSON-Patch-only endpoint |
| Invalid request syntax | `400 Bad Request` | Malformed JSON or structurally invalid request |
| Syntactically valid content violating business rules | `422 Unprocessable Content` or `409 Conflict` by error type | Choose and document consistently |
| `If-Match` precondition fails | `412 Precondition Failed` | Distinct from invalid input data errors |
| Mandatory precondition omitted by client | `428 Precondition Required` | API-dependent policy |
| Lacks valid authentication | `401 Unauthorized` | Usually includes matching auth challenge |
| Authenticated yet unauthorized | `403 Forbidden` | May mask resource with 404 per policy |
| Rate limit exceeded | `429 Too Many Requests` | May include `Retry-After` |

Status codes are part of the **HTTP contract**, not chosen to match function-naming preferences. Never return `200 OK` with `{"error":"not found"}` for every failure: clients, observability, and caches will misread it as a successful response.

**Frequently overlooked header details:**

- `Allow` on `405` tells clients which methods the resource supports.
- `Location` after `201` points to the new resource; after `202` typically directs to the tracking resource when using a job model.
- `ETag` and `If-Match` collaborate to prevent stale overwrites; `If-None-Match` supports conditional GET.
- `Accept-Patch` can advertise supported patch types; if supporting two different formats, document syntax and semantics of each.
- `Cache-Control`, `Vary`, and related headers must be designed alongside data policy, never enabling caching haphazardly.

## 13. Distinguishing idempotency from transaction isolation

Consider `POST /payments` creating a payment and `PUT /orders/123` replacing order data. Both may cross unreliable networks.

| Issue | What idempotency solves | What it does NOT solve by itself |
|---|---|---|
| Client retries same request | Reduces/eliminates **repeating intended effects** when implemented properly | Does not guarantee identical response bytes or status |
| Concurrent updates | Can keep one repeated operation from multiplying effects | Does not prevent **lost updates** between two different requests |
| Multiple systems | Prevents duplicates across one business boundary | Does not create ACID transactions across DB/payment providers |
| External side effects | Can deduplicate by idempotency key if integrated properly | Cannot "undo" emails/transfers that already happened |
| Caching | Does not determine whether responses are cacheable | Requires dedicated caching policies |

For instance, `PUT` "replace whole configuration with A" remains idempotent for one repeated request, yet if two clients sequentially send states A and B, the later client can overwrite the earlier one without concurrency control. Thus **idempotency** and **optimistic concurrency** solve two distinct problems.

## 14. Implementing in Java/Spring: route by resource

Spring MVC uses annotations to map methods and URIs. Java method names can change without affecting the contract, as long as annotations, behavior, requests/responses, and compatibility policies stay right.

Illustrative controller for `GET`, `POST`, `PUT`, `PATCH`, and `DELETE` on an order resource:

```java
import com.fasterxml.jackson.databind.JsonNode;
import java.net.URI;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> findOne(@PathVariable UUID id) {
        OrderView order = service.find(id); // 404 if not found
        return ResponseEntity.ok()
                .eTag(order.etag())
                .body(order);
    }

    @PostMapping
    ResponseEntity<OrderView> createNew(
            @RequestBody CreateOrderRequest input) {
        OrderView created = service.create(input);
        return ResponseEntity
                .created(URI.create("/orders/" + created.id()))
                .body(created);
    }

    @PutMapping("/{id}")
    ResponseEntity<OrderView> overwrite(
            @PathVariable UUID id,
            @RequestHeader("If-Match") String expectedEtag,
            @RequestBody ReplaceOrderRequest input) {
        OrderView updated = service.replace(id, input, expectedEtag);
        return ResponseEntity.ok()
                .eTag(updated.etag())
                .body(updated);
    }

    @PatchMapping(
            path = "/{id}",
            consumes = "application/merge-patch+json")
    ResponseEntity<OrderView> applyChanges(
            @PathVariable UUID id,
            @RequestHeader("If-Match") String expectedEtag,
            @RequestBody JsonNode patch) {
        OrderView updated = service.patch(id, patch, expectedEtag);
        return ResponseEntity.ok()
                .eTag(updated.etag())
                .body(updated);
    }

    @DeleteMapping("/{id}")
    ResponseEntity<Void> remove(@PathVariable UUID id) {
        service.delete(id);
        return ResponseEntity.noContent().build();
    }
}
```

**Limits of this example:** `OrderService` and types `OrderView`, `CreateOrderRequest`, `ReplaceOrderRequest` are application contracts to define; this snippet **is not a complete API to copy and run directly**. For production use, handle at least:

- Authentication, authorization by order owner/tenant; input validation and business rules.
- Mapping exceptions to accurate statuses (`404`, `409`, `412`, `422`, etc.), rather than letting all errors return `500`.
- Blocking unwanted modifications when `PUT` or `PATCH` touches server-managed fields.
- Checking `If-Match` and persisting changes **atomically** by database version.
- Preventing `DELETE` from causing harmful repeated side effects; if orders need audit trails, expose a cancellation resource rather than deleting.
- Defining supported patch formats and validating editable paths/fields.

Method names `findOne`, `createNew`, `overwrite`, `applyChanges`, `remove` can freely change; **the client contract lies in annotations and business behavior**, not Java method names.

### Don't use @PostMapping for everything because it's "easy to code"

The following works at the HTTP transport level yet loses resource semantics:

```java
@PostMapping("/getOrder")
OrderView getOrder(@RequestBody IdRequest request) {
    return service.find(request.id());
}
```

If the request only reads by ID without special constraints, use `@GetMapping("/{id}")`. When complex search structures cannot reasonably travel in a URI, `POST` remains an option to consider; document the rationale in the contract.

## 15. Using OpenAPI to express intent to clients

OpenAPI documents can specify each method/URI, responses, headers, and media types. The following **excerpt** illustrates intent; it lacks full schemas/security needed for a complete OpenAPI document:

```yaml
paths:
  /orders:
    get:
      summary: "List orders the user is permitted to view"
      parameters:
        - name: status
          in: query
          required: false
          schema:
            type: string
      responses:
        "200":
          description: "Order list"
    post:
      summary: "Create a new order"
      responses:
        "201":
          description: "Order created"
          headers:
            Location:
              description: "URI of the new order"
              schema:
                type: string

  /orders/{orderId}:
    get:
      summary: "Get an order"
      responses:
        "200":
          description: "Order representation"
        "404":
          description: "Not found or not disclosed"
    put:
      summary: "Replace manageable representation"
      responses:
        "200":
          description: "Replacement succeeded"
        "412":
          description: "If-Match mismatch"
    patch:
      summary: "Apply JSON Merge Patch"
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
      responses:
        "200":
          description: "Update succeeded"
        "412":
          description: "If-Match mismatch"
    delete:
      summary: "Delete resource if policy permits"
      responses:
        "204":
          description: "No content returned"
```

To make the document genuinely usable, add the `orderId` path parameter, data schemas, `requestBody` for `POST/PUT`, security schemes, error responses, and conditional headers per your team's OpenAPI version. Most importantly, **documentation and implementation must stay aligned**. Never document `PUT` as "full replacement" while the implementation updates only fields present in the payload.

## 16. Testing HTTP semantics: verify behavior, not just code 200

REST API testing should cover **effects on resources**, **responses**, **headers**, **permissions**, and **repeatability**. Calling an endpoint once and expecting `200` does not prove the contract is sound.

### Test matrix

| Scenario | Behavior to observe | Bug classes caught |
|---|---|---|
| Call `GET /orders/123` multiple times | Does not create/transition order on read request | GET with side effects |
| Call `HEAD` | Matching status/headers; no response body | Broken HEAD semantics |
| `POST /orders` succeeds | New resource exists; `201` and matching `Location` | Unclear created resource |
| Retry transactional `POST` with same idempotency key | Does not create second transaction per contract | Duplicate payment/order |
| Same key with different payload | Returns contract error, never silently reuses | Flawed deduplication |
| Resend same `PUT` with no intervening edits | Desired state does not accumulate up/down | Non-idempotent PUT |
| `PUT` missing fields from full representation | Applies defined replacement rules, no silent partial merge | Using PUT as PATCH |
| `PATCH` edits one field | Unrelated fields remain intact per rules | Broken partial update |
| `PUT/PATCH` with stale `If-Match` | `412`, data not overwritten | Lost update |
| Send `DELETE` second time | Resource remains inactive; no repeated side effects | Non-idempotent DELETE |
| Send unsupported method | `405` and appropriate `Allow` | Catch-all route accepting every method |
| Cross-tenant user edits order | `403` or `404` per policy; data unchanged | Missing authorization |
| `GET` with matching `If-None-Match` | `304`, returns no body | Broken conditional GET |

### Spring MockMvc example

Test snippet exercising an existing controller to verify **observable HTTP semantics**:

```java
mockMvc.perform(get("/orders/{id}", orderId))
        .andExpect(status().isOk())
        .andExpect(header().exists("ETag"))
        .andExpect(jsonPath("$.id").value(orderId.toString()));

mockMvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(createOrderJson))
        .andExpect(status().isCreated())
        .andExpect(header().string(
                "Location", org.hamcrest.Matchers.startsWith("/orders/")));

mockMvc.perform(patch("/orders/{id}", orderId)
                .header("If-Match", "\"stale-version\"")
                .contentType("application/merge-patch+json")
                .content("{\"status\":\"CONFIRMED\"}"))
        .andExpect(status().isPreconditionFailed());
```

The test assumes the application supplies `mockMvc`, `orderId`, `createOrderJson`, stubs/services, and matching ETag responses. Beyond response checks, assert repository state or side-effect spies to prove a `GET` leaves orders unchanged, a keyed `POST` does not duplicate transactions, and a `412` actually prevented writing.

### One especially important test: concurrent conflict

1. Create a resource at version v1; two clients read the same ETag.
2. Client A updates with `If-Match: v1`; receives ETag v2.
3. Client B attempts updating with `If-Match: v1`; must receive `412`.
4. Re-read the resource and verify A's change persists.
5. Run concurrently across many iterations to catch races; version checks must sit inside the same atomic database update.

## 17. Common misconceptions and rebuttals

| Misconception | Why is it wrong? | Right way to think |
|---|---|---|
| "Function named `getX` means use GET." | The function might create resources or secretly send emails | Examine the effect the client **requests**, not the name |
| "GET must always return 200." | Can be `304`, `404`, `403`, `206`, or another error | Status reflects outcome and preconditions |
| "POST is always for creation." | POST can start processing, create jobs, or submit action requests | Target resource processes representation per contract |
| "PUT is only for updates." | PUT can create a resource at the target URI if contract permits | PUT sets state at a specified URI |
| "PUT and PATCH differ by having an ID or not." | Both typically target a single resource's URI | They differ by **replacement** vs. **change set** |
| "PATCH is always idempotent." | Some repeated patch ops can increment/insert again | Inspect the semantics of each patch document |
| "DELETE idempotent means the second call must be 204." | Idempotency governs intended effect, not forcing identical status | `404` on the next call can still be right |
| "Having an idempotency key guarantees payment runs once." | Headers do not replace persistence/reconciliation and retry logic | Implement durable transactions and deduplication |
| "POST is more secure than GET because it has a body." | Security depends on auth, authorization, CSRF, validation | Security controls are orthogonal to method |
| "Status 200 means the contract succeeded." | Response may violate semantics, body, or side effects | Inspect resource state and protocol |
| "Methods don't affect caching or retries." | HTTP intermediaries rely on method semantics | Pick the right method so clients understand properly |

## 18. Practice exercise: fixing a REST API using POST for every function

Suppose a shipping system currently has:

```text
POST /getShipment
POST /searchShipments
POST /addShipment
POST /editShipmentAddress
POST /markShipmentDelivered
POST /deleteShipment
POST /downloadShipmentLabel
POST /requestReturn
```

### Task

Redesign URIs/methods around resources; explain each choice in terms of safe/idempotent properties and business effects. State when conditional requests or idempotency keys are needed. Do not assume every flow may physically delete data.

### One reasonable design

| Legacy endpoint | Proposed endpoint | Rationale |
|---|---|---|
| `POST /getShipment` | `GET /shipments/{id}` | Read a single shipment |
| `POST /searchShipments` | `GET /shipments?status=IN_TRANSIT&page=1` | Query list by filters fitting in URI |
| `POST /addShipment` | `POST /shipments` | Create shipment; server assigns ID |
| `POST /editShipmentAddress` | `PATCH /shipments/{id}` | Modify only an editable subset of fields |
| `POST /markShipmentDelivered` | `PATCH /shipments/{id}` or `POST /shipments/{id}/delivery-confirmations` | If merely setting status, PATCH; if confirmation needs ID, evidence, and workflow, create confirmation resource |
| `POST /deleteShipment` | `DELETE /shipments/{id}` or `POST /shipments/{id}/cancellations` | If truly removing resource, DELETE; if cancelling with audit, cancellation-request resource |
| `POST /downloadShipmentLabel` | `GET /shipments/{id}/label` | Download existing file, read-only |
| `POST /requestReturn` | `POST /shipments/{id}/returns` | Create return request with status, ID, and audit |

**Note on shipping labels:** If `downloadShipmentLabel` actually **generates a label, allocates a tracking number, or bills on first call**, do not assume it is GET. Use `POST /shipments/{id}/labels` to create the label resource, then `GET /shipments/{id}/labels/{labelId}` to download. Actual behavior is the deciding factor.

### Extension questions

1. For `POST /shipments/{id}/returns`, the network times out after the server creates the request. How do you handle retries without creating two return requests?
2. Two staff members edit the address concurrently via `PATCH`. Which headers and storage conditions prevent overwrites?
3. A client calls `GET /shipments/{id}/label` before the label is generated. Should it silently create the label or return a not-ready status and provide a separate creation flow?
4. If you only want to hide a shipment from display while retaining history for audits, should you use `DELETE`? What depends on the contract?
5. A search API has huge JSON queries tens of KB in size. When should you use `POST /shipment-searches` or a clearly documented POST search endpoint instead of `GET`?
6. Configuring proxy caches for per-customer labels requires checking which factors to avoid leaking info across users?

## 19. Pre-release REST API review checklist

- [ ] URIs describe resources/collections, uncoupled from Java method names.
- [ ] `GET` and `HEAD` carry no client-requested business side effects.
- [ ] `POST` is used properly for creating child resources or processing requests; responses distinguish completed from in-progress.
- [ ] `PUT` sets resource state at a known URI, never implemented as increment/accumulation.
- [ ] `PATCH` has documented media types and patch semantics; clarifies omitted fields, `null`, and repeated mutations.
- [ ] `DELETE` expresses removing the resource per contract; never triggers unchecked repeated fees/business events.
- [ ] Status codes, `Location`, `Allow`, `ETag`, and related headers match actual behavior.
- [ ] Where updates risk lost updates, `If-Match` and atomic version checks are used.
- [ ] For transactional `POST`, an idempotency-key policy and retry/crash handling exist.
- [ ] Cache policies match data sensitivity and authorization; never leak private content.
- [ ] Every endpoint enforces authentication, resource-level authorization, and input validation, including GET.
- [ ] OpenAPI accurately documents methods, URIs, requests/responses, error statuses, and media types.
- [ ] Tests prove safe/idempotent behavior, concurrent conflicts, and post-retry outcomes—not just status 200.
- [ ] Flows with auditing or dedicated lifecycles are modeled as appropriate resources.

## 20. Core takeaway

**An HTTP method is a semantic commitment to clients and intermediaries**, not a convenient label for a handler function. `GET/HEAD` serve safe operations, `POST` handles creation or contracted processing, `PUT` sets resource state at a known URI, `PATCH` applies change sets, and `DELETE` requests resource removal.

Sound design does more than make APIs readable. It enables proper caching and retries, supports concurrent update control, produces accurate OpenAPI specs, clarifies security reviews, and yields trustworthy business tests. **Ask what the client wants to change on the resource and what must happen when the request repeats** before choosing annotations or Java/Spring method names.
