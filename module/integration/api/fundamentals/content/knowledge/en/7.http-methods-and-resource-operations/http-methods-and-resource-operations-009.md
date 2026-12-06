# Method Semantics and Caller-Observable Side Effects

## 1. An HTTP Method Is More Than a Verb Before a URL

A sales application calls an API to read products, create orders, change quantities, cancel orders, or make payments. In these scenarios, the **HTTP method** expresses part of the request's intent and establishes shared expectations among clients, servers, proxies, caches, crawlers, and HTTP libraries.

Example:

```http
GET /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
```

```http
DELETE /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
```

Both requests point to the same URI yet **carry completely different meanings**. The first seeks to read information without requesting deletion. The second requests a state change per contract. If the server uses `GET` to execute deletion, not only is the endpoint naming wrong: clients, browser prefetchers, caches, crawlers, or link-checking tools can accidentally trigger an unwanted action.

In the **HTTP Method Semantics and Resource Operations** chapter of `INTEGRATION_API_FUNDAMENTALS`, this lesson examines the difference between **the action the client requests**, **byproducts of processing**, and **changes observable by the caller or related systems**. Distinguishing them is essential to designing an API as a safe, reliable, compatible, and well-performing **integration contract**.

### 1.1. Four questions to ask before choosing a method

1. Is the client **reading state** or **requesting creation/modification/deletion** of a resource?
2. If **the same request is sent two or more times**, does the final requested effect differ from sending it once?
3. Are there **business impacts or external signals** appearing outside the response, such as charging money, sending emails, emitting events, or calling webhooks?
4. If the response is lost, can the caller determine **how far the server got** before deciding to retry?

HTTP provides general rules that partially answer these questions, while the API contract must still document specific data, permissions, resource versions, errors, and business effects.

## 2. Three Core Concepts: Safe, Idempotent, and Cacheable

The HTTP specification defines key properties of methods.

| Property | Correct Understanding | Must Not Be Confused With |
| --- | --- | --- |
| **Safe (operationally safe semantics)** | Client **does not request and does not expect** state changes on the origin server as the method's purpose. | Zero writes/logging/caching whatsoever, or "absolute security safety." |
| **Idempotent** | The **intended effect** of multiple identical requests on the server is equivalent to one request. | Identical responses, executing handler strictly once, producing no audit logs, or needing no authorization. |
| **Cacheable** | The protocol and relevant conditions allow storing and reusing the response. | Every response of that method gets cached, or caching is always safe for sensitive data. |

### 2.1. Safe relates to what the client requests

According to HTTP semantics, actions like reading data are not supposed to request business state changes on the origin server. Even so, a `GET` may cause the server to **write access logs, update monitoring counters, increment cache hit counts, or warm caches**. Those are **incidental/auxiliary consequences** of request handling, not the business operation the client requested.

Therefore, "GET is safe" does not mean "after GET, not a single bit on the server changed." It means the caller is not responsible for accidentally triggering a **state-changing action designed by the API as GET's purpose**.

### 2.2. Idempotent speaks to intended effect, not execution count

For instance, `PUT /v1/carts/C-42/items/SKU-01` with `{"quantity":2}` can be sent twice. If each time the server **sets** quantity to 2, the final state of that cart item remains 2.

Conversely, `POST /v1/carts/C-42/items/SKU-01/increments` with `{"delta":2}` might be defined as **adding 2**. Sending it twice increases quantity by 4, so that action is not idempotent.

An idempotent method can still:

- return `201` on the first call and `200`/`204` on subsequent calls;
- update logs, metrics, or audit trails on each received request;
- create internal processing executions with varying durations;
- fail due to permission errors, network errors, or conflicts despite the idempotency of its **intended effect**.

**Idempotent does not mean "exactly-once execution."** In particular, external side effects like calling payment gateways or sending emails must be engineered independently so they are not unintentionally duplicated.

### 2.3. Cacheability is a response-reuse contract

Responses to `GET` and `HEAD` are natural caching candidates when HTTP conditions allow. HTTP also permits caching certain `POST` responses under specific conditions, such as explicit freshness and appropriate response identification; practical support is typically limited.

A response with `Cache-Control: no-store` must not be stored by caches per that directive; `no-cache` usually allows storage yet requires revalidation before reuse. Cacheability **differs** from safe or idempotent: `PUT` is idempotent, which does not mean PUT responses are cached like GET.

## 3. Overview Table of HTTP Method Semantics

| Method | Safe? | Idempotent? | Common Purpose | Side-Effect Notes |
| --- | --- | --- | --- | --- |
| **GET** | Yes | Yes | Retrieve current representation of a resource. | Do not use to trigger order creation, payment, resource deletion, or requested state changes. |
| **HEAD** | Yes | Yes | Receive metadata corresponding to GET without receiving content. | Does not request business change; has no response content. |
| **OPTIONS** | Yes | Yes | Query communication options/capabilities for a resource or server. | Can be used in CORS preflight; not a resource-write command. |
| **TRACE** | Yes | Yes | Test request path per HTTP diagnostic semantics. | Many systems disable it due to security risks; not a business management method. |
| **PUT** | No | Yes | Create or replace the state of the **target resource** with the submitted representation. | Intentionally modifies; intended effect of repeating same PUT is equivalent. |
| **DELETE** | No | Yes | Request removing link/functionality identified at target URI per contract. | Intentionally modifies; not synonymous with "hard database delete." |
| **POST** | No | Not by default | Request target resource to process representation per its own semantics. | Can create resources, execute commands, launch jobs, or trigger business effects. |
| **PATCH** | No | Not by default | Apply a set of changes to an identified resource. | Can be idempotent **if** patch content and business logic are designed that way. |
| **CONNECT** | No | Not by default | Request intermediary to establish a tunnel to target. | Not a typical resource CRUD method. |

The safe/idempotent properties in the table reflect **standard method semantics**, not a guarantee every real-world server implements them properly. A `GET` coded to charge money still produces an actual side effect, meaning that endpoint violates GET's safety expectation.

**Note:** `PATCH` is standardized in RFC 5789; the table shows PATCH's default properties, without forbidding a specific PATCH operation from having idempotent behavior. For caching, do not turn the method table into "which methods are always cached"; evaluate status, headers, and corresponding HTTP rules.

## 4. Where Are "Side Effects" Observed?

In API design, *side effect* is a broad term. To avoid ambiguous debate, divide consequences into three tiers:

| Effect Group | Examples | Must Consumers Treat It as Part of the Contract? |
| --- | --- | --- |
| **Requested business effect** | Change delivery address, record payment, set item quantity, cancel order. | **Yes.** This is what method + target + payload request to execute. |
| **Published business consequences** | Emit `OrderCreated`, send confirmation email, generate invoice, call webhook, update stock count. | **Yes when committed.** Must clarify timing, multiplicity, failures, and potential lag. |
| **Auxiliary/incidental consequences** | Access logs, trace spans, metrics, cache warming, CPU cost, internal access statistics. | Usually **not a business operation** requested by caller; may still matter for privacy, audit, performance, or compliance. |

For example, `GET /v1/products/SKU-01` incrementing a `product_reads_total` metric is normal. However, if GET simultaneously **deducts 10,000 VND** from a user's wallet as a "product viewing fee," that deduction becomes a caller-observable business effect and **must not be hidden inside a safe method**.

A `POST /v1/orders` can create an order, reserve stock, emit events, and return `201` or `202` per workflow. If a confirmation email is a business requirement, the server must clarify whether the email is sent **before or after announcing success**, how it retries on failure, and whether duplicates are possible.

### 4.1. "Caller-observable" goes beyond the HTTP response

The caller can detect consequences via:

- **Re-reading the resource:** `GET /orders/{id}` shows changed status.
- **Money and inventory data:** balance decreased, stock reserved, resource version changed.
- **Events and callbacks:** subscriber receives `OrderPaid`, webhook notifies completion.
- **User notifications:** email, SMS, push notifications.
- **Audits and other integrations:** a third-party system records a transaction or generates an invoice.
- **Status/headers in response:** `201 Created`, `Location`, `ETag`, `202 Accepted`, and operation ID.

Effects can appear **after** the HTTP response is sent, or have completed **before** the client receives the response. This is a major reason timeouts and retries must be designed carefully.

### 4.2. Illustrative diagram

```mermaid
flowchart LR
    C["Consumer"] -->|"POST /orders"| API["Orders API"]
    API --> DB[("Orders DB")]
    API --> MQ["Event / Queue"]
    MQ --> MAIL["Notification Service"]
    MQ --> INV["Inventory Service"]
    API -->|"201 / 202 + ID"| C
    C -->|"GET /orders/{id}"| API
```

Order status in the database is the primary resource; events, notifications, and stock reservations can be **related business consequences**. Never assume the whole chain finished merely because an API returned `202 Accepted`. There must be a contract for final state and recovery mechanisms.

## 5. GET and HEAD: Read Resources, Do Not Command Changes

### 5.1. GET should express fetching a representation

Example faithful to safe semantics:

```http
GET /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"

{"id":"ORD-1042","status":"paid"}
```

The client requests reading data. The server can write access logs, recompute caches, or increment internal metrics, yet **must not treat GET as a command** to create/update/delete resources. When multiple users, proxies, or crawlers call the same URL, the business purpose remains reading.

### 5.2. GET can become accidentally dangerous if misused

A flawed design:

```http
GET /v1/orders/ORD-1042/cancel HTTP/1.1
Host: api.shop.example
```

If the server actually cancels the order on receiving GET, the effect can be triggered by link-preview browsers, crawlers, URL checkers, cache/prefetch systems, or misclicks. It also breaks expectations of clients that automatically retry safe requests.

An alternative design requires **an operation with state-changing semantics** per domain:

```http
POST /v1/orders/ORD-1042/cancellations HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Idempotency-Key: cancel-ord-1042-attempt-1

{"reason":"customer_request"}
```

Alternatively, the server can model resource state and permit `PATCH /orders/ORD-1042` with version preconditions, if suitable for the workflow. Which approach to choose depends on the contract; **the crucial point is never using GET as a cancel command**.

A link `GET /unsubscribe?token=...` in an email can also be visited by email security link scanners before the recipient clicks it. For actions with real impact, use a **confirmation** step over an appropriate non-safe operation, while protecting tokens and preventing forged requests.

### 5.3. HEAD is GET without transmitting response content

With `HEAD`, the server processes identically to GET in terms of resource-reading meaning yet **sends no response content**. Example:

```http
HEAD /v1/reports/R-91 HTTP/1.1
Host: reports.example.org
```

```http
HTTP/1.1 200 OK
ETag: "report-v3"
Content-Type: application/pdf
Content-Length: 128000
```

`Content-Length` in HEAD can describe the content size the corresponding GET would send (if provided per HTTP rules); **it does not mean HEAD sends a 128,000-byte body**. HEAD is safe and idempotent; do not use it to secretly "trigger report rendering."

### 5.4. Caching and GET do not alter safety

```http
GET /v1/products/SKU-01 HTTP/1.1
Host: api.shop.example
If-None-Match: "product-v4"
```

The server can return `304 Not Modified` without a body if the revalidation condition passes. This result remains **reading/checking a representation**, not updating business data. A cache may update its metadata; that is no reason to call GET an unsafe method.

## 6. POST: Delegating Work to the Target Resource and Clarifying Impact

POST asks the target resource to **process the representation** per semantics published by that resource. It is commonly used to create a resource in a collection, perform a business action, or launch a long-running task.

### 6.1. Creating an order with server-assigned ID

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "externalOrderId": "WEB-1042",
  "items": [{"sku":"SKU-01","quantity":2}]
}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-1042
Content-Type: application/json

{"id":"ORD-1042","status":"created"}
```

**Intended effect:** create an order resource. Published consequences might include emitting events, reserving stock, or sending notifications. Sending **the exact same POST again** without a deduplication contract can cause the server to create a new order. POST is **not defined by HTTP as idempotent by default**.

Using `201 Created` must correspond to the resource having been created; `Location` can supply the created resource's URI. Do not return `201` if the server only enqueued work without creating the resource described in the contract.

### 6.2. Asynchronous tasks and 202 Accepted

```http
POST /v1/report-jobs HTTP/1.1
Host: reports.example.org
Content-Type: application/json

{"month":"2026-10"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/JOB-17
Content-Type: application/json

{"jobId":"JOB-17","status":"queued"}
```

`202 Accepted` only states the request **was accepted for processing**, not that the report will succeed. The caller needs a status resource like `GET /v1/report-jobs/JOB-17` or a published callback mechanism. Status `200` on GET job merely represents a successful read; body `{"status":"failed"}` can still describe **a failed job**.

### 6.3. Sensitive impacts must not hide behind fake success responses

A `POST /v1/payments` endpoint must clearly specify **authorize**, **capture**, or **refund** because each has distinct financial consequences. Do not just expose a `POST /do` and force consumers to guess effects from arbitrary JSON. With money, execution count must be controlled at the business layer; HTTP `200`/`201` or an improperly implemented idempotency key is not enough.

## 7. PUT: Replacing Target State and the Meaning of Idempotency

PUT requests creating or replacing **the state of the target resource** with the submitted representation, following rules appropriate to the resource and media type. The client knows the target URI:

```http
PUT /v1/carts/C-42/items/SKU-01 HTTP/1.1
Host: api.shop.example
Content-Type: application/json

{"quantity":2}
```

Sending this exact request twice, absent competing changes from elsewhere, both express **the intent to set quantity to 2**. The server may return `201 Created` when the item is newly created, or `200 OK`/`204 No Content` when replacing/updating an existing resource per PUT semantics.

### 7.1. Bad example: PUT that accumulates

```http
PUT /v1/carts/C-42/items/SKU-01 HTTP/1.1
Content-Type: application/json

{"incrementBy":2}
```

If the server interprets this as **add 2 more** each time, repeating the same request yields 4, 6... This is **not** the idempotent intended effect clients and HTTP infrastructure expect from PUT. Use a target-state representation `{"quantity":2}`, or design a dedicated operation and deduplicate it as a command with cumulative effects.

### 7.2. PUT does not automatically mean upsert is allowed

HTTP supports creation semantics at a specific URI via PUT, yet the server has the right to reject operations per resource rules. For resources created only after business validation, the API may require POST for creation and reserve PUT solely for replacing an existing representation.

When wanting to **create only if absent**, the client can use:

```http
PUT /v1/external-documents/DOC-19 HTTP/1.1
Host: documents.example.org
If-None-Match: *
Content-Type: application/json

{"title":"October Report"}
```

If the resource already has a current representation, the precondition fails and the server can return `412 Precondition Failed`. When wanting to write only if the version hasn't changed, use `If-Match` with an appropriate validator. **Preconditions and authorization are two separate things**: a satisfied precondition does not grant the caller write permission.

### 7.3. PUT idempotency does not guarantee arbitrary side effects

If a PUT is wired up to "send a confirmation email and award loyalty points on every incoming request," those business side effects can repeat. You must decide whether emails/points attach to **a successful state transition** or to **each request**, and apply proper transactions/deduplication. Do not assume the `PUT` label alone eliminates duplicate external effects.

## 8. PATCH: A Set of Changes That May or May Not Be Idempotent

PATCH represents **how to modify** a resource rather than replacing the full representation like PUT. Detailed semantics depend on the media type and API contract.

### 8.1. Example of PATCH that can usually be designed idempotent

With JSON Merge Patch (RFC 7396):

```http
PATCH /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Content-Type: application/merge-patch+json

{"shippingNote":"Deliver after 18:00"}
```

If the server merely sets `shippingNote` to the given string and has no other call-count-dependent side effects, resending the same patch steers toward the same final state. Even so, **PATCH is not guaranteed idempotent by HTTP in all cases**.

With JSON Patch (RFC 6902), a `replace` operation can have an idempotent effect in an appropriate context:

```http
PATCH /v1/orders/ORD-1042 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op":"replace","path":"/shippingNote","value":"Deliver after 18:00"}
]
```

Other operations such as `add` to an array at `/-`, or custom semantics like `increment`, can yield different results when repeated. Do not equate **the PATCH method name** with a mandatory idempotency property.

### 8.2. Protecting changes under contention

Two clients both read `ETag: "order-v7"`. If one has updated, the remaining request must avoid overwriting the new state:

```http
PATCH /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
If-Match: "order-v7"
Content-Type: application/merge-patch+json

{"shippingNote":"Deliver after 18:00"}
```

If the validator no longer matches, the server can return:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"title":"Resource version has changed","status":412}
```

The `If-Match` precondition checks **representation version**; whether the business state transition is still allowed may need extra validation returning an appropriate error like `409 Conflict`.

## 9. DELETE: Idempotent Does Not Mean Always Returning 204

DELETE requests the server to remove **the association between the target URI and its corresponding functionality/resource** per service semantics; implementation can be soft delete, marking cancelled, revoking access, or purging data completely.

First time:

```http
DELETE /v1/drafts/D-91 HTTP/1.1
Host: documents.example.org
```

```http
HTTP/1.1 204 No Content
```

Second time for the same URI:

```http
HTTP/1.1 404 Not Found
```

In this illustrative contract, after either one or two DELETEs, **the draft no longer exists at that URI**. DELETE still has an **idempotent intended effect** even though the second response differs from the first.

A server can also be designed to return `204` both times if appropriate; rules must be published. A DELETE accepted for asynchronous processing can return `202 Accepted`, in which case final status must be tracked.

### 9.1. Audit trails and post-delete consequences

A DELETE can create an audit record on each call; this **does not automatically break** idempotency per HTTP's definition of intended effect. However, if each DELETE **issues another refund**, **sends another cancellation request to the carrier**, or **awards loyalty points**, externally visible business impacts must be shielded from repeated submissions.

DELETE can fail with `403`, `404`, `409`, or `412` depending on permissions, state, and preconditions. Do not assume DELETE will "just succeed by erasing," especially for orders already paid or in transit.

## 10. Remaining Methods and Why Not to Use Them Arbitrarily

### 10.1. OPTIONS

`OPTIONS` queries communication capabilities with a target resource or server. Browsers may send a **CORS preflight**:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.shop.example
Origin: https://app.shop.example
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type
```

The server/gateway can reply with CORS headers per policy. OPTIONS is safe and idempotent; do not use it to run batch data updates. CORS is a browser protection mechanism and **does not replace** API authentication/authorization.

### 10.2. TRACE

`TRACE` serves HTTP message loopback diagnostics and by standard semantics is safe/idempotent. Many deployments **disable TRACE** to reduce the risk of leaking or reflecting sensitive information. Do not leave TRACE open in production just to provide a generic debug endpoint, or stuff business operations into TRACE.

### 10.3. CONNECT

`CONNECT` asks an intermediary to establish a tunnel to a destination authority; it does not mean "create a REST resource." Risks arise if a proxy permits tunneling to arbitrary targets or ports. CONNECT is not safe/idempotent by default and must be governed separately in proxy infrastructure.

## 11. Request Succeeded, Response Lost: Network Failure Boundaries

A common cause of integration bugs:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant A as Orders API
    participant D as Database
    C->>A: POST /orders (request R-1)
    A->>D: Create order ORD-1042
    D-->>A: Commit succeeded
    A--xC: 201 + Location lost on network
    Note over C: Client only sees timeout
    C->>A: Resend R-1?
```

**A client-side timeout does not prove the server failed to execute the request.** The server may have committed order creation, charged money, or emitted events before the connection dropped. Similarly, `504 Gateway Timeout` is an HTTP response emitted by a gateway when no timely upstream response arrives; the backend **may still have executed the operation**.

Therefore, retry decisions cannot rely solely on "the client never received `201`":

| Request | Retry Handling When Outcome Is Uncertain |
| --- | --- |
| `GET`/`HEAD` implemented safely | Can retry with limits per deadline/backoff; watch server load. |
| `PUT`/`DELETE` honoring idempotent semantics | Basis exists to retry intended effect; still check permissions, concurrency, external side effects, and final state. |
| `POST` creating orders/payments | Never retry blindly; use idempotency keys, operation IDs, business references, or lookup/reconciliation. |
| `PATCH` | Check whether patch is idempotent; accumulative edits need deduplication or status queries. |
| `429`/`503` | Respect `Retry-After` if present, cap attempts, exponential backoff and jitter; do not bypass idempotency rules. |

HTTP `500` can also be emitted after a side effect committed when response serialization fails. Thus, **status codes only indicate what the client observed at the HTTP layer**; final business outcomes must be established via contracts, state, or reconciliation.

### 11.1. Preventing duplicate POSTs with Idempotency-Key

A payment creation API can publish:

```http
POST /v1/payments HTTP/1.1
Host: payments.example.org
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: order-1042-payment-attempt-1

{
  "orderId": "ORD-1042",
  "amount": 125000,
  "currency": "VND"
}
```

The provider must **actually enforce** deduplication rules where payment creation occurs, not merely read the header. The contract should state:

1. **Key scope:** per which tenant, operation, endpoint, or business transaction.
2. **TTL:** how long key/results are stored; retries after TTL may become new operations.
3. **Same key + same payload:** return the established result or corresponding operation ID without re-executing business effects.
4. **Same key + different payload:** reject with a consistent error code; never silently use the differing payload.
5. **Concurrent arrival:** two requests with the same key must coordinate atomically so both do not trigger side effects.
6. **Outcome still in progress:** return tracking info, never initiate an extra payment.
7. **Third parties:** if a payment gateway is involved, leverage the gateway's idempotency/reconciliation; a local key alone does not guarantee external once-only execution.

**Distinguish:** `resourceId` identifies the resource; `externalOrderId` supports reconciliation; `Idempotency-Key` identifies a potentially repeatable request. Keys may correlate yet are not interchangeable by default.

### 11.2. Example of a safer processing model

```text
Consumer sends POST /payments + key K
   |
   v
Server verifies permissions and validity
   |
   v
Set or look up idempotency state of K via atomic mechanism
   |--- Completed   -> return result/operation ID bound to K
   |--- In progress -> return in-progress status per contract
   |--- Absent      -> record new operation, execute business logic
                           |
                           v
                  Persist result durably + serve retries/reconciliation
```

For writing to a database and emitting events, a **transactional outbox** may be needed to avoid transactions succeeding without emitting events. For event consumers, idempotency/deduplication is needed to avoid duplicate handling on broker redelivery. These mechanisms protect **end-to-end effects** without altering the original definition of HTTP methods.

## 12. Method Semantics Directly Relate to Security

### 12.1. Avoid state-changing GET

Using GET to create/delete/transfer money allows bots, crawlers, browser prefetchers, proxies, or users opening links to trigger unintended actions. It also creates CSRF risk in cookie-based apps, since simple link fetches can be sent in a browser context.

Do not treat "switching to POST" as a complete CSRF defense. When using cookies/sessions, evaluate **CSRF tokens, SameSite, Origin/Referer checks, content types, and authentication rules** appropriately. User and resource-level authorization is always mandatory.

### 12.2. Do not place financial impact behind an auto-callable URI

For instance, `GET /purchase?product=SKU-01` can be invoked by a preview tool, plugin, or page refresh. If a business action has a "purchase" effect, design a non-safe operation with necessary confirmation, clear business identifiers, and duplicate prevention.

Never send card numbers, access tokens, secrets, or sensitive data in query strings just for "easy GET calling." URLs routinely appear in logs, history, traces, and monitoring tools.

### 12.3. Idempotent does not mean permission-safe

`DELETE /v1/users/U-19` may be idempotent in deletion effect, yet is definitely not a "safe" operation for an unauthorized user. **Authentication, authorization, object-level access control, and auditing** constraints are completely independent of HTTP safe/idempotent properties.

### 12.4. GET can still cause heavy load

GET being safe does not mean GET is cheap. Complex reporting queries can consume CPU, memory, database I/O, call dependent services, and bottleneck the system. Use pagination, query limits, sensible caching, rate limits, and move to asynchronous jobs for heavy workloads. **Never turn GET into an uncontrolled job-spawning command** just to avoid managing an async API.

## 13. Method, Status Code, and Representation Must Align

When designing an API as a contract, describe **intended outcomes** and **observable changes** per operation.

| Operation | Usually Suitable Response | What Clients Need to Understand |
| --- | --- | --- |
| `GET /products/{sku}` | `200` + representation, `304` for conditional GET, `404` when absent. | Read-only; cacheable per policy. |
| `POST /orders` | `201 Created` + `Location` once created; `202` if only accepted for processing. | May create side effects; needs deduplication on retry. |
| `PUT /items/{sku}` | `201` on creation, `200`/`204` on replacement. | Sets resource state per target representation; can use preconditions. |
| `PATCH /orders/{id}` | `200`/`204` when applied, `412` if `If-Match` fails. | Effect depends on patch; do not assume idempotent automatically. |
| `DELETE /drafts/{id}` | `204` when deleted; later calls may return `404`. | Intended effect is idempotent despite differing statuses. |
| `POST /payments` | Status per contract, body carries operation/payment ID. | Must not execute duplicate financial transactions on retry. |

**Semantics must be enforced**, not merely written in docs. If an API advertises idempotent PUT yet the handler sends two invoices on repeated requests, consumers suffer behavioral breakage even if JSON responses still match the schema.

### 13.1. Describing with OpenAPI

Abbreviated OpenAPI 3.1 snippet illustrating three operations and corresponding statuses:

```yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
paths:
  /orders:
    post:
      summary: Create a new order
      description: >
        Has side effect of creating an order. If resent after timeout,
        the client must follow the API's idempotency policy.
      responses:
        "201":
          description: Order created
          headers:
            Location:
              schema:
                type: string
        "409":
          description: Business or identifier conflict per contract
  /orders/{orderId}:
    get:
      summary: Read order status without requesting business changes
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order details
        "404":
          description: Resource not found or cannot be disclosed
    delete:
      summary: Request deleting/cancelling resource when business permits
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "204":
          description: Executed successfully with no content returned
        "409":
          description: Business state disallows deletion
```

The example above is **not yet a complete production spec**: it needs request schemas, authentication/security schemes, response bodies, headers, retry policies, timeouts, consistency, and error formats. Because **side effects cannot be expressed directly in JSON Schema**, `description`, behavioral docs, examples, and **contract tests** are required.

## 14. Testing Semantics: Don't Just Compare Status and JSON

An API can return valid `204` and schemas yet break business logic via duplicate side effects. Quality testing needs system-wide observable verification:

| Test | Behavior to Verify |
| --- | --- |
| Repeated GET and crawler GET | Creates/deletes no resources and performs no payment actions due to GET. |
| HEAD | Response has no content; triggers no business changes. |
| Repeated PUT with same request | Target state matches single-call effect; repeated audit/logs do not multiply unwanted impacts. |
| Repeated DELETE | Resource is considered deleted per contract; statuses may vary across calls. |
| Order-creation POST retried with same idempotency key | Two orders do not appear within committed scope. |
| Two concurrent POSTs with same key | Atomic deduplication; one business operation runs per contract. |
| POST with same key yet different payload | Rejected or handled per published rules; never mixes results. |
| Repeated `increment` PATCH | If operation is non-idempotent, client is warned and deduplication or lookup mechanism exists. |
| Lost response after DB commit | Client retrieves outcome; retry per rules creates no new operation. |
| Gateway timeout after side effect | Trace, operation ID, or reconciliation exists to resolve ambiguous cases. |
| Repeated event/webhook delivery | Subscribers handle idempotently without emitting duplicate unwanted business impacts. |

Tests must verify **resource state, actual count of real business side effects, events/callbacks, and proper audits**. Mocking an HTTP client returning `201` only proves the test fixture, not that databases and auxiliary services escaped duplicate effects.

### 14.1. Measuring reliability and performance

Alongside correctness, monitor:

- `GET` cache hit rates and p95/p99 latency; avoid caching data across wrong permissions/tenants.
- Retry counts, timeout points, sources of `502/503/504` from proxies and upstreams.
- Duplicate rates caught by `Idempotency-Key`, counts of concurrent in-flight requests sharing a key.
- Actual side-effect counts (financial transactions, emails, events) versus unique business operations.
- Counts of `409`, `412` from data/version conflicts; resolution times.
- Ratio of `202` jobs ultimately reaching `completed/failed`, not merely "accepted" counts.

Do not equate **a high HTTP 2xx rate** with **a high business completion rate**. An API returning `202` for every request while most jobs fail is not a reliable integration system.

## 15. Case Study: Duplicated Order Placement

### 15.1. Context

Partner A submits an order via:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json

{"externalOrderId":"WEB-1042","items":[{"sku":"SKU-01","quantity":2}]}
```

The API creates `ORD-1042`, reserves stock, and sends an email. While the server returns `201 Created`, the network drops. Partner A sees a timeout error and automatically re-POSTs the same payload. The server creates `ORD-1043`, reserves more stock, and sends a second email.

### 15.2. Root cause

**Not merely a slow network.** The integration lacked recovery rules for lost responses. POST is not idempotent by default; resending the same body does not guarantee returning the same resource. Sending emails and reserving stock were tied to "each request execution" instead of a **single business operation**.

### 15.3. Fix design

1. Partner sends a stable `Idempotency-Key` for one order-creation request.
2. Provider specifies key namespace by tenant + operation, TTL, payload comparison rules, and concurrent duplicate-key handling.
3. Within a durable transaction, provider creates the order and binds the operation/key to the outcome; enforces uniqueness on business references if domain requires.
4. Asynchronous impacts like emitting events/emails link to the **operation ID** and run deduplicated; an outbox can be used.
5. On retry or investigation, the partner can use the same key or look up by `externalOrderId` to find **the exact resource already created**.
6. Reconciliation detects mismatches where order/email/reservation counts diverge from business operation counts.

### 15.4. Lessons learned

**Method semantics are a starting point, not an automatic fence protecting business logic.** Choosing POST for order creation is reasonable; yet to make the API reliable against network failures, you must define idempotency and outcome verification. Using GET to create orders to "retry easier" is an even worse error because it violates safe semantics and gets triggered by automated components.

## 16. Self-Check Exercises

**Exercise 1 – Is GET truly safe?** A server returns product info via GET. Every request writes an access log, increments a metrics counter, and warms a cache. Does this method automatically lose safety? Why?

**Exercise 2 – Repeated PUT with different statuses.** The first `PUT /v1/users/U-19/preferences` setting `{"theme":"dark"}` returns `201`. Sending the same request a second time returns `204`. Does this violate idempotency?

**Exercise 3 – Points-increment PATCH.** API `PATCH /v1/customers/C-1/points` with `{"incrementBy":100}` gets applied twice. Can we retry by default after a read timeout? Propose a safer design.

**Exercise 4 – Deleting yet emailing.** `DELETE /v1/drafts/D-1` is called twice. The resource is deleted after the first call, yet every call sends a "Document deleted" email. Distinguish resource state from observable side effects; propose a fix.

**Exercise 5 – POST times out.** Client sends `POST /payments`, server captures funds, yet the response is lost. What makes retrying dangerous? What mechanisms are needed to recover?

**Exercise 6 – Cancel command via GET.** A team proposes `GET /orders/ORD-1/cancel?confirmed=true`. Why is it still dangerous despite `confirmed=true`?

**Exercise 7 – 202 Accepted.** `POST /report-jobs` returns `202` yet the job later fails. Which signals should the client rely on to conclude the final outcome?

**Exercise 8 – Evaluate statements.** True or false, with a brief explanation:

1. "Idempotent means the server runs the handler strictly once."
2. "Every HTTP 2xx indicates an asynchronous workflow has completed."
3. "DELETE can be idempotent even if the second call returns `404`."
4. "GET can automatically deduct money as long as the HTTP server still returns `200`."
5. "Safe means a method produces zero logs."
6. "PATCH is always non-idempotent, even when simply replacing one field with a fixed value."

<details>
<summary>Suggested answers</summary>

1. No. Logs, metrics, and caches can be auxiliary consequences, not client-requested business changes. Still, GET must never be used as a resource-modifying command.
2. No. Target state and intended effect are identical; idempotency does not require responses to match every time.
3. No, because adding 100 twice adds 200. Can use an operation ID/idempotency key, or model an operation setting target state with version/preconditions when sensible.
4. DELETE can be idempotent regarding resource removal, yet sending two emails is an observable impact that must be engineered. Send email only on **actual deletion state transitions**, or deduplicate by business operation ID.
5. Caller does not know the transaction already captured and resending can double-capture. Needs idempotency enforced by the provider/payment gateway, operation/payment ID to query, outcome persistence, and reconciliation.
6. GET must be safe semantically. Query `confirmed=true` does not change method properties; crawlers, prefetchers, and link scanners can still call the URL. Use an authenticated non-safe operation with confirmation and duplicate protection.
7. `202` only confirms acceptance. Client must inspect the job resource, published webhooks, or events and read the final `completed/failed` status.
8. (1) False: intended effect, not execution count. (2) False: `202` is not yet finished. (3) True. (4) Wrong in HTTP design: that endpoint violates GET's safety expectation. (5) False. (6) False: PATCH can be designed idempotent in specific contexts.

</details>

## 17. Checklist for Publishing Method and Side-Effect Contracts

Before publishing an API, provider and consumer teams should agree on:

1. **Intent**: is each endpoint reading, setting/replacing, partially modifying, deleting, or executing a business action?
2. **Right method**: are any business-changing operations hidden behind GET/HEAD/OPTIONS?
3. **Idempotency**: do repeated identical requests have the same intended effect? If not, how are clients guided to recover?
4. **Related side effects**: when are events, webhooks, emails, payments, inventory, and invoices triggered, and who guarantees no duplicates?
5. **Responses/statuses**: do `201`, `202`, `204`, `409`, `412`, `429`, `503` reflect published semantics?
6. **Uncertain network**: on timeout/`502`/`504`, which operation or resource does the client look up before retrying?
7. **Write preconditions**: are `ETag`, `If-Match`, `If-None-Match`, and conflict rules used appropriately?
8. **Security**: are authentication, object-level authorization, CSRF, tokens in URLs/logs, and resource permissions handled independently of method?
9. **Performance/caching**: is GET safe to prefetch/cache? Which responses must never be cached? Do heavy tasks need async jobs?
10. **Compatibility and testing**: will changing methods, error codes, resource states, or repeat semantics cause existing consumers to misbehave operationally?

Do not only test "calling once gets `200`." Real integrated systems encounter **repeated requests, lost responses, slow networks, async processing, and concurrent callers**. Method contracts must hold up across all of those cases.

## 18. References and Conclusion

- [RFC 9110 — HTTP Semantics, Section 9](https://www.rfc-editor.org/rfc/rfc9110): methods, safe/idempotent semantics, GET, HEAD, POST, PUT, DELETE, CONNECT, OPTIONS, and TRACE.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): PATCH semantics, idempotency cases, and change preconditions.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396): patching with merged JSON representations.
- [RFC 6902 — JavaScript Object Notation (JSON) Patch](https://www.rfc-editor.org/rfc/rfc6902): patch operations using `add`, `remove`, `replace`, `test`, etc.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): rules for reusing HTTP responses.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured HTTP error representation.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): declaring methods, requests, responses, and schemas in an API contract.

**Takeaway:** `safe` means the caller requests no business change; `idempotent` means repeating the same request has an **intended** effect equivalent to one call; `cacheable` means a response may be reused under HTTP conditions. Yet **observable business effects** also include resource changes, payments, emails, events, and webhooks. A reliable API must document and control these consequences, especially when responses are lost or callers retry.
