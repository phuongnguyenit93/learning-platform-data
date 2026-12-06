# Representing Business State with Resources

## Lesson Objectives

In the **Resource Modeling** chapter of the **INTEGRATION_API_REST** module, this lesson addresses a core design question: how should clients observe and influence business lifecycles through REST resources?

After this lesson, you will be able to:

- Distinguish business state, HTTP status, and storage/technical state.
- Model a lifecycle using states, transitions, and transition conditions.
- Choose between updating a state attribute and creating a business resource such as a cancellation request or payment.
- Design URIs, requests, responses, and errors so clients understand state-transition outcomes.
- Handle concurrent updates, request retries, and asynchronous jobs within a business flow.
- Turn those decisions into contracts implementable and testable in Java/Spring or equivalent technologies.

The running example is an order-placement system. The rules below are **conventions of the illustrative system**, not a mandatory lifecycle for every sales platform.

## 1. What Questions Does Business State Answer?

An order is more than a set of database columns. At any moment, the business needs to know what stage the order is in, what can happen next, and why an operation might be rejected.

Examples:

- A draft order allows editing address and item quantities.
- A confirmed order locks its contents, yet can be paid or cancelled per policy.
- A paid order requires a refund workflow if the customer requests cancellation.
- An order handed off to a carrier cannot be cancelled through the normal flow.

A `CONFIRMED` status is only useful when tied to meanings and rules like these. Simply adding a `status` string and letting clients assign any value does not model a business lifecycle.

### Three Easily Confused Concepts

| Concept | Example | Meaning |
| --- | --- | --- |
| Business state | `order.status = "CONFIRMED"` | The order is currently in the confirmed stage |
| HTTP status code | `200 OK`, `409 Conflict` | Processing result of a specific HTTP request |
| Storage/technical state | `version = 8`, `deleted_at`, worker processing flag | Serves synchronization, persistence, or operations |

A `GET /orders/ord-1042` request can return `200 OK` for a `CANCELLED` order. HTTP succeeded because the resource was read; the order being cancelled is business content.

Conversely, `409 Conflict` does not mean the order has status `CONFLICT`. It indicates the current request conflicts with the resource's state or existing constraints.

## 2. Distinguishing Resource, Representation, and State Transition

A **resource** is an identified object the API allows referencing, such as order `ord-1042`.

A **representation** is the data the API sends for the resource at a given point in time. A JSON representation may contain status, total, links, and update timestamp.

A **state transition** is a valid lifecycle change, such as `DRAFT` to `CONFIRMED`. The change may be triggered by a user request or an event from another system.

Example reading an order:

```http
GET /orders/ord-1042 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord-1042-v7"
Cache-Control: private, no-cache

{
  "id": "ord-1042",
  "status": "DRAFT",
  "total": {
    "amount": "1250000",
    "currency": "VND"
  },
  "updatedAt": "2026-11-17T02:00:00Z",
  "links": {
    "self": "/orders/ord-1042",
    "confirmation": "/orders/ord-1042/confirmation",
    "cancellations": "/orders/ord-1042/cancellations"
  },
  "allowedTransitions": ["CONFIRM", "CANCEL"]
}
```

Here:

- `id` and URI identify the order; this identity never changes when the order transitions states.
- `status` is a stable contract state code, not a UI-localized label.
- `allowedTransitions` is a hint based on data, caller identity, and policy at read time.
- `ETag` is the representation version validator, reused in concurrency control examples.
- `private, no-cache` allows private caches to store the representation while requiring revalidation before reuse. This is an illustrative choice; more sensitive data may require `no-store`.

The field names in `links` and `allowedTransitions` above are API-specific conventions. Clients need the contract to know HTTP methods, request bodies, and action semantics; these names do not automatically establish a standard hypermedia control protocol.

Clients must not treat `allowedTransitions` as permanently granted execution rights. After reading, state or permissions can change. The server must recheck when processing requests.

## 3. Modeling the Lifecycle Before Picking Endpoints

Start with business questions:

1. Which stages are meaningful to users?
2. What is allowed to change at each stage?
3. Which transitions are permitted, and who may execute them?
4. Which data is required during a transition?
5. Are there external side effects such as capturing payment, reserving stock, or dispatching shipping?
6. Upon failure, what state does the system retain and how do users proceed?

For this example, the order lifecycle convention is:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CONFIRMED: Confirm
    DRAFT --> CANCELLED: Cancel
    CONFIRMED --> PAID: Payment recorded
    CONFIRMED --> CANCELLED: Cancel before payment
    PAID --> FULFILLED: Handed off to carrier
    CANCELLED --> [*]
    FULFILLED --> [*]
```

`FULFILLED` in this example means handed off to the carrier. If a business needs to distinguish delivered, received, and reconciled, corresponding milestones must be modeled.

### The Transition Table Is the Core Business Contract

| Current state | Transition | Key conditions | Resulting state |
| --- | --- | --- | --- |
| `DRAFT` | Confirm | Valid line items, complete address, sales policy satisfied | `CONFIRMED` |
| `DRAFT` | Cancel | Order owner or authorized staff | `CANCELLED` |
| `CONFIRMED` | Record payment | Valid payment proof, matching amount and currency, transaction not previously recorded | `PAID` |
| `CONFIRMED` | Cancel | No payment recorded yet, meets cancellation policy | `CANCELLED` |
| `PAID` | Hand off to carrier | Goods prepared, caller authorized to confirm handoff | `FULFILLED` |

There is no `DRAFT → FULFILLED` row, so the server must reject requests skipping mandatory stages.

There is no direct `PAID → CANCELLED` row. That case requires a dedicated workflow to handle refunds. Never simply set `CANCELLED` and ignore captured funds.

### States Do Not Replace Business Invariants

Certain rules must hold true after every operation:

- A `CONFIRMED` order must have at least one valid line item.
- A `PAID` order must have payment evidence accepted by the system.
- An external payment transaction must never be recorded twice.
- A `CANCELLED` order must not generate new carrier handoff requests under normal flow.

These rules are **invariants**. Controllers, background jobs, and event handlers must all go through the appropriate business protection layer; checking at a single endpoint is not enough.

## 4. Choosing How to Represent a Business Change

No single URI pattern fits every state transition. What must be preserved is clarity of resource semantics, HTTP methods, and business constraints.

### Option A: Updating State as an Attribute

```http
PATCH /orders/ord-1042 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-ord-1042-v7"

{
  "status": "CONFIRMED"
}
```

This fits when:

- The transition is simple and processed immediately.
- There is little or no extra input data.
- There is no need for a transition record with its own URI and lifecycle.
- The API clearly specifies which attributes clients may edit.

The body above expresses the desired state. The server must still validate the transition graph, permissions, data, and version.

Do not map raw JSON straight onto entities to allow editing arbitrary attributes. Fields like `paidAt`, `paymentStatus`, or `createdBy` should only be updated through controlled business workflows.

With JSON Merge Patch, `null` means deleting the property in the patch model. The contract must reject deleting required attributes like `status` rather than leaving data in an undefined state.

### Option B: Representing a Milestone with Fixed Identity

If each order has at most one valid confirmation and confirming carries its own data, it can be modeled as a singleton resource:

```http
PUT /orders/ord-1042/confirmation HTTP/1.1
Content-Type: application/json

{
  "acceptedTermsVersion": "2026-10",
  "customerReference": "PO-8841"
}
```

The server can return `201 Created` with `Location` when creating the confirmation milestone for the first time. If the resource already exists and a repeated request carries the same intent, the contract can return the existing representation with `200 OK`, or `204 No Content` if returning no body.

Choosing `PUT` means the client knows the target URI and sends the desired representation of that resource. The intended effect of repeating identical requests must remain idempotent: never create another confirmation or repeat side effects like reserving stock.

Do not pick `PUT` merely to name a command. This design must specify what the `confirmation` resource expresses, accepted fields, and how requests with different contents are handled once confirmed.

### Option C: Creating a Business Resource with Its Own Lifecycle

A cancellation request may need a reason, requester, approval, refund, and processing history. Then it deserves its own identity:

```http
POST /orders/ord-1042/cancellations HTTP/1.1
Content-Type: application/json
Idempotency-Key: cancel-ord-1042-9f2a

{
  "reasonCode": "CUSTOMER_REQUEST",
  "comment": "Customer changed delivery plans"
}
```

If cancellation completes immediately:

```http
HTTP/1.1 201 Created
Location: /orders/ord-1042/cancellations/can-301
Content-Type: application/json

{
  "id": "can-301",
  "orderId": "ord-1042",
  "status": "COMPLETED",
  "reasonCode": "CUSTOMER_REQUEST",
  "orderStatusAfter": "CANCELLED",
  "completedAt": "2026-11-17T02:05:00Z"
}
```

`can-301` is the cancellation request; `ord-1042` remains the order. The statuses of the two resources answer different questions:

- `cancellation.status`: how far has the cancellation process progressed?
- `order.status`: what stage is the order in?

Do not add intermediate resources for every tiny assignment. Editing a note probably does not need a `note-change-request`. Dedicated resources shine when there is identity, data, permissions, history, or an independent lifecycle to track.

### Quick Selection Guide

| Situation | Model to consider | Points to clarify |
| --- | --- | --- |
| Simple transition, handled immediately | `PATCH /orders/{id}` | Editable fields and valid transitions |
| Single milestone, known URI | `PUT /orders/{id}/confirmation` | Milestone representation, invariants, repeat behavior |
| Multiple requests, history, or long-running | `POST /orders/{id}/cancellations` | Identity, lifecycle, idempotency, and outcomes |
| Independent business object | `POST /payments`, `POST /shipments` | Relationship to order and sync rules |

Pick one primary approach per business capability. If both `PATCH status=CANCELLED` and creating `cancellation` are allowed, ensure both paths obey the same rules. In many systems, exposing only the cancellation-request path is easier to govern.

## 5. URIs and Methods Must Match the Contract

A resource design must make clear what object is being created, read, or edited.

| Design | Assessment |
| --- | --- |
| `GET /orders/ord-1042` | Reads the order and current status |
| `PATCH /orders/ord-1042` | Modifies parts of the representation allowed by contract |
| `POST /orders/ord-1042/cancellations` | Creates a cancellation request linked to the order |
| `GET /orders/ord-1042/cancellations/can-301` | Tracks a cancellation request |
| `GET /cancelOrder?id=ord-1042` | Uses GET for business side effects, violating GET's safe semantics |
| `DELETE /orders/ord-1042` to keep the order yet mark cancelled | Misleading if the contract actually performs business cancellation |

Business cancellation and resource deletion can have different meanings. If cancelled orders still need to be read for customer support and reconciliation, represent cancellation via status or a cancellation resource. Never use `DELETE` simply because the UI button says "Cancel."

Action-named endpoints like `POST /orders/{id}/cancel` can still be defined consistently under HTTP. However, before choosing one, check whether the domain has a clearer resource concept like `cancellation`. Turning a verb into a noun without defining identity and contract does not improve the model either.

## 6. Returning State Transition Results over HTTP

### Synchronous Success

After a completed update, the API can return the current representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord-1042-v8"

{
  "id": "ord-1042",
  "status": "CONFIRMED",
  "confirmedAt": "2026-11-17T02:03:00Z",
  "updatedAt": "2026-11-17T02:03:00Z"
}
```

If returning `204 No Content`, the response has no body. Clients may need to re-read if they want the new status or server-computed fields.

### Errors Must Explain Actionable Causes

Suppose a client tries to cancel an order already handed off to the carrier:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-transition-not-allowed",
  "title": "Cannot cancel order in current state",
  "status": 409,
  "detail": "Order has already been handed off to carrier; use the return process.",
  "instance": "/orders/ord-1042",
  "code": "ORDER_TRANSITION_NOT_ALLOWED",
  "currentStatus": "FULFILLED",
  "requestedTransition": "CANCEL"
}
```

In this example, `status: 409` on the error object is the HTTP code, while `currentStatus` is the business state. `code`, `currentStatus`, and `requestedTransition` are API-defined extension fields.

Clients should branch on stable codes like `code`. Never parse `detail` strings, as wording may change or be localized.

| Scenario | HTTP code per illustrative contract | Guidance for client |
| --- | --- | --- |
| Malformed JSON or structural type error | `400 Bad Request` | Fix request |
| Unauthenticated or invalid credentials | `401 Unauthorized` | Perform authentication flow |
| Authenticated but lacking operation permission | `403 Forbidden` | Do not retry with same permissions |
| Resource not found | `404 Not Found` | Verify resource identity |
| Structurally valid request missing required business data | `422 Unprocessable Content` | Supply or fix data |
| Transition invalid in current state | `409 Conflict` | Read new state and pick valid action |
| `If-Match` no longer matches | `412 Precondition Failed` | Re-read before deciding to retry |
| Endpoint requires version precondition but none sent | `428 Precondition Required` | Supply precondition per contract |

Boundaries between certain validation errors may be defined differently by another API. The contract must remain consistent and error examples must match actual implementation behavior.

Do not return internal details such as SQL queries, stack traces, or sensitive payment data. Whether to return `403` or mask existence with `404` for unauthorized resources also requires a consistent policy.

## 7. Transitions Must Be Safe Under Concurrency

Two requests might both read an order at version 7:

- Request A wants to confirm the order.
- Request B wants to edit line items of the draft order.

If both merely check a stale copy and overwrite, the system might end up with a confirmed order whose contents were modified unlawfully.

### Use Version Preconditions at the API

The client reads `ETag: "order-ord-1042-v7"`, then sends:

```http
PATCH /orders/ord-1042 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-ord-1042-v7"

{
  "status": "CONFIRMED"
}
```

If the resource version has changed, the server returns `412 Precondition Failed` and applies no changes.

`If-Match` uses strong comparison. A weak ETag like `W/"..."` is unsuitable for this check. Clients must treat ETags as opaque values and never increment version numbers inside the string.

### HTTP Checks Do Not Replace Server-Side Atomicity

Version preconditions must be enforced through to the data write. Simply comparing the ETag in the controller and writing unconditionally still leaves a race window.

Illustrative SQL example:

```sql
UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1,
    confirmed_at = :confirmed_at
WHERE id = :order_id
  AND status = 'DRAFT'
  AND version = :expected_version;
```

If zero rows are updated, the service must distinguish the cause per contract: order missing, version mismatch, or transition disallowed. Distinction must occur within a consistent transaction design, avoiding inferring reasons from a stale read.

The SQL statement only illustrates conditional writes. Invariants such as line items, totals, and addresses must also be checked and protected within the appropriate consistency boundary.

If an operation affects external systems such as payment gateways, local database transactions cannot roll back external effects automatically. Where needed, use stateful workflows, durable messaging or outboxes, safe retry handling, and appropriate compensating operations.

## 8. Distinguishing Idempotency from Concurrency Control

Two mechanisms address two distinct problems:

| Mechanism | Question addressed |
| --- | --- |
| `If-Match` | Am I editing the exact version I read? |
| Idempotency key | Is this retried request the same intent already processed? |
| Transition rules | Given the current state, is this action valid? |

For example, a client submits a cancellation request, the server succeeds, yet the response is lost. The client resends the same request. If the server creates another cancellation request and dispatches another refund job, checking order status alone may not adequately protect against duplicate side effects.

With `Idempotency-Key` in the example, the contract should specify:

1. Key scope tied to caller/tenant and operation type.
2. Same key and equivalent payload return the same recorded result per replay policy.
3. Same key with different payload is rejected with a clear error, e.g., `409 Conflict`.
4. Keys have a concrete retention TTL; clients know the guarantee window.
5. Two concurrent requests with the same key must be arbitrated atomically.
6. Deduplication records and business results must remain consistent when a process fails mid-way.

`Idempotency-Key` here is part of the illustrative API contract; the server must implement corresponding storage and checks. Adding the header on the client alone creates no guarantees.

In the example's replay policy, after authentication and authorization, the server recognizes a completed request by its key before re-evaluating business conditions that may have changed because of that very request. When combining keys with `If-Match`, documentation must specify replay behavior when the old ETag was the one before the successful run.

Idempotency does not mean every submission receives a byte-for-byte identical response, nor does it guarantee exactly-once processing across a distributed system. What matters is that business side effects are controlled according to published commitments.

## 9. Representing Asynchronous Workflows

Suppose a cancellation request must await confirmation from another system. The server can return:

```http
HTTP/1.1 202 Accepted
Location: /orders/ord-1042/cancellations/can-302
Content-Type: application/json

{
  "id": "can-302",
  "orderId": "ord-1042",
  "status": "PENDING",
  "links": {
    "self": "/orders/ord-1042/cancellations/can-302",
    "order": "/orders/ord-1042"
  }
}
```

`202 Accepted` means the request was accepted for processing, not a promise that the order has been cancelled.

In this contract, `Location` indicates the URI clients use to track the cancellation request. Clearly document the tracking flow; do not assume `202` defines that whole mechanism by itself.

The cancellation request lifecycle could be:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PROCESSING
    PROCESSING --> COMPLETED
    PROCESSING --> FAILED
    COMPLETED --> [*]
    FAILED --> [*]
```

The client reads the request resource again:

```http
GET /orders/ord-1042/cancellations/can-302 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "can-302",
  "orderId": "ord-1042",
  "status": "FAILED",
  "failure": {
    "code": "CANCELLATION_WINDOW_CLOSED",
    "message": "Order was handed off to carrier before cancellation was approved."
  },
  "completedAt": "2026-11-17T02:07:00Z"
}
```

HTTP is still `200 OK` because reading the request resource succeeded. `FAILED` is the business outcome of the tracked request.

While the request is pending, the system must pick a clear concurrency policy:

- Lock handoff once a cancellation request is accepted; or
- Allow handoff to proceed, then re-evaluate conditions when processing the cancellation request.

The error example above uses the second policy. Never let both independent flows complete if doing so violates invariants.

If the domain needs to display "cancelling" as a real order stage, `CANCELLATION_PENDING` can be added or a separate processing state modeled. Adding a state must come with rules on blocked actions, wait timeouts, and failure recovery.

Clients should poll at bounded intervals with backoff and stop upon reaching a terminal state. A client-side timeout only means no result arrived within the wait window; it does not prove the server workflow failed.

## 10. Splitting State Dimensions When One Enum Overloads

A single enum bloats easily:

```text
PAID_NOT_SHIPPED
PAID_PARTIALLY_SHIPPED
PARTIALLY_REFUNDED_SHIPPED
REFUNDED_RETURNED
...
```

When dimensions progress relatively independently, represent them separately:

```json
{
  "id": "ord-1042",
  "orderStatus": "CONFIRMED",
  "paymentStatus": "PAID",
  "fulfillmentStatus": "NOT_STARTED"
}
```

This is an **alternative extension design** to the single enum in earlier sections. When switching to this model, redefine all rules; do not mix two sets of semantics in one contract.

Splitting states does not mean accepting every combination. Examples:

- Do not allow creating a shipping order if policy requires payment and `paymentStatus` has not met conditions.
- `paymentStatus = REFUNDED` does not automatically prove goods returned to stock.
- Cancelling an order does not automatically mean a refund has completed.

Aggregate display values like `displayStatus` can be computed for UIs. When exposing them, clearly specify they are derived data, precedence rules across multiple dimensions, and potential update lag.

## 11. Storing History Without Confusing It with Event Sourcing

Current state answers "where is it now." History answers "which steps has it gone through."

Example state-transition record:

```json
{
  "id": "tr-908",
  "orderId": "ord-1042",
  "fromStatus": "DRAFT",
  "toStatus": "CONFIRMED",
  "occurredAt": "2026-11-17T02:03:00Z",
  "actor": {
    "type": "CUSTOMER",
    "id": "cus-88"
  },
  "reasonCode": "CUSTOMER_CONFIRMED",
  "requestId": "req-58ca"
}
```

If users or operations need lookup, you can provide:

```http
GET /orders/ord-1042/transitions?limit=20&cursor=opaque-token
```

For a history collection, the contract must specify stable ordering, pagination, and access permissions. Avoid exposing internal notes or personal data merely because they exist in logs.

Transition timestamp, actor identity, and reason code are server-controlled. Do not trust fields like `actorId` sent by clients when they must reflect the authenticated actor.

Having a state-transition history table does not mean the system uses event sourcing. You can still store current state and history in a standard data model. What must be ensured is that they do not contradict each other after a transaction completes.

## 12. Sketching Domain Classes in Java

The example below focuses on transition rules. It is an illustrative excerpt, not a complete application, and omits persistence, HTTP mapping, and payment handling.

```java
import java.time.Instant;

enum OrderStatus {
    DRAFT, CONFIRMED, PAID, FULFILLED, CANCELLED
}

record ConfirmationFacts(
        boolean hasItems,
        boolean hasDeliveryAddress,
        boolean salesPolicySatisfied
) {}

final class TransitionNotAllowed extends RuntimeException {
    TransitionNotAllowed(OrderStatus current, OrderStatus target) {
        super("Cannot transition from " + current + " to " + target);
    }
}

final class Order {
    private final String id;
    private OrderStatus status;
    private Instant confirmedAt;

    Order(String id, OrderStatus status) {
        this.id = id;
        this.status = status;
    }

    void confirm(ConfirmationFacts facts, Instant now) {
        if (status != OrderStatus.DRAFT) {
            throw new TransitionNotAllowed(status, OrderStatus.CONFIRMED);
        }
        if (!facts.hasItems()
                || !facts.hasDeliveryAddress()
                || !facts.salesPolicySatisfied()) {
            throw new IllegalArgumentException(
                    "Order does not satisfy confirmation requirements");
        }

        status = OrderStatus.CONFIRMED;
        confirmedAt = now;
    }

    String id() {
        return id;
    }

    OrderStatus status() {
        return status;
    }

    Instant confirmedAt() {
        return confirmedAt;
    }
}
```

Key design points:

- Do not expose a general `setStatus` allowing any class to bypass rules.
- `confirm` expresses business intent and checks conditions before changing state.
- Time is passed in for testability, typically sourced from a `Clock` in the application layer.
- `ConfirmationFacts` must be assembled by the server from trusted data. Never accept these three flags from the client and assume conditions are met.
- This code only guards transitions on one in-memory object; persistence-level versioning/transactions are still required when concurrent requests run.

In a Java/Spring application, responsibilities can be divided as:

| Component | Responsibility |
| --- | --- |
| Controller | Read URI, headers, request DTO; return response per contract |
| Application layer | Verify resource permissions, orchestrate business flow, transactions, and idempotency |
| Domain model / policies | Enforce state transitions and invariants |
| Repository | Read/write data, enforce concurrency control |
| Error mapper | Translate categorized errors into stable HTTP codes and problem details |

Exact ordering depends on design, yet no alternate call path may bypass permissions or invariants. Version errors and transition errors must also stay distinct when mapping to `412` and `409`.

## 13. What to Document in the Contract and What to Test?

### What Belongs in OpenAPI or API Documentation

Do not merely declare `status` as a string. The contract needs:

- List of public statuses and the meaning of each value.
- Which fields are read-only, which are editable, and separate request schemas where needed.
- Permitted state transitions and associated preconditions.
- Sample requests/responses for success, conflict, and version mismatch.
- Methods, URIs, headers, media types, and response codes.
- Idempotency rules, key retention period, and duplicate-request handling.
- Tracking resource for async flows, terminal states, and how to retrieve results.
- Caching and concurrent update rules.
- Permissions required for each action on each resource.

An enum schema validates allowed values, yet rarely expresses preconditions like "only transition `DRAFT → CONFIRMED` when the address is valid." Those rules must be documented and enforced by the server.

When adding a new status enum value, consider the impact on clients generated from closed enums. Clients should have fallback handling for unknown values; if that has not been agreed upon, extending an enum can break compatibility.

### Behavior-Based Test Matrix

| Case | What to verify |
| --- | --- |
| Valid draft order confirmed | Status, timestamp, and version update accurately |
| Draft order missing address | Rejected per contract; no partial data update |
| Handed-off order requested to cancel | Returns transition error; no unintended cancellation effect |
| Another user sends request with guessable ID | Permissions checked on that order; no data leak |
| Two requests with same ETag race to update | Only the still-valid operation commits; no lost updates |
| Request with same key retried after timeout | No extra request or business side effect created |
| Two concurrent requests with same key | Single consistent business outcome |
| Same key with different payload | Rejected clearly per contract |
| Cancellation request accepted then fails processing | Tracking resource reflects failure; order retains valid state |
| State saved successfully yet message send fails | Recovery/continuation mechanism works; no lost pending task |

Testing must check more than HTTP codes. Verify final data, history, side effects, and retry behavior. For concurrency conflicts, tests must create genuine contention at the appropriate persistence boundary.

## 14. Common Modeling Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Letting clients set any `status` value | Bypasses preconditions and creates invalid states | Use allowed-field lists and transition policies |
| Listing an enum without a transition table | Unclear which state can move to which | Document transition graph, conditions, and permissions |
| Treating `200` as meaning payment succeeded | Confuses HTTP outcome with business outcome | Read the status of the appropriate resource |
| Changing `PAID → CANCELLED` and forgetting refunds | Order and payment ledger contradict each other | Model cancel/refund workflow with separate states |
| Checking version then writing unconditionally | Two requests can still pass the check | Protect until commit with proper concurrency control |
| Relying on hidden UI buttons | Direct callers can still invoke actions | Enforce permissions and state checks on the server |
| Returning `202` with no tracking mechanism | Clients cannot tell when work finishes or fails | Provide request/job resource and tracking contract |
| Adding a request resource for every tiny edit | Unnecessary intermediate layers in API | Separate only when business value or lifecycle warrants it |

## 15. Application Exercise

Design an API for approving leave requests with these requirements:

- Employees create requests in draft state.
- Employees submit requests for approval once complete.
- Managers have permission to approve or reject.
- Employees can withdraw a pending request.
- Approval and withdrawal can occur nearly simultaneously.
- Callers can retry requests after losing connection.

Complete in order:

1. Draw the state diagram and build a transition table.
2. Specify permissions and required data for each transition.
3. Choose where attribute updates apply vs. where resources like `approval` or `withdrawal` are needed.
4. Write a successful request/response pair and a conflict response.
5. Describe outcomes when two requests race and when a request is retried.
6. Select at least three invariants to protect inside transactions.

Self-check hint: if both an approval request and a withdrawal request succeed yet the final state fails to reflect a clear policy, the model lacks concurrency rules. If retrying a request deducts leave balance twice, the design lacks duplicate-effect protection.

A complete model lets readers clearly answer: **where is the resource in the business process, why can or cannot it move forward, who is allowed to act, and how do clients observe the outcome?**
