# Choosing Methods for Creating, Updating, Deleting, and Business Actions

When designing an integration API, choosing `POST`, `PUT`, `PATCH`, or `DELETE` is not merely an endpoint naming habit. **The HTTP method is part of the behavioral contract:** clients, HTTP libraries, gateways, caches, and intermediaries may rely on method semantics to decide how to send, retry, cache, or handle errors. Choosing an inappropriate method can cause an application to create duplicate orders on retry, overwrite fresh data, or use a "delete" operation to hide a complex cancellation workflow.

This lesson belongs to the **HTTP Method Semantics and Resource Operations** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. Following the orientation of treating an API as a communication contract between systems, we will learn how to choose methods based on **who decides the URI, the meaning of the operation, safety, idempotency, resource lifecycle, and compatibility requirements**. The lesson also examines security, reliability, performance, and error behavior in networked integration.

The examples use **order**, **shipping address**, **stock reservation**, and **order cancellation request** resources. Business rules stated in examples are hypothetical for learning design; every real system must confirm them with consumers and domain owners.

## 1. An HTTP Method Expresses Intent, Not a Function Name in Code

In an HTTP call, the method and URI together describe the client's intent:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
```

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "rev-7"

{"shippingAddressId":"addr_19"}
```

Both requests target the same URI, yet carry different semantics: one **reads a representation**, while the other **requests partially modifying a resource**. Nor should you assume every business operation must map to editing a JSON field; for example, requesting a refund is an action with conditions, permissions, outcomes, and side effects that may require its own resource.

### Separating four decisions

Before defining an endpoint, answer:

1. **What is the resource?** `order`, `shipment`, `payment`, or `cancellation-request`?
2. **What does the client want?** Create a new resource, replace the entire representation, modify part of it, delete a resource, or propose a business step?
3. **Who decides the new resource's URI?** Does the server generate the ID upon receiving POST, or does the client already know the target URI and want to PUT there?
4. **If the client resends the same request, what must happen?** Only one business effect, or does each request intentionally create a new object/event?

Without answering these four questions, deciding "use POST for everything out of convenience" or "one method per CRUD operation" can easily go wrong.

## 2. Overview of Commonly Used HTTP Methods

| Method | Purpose per HTTP Semantics | Safe? | Idempotent? | Common API Applications |
|---|---|---|---|---|
| `GET` | Retrieve current representation of a resource | Yes | Yes | Read an order or list of orders |
| `HEAD` | Same semantics as GET, without response body | Yes | Yes | Check metadata, ETag, existence |
| `OPTIONS` | Query communication options for resource/server | Yes | Yes | Capability discovery, CORS preflight |
| `POST` | Ask target resource to process content per its own semantics | No | Not by default | Create in collection, submit action, create job |
| `PUT` | Create or replace resource state at target URI with sent representation | No | Yes | Replace resource with known URI; upsert with clear contract |
| `PATCH` | Apply a set of changes to the target resource | No | Not by default | Partially modify a resource |
| `DELETE` | Request removing the URI's association with current functionality / remove resource per server semantics | No | Yes | Delete a draft, remove mapping or resource |

**Safe** means the client does not request changing resource state as the operation's purpose. The server can still record access logs or statistics when receiving GET/HEAD; that internal side effect does not make GET a "business-data-writing" method.

**Idempotent** means the intended effect on the server of **multiple identical requests** must equal the effect of a single request. It does **not** mean every response is identical, there are no audit logs, or the request is guaranteed to succeed. For example, the first DELETE may return `204`, and the next may return `404` while preserving idempotent semantics because the resource no longer exists at that URI.

Safe methods like GET/HEAD/OPTIONS are inherently idempotent as well. PUT and DELETE are idempotent by method definition; POST and PATCH **can be designed** so a specific operation is idempotent, though this must not be assumed by default.

### Idempotency is especially critical over a network

Suppose the server saves an order successfully yet the response is lost on the network. The client cannot rely on a timeout to infer the operation never happened. If retrying a creation POST lacks duplicate prevention, the system may create two orders; if retrying a PUT replacing the exact same desired state, the intended effect is still typically one resource in that state. Nevertheless, **method idempotency does not replace concurrency control and authorization**.

## 3. Choose Collection URI and Item URI Before Choosing the Method

A common URI model:

```text
/v1/orders                      order collection
/v1/orders/{orderId}            a specific order
/v1/orders/{orderId}/shipments  shipment collection belonging to order
/v1/orders/{orderId}/shipments/{shipmentId}
                                a specific shipment
```

This is an intuitive convention in resource-oriented APIs, not the only syntax mandated by HTTP. What matters is that URIs have **stable resource meaning**, consistent responses, and consistent access control.

- When the client **does not know the ID and relies on the server to create it**, sending POST to the **collection** is a common choice.
- When the client **knows the resource URI and wants to create/replace there**, consider PUT to the **item URI** if the server allows it.
- When changing some attributes of an item, consider PATCH to the **item URI**.
- When requesting the server to remove a resource, consider DELETE to the **item URI**.
- When starting a **business workflow**, evaluate POST to an **action URI** or POST to create an **operation/request resource** with its own lifecycle.

Do not look solely at how many fields are sent to pick a method. A one-field body can represent an entire complex business action; a body with dozens of fields can be a full resource replacement via PUT.

## 4. GET, HEAD, and OPTIONS: Clarifying the "Read-Only" Boundary

Even though this lesson focuses on creating, editing, and deleting, boundaries with read methods must be clear.

### GET must not trigger business changes

Example:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "rev-7"
Cache-Control: private, no-store

{
  "id":"ord_2048",
  "status":"draft",
  "shippingAddressId":"addr_19"
}
```

If wanting to "confirm order," avoid designing `GET /v1/orders/ord_2048/confirm`. Crawlers, prefetchers, caches, or clients merely reading a link could execute GET outside user intent, causing unintended business impacts.

GET on a resource can display **allowed actions** for a UI, yet the server must still re-verify permissions and state when the action is executed.

### HEAD is like GET without returning the representation body

`HEAD /v1/orders/ord_2048` can return headers such as `ETag` and `Last-Modified` without sending a response body. This is useful when clients need to inspect metadata before downloading large resources, if properly implemented by the server.

### OPTIONS is not a business API

`OPTIONS` can describe communication capabilities with a resource; in web browsers it relates to **CORS preflight**. `Allow` responses or `Access-Control-Allow-*` headers do not replace **business authorization checks**. CORS is a browser access policy, not an API authentication mechanism.

## 5. POST to Create Resources When the Server Chooses Identifiers

A common scenario: the client needs to create an order yet cannot pick valid IDs itself; the server owns allocation rules.

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: create-order-req-00091

{
  "customerId":"cus_17",
  "items":[{"sku":"SKU-51","quantity":2}]
}
```

If the server **creates the resource immediately**, an appropriate response:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_2048
Content-Type: application/json
ETag: "rev-1"

{
  "id":"ord_2048",
  "status":"draft",
  "customerId":"cus_17",
  "items":[{"sku":"SKU-51","quantity":2}]
}
```

Meaning:

- `POST /v1/orders` asks the collection to process a creation; the server chooses ID `ord_2048`.
- `201 Created` indicates one or more resources were created when request processing finished.
- `Location` points to the primary created resource URI; it can be an absolute URI or valid relative reference.
- The response body often returns the representation so the client avoids an extra GET, though the contract can choose `201` with no body.
- `ETag` if present is a validator of that representation, usable for later conditional operations.

### When creation is a long-running job

If creation starts a job yet **has not finished creating the business resource**, `202 Accepted` and a task-tracking URI can be returned. Do not return `201 Created` for an order that does not yet actually exist merely because work was enqueued. However, if the server created a **job resource** in another POST, `201` can be accurate for creating that job; clearly distinguish **which resource was created**.

### POST is not inherently idempotent

When a client sends the same `POST /v1/orders` twice, the server may create two orders unless the contract specifies otherwise. For operations needing safe retries, the API can use `Idempotency-Key` under **provider-defined conventions**: same caller, same key, and same payload within the retention window return the same outcome; reusing a key with a different payload is rejected. Never claim an arbitrary header "automatically" makes every server deduplicate.

## 6. PUT to Create/Replace a Resource at a Known URI

`PUT` expresses the intent: "Make the resource at the target URI have the state described by the representation I am sending." It typically fits when **the client already knows the resource URI**, or even wants to choose the identifier within permitted scope.

For example, a partner has permission to manage webhook configuration by a fixed name:

```http
PUT /v1/integrations/partner-17/webhook-config HTTP/1.1
Content-Type: application/json
If-None-Match: *

{
  "endpoint":"https://partner.example.test/webhooks/orders",
  "enabled":true,
  "subscribedEvents":["OrderConfirmed","OrderCancelled"]
}
```

If the resource does not exist and the server permits creation at this URI:

```http
HTTP/1.1 201 Created
Location: /v1/integrations/partner-17/webhook-config
ETag: "cfg-v1"
```

`If-None-Match: *` here is a **precondition to create only when no current representation exists**. If one already exists, the server must not silently overwrite it and instead returns an appropriate precondition error (typically `412 Precondition Failed`).

When the resource already exists, the client replaces it using the latest version:

```http
PUT /v1/integrations/partner-17/webhook-config HTTP/1.1
Content-Type: application/json
If-Match: "cfg-v1"

{
  "endpoint":"https://partner.example.test/webhooks/new",
  "enabled":false,
  "subscribedEvents":["OrderConfirmed"]
}
```

The response can be `200 OK` if returning the new representation or `204 No Content` if sending no body. PUT's idempotency ensures **repeating the same desired state** does not create extra resources, yet an `If-Match` precondition can cause a retried request after a successful update to receive `412` because the ETag changed; that **does not contradict** PUT's idempotent semantics.

### PUT is not synonymous with "update any few fields"

When designing PUT as **representation replacement**, if the client omits a field edited independently elsewhere, the server may treat that field as reverting to default or cleared. If an API defines "PUT that only edits sent fields," consumers easily confuse it with PATCH. Document clearly how omitted fields, read-only fields, and defaults are handled; if partial updates are needed, choose PATCH.

`PUT` does not force every resource to allow clients to pick arbitrary URIs. The server can reject creation at invalid URIs, restrict identifiers, or allow PUT only for existing resources. **Do not infer PUT is always an upsert** if the contract has not published creation support.

## 7. PATCH to Partially Modify a Resource

`PATCH` expresses a request to apply **a set of changes** to the target resource. It fits when the client only wants to edit certain fields without resending the full representation.

### 7.1. JSON Merge Patch

`application/merge-patch+json` describes a patch representation resembling a JSON object:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "rev-7"

{
  "shippingAddressId":"addr_25",
  "note":"Deliver during business hours"
}
```

If the resource is in `draft` and the actor has permission, the server can change these two fields while preserving `items`. With **JSON Merge Patch**, a member with value `null` normally means **remove the member** from the target object, not always "set business value null." If the API needs to distinguish a real null value from a removal operation, consider JSON Patch or a different update contract.

Do not assume every object sent to PATCH is a Merge Patch. `Content-Type` must declare the exact **patch syntax and semantics** the server accepts. Plain `application/json` does not define any merge rules by itself.

### 7.2. JSON Patch

`application/json-patch+json` represents an ordered list of operations:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "rev-7"

[
  {"op":"test","path":"/status","value":"draft"},
  {"op":"replace","path":"/shippingAddressId","value":"addr_25"}
]
```

The `test` operation allows checking expected state right inside the patch document; if the condition is false, **the patch is not half-applied**. The server must evaluate operations as an atomic unit against the resource, while still checking authorization/guards.

`If-Match` remains useful even with `test`: it protects against a client editing a **stale representation**, while `test` checks a specific content condition.

### 7.3. Is PATCH idempotent?

According to HTTP, **PATCH is not idempotent by default**. Example:

```json
[
  {"op":"add","path":"/tags/-","value":"urgent"}
]
```

If appended to the array multiple times, duplicate elements can appear. Conversely, a patch like "replace value with X" **can** be designed to be business-idempotent. Never guess from the method label: determine the exact effect on retry, combining ETag or idempotency keys as needed.

### 7.4. Restricting editable fields by state

An `order` resource in `draft` may permit editing `shippingAddressId`; once `shipped`, changing the address may be forbidden or must go through a separate delivery adjustment request. **PATCH does not bypass the lifecycle.** A valid body and schema are still not enough; the server must enforce guards and field-level authorization.

## 8. DELETE to Remove a Resource, Not a Synonym for "Cancel"

`DELETE` asks the server to **remove the association between the target URI and its current functionality**; how stored data is deleted (physical delete, soft delete marker, audit retention) is a system implementation/contract decision. Do not promise instant physical erasure if the server actually needs to retain accounting documents or audits.

Example deleting an unsubmitted draft:

```http
DELETE /v1/orders/ord_draft_19 HTTP/1.1
If-Match: "rev-3"
```

When complete, the server can return:

```http
HTTP/1.1 204 No Content
```

`204` means the request finished and **has no response body**. Another DELETE call may return `200 OK` with a representation of status/confirmation if the API defines it so; or `202 Accepted` when deletion is accepted yet processing is incomplete.

### DELETE is idempotent yet responses can differ

The first successful DELETE returns `204`; the next may return `404 Not Found` because the resource no longer exists. The intended effect of identical attempts remains **the URI is no longer bound to an active resource**, so the method stays idempotent. If the client needs uniform results across retries, the contract can specify the appropriate response; HTTP does not require returning `204` every time.

### When "cancel" is a business flow, do not pick DELETE out of habit

Cancelling a confirmed order may require releasing inventory, cancelling shipments, refunding/releasing funds, and sending notifications. That is a **state transition or business workflow**, not simply deleting a resource. APIs typically need to retain the order URI for history lookup and auditing after cancellation.

A clearer option:

```http
POST /v1/orders/ord_2048/cancellation-requests HTTP/1.1
Content-Type: application/json
Idempotency-Key: cancel-ord-2048-req-1

{"reason":"customer_changed_mind"}
```

The call can create a trackable **cancellation request resource**. If cancellation is immediate and the contract allows, an action `POST /v1/orders/ord_2048/cancel` can also make sense. Do not force one URI pattern across every organization: choose based on whether **the action has its own identity, data, and lifecycle**.

## 9. Business Actions: When CRUD Cannot Express Enough

Some operations carry deeper meaning than "edit a field":

- `submit` an order from draft to awaiting confirmation.
- `capture` an authorized payment.
- `approve` a credit request after policy checks.
- `reserve` stock for an order with an expiration time.
- `refund` an amount with its own receipt and outcome.
- `publish` a piece of content for multiple systems to access.

Distinguish three designs:

| Design | Example | When to Consider |
|---|---|---|
| **Status update via PATCH** | `PATCH /orders/{id}` with `{"status":"submitted"}` | Public status is an updatable attribute, transition is simple, and contract clearly documents guards |
| **Action endpoint using POST** | `POST /orders/{id}/submit` | Action has a business name, clear guards/side effects, no separate identity needed |
| **Create request/operation resource via POST** | `POST /orders/{id}/cancellation-requests` | Action has its own lifecycle, status, reason, history, or async processing |

**There is no rule banning all verbs from paths in resource-oriented endpoints.** What matters is that the expression is clear, stable, documented, and avoids mixing unrelated behaviors.

### Action endpoints need a contract like any real operation

Suppose `POST /v1/orders/ord_2048/submit`:

```http
POST /v1/orders/ord_2048/submit HTTP/1.1
Content-Type: application/json
Idempotency-Key: submit-ord-2048-req-1

{"expectedRevision":7}
```

The server must specify: who can submit, which states are permitted, required fields, how `expectedRevision` is checked, what code is returned if the order is no longer `draft`, and how retries work.

`expectedRevision` is an **application-contract precondition**; it is not automatically equivalent to HTTP's `If-Match`. If using `If-Match` on `/orders/{id}/submit`, per HTTP that precondition applies to the **request's target resource**, and should not implicitly be compared against `/orders/{id}`'s ETag. When wanting to use the order's ETag directly, `PATCH /orders/{id}` with `If-Match` is a simpler and clearer expression.

### Do not turn POST into a "do everything" gateway

Example to avoid without strong justification:

```http
POST /v1/action HTTP/1.1
Content-Type: application/json

{
  "entity":"order",
  "entityId":"ord_2048",
  "operation":"doSomething",
  "parameters":{"mode":3}
}
```

This makes the contract hard to discover, hard to authorize, and hard to observe by business operation. Specific resources/actions, schemas, and policies are better; only use a generic command mechanism if the product/integration layer truly needs a governed DSL.

## 10. End-to-End Flow: An Order Across Methods

Consider an illustrative lifecycle:

```mermaid
stateDiagram-v2
  [*] --> draft: POST /orders creates draft
  draft --> draft: PATCH edits allowed fields
  draft --> submitted: POST /orders/{id}/submit
  submitted --> confirmed: System confirms
  submitted --> rejected: Rejected
  confirmed --> shipped: Create/hand off shipment
  draft --> deleted: DELETE /orders/{id} if policy permits
  submitted --> cancellation_pending: POST cancellation-requests
  confirmed --> cancellation_pending: POST cancellation-requests
  cancellation_pending --> cancelled: Cancellation completed
  cancellation_pending --> confirmed: Cancellation failed if reverting to confirmed is valid
  shipped --> delivered: Delivered successfully
  deleted --> [*]
  rejected --> [*]
  cancelled --> [*]
  delivered --> [*]
```

This diagram **illustrates one design option**, not a mandatory workflow. Transitions also depend on payment timing, inventory, and shipping rules; in practice `cancellation_pending` may be the state of a **cancellation request resource** rather than an Order enum. In that case, model both lifecycles explicitly instead of collapsing two entities into one diagram.

### Operation mapping table

| Need | Example Request | Reason for Choice | Illustrative Response |
|---|---|---|---|
| Create order, server assigns ID | `POST /v1/orders` | Create in collection | `201 Created` + `Location` |
| Read order | `GET /v1/orders/{id}` | Requests no changes | `200 OK` + JSON |
| Edit address on draft | `PATCH /v1/orders/{id}` | Partial edit with guards | `200 OK`/`204 No Content` |
| Submit order | `POST /v1/orders/{id}/submit` | Conditional business action | `200 OK` or `202 Accepted` per processing mode |
| Update entire integration config at fixed URI | `PUT /v1/integrations/{id}/config` | Replace representation | `200`/`204`; `201` if creation allowed |
| Delete draft | `DELETE /v1/orders/{id}` | Remove draft resource per policy | `204 No Content` |
| Request cancelling confirmed order | `POST /v1/orders/{id}/cancellation-requests` | Create separate job/request | `201 Created` if request resource created; or `202` if only accepted for processing |
| Query cancellation status | `GET /v1/orders/{id}/cancellation-requests/{requestId}` | Read task lifecycle | `200 OK` |

**The difference between `201` and `202` must depend on which resource was created and what has finished**, not simply on the method being POST. If a cancellation request resource is created immediately and the cancellation workflow runs afterward, `201 Created` with the new resource's URI is clear; if work is only accepted without finishing processing, `202 Accepted` needs a tracking mechanism.

## 11. Status Codes and Headers Help Describe Outcomes Accurately

| Code / Header | Use When | What Not to Misunderstand |
|---|---|---|
| `200 OK` | Operation succeeded and returns result-describing content | Not mandatory for every success |
| `201 Created` | Request created one or more resources | Does not mean all other background processing finished |
| `202 Accepted` | Request received for processing, not yet complete | Does not guarantee processing will succeed |
| `204 No Content` | Operation executed successfully, no body | Never put a JSON body after this status |
| `400 Bad Request` | Request syntax/parameters invalid per contract | Not every business error is 400 |
| `401 Unauthorized` | Missing/invalid authentication for protected resource | Not merely "user lacks permission" |
| `403 Forbidden` | Request understood yet permission/access condition denied | Do not use arbitrarily to hide missing authentication |
| `404 Not Found` | Resource not found or policy does not disclose existence | Do not force clients to guess cancelled vs. deleted |
| `405 Method Not Allowed` | Method recognized yet disallowed at this URI | Should return `Allow` header listing currently supported methods |
| `409 Conflict` | Conflict with current resource state | Not solely for database deadlocks |
| `412 Precondition Failed` | `If-Match`/`If-None-Match` not satisfied | Different from 409 due to forbidden transition |
| `415 Unsupported Media Type` | Request body `Content-Type` unsupported | Not "valid JSON violating business rules" |
| `422 Unprocessable Content` | Syntactically valid yet content violates processing rules | Can use 409 if the issue is a state conflict |
| `428 Precondition Required` | Server requires a precondition before allowing edits | Client must provide a valid precondition |
| `429 Too Many Requests` | Call limit exceeded | Retry per policy/backoff |
| `503 Service Unavailable` | Service temporarily unavailable | Do not conflate with resource not found |
| `Location` | Points to URI of created resource or job status per contract | Not always present on POST |
| `ETag` / `If-Match` | Version validator for conditional updates | Clients must not infer revisions from ETag strings |

### Example of an invalid action error

Order is already `shipped` yet caller requests `cancel`; policy rejects it:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/invalid-order-transition",
  "title":"Invalid order transition",
  "status":409,
  "detail":"Shipped orders cannot be cancelled by this operation.",
  "instance":"/v1/orders/ord_2048",
  "code":"ORDER_TRANSITION_NOT_ALLOWED",
  "currentStatus":"shipped"
}
```

`application/problem+json` uses the Problem Details format for HTTP APIs; `code` and `currentStatus` are custom extensions in this example. The `type` URI is illustrative, not a live available document. Error responses must avoid leaking resource state to unauthorized callers.

### Method and media type errors

If `/v1/orders/{id}` only supports GET/PATCH/DELETE and the caller sends PUT:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH, DELETE, OPTIONS
```

The `Allow` list here **assumes the server actually implements those methods**. If the server accepts JSON Patch yet the client sends an unsupported XML format, `415 Unsupported Media Type` is more appropriate than `405` because **the method is valid yet the body format is unsupported**.

## 12. Avoiding Data Overwrites: ETag and Conditional Requests

An edit using either PUT or PATCH can overwrite data someone else just changed. Example:

1. Clients A and B both read a `draft` order with ETag `"rev-7"`.
2. A PATCHes the address; the server updates to `"rev-8"`.
3. B PATCHes status or another field based on the old representation `"rev-7"`.

If the API requires `If-Match`:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "rev-7"

{"shippingAddressId":"addr_25"}
```

After A's change, B's request with the stale ETag receives:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/stale-resource",
  "title":"Resource version is stale",
  "status":412,
  "code":"STALE_RESOURCE"
}
```

The client must GET again, read the new data, and decide whether to attempt the update. **Do not automatically replay an old PATCH** if the newer change affects the user's decision.

### Two common precondition styles

- **`If-Match: "etag"`:** only execute the update when the current representation matches the known ETag. For overwrite protection, use an appropriate strong validator and check atomically on the server.
- **`If-None-Match: *`:** typically used to request creating a resource at a URI **only when no current representation exists**, especially PUT create-if-absent.

ETag is an opaque value issued by the server. Never turn `"rev-7"` into a protocol forcing clients to increment to `"rev-8"` themselves. The server must bind preconditions to **the exact target resource** and corresponding write action.

### How does `409` differ from `412`?

- `412`: HTTP precondition on target resource is no longer true; **stale representation/version**.
- `409`: current business state disallows the operation, even if the client read the latest copy; **transition conflict**.

For example, an order is `shipped` with a current ETag and the user requests cancellation: `409` fits in a contract using this status. If the user also sends an ETag from when it was `draft`, `412` may occur before the server evaluates the transition. The server must be consistent in check ordering and avoid leaking sensitive details via errors.

## 13. Retries, Idempotency Keys, and Uncertain Communication

Distributed integrations often cannot tell **request never arrived** apart from **request committed yet response lost**. Retry strategies must be designed upfront.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Order API
    participant DB as Database
    C->>S: POST /orders (Idempotency-Key: K)
    S->>DB: Create order + record K and outcome
    DB-->>S: Commit succeeded
    S--xC: 201 Created (response lost)
    C->>S: Retry POST /orders (same K, same payload)
    S->>DB: Look up stored outcome by K/caller
    DB-->>S: ord_2048 already created
    S-->>C: Return corresponding outcome, no new order created
```

This is an **illustrative design**. Not every API with Idempotency-Key stores responses verbatim; clearly publish key scope, retention window, how payload mismatches are detected, what is returned while the prior request is still running, and how expired keys are handled.

### Retry table by method

| Method/Scenario | Can Retry Automatically? | Conditions |
|---|---|---|
| `GET` / `HEAD` | Usually safe in business intent | Bound retries, avoid load storms, check permissions |
| `PUT` with same payload | Method-idempotent in intended effect | Watch changed `If-Match` and non-idempotent side effects in code |
| `DELETE` with same target | Method-idempotent in intended effect | Subsequent call may return `404`; understand contract and permissions |
| `PATCH` | Not by default | Check whether patch is idempotent or use preconditions/keys/dedup |
| `POST` creating/charging | Not by default | Idempotency key or safe reconciliation/lookup mechanism |
| `POST` action | Depends on action | Repeat rules, current state, unique business keys |

**Retries must be bounded**: exponential backoff, jitter, timeout budgets, and honoring `Retry-After` when provided by the server in context. Never infinitely retry a `409` due to invalid state, `400` due to bad payload, or `403` due to missing permissions.

### Idempotency and "exactly once"

Idempotency prevents multiple equivalent requests from creating **multiple unintended business effects**. It does not automatically guarantee "exactly-once" for every email, event, payment, or consumer. When an action must emit messages, combine transactions/outboxes, business keys, consumer-side deduplication, and reconciliation.

## 14. Choosing Methods for Asynchronous Operations

A POST can start a long workflow, such as importing 1 million records:

```http
POST /v1/import-jobs HTTP/1.1
Content-Type: application/json
Idempotency-Key: import-file-123

{"sourceFileId":"file_123","mode":"validate_and_import"}
```

If the server **immediately creates a job resource** and only then begins business processing, a clear representation is:

```http
HTTP/1.1 201 Created
Location: /v1/import-jobs/job_72
Content-Type: application/json

{
  "id":"job_72",
  "status":"queued",
  "statusUrl":"/v1/import-jobs/job_72"
}
```

`201` here confirms creating the **job resource**, **not that the import finished**. The client proceeds to GET `/v1/import-jobs/job_72` to follow `queued → running → completed | failed`.

Another design that does not publish a resource immediately and only accepts the work can use `202 Accepted` with appropriate monitoring info. Whichever approach is chosen, clearly state:

- Which response is merely **acceptance** and which is the **final outcome**.
- How long idempotency keys and job resources remain retained/alive.
- Who can view/cancel jobs, and how error outputs and download links are protected.
- How the system behaves if the client disconnects, a worker restarts, or a job retries.
- Whether a cancel task actually stops/reverts business work or merely logs the request.

Do not change GET to POST just because GET answers slowly: analyze **workflow and representation**. Perhaps a GET fetching a huge resource should be optimized/paginated, or a data-preparation task needs its own job.

## 15. Security, Performance, and Caching Depend on Method Usage

### Authorization by action and state

GET viewing an order may be granted to the buyer; PATCHing address only to the order owner while `draft`; POST confirming payment only to an authorized service; DELETEing a draft may be forbidden once `submitted`.

**Having a valid token is not enough.** The server must check permission on the exact `orderId` and state at execution time. Never rely on UI hiding a "Cancel" button or clients not displaying an action's URI.

### Do not send sensitive data in URIs or logs

URIs and query strings can appear in logs, history, analytics, and proxy infrastructure. Do not place tokens, secrets, or card details in paths/queries. Use TLS for APIs, protect headers/bodies, and limit logging. `GET` is suited for querying **data without business effects**, not stuffing state-changing commands into query parameters.

### Caching and method semantics

- `GET` and `HEAD` have HTTP caching mechanisms when policy permits; design `Cache-Control`, `ETag`, and access controls properly.
- `POST` is not cached by default in ordinary clients; HTTP has cases for caching POST with specific metadata, yet do not rely on it without controlling the entire path.
- Write operations like PUT/PATCH/DELETE can affect the validity of cached representations; servers/proxies must handle invalidation and avoid returning inappropriate stale data.
- `If-None-Match` on GET can support `304 Not Modified` responses, **a different purpose** from `If-Match` protecting updates.

If the resource is an account balance or low-stock inventory about to sell out, cache policy must match acceptable freshness; the right method alone does not ensure data is always up to the millisecond.

### Load and body limits

PATCH with a few fields usually saves bandwidth compared to a full PUT, yet the server must merge/validate; PUT can be simpler for target state when representations are complete. Do not assume PATCH is always faster. Measure p95 latency, body size, update contention, and database query counts.

Resource-creating POSTs need rate limits, size controls, duplicate prevention, and quotas. Expensive actions like exports/refunds/cancellations also need dedicated rate/concurrency limits.

### Security with DELETE and dangerous operations

Deletion can be irreversible or require compliance retention. Verify actor, policy, audits, business-level confirmation, and design recovery flows if needed. Do not confuse using DELETE with **permission to delete**; the method only expresses intent, it does not grant authority.

## 16. Process for Choosing Methods Based on Business Meaning

```mermaid
flowchart TD
  A["What does the consumer want<br/>to do with the resource?"] --> B{"Read-only / metadata only?"}
  B -->|Yes| C["GET or HEAD"]
  B -->|No| D{"Create a new resource?"}
  D -->|Yes| E{"Has client defined target URI<br/>and wants state at that URI?"}
  E -->|Yes| F["Consider PUT<br/>with create-if-absent or replace"]
  E -->|No| G["POST to collection<br/>server assigns ID"]
  D -->|No| H{"Replace full representation?"}
  H -->|Yes| I["PUT at item URI"]
  H -->|No| J{"Modify partial state?"}
  J -->|Yes| K["PATCH if contract defines patch clearly"]
  J -->|No| L{"Remove resource / mapping?"}
  L -->|Yes| M["DELETE per policy"]
  L -->|No| N["POST action or POST to create<br/>operation/request resource"]
  C --> O["Verify safety, idempotency,<br/>caching, auth, errors, and concurrency"]
  F --> O
  G --> O
  I --> O
  K --> O
  M --> O
  N --> O
```

**Application steps:**

1. Write the **business scenario**, without starting with HTTP method names.
2. Identify the **target resource** and who owns the ID.
3. Separate **creating a resource** from **requesting execution of a workflow**.
4. Determine whether the operation replaces **all** or **part** of the representation, and whether guards/lifecycles apply.
5. Finalize **idempotency and retries** on lost responses, especially for POST/PATCH.
6. Define **status codes, Location, ETag, preconditions, and Problem Details errors**.
7. Verify **permissions, caching, rate limits, observability, and compatibility** with consumers.
8. Test repeated identical requests, concurrent submissions, and slow dependent systems.

An endpoint with the "right method per table" yet lacking clear retry and error behavior remains a weak integration contract.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| `GET /orders/{id}/cancel` to cancel an order | Crawlers/prefetchers can trigger the action, violating safe semantics | POST cancel action/resource |
| `POST /orders/{id}` to update any field with no rules | Hard to tell replace vs. partial; ambiguous idempotency | PUT/PATCH or POST action with clear contract |
| PUT sending only a few fields while server silently merges | Consumers misunderstand replacement and fail on missing fields | Use PATCH or document update semantics explicitly |
| PATCH allowing arbitrary `status` edits | Bypasses guards, lifecycle, and permissions | Permit only valid transitions or dedicated actions |
| DELETEing a delivered order as "order cancel" | Loses history, skips refunds/returns | Design proper return/cancellation resources |
| `201 Created` when only queueing a job before creating target resource | Clients think business resource exists | `202` or `201` for an actual job resource |
| Creating order via POST and retrying on timeout without a key | Duplicate orders / double charges | Idempotency key, unique business key, reconciliation |
| PUT/PATCH without version checks | Overwrites concurrent updates | `If-Match` with strong ETag or atomic revision |
| Confusing `412` with `409` | Clients retry wrongly or fail to re-read | Distinguish stale precondition from business conflict |
| Using `200` with body everywhere | Blurs creation, acceptance for processing, and no-body success | Use 201/202/204 when semantically right |
| `405` without returning `Allow` | Hard to discover valid methods | Return `Allow` for currently permitted methods |
| Changing public methods without planning | Old SDKs/proxies/clients may break | Versioning, deprecation, parallel support, and contract tests |

## 18. Scenario Exercises and Answers

For each requirement, choose the method, URI, and explain **semantics/idempotency**. If multiple valid options exist, state the selection conditions.

**Scenario 1.** An app creates a new order; the server assigns `orderId`. After sending the request, the client may lose network before receiving a response.

**Scenario 2.** A partner wants to configure settings at `/integrations/partner-17/config`; the URI is known, created the first time, and fully replaced thereafter.

**Scenario 3.** The order owner changes only `shippingAddressId` while the order is `draft`; the server supports JSON Merge Patch.

**Scenario 4.** A system wants to increment `retryCount` by 1 per request and plans to resend on timeout. Can PATCH be assumed idempotent by default?

**Scenario 5.** A user wants to cancel a paid order; refunding/releasing funds and freeing inventory may take several minutes.

**Scenario 6.** A client calls DELETE on a draft twice; the first returns `204`, the second returns `404`. Does this make DELETE lose idempotency?

**Scenario 7.** Two clients both fetch ETag `"rev-7"`. Client A PUTs a config change and receives `"rev-8"`. Client B PUTs with `If-Match: "rev-7"`. How should the server respond?

**Scenario 8.** A client sends `PATCH /orders/{id}` with `Content-Type: text/plain`, while the API only accepts `application/json-patch+json`.

**Scenario 9.** The dev team wants to change `POST /orders` to `PUT /orders/{id}` without notice, thinking PUT is "more optimal." What must be evaluated?

### Suggested Answers

1. **`POST /v1/orders`**, returning `201 Created` and `Location` once the order is actually created; use an **idempotency key** (or business key/outcome lookup) to prevent duplicate orders on retry.
2. **`PUT /v1/integrations/partner-17/config`** if the contract lets clients pick the URI and replace the full representation. Initial creation can use `If-None-Match: *`; subsequent replacements can use `If-Match` and ETag.
3. **`PATCH /v1/orders/{id}`** with `application/merge-patch+json`, body containing the field to edit, `If-Match` if the API uses optimistic concurrency; server checks owner and state.
4. **No.** PATCH is not idempotent by default; an "increment by 1" operation repeated will change state multiple times. Redesign to set a target value, use a request ID/deduplication, or use a transaction protecting business intent.
5. **`POST /v1/orders/{id}/cancellation-requests`** creates a cancellation request, or `POST /v1/orders/{id}/cancel` if an immediate action has a clear contract. When processing takes long, distinguish acceptance from final outcome (`201` for an immediately created request resource or `202` for accepted processing).
6. **No.** DELETE is idempotent in intended effect; the second response can differ because the resource disappeared.
7. **`412 Precondition Failed`** due to stale ETag; client re-GETs and reviews changes before deciding to PUT again.
8. **`415 Unsupported Media Type`** because the method may be valid yet the body format is unsupported. `405` only fits when the method is disallowed on the resource.
9. Must evaluate **who picks URI/ID, whether operation is create or replace, client reliance on 201/Location responses, SDK retry/compatibility**, and provide a migration plan. Changing a method is a breaking contract change, not a harmless optimization.

## 19. Checklist for Designing an API Operation

- [ ] Identified **resource, target URI, and business intent** before picking a method.
- [ ] GET/HEAD/OPTIONS are not used to trigger business state changes.
- [ ] POST creates in a collection or triggers an action/job with a clear contract.
- [ ] PUT is only used when replacing/creating at a known URI and missing-field semantics are published.
- [ ] PATCH publishes exact media types, patch rules, guards, and atomicity.
- [ ] DELETE reflects removing a resource/mapping per policy, not hiding complex cancellation/refunds.
- [ ] **Safe/idempotent** properties and repeat-submission behavior are defined.
- [ ] Appropriate `201`/`202`/`204`, `Location`, and bodies; never return a body with `204`.
- [ ] `409`, `412`, `415`, `405`, and `428` are distinguished consistently.
- [ ] Uses ETag/`If-Match` or atomic revisions when overwrite risks exist.
- [ ] POST/PATCH/actions have idempotency plans, bounded retries, and post-timeout reconciliation.
- [ ] Authorization checks **actor, resource, and state**, not merely token validity.
- [ ] Caching/rate limits, auditing, dependency failures, and side effects have explicit policies.
- [ ] Contract tests cover initial calls, retries, concurrent calls, and legacy client versions.

**Conclusion:** Choosing an HTTP method is choosing **predictable and verifiable semantics** between systems. Typically, POST creates resources with server-assigned IDs or invokes actions; PUT creates/replaces resources at defined URIs; PATCH partially edits; DELETE removes resources per policy. For business actions with their own lifecycle, model an operation/request resource rather than forcing everything into editing or deleting a field. Combining the right method with URI, HTTP status, permissions, concurrency, and retries makes an API contract both easy to use and resilient as networks and consumers evolve.
