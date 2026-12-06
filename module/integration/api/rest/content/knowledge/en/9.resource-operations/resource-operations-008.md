# Cancellation, Approval, and Business State Transition Requests in REST APIs

## 1. Why business operations are more than CRUD

Designing REST APIs around **resources, URIs, and HTTP methods** gives systems clean contracts. Yet many real-world workflows are not simply creating, reading, updating, or deleting a record:

- A customer **requests cancellation** of an order. The system must verify whether shipping has begun, and may then release inventory and void or refund payment.
- A department manager **approves or rejects** a purchase request. The system must check roles, spending limits, current state, and approval history.
- Warehouse staff **transition** an order from `READY_TO_SHIP` to `SHIPPED`. Transitions carry preconditions and can trigger downstream shipping actions.

Modeling these operations as arbitrary edits like `PATCH /orders/123 {"status":"CANCELLED"}` lets clients bypass business rules, produce invalid states, or complicate auditing. Conversely, turning every path into `/cancelOrder`, `/approveOrder`, or `/setOrderStatus` reduces the API to a flat RPC list lacking resource structure.

This lesson belongs to the **Resource Operations** chapter of the **INTEGRATION_API_REST** module. It focuses on designing resources and URIs for **cancellation requests, approvals, and business state transitions**; picking `POST`, `PATCH`, `PUT`, or `DELETE` properly; and combining HTTP statuses, idempotency, preconditions, security, OpenAPI, and testing in Java/Spring.

**Learning objective:** After this lesson, learners can model business workflows into resources and state machines, design safely executable requests/responses, distinguish conflicts from authorization errors, and implement side-effecting operations without losing control under retries or asynchronous execution.

## 2. Start from domain language and invariants

Before picking URLs, answer:

1. **What object changes?** Order, purchase request, approval record, cancellation request, or shipment event?
2. **Who may request and who may decide?** Customer, approver, warehouse operator, or an automated workflow?
3. **What are the preconditions?** Current state, spending limits, ownership, data version, and external side effects.
4. **Is the outcome immediate or merely accepted?** A command might finish inside the current transaction or take minutes to execute.
5. **Is there a historical resource needing traceability?** Cancellation requests and approval decisions typically need their own ID, actor, timestamp, reason, and outcome.
6. **Can the same request be resent?** Timeouts, gateway retries, and background workers make duplicates normal occurrences.

Order example:

| Invariant | API consequence |
| --- | --- |
| An order handed to the carrier cannot be cancelled via pre-shipment cancellation | Check status and coordinate with warehouse before confirming cancellation |
| A cancellation request executes its business effect only once, even on POST retries | Idempotency key, cancellation request identifier, and persisted result |
| Cancellation may involve inventory and payment across separate services | Requires `PENDING`/`PROCESSING` states, orchestration, and compensation or reconciliation |
| Users may act only on orders within their permission scope | Enforce authorization per request and per resource |
| Every cancel/approve decision needs an audit trail | Record actor, reason, before/after state, timestamp, and correlation ID |

A well-designed HTTP contract expresses client **intent** while letting the server enforce invariants. Clients must never be the final authority for critical state transitions.

## 3. Choosing an endpoint model: updating a resource vs. creating a business resource

No single URL pattern suits every product. Base your choice on the **nature and lifecycle** of the operation.

| Need | Suitable model | Example |
| --- | --- | --- |
| Updating scoped attributes on a resource | `PATCH` with appropriate preconditions and permissions | `PATCH /orders/{id}` to edit delivery notes while permitted |
| Replacing full resource representation at a known URI | `PUT`, if the contract truly supports replacement semantics | `PUT /user-preferences/{userId}` |
| Creating a **business request** with its own ID and lifecycle | `POST` to a subcollection | `POST /orders/{id}/cancellation-requests` |
| Recording a **decision** with independent history | `POST` to a decisions collection | `POST /purchase-requests/{id}/decisions` |
| Triggering processing without a standalone result resource | `POST` to a clearly modeled resource with explicit contract | `POST /shipments/{id}/dispatches` |
| Removing a resource link if genuinely a deletion | `DELETE` on the resource URI | `DELETE /shopping-carts/{cartId}/items/{itemId}` |

**Never use `DELETE /orders/{id}` simply because people say "delete/cancel an order."** In HTTP, `DELETE` means removing the URI-to-resource association, whereas cancelling an order often preserves the record, logs a request, releases stock, and refunds payment. If an API intentionally models cancellation as `DELETE`, document those deletion semantics and expected effects explicitly; for auditable workflows, a cancellation-request resource usually expresses the domain much better.

Similarly, an "approve" action should not default to `PUT /requests/{id}` with client-written full JSON. When an approval decision is a business event with a reason, approver, and dedicated policies, model **decision** as a resource.

### 3.1. Should verb URIs ever be used?

A path such as `POST /orders/{id}/cancel` can be a pragmatic **command endpoint** choice if the contract is stable and thoroughly guarded. However, when you need history, multiple request tracking, async monitoring, or rejection-reason lookups, resource URIs like `/cancellation-requests` express the model far more cleanly.

Prefer **domain-meaningful nouns** and avoid generic catch-all endpoints like `POST /execute` taking arbitrary action names in the body. Readability, authorization, observability, and maintainability matter more than dogmatically enforcing "URLs must never contain verbs."

## 4. Design the state machine before writing controllers

### 4.1. Order and cancellation-request states

Suppose an order has these states:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAYMENT_AUTHORIZED: Payment authorized
    PAYMENT_AUTHORIZED --> FULFILLING: Warehouse accepted
    FULFILLING --> SHIPPED: Handed to carrier
    SHIPPED --> DELIVERED: Delivery confirmed
    CREATED --> CANCELLATION_PENDING: Request cancellation
    PAYMENT_AUTHORIZED --> CANCELLATION_PENDING: Request cancellation
    FULFILLING --> CANCELLATION_PENDING: Request cancellation if stoppable
    CANCELLATION_PENDING --> CANCELLED: Release/void confirmed
    CANCELLATION_PENDING --> CREATED: Cancellation rejected, resume
    CANCELLATION_PENDING --> FULFILLING: Cancellation rejected, resume
    CANCELLATION_PENDING --> PAYMENT_AUTHORIZED: Cancellation rejected, resume
```

This is a simplified diagram: to return accurately to the prior state when a cancellation request is rejected, the system must **persist the previous state** or equivalent workflow data. If cancelling during `FULFILLING` is permitted, confirm **the warehouse has not handed off the shipment** before finalizing; checking status only inside the Order DB does not eliminate races with the Shipment Service.

Each **cancellation request** has its own lifecycle:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PROCESSING: Worker picks up command
    PROCESSING --> SUCCEEDED: Order validly cancelled
    REQUESTED --> REJECTED: Preconditions not met
    PROCESSING --> REJECTED: Cannot cancel per business rules
    PROCESSING --> NEEDS_ATTENTION: External system state unknown
    NEEDS_ATTENTION --> PROCESSING: Reconciled / safe retry
    SUCCEEDED --> [*]
    REJECTED --> [*]
```

**Distinguish clearly:** `CANCELLATION_PENDING` is an **order** state; `REQUESTED`, `PROCESSING`, `SUCCEEDED`... are **cancellation request** states. Never equate "client submitted the request successfully" with "order was cancelled successfully."

### 4.2. State transition rules are business rules

| Current order state | Cancellation request | Recommended behavior |
| --- | --- | --- |
| `CREATED` | Authorized customer requests cancel | Accept; check related effects then finalize |
| `PAYMENT_AUTHORIZED` | Cancellation requested | Accept; handle payment void and inventory release |
| `FULFILLING` | Cancellation requested | Depends on stop-fulfillment capability; may reject or confirm with warehouse |
| `SHIPPED` / `DELIVERED` | Pre-shipment cancel requested | Reject per business rules; guide toward return/refund if supported |
| `CANCELLATION_PENDING` | Resent identical request | Return idempotent recorded result without spawning new effects |
| `CANCELLED` | New cancellation request sent | Return already-cancelled status or conflict per contract; never repeat side effects |

A transition **guard** is a required precondition, e.g., `currentState == PAYMENT_AUTHORIZED`, unshipped, authorized actor, unchanged version, no duplicate or conflicting operation running. **Effects** include state updates, audit records, event emission, and external service calls per workflow.

### 4.3. State machine for approvals

Suppose a purchase request has states:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Submit for approval
    SUBMITTED --> APPROVED: Authorized approver approves
    SUBMITTED --> REJECTED: Authorized approver rejects
    SUBMITTED --> WITHDRAWN: Requester withdraws
    APPROVED --> [*]
    REJECTED --> [*]
    WITHDRAWN --> [*]
```

An approval decision is valid only when the resource is `SUBMITTED`, the actor is authorized, no final decision exists yet, and business rules (limits, segregation of requester and approver, approval tiers) hold. If workflows require **multi-level approval**, this single-decision model does not suffice directly: expand into stages/levels and derive the overall state from individual steps.

## 5. API contract for cancellation requests

### 5.1. Creating a cancellation request

Suppose the client owns order `ord-123` and the API requires `Idempotency-Key`:

```http
POST /api/orders/ord-123/cancellation-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: cancel-ord-123-session-45
Expected-Order-Version: 7

{
  "reasonCode": "CUSTOMER_REQUEST",
  "comment": "Customer no longer needs the order"
}
```

`Expected-Order-Version` here is an **application-defined header**, not a standard HTTP header. It asks the server to verify the **parent order's** version before creating the cancellation request. If used, publish how clients obtain the version, how mismatches fail (usually `409 Conflict`), and retry rules. Even without a client-sent version header, the server must enforce state transition preconditions **atomically** in storage.

If the API **created and durably saved** a cancellation request resource, `201 Created` is an appropriate response, **even while the order cancellation executes asynchronously**:

```http
HTTP/1.1 201 Created
Location: /api/orders/ord-123/cancellation-requests/can-9001
Content-Type: application/json

{
  "id": "can-9001",
  "orderId": "ord-123",
  "status": "REQUESTED",
  "reasonCode": "CUSTOMER_REQUEST",
  "requestedAt": "2026-11-18T08:30:00Z",
  "links": {
    "self": "/api/orders/ord-123/cancellation-requests/can-9001",
    "order": "/api/orders/ord-123"
  }
}
```

Meaning of `201`: **the cancellation request resource was created**. It **does not** mean the order has transitioned to `CANCELLED`. Sample IDs and timestamps are illustrative; the production server generates its own values.

When the API **only accepts work for deferred processing** without immediately creating a result resource, `202 Accepted` fits well:

```http
HTTP/1.1 202 Accepted
Location: /api/operations/op-455
Content-Type: application/json
Retry-After: 3

{
  "operationId": "op-455",
  "status": "PENDING",
  "statusUrl": "/api/operations/op-455"
}
```

`202` only confirms the request was accepted for processing; it **does not guarantee ultimate success**. A monitor resource or status URL lets clients poll progress. `Retry-After` is optional guidance on when to check back, not mandatory on every 202.

### 5.2. Querying cancellation request and order status

```http
GET /api/orders/ord-123/cancellation-requests/can-9001 HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "can-9001",
  "orderId": "ord-123",
  "status": "SUCCEEDED",
  "requestedAt": "2026-11-18T08:30:00Z",
  "completedAt": "2026-11-18T08:31:10Z",
  "result": {
    "orderStatus": "CANCELLED"
  }
}
```

`GET` must be safe: reading status must never trigger additional cancellation or refund processing. For proactive updates, add authenticated webhooks/SSE under a separate contract; webhooks also require signature verification and deduplication.

### 5.3. Status codes by condition

| HTTP status | When to use | Example |
| --- | --- | --- |
| `200 OK` | Completed synchronously and returning result representation | Returns transitioned order |
| `201 Created` | Created cancellation-request or approval-decision resource | Created `cancellation-request` with ID |
| `202 Accepted` | Accepted for async execution, outcome not final yet | Created operation awaiting warehouse/payment |
| `204 No Content` | Completed synchronously with no response body | Successful state-update PATCH |
| `400 Bad Request` | Malformed JSON/syntax or invalid request parameter | Broken JSON |
| `401 Unauthorized` | Missing valid authentication | Missing bearer token |
| `403 Forbidden` | Authenticated yet barred from acting | User cannot approve another user's request |
| `404 Not Found` | Resource missing or deliberately hidden | Non-existent order ID |
| `409 Conflict` | Conflicts with **current business state** | Already shipped, cannot cancel under this flow |
| `412 Precondition Failed` | HTTP `If-Match` condition mismatches representation of **request's target resource** | `PATCH /orders/{id}` sent `"order-v7"` when order is v8 |
| `415 Unsupported Media Type` | Request body uses unsupported media type | Server accepts JSON only, client sent XML |
| `422 Unprocessable Content` | Syntactically valid content and supported media type, yet semantically unprocessable | Unsupported `reasonCode` per contract |
| `428 Precondition Required` | Server requires HTTP condition such as `If-Match` and client omitted it | `PATCH /orders/{id}` mandates If-Match |
| `429 Too Many Requests` | Rate limit exceeded | Too many requests in window |

Statuses are **choices to standardize in the API contract**; not every system uses all of them. Notably, `409` denotes business conflicts while `412` reflects an unsatisfied HTTP conditional request. Do not conflate the two, which leaves clients unsure whether to reload the resource or change action.

Example `409` with Problem Details:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "The order has already been handed to the carrier.",
  "instance": "/api/orders/ord-123/cancellation-requests",
  "code": "ORDER_ALREADY_SHIPPED"
}
```

Exclude private order details or internal system info from error responses. Stable error codes let clients decide whether to guide users toward returns or permit retries.

## 6. API contract for approvals and rejections

For a submitted purchase request, create a **decision** resource:

```http
POST /api/purchase-requests/pr-42/decisions HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: approve-pr-42-20261118
Expected-Request-Version: 4

{
  "decision": "APPROVE",
  "comment": "Within budget limit and procurement plan"
}
```

If saved and transitioned synchronously:

```http
HTTP/1.1 201 Created
Location: /api/purchase-requests/pr-42/decisions/dec-19
Content-Type: application/json

{
  "id": "dec-19",
  "requestId": "pr-42",
  "decision": "APPROVE",
  "statusAfter": "APPROVED",
  "decidedAt": "2026-11-18T09:20:00Z"
}
```

`Expected-Request-Version` is likewise an **application header** protecting the **parent purchase request's** version while the endpoint `POST`s to the `decisions` collection. It does not carry HTTP `If-Match` semantics on its own. On version mismatch, the illustrative contract uses `409`; to use standard `If-Match`/`412`, apply it directly on **the target resource URI being modified** with a conditional-supporting method.

For `REJECT`, the same collection accepts `{"decision":"REJECT","comment":"..."}`. Clients must never supply arbitrary `decidedBy` or `approvedBy` values as verified authority; **the server extracts the actor from the authenticated identity** and checks role, spending limits, and segregation-of-duties rules. Digital signatures, multi-tier approvals, delegation, or multi-approver quorums are additional business rules requiring testing.

**Alternative model:** `PATCH /api/purchase-requests/pr-42` with a payload updating `status` can make sense when modifying a controlled attribute without needing a standalone decision resource. However, when each approval action must be preserved as an independent event, `POST /decisions` expresses it more clearly. Either way, the server must enforce state machines and authorization on transitions.

### 6.1. Two concurrent approvers

Suppose A submits `APPROVE` and B submits `REJECT` for the same `SUBMITTED` request. Only **one final transition** may commit when policy allows a single decision-maker:

```text
T0: purchase_request.status = SUBMITTED, version = 4
T1: Approver A reads v4; Approver B reads v4
T2: A sends APPROVE with Expected-Request-Version: 4
T3: B sends REJECT with Expected-Request-Version: 4
T4: Server commits the winning request first, incrementing version to 5
T5: The other request receives 409 (business version conflict)
```

Even without a separate version header, competing state changes must be guarded via **atomic conditional updates** or optimistic locking; business conflicts can map to `409`. An idempotent replay of **the exact already-committed decision** returns the recorded outcome per contract rather than creating a second decision.

## 7. Idempotency for creating requests and decisions

### 7.1. POST is not idempotent by default

Under HTTP, `GET`, `PUT`, and `DELETE` are idempotent in **intended effect**, whereas `POST` carries no such built-in guarantee. Nevertheless, APIs can build **application-level idempotency** so clients can safely retry `POST` after timeouts.

Same request example:

```http
POST /api/orders/ord-123/cancellation-requests
Idempotency-Key: key-777
Content-Type: application/json

{"reasonCode":"CUSTOMER_REQUEST"}
```

The first call creates `can-9001`. If the client times out and resends **the same key, same principal/scope, and same payload**, the server must return **the exact recorded outcome** per published idempotency policy rather than creating `can-9002` and issuing a second refund. If the same key arrives with a different payload, return an idempotency conflict error (e.g., `409`) with a clear error code.

### 7.2. Designing idempotency keys

| Requirement | Reason |
| --- | --- |
| Scope key by tenant/principal, operation, or resource | Prevents key collisions across users and endpoints |
| Record key and request fingerprint | Detects reusing a key for different contents |
| Persist execution outcomes durably | Retries after restarts or failovers still return the same resource/outcome |
| Enforce unique constraint in authoritative DB | Prevents two concurrent requests with the same key from creating duplicate effects |
| Distinguish `IN_PROGRESS`, `COMPLETED`, and `FAILED` | Avoids re-executing operations while outcomes remain indeterminate |
| Define TTL/retention and post-expiration behavior | Clients understand replay limits; long-lived effects still need business dedup |

Client-generated keys should not contain secrets or personal data. Business identifiers like `orderId` and `cancellationRequestId` still require authorization checks—never treat an idempotency key as proof of ownership.

### 7.3. Cross-service retries

Idempotency at the HTTP edge **is not enough** once workers call Inventory, Payment, or Warehouse:

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant DB as Order DB + Outbox
    participant Worker
    participant Payment
    participant Warehouse

    Client->>API: POST cancellation request (Idempotency-Key)
    API->>DB: TX: create request + order pending + outbox
    DB-->>API: Commit
    API-->>Client: 201 Created (request resource)
    DB-->>Worker: Relay dispatches / worker picks up
    Worker->>Warehouse: Stop fulfillment (operationId)
    Warehouse-->>Worker: Fulfillment stopped
    Worker->>Payment: Void/refund by state (operationId)
    Payment-->>Worker: Result
    Worker->>DB: TX: persist outcome + outbox
    Client->>API: GET /cancellation-requests/{id}
    API-->>Client: 200 SUCCEEDED / REJECTED / NEEDS_ATTENTION
```

In real deployments, Warehouse/Payment integrations must handle **timeouts, duplicates, late arrivals, and reconciliation**. Payment Service calls must pass idempotency keys compatible with the provider contract. Never treat an HTTP timeout as proof that a payment or refund did not happen.

**Transactional Outbox** keeps state changes and event-publishing intent inside the same local transaction. It does not magically yield end-to-end exactly-once delivery: brokers can redeliver messages, so consumers need inboxes/dedup and stable command IDs.

## 8. Concurrency, ETag, If-Match, and atomicity

### 8.1. Why race conditions must be guarded

An application check such as:

```text
if order.status == PAYMENT_AUTHORIZED:
    order.status = CANCELLATION_PENDING
    save(order)
```

fails if a concurrent request transitions the order to `SHIPPED`. Both read the stale status and write over each other. The server must enforce invariants **at the commit point**, not merely via `if` statements on previously read objects.

### 8.2. Optimistic concurrency with the target resource's ETag

Client reads the order:

```http
GET /api/orders/ord-123 HTTP/1.1
```

```http
HTTP/1.1 200 OK
ETag: "order-v7"
Content-Type: application/json

{"id":"ord-123","status":"PAYMENT_AUTHORIZED"}
```

If the API supports **direct updates** to `order` (e.g., editing delivery notes while eligible), the client sends a request **to the order URI itself** with the ETag just read:

```http
PATCH /api/orders/ord-123 HTTP/1.1
If-Match: "order-v7"
Content-Type: application/merge-patch+json

{"deliveryNote":"Leave at reception"}
```

Assuming the API declares and supports JSON Merge Patch, if the order is already at version 8, `If-Match` fails and the server can return:

```http
HTTP/1.1 412 Precondition Failed
ETag: "order-v8"
Content-Type: application/problem+json

{"type":"about:blank","title":"Precondition Failed","status":412}
```

`If-Match` uses **strong comparison** under HTTP; never use weak ETags like `W/"..."` to guard critical writes. ETags must accurately reflect the **target resource's** representation allowed by the API as a precondition. On `POST /orders/{id}/cancellation-requests`, the target URI is **the cancellation-requests collection**, so `If-Match` does not automatically mean the **parent order's** ETag. That is why Section 5 illustrated an application header `Expected-Order-Version` instead of misusing `If-Match`.

When a contract uses **`PATCH /orders/{id}`** to perform an allowed state transition, the order's `If-Match` is a clean choice and `412`/`428` fit HTTP semantics naturally. With `POST` using an application version header, version conflicts map to `409` in our sample contract.

### 8.3. Atomic conditional update

The SQL below illustrates the order guard inside **one database transaction**:

```sql
BEGIN;

-- If status or version changed, do not transition state.
UPDATE orders
SET status = 'CANCELLATION_PENDING',
    version = version + 1
WHERE id = :order_id
  AND version = :expected_version
  AND status IN ('CREATED', 'PAYMENT_AUTHORIZED')
RETURNING id, version;

-- Only if UPDATE returned exactly one row:
-- 1) INSERT cancellation_requests with unique request_id/idempotency.
-- 2) INSERT outbox_events with unique event_id.
-- 3) COMMIT all. Otherwise ROLLBACK.

COMMIT;
```

`UPDATE ... RETURNING` here uses PostgreSQL syntax. If 0 rows return, the handler must diagnose which guard failed and map the error (`409` when business version or state is invalid; `404` when absent/hidden). On a **direct PATCH** endpoint with `If-Match`, an unmet HTTP precondition maps to `412`. Idempotency unique keys belong in the same authoritative boundary; when two requests share a key concurrently, handle unique conflicts and return the saved outcome once the winning transaction commits.

**Note:** an SQL statement in the Order DB protects only Order DB data. If a separate warehouse service already started shipping, flipping Order to `CANCELLATION_PENDING` **does not automatically stop** Warehouse from dispatching. Coordinate via warehouse reserve/stop/confirm protocols, status checks, and fallback paths when cancellation comes too late.

## 9. Asynchronous handling and intermediate states

Many business operations span external services and cannot finish before the HTTP response returns:

```mermaid
flowchart TD
    A[Client creates cancellation request] --> B[API authenticates, authorizes, saves request and outbox]
    B --> C[REQUESTED / PROCESSING]
    C --> D{Warehouse stopped fulfillment?}
    D -->|No| E[REJECTED + business reason]
    D -->|Yes| F{Payment handled safely?}
    F -->|Yes| G[SUCCEEDED, order CANCELLED]
    F -->|Unknown| H[NEEDS_ATTENTION + reconcile and retry]
    H --> F
```

Crucially, **maintain two status levels**: the processing request's status and the target resource's status. Example:

```json
{
  "id": "can-9001",
  "status": "PROCESSING",
  "order": {
    "id": "ord-123",
    "status": "CANCELLATION_PENDING"
  },
  "progress": "WAITING_FOR_PAYMENT_VOID"
}
```

Clients must not keep firing POSTs with the same content endlessly. Once holding `requestId`, `GET` the cancellation-request resource or listen via authenticated update channels. If the very first response was lost, retry with **the same Idempotency-Key** to recover the server's result.

### 9.1. Turning state transitions into resilient workflows

Production flows typically require:

- Bounded retries, exponential backoff/jitter, and dead-letter handling.
- Deduplication by `commandId`/`eventId`, storing outcomes durably.
- Explicit business timeouts, distinguishing confirmed failures from unknown outcomes.
- Compensating actions for previously reserved resources or processed funds.
- Manual-intervention states and reconciliation workflows with clear ownership.
- Protection against **late successes** arriving after a workflow already moved states.

For instance, if `voidPayment` times out, never automatically trigger a `refund` before verifying the PSP's actual state. Once funds are captured, refund logic differs from voiding an authorization. Financial calls require stable operation IDs and authenticated webhooks.

## 10. Authorization and auditing for state transitions

Define **who may request**, **who approves**, and **who runs technical steps**. Build a matrix:

| Role | Request cancel on own order | Approve purchase request | Confirm shipment |
| --- | --- | --- | --- |
| Customer | Yes, when eligible | No | No |
| Support agent | Yes, within granted scope | Usually no | No |
| Authorized approver | Does not auto-grant order cancel | Yes, within limit and workflow | No |
| Warehouse staff | No | No | Yes, for assigned shipments |
| System job | Only under service identity and valid commands | Only if designed as automated | Under service account and workflow |

HTTP `401` reflects missing/invalid **authentication**; `403` indicates an authenticated actor is **not authorized**. Some APIs intentionally return `404` to hide resource existence, yet that policy must be consistent and leak no info via body or timing.

### 10.1. Authorization belongs in the final handling service

Never rely on hidden UI buttons or API gateway authentication alone to skip service-layer authorization. In `POST /purchase-requests/{id}/decisions`, the server must verify:

1. Actor is logged in and belongs to the right tenant/org unit.
2. Actor holds `APPROVE_PURCHASE_REQUEST` within this scope.
3. Actor complies with **no self-approval** policies where applicable.
4. Approval limit and tier match the amount/category.
5. Resource remains in an eligible state and version.
6. Decision and audit use server-verified identity, never trusting client-supplied `approvedBy`.

Keep credentials, signatures, and sensitive info out of URLs and unnecessary events. If comments/reasons hold personal data, enforce read permissions and retention windows.

### 10.2. Auditing and traceability

Each critical decision or transition should capture:

| Field | Purpose |
| --- | --- |
| `operationId` / `requestId` | Trace a logical request across retries |
| `actorId` and `actorType` | Identify human or service actor |
| `resourceId`, `tenantId` | Scope permissions and reconciliation |
| `fromState`, `toState` | Show exact state change |
| `reasonCode`, `comment` | Business justification; redact sensitive details if needed |
| `occurredAt`, `correlationId` | Reconstruct timelines across services |
| `idempotencyKey` (or hash) | Identify retried requests |
| `policyVersion` | Identify which rule version governed the decision for audits |

Never delete decision history merely because a resource reached a terminal state. Audit logs need tamper-resistance and retention matching legal/business obligations.

## 11. Java/Spring Boot: separating HTTP contracts from business rules

The examples use **Java 17+, Spring Boot 3/Spring MVC 6**, focusing on endpoint definitions and service responsibilities. Remaining interfaces/DTOs represent application contracts to implement separately; the snippets illustrate architecture, not a standalone runnable project.

### 11.1. Controller receiving cancellation requests

```java
package example.orders.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import java.net.URI;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders/{orderId}/cancellation-requests")
public class CancellationRequestController {

    private final CancellationApplicationService service;

    public CancellationRequestController(CancellationApplicationService service) {
        this.service = service;
    }

    public record CancellationInput(@NotBlank String reasonCode,
                                    String comment) {}

    public record CancellationView(String id, String orderId,
                                   String status, String reasonCode) {}

    @PostMapping
    public ResponseEntity<CancellationView> requestCancellation(
            @PathVariable String orderId,
            @Valid @RequestBody CancellationInput input,
            @RequestHeader("Idempotency-Key") String idempotencyKey,
            @RequestHeader(value = "Expected-Order-Version", required = false)
                String expectedOrderVersion,
            Authentication principal) {

        // Service enforces permissions, expected version, state transition,
        // idempotency, auditing, and outbox within a proper transaction.
        CancellationView created = service.create(
                orderId, principal.getName(), idempotencyKey,
                expectedOrderVersion, input);

        URI location = URI.create("/api/orders/" + orderId
                + "/cancellation-requests/" + created.id());
        return ResponseEntity.created(location).body(created);
    }

    @GetMapping("/{requestId}")
    public CancellationView get(
            @PathVariable String orderId,
            @PathVariable String requestId,
            Authentication principal) {
        return service.findVisibleTo(orderId, requestId, principal.getName());
    }
}
```

`Authentication` and `@Valid` behavior depend on the project's Spring Security / Bean Validation setup. The service must **genuinely authorize access to the order**: passing `principal.getName()` from the controller only conveys identity, not authorization. Before embedding client-passed IDs into response URIs, validate ID format or use URI builders / server-issued canonical values.

### 11.2. Business service and transaction

Service flow expressed in pseudocode:

```text
createCancellation(orderId, actor, key, expectedVersion, payload):
    authorize(actor, "REQUEST_CANCELLATION", orderId)
    validate_request_format(payload)

    begin_transaction()
        previous = find_idempotency_record(actor, orderId, key)
        if previous exists:
            verify_same_payload_or_fail_conflict(previous, payload)
            return previous.recorded_response

        order = load_order_for_update_or_optimistic_version(orderId)
        validate_expected_order_version_if_supplied(order, expectedVersion)
        assert_cancellation_allowed_for_order_state(order)

        request = insert_cancellation_request(...)
        update_order_conditionally_to_CANCELLATION_PENDING(...)
        insert_idempotency_result(actor, orderId, key, payload, request)
        insert_outbox_event("CancellationRequested", request.id, order.id)
    commit_transaction()

    return request_created_response
```

The pseudocode portrays **one local transaction**; real implementations must handle concurrency via unique constraints, locks/versions, and exception mapping. Never publish broker messages **before** the transaction commits, nor expect a post-commit broker call to be atomic with the DB. An outbox relay emits events post-commit; workers and downstream systems execute idempotently.

### 11.3. Explicit error-handling contracts

Spring's `ProblemDetail` standardizes errors:

```java
@ExceptionHandler(BusinessConflictException.class)
ResponseEntity<ProblemDetail> conflict(BusinessConflictException ex) {
    ProblemDetail body = ProblemDetail.forStatus(409);
    body.setTitle("Business state conflict");
    body.setDetail(ex.getMessage()); // Use controlled messages only.
    body.setProperty("code", ex.errorCode());
    return ResponseEntity.status(409).body(body);
}
```

In production, put handlers in `@RestControllerAdvice` with dedicated mappings for validation (`400`/`422` per contract), `412`, `428`, `401`/`403`, and system errors. Never return raw exceptions or stack traces to clients. Ensure any failure inside a transaction causes local changes to **roll back** as intended.

### 11.4. Do not confuse annotations with operational guarantees

| Tool | What it gives | What it does NOT solve alone |
| --- | --- | --- |
| `@PostMapping` | Routes by method | Idempotency or duplicate-request handling |
| `@Valid` | Validates DTO constraints | Cross-resource state rules |
| `@PreAuthorize` / security filter | Partial access checks | Complex domain/ownership checks unless implemented |
| `@Transactional` | Atomicity within configured transaction manager/DB | Transactions across PSPs, brokers, and external services |
| JPA `@Version` | Entity optimistic locking | End-to-end idempotency or fencing on external systems |
| Outbox and message broker | More reliable post-commit task dispatch | System-wide exactly-once execution |

## 12. OpenAPI documenting operations and states

Contracts should specify sub-resources, idempotency keys, preconditions, HTTP statuses, and schemas. Minimal OpenAPI 3.1 example:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /api/orders/{orderId}/cancellation-requests:
    post:
      operationId: requestOrderCancellation
      summary: Create a cancellation request
      parameters:
        - in: path
          name: orderId
          required: true
          schema: { type: string }
        - in: header
          name: Idempotency-Key
          required: true
          schema: { type: string, minLength: 1 }
        - in: header
          name: Expected-Order-Version
          required: false
          description: Application-specific version of the parent order
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [reasonCode]
              properties:
                reasonCode: { type: string }
                comment: { type: string }
      responses:
        '201':
          description: Cancellation request resource created
          headers:
            Location:
              description: URI of the cancellation request
              schema: { type: string }
        '400': { description: Invalid request }
        '401': { description: Authentication required }
        '403': { description: Not authorized }
        '404': { description: Order not found or hidden }
        '409': { description: Business conflict or idempotency conflict }
  /api/orders/{orderId}/cancellation-requests/{requestId}:
    get:
      operationId: getCancellationRequest
      parameters:
        - in: path
          name: orderId
          required: true
          schema: { type: string }
        - in: path
          name: requestId
          required: true
          schema: { type: string }
      responses:
        '200': { description: Cancellation request status }
        '404': { description: Request not found or hidden }
```

This skeleton focuses on operations/paths; before publishing, add `securitySchemes`, response/error schemas, examples, idempotency policy, and async lifecycle descriptions. Declaring statuses in OpenAPI **does not make the server enforce them**; pair with contract and integration tests.

## 13. Testing business state transitions

### 13.1. Test matrix

| Scenario | Check | Expectation |
| --- | --- | --- |
| Valid `CREATED` order, authorized actor | POST cancellation request | `201`, `Location`, request `REQUESTED`; order in intermediate state |
| Repeated POST with same key/payload | Send twice or concurrently | Same request/outcome per contract; only one effect |
| Same key, different payload | Change `reasonCode` on retry | Idempotency conflict error |
| Order already `SHIPPED` | POST pre-shipment cancel | `409` with appropriate business error code |
| Stale order business version | POST cancel with mismatched `Expected-Order-Version` | `409`, no request or outbox event created |
| Stale ETag on direct order edit | `PATCH /orders/{id}` with mismatched `If-Match` | `412`, order unchanged |
| Missing required HTTP precondition | `PATCH /orders/{id}` omitting `If-Match` when policy requires it | `428`, data unchanged |
| Unauthenticated | POST or GET protected resource | `401` per security contract |
| Not order owner | POST cancel on someone else's order | `403` or `404` per anti-disclosure policy |
| Creator self-approves when forbidden | POST `APPROVE` | `403`/`409` per agreed policy classification |
| Two opposing approvers | Two POSTs at same version | One decision commits; one concurrency error |
| Worker dies after commit before publish | Restart relay | Event published after restart, no lost update |
| Event delivered twice | Run same command twice | No double inventory release / void / refund |
| PSP times out after accepting call | Reconcile and retry with same operation ID | No duplicate financial transaction |
| Poll request while processing | GET `REQUESTED`/`PROCESSING` | `200` with actual state, zero side effects |
| Late warehouse result after cancel | Deliver out-of-order event | Workflow guards and reconciles; avoids corrupt final state |

### 13.2. Test core domain logic before HTTP

For state machines, test valid and invalid transitions across every input state, plus concurrency at transaction boundaries. Example:

```java
// Service-layer test pseudocode:
// given order.status = SHIPPED
// when createCancellation(orderId, actor, uniqueKey, ...)
// then BusinessConflictException(code = "ORDER_ALREADY_SHIPPED")
// and no cancellation request persisted
// and no payment/warehouse command emitted
```

Controller tests verify **status, headers, body**; service/DB tests verify **business invariants, atomicity, unique keys, and side effects**. In multi-service architectures, run integration/fault tests across brokers, gateways, and PSP sandboxes to verify real retry paths.

### 13.3. Pre-release review checklist

- [ ] Endpoints have clear resources/URIs and HTTP methods matching business intent.
- [ ] State machine lists guards, effects, and invalid transitions.
- [ ] `201` describes created resources; `202` describes pending work with a status lookup URL.
- [ ] `409` for business/application-version conflicts; `412` and `428` for HTTP conditional requests on the right target resource.
- [ ] `POST` is protected by idempotency and duplicate checks in the authoritative DB.
- [ ] State/audit/outbox updates commit atomically in one local transaction.
- [ ] Authorization checks actor, role, tenant, ownership, and multi-tier policies.
- [ ] Reading status via `GET` triggers zero side effects.
- [ ] Workers handle retries, duplicates, timeouts, late responses, and external reconciliation.
- [ ] OpenAPI, gateway, CORS, controllers, and tests agree on paths/methods.
- [ ] Correlation IDs, stuck-state metrics, and scoped logs/audits are configured.

## 14. Case study exercise

An internal expense system has `/expense-claims/{id}` with states `DRAFT`, `SUBMITTED`, `APPROVED`, `REJECTED`, `PAID`. Rules:

- Creators can submit from `DRAFT`, yet cannot self-approve.
- Approvers have a 20 million VND limit.
- Once `APPROVED`, claims cannot be rejected afterward; once `PAID`, history cannot be deleted.
- Payouts run asynchronously and can time out.

**Practice tasks:** (1) Propose URIs for submission and approve/reject decisions; (2) draw the state machine; (3) choose statuses for valid approval, over-limit approval, version-colliding decision, and in-progress payout; (4) specify idempotency scope and at least three concurrency/failure tests.

**Solution hints:** use `POST /expense-claims/{id}/submissions` to create a submission resource and `POST /expense-claims/{id}/decisions` to record decisions; `APPROVED` ends the approval cycle, not necessarily `PAID`. Valid decisions creating a resource can return `201`; accepted payout commands can return `202` with an operation URL; exceeding limits must be blocked by authorization/business policy (`403` or `409` per clear contract). For `POST /decisions` using an API-defined parent version header, stale versions can return `409`; mismatched `If-Match` on `PATCH /expense-claims/{id}` returns `412`. Test two concurrent approvers, duplicate POSTs with the same key, PSP timeouts, and late callbacks. For multi-tier approvals, add explicit approval steps rather than letting every approver set `APPROVED` directly.

## 15. Conclusion

**Cancellation, approval, and state transition** requests are business operations carrying preconditions, histories, and potentially cross-database effects. REST APIs should model **target resources**, **request/decision resources**, and **processing lifecycles** explicitly; choose methods by semantics rather than treating every action as CRUD or letting clients freely mutate status fields.

A solid contract combines **state machines, authorization, idempotency, concurrency control, accurate HTTP statuses, auditing, outbox/workers, and async status tracking**. In Java/Spring, controllers merely terminate the HTTP protocol; business correctness must be enforced at transaction boundaries and inside side-effecting services, then proven with targeted tests.
