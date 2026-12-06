# Designing Resource Lifecycles and Valid State Transitions

In an API, a resource is more than a set of JSON fields accessed via a URI. Many resources have a **lifecycle**: created, edited, submitted for review, confirmed, completed, or cancelled. Each state determines **which operations are permitted**, who may execute them, which data must be present, and what must happen when an operation succeeds or fails.

If an API lets clients assign `status` arbitrarily, a shipped order could suddenly revert to draft, a completed payment could be "confirmed" a second time, or two concurrent requests could overwrite each other's decisions. Therefore, lifecycle design is part of the **communication contract**, not merely an internal code detail.

This lesson belongs to the **Resource Modeling and URI Design** chapter in the `INTEGRATION_API_FUNDAMENTALS` module. The goal is to learn how to design state and state-transition models for integration APIs, tied to URIs, HTTP methods, request–response, errors, compatibility, security, reliability, and performance. The illustrative business rules below are **hypothetical design assumptions for learning**, not mandatory standards for every ordering system.

## 1. How do resources, states, and lifecycles differ?

A **resource** is an object/concept exposed by the API to consumers, with an identifier and supported operations. For example, an order resource is identified by:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
```

The response might be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-rev-7"

{
  "id": "ord_2048",
  "status": "draft",
  "items": [{"sku":"SKU-51","quantity":2}],
  "currency": "VND",
  "totalAmount": 250000,
  "updatedAt": "2026-11-20T08:30:00Z"
}
```

In this example:

- **Identifier** `ord_2048` remains stable as the order changes state.
- **State** `draft` indicates the order can currently be edited and has not yet been submitted.
- **Lifecycle** is the set of states, **allowed transitions**, execution conditions, side effects, and error rules.
- **Representation** is the JSON returned at a point in time; not the entire internal business model.

A resource can keep the same URI when its state changes. **There is no need to switch URIs** from `/draft-orders/{id}` to `/confirmed-orders/{id}` merely to reflect state, if its business identity remains the same order. However, if a "draft" and an "issued order" are genuinely two resource types with different lifecycles/identifiers, separating models can still fit; base this on semantics.

### Three concepts to distinguish

| Concept | Question | Example |
|---|---|---|
| **State** | What stage is the resource in? | `draft`, `submitted`, `shipped` |
| **Transition** | Which valid event/action turns state A into state B? | `draft → submitted` via submit action |
| **Guard / invariant** | When is it permitted, and what must always hold true? | Order must have at least one item before submission |

**State does not have to be a single linear string.** Some systems separate payment, shipping, and fraud-check states into independent dimensions or sub-resources. Forcing everything into one giant `orderStatus` enum can cause a combinatorial explosion; later sections discuss how to split them.

## 2. Start from business stories, not from enums

Before drawing a diagram, identify the actors and real-world scenarios:

1. Customer creates a draft and can edit line items.
2. Customer submits the order when address, quantities, and required details are valid.
3. System confirms once payment rules and inventory availability are verified.
4. If confirmation criteria fail per policy, the order is rejected.
5. Warehouse hands goods over for confirmed orders.
6. Order completes delivery upon receiving valid delivery proof.
7. Orders can be cancelled at certain stages, yet a completed transaction cannot be "cancelled" in the same sense.

This mapping leads to choosing a set of states **sufficient for business decisions**, rather than copying every UI step or database column.

| State | Business meaning | Is terminal state? |
|---|---|---|
| `draft` | Unsubmitted draft; editable | No |
| `submitted` | Submitted; awaiting confirmation decision | No |
| `confirmed` | Accepted and eligible for fulfillment processing | No |
| `shipped` | Handed over to shipping carrier | No |
| `delivered` | Successfully delivered per reconciliation rules | Yes, in this simple model |
| `cancelled` | Order terminated before delivery | Yes |
| `rejected` | Declined during confirmation stage | Yes |

"Terminal state" here means **no further order-state transitions exist within this model's scope**. Post-delivery, separate return or refund resources can still be created; there is no need to erase delivered order history.

Avoid defining `completed`, `success`, or `active` without specifying **completed what**. Vague names are hard to test and lead consumers to incorrect assumptions.

## 3. Drawing a finite-state machine

Minimalist model for the example:

```mermaid
stateDiagram-v2
    [*] --> draft: create order
    draft --> submitted: submit order
    draft --> cancelled: cancel draft
    submitted --> confirmed: accept
    submitted --> rejected: reject
    submitted --> cancelled: withdraw request
    confirmed --> shipped: hand over to carrier
    confirmed --> cancelled: cancel before handover
    shipped --> delivered: confirm delivery
    delivered --> [*]
    rejected --> [*]
    cancelled --> [*]
```

The diagram answers **which transitions exist**. It does not yet answer **who is authorized** and **which conditions must hold**. Those two parts must be published in the contract and enforced by the server.

### Transition table as the rule source

| From | Action | To | Who can initiate? | Key conditions |
|---|---|---|---|---|
| Non-existent | `create` | `draft` | Customer or authorized app | Valid order creation payload |
| `draft` | `submit` | `submitted` | Order owner | At least one item, valid address, within limits |
| `draft` | `cancel` | `cancelled` | Order owner | No external work needing compensation |
| `submitted` | `confirm` | `confirmed` | Authorized order processing service | Payment/inventory satisfy policy; not processed twice |
| `submitted` | `reject` | `rejected` | Authorized order processing service | Valid rejection reason |
| `submitted` | `cancel` | `cancelled` | Order owner or support team | No final confirmation yet; handle race with `confirm` |
| `confirmed` | `ship` | `shipped` | Warehouse/fulfillment | Order ready for handover; valid shipment info |
| `confirmed` | `cancel` | `cancelled` | Authorized role | Not yet handed over; holds released/compensated properly |
| `shipped` | `deliver` | `delivered` | Trusted shipping integration | Valid delivery confirmation |

**Unlisted transitions are rejected.** For instance, `draft → delivered`, `shipped → draft`, and `delivered → cancelled` are outside the contract. Never let clients send arbitrary `status` values hoping the server will sort them out.

The `confirmed → cancelled` transition is an intentional rule of this example: if a business does not support cancellation after confirmation, **remove that edge** from the diagram/table; if it supports cancellation once already in transit, a different compensation business model is needed rather than merely adding an arrow.

## 4. Guards, invariants, and side effects of state transitions

A state transition is not an assignment `order.status = "confirmed"`. It has at least four layers:

1. **State precondition:** the order is genuinely in an allowed source state.
2. **Business guard:** additional conditions are satisfied.
3. **Authorization:** the actor is authorized to perform the action on **that specific order**.
4. **Side effect / postcondition:** persist the new state and related changes reliably.

Example `submit` from `draft`:

```text
Preconditions:
  order.status == draft
  caller owns order (or has delegated permission)

Guards:
  items.length >= 1
  all quantities > 0
  shippingAddress is valid for chosen fulfillment mode

Effects:
  status := submitted
  statusChangedAt := now()
  revision := revision + 1
  record OrderSubmitted for downstream processing

Postconditions:
  order.status == submitted
  same order ID; old draft is not silently recreated
```

Notes:

- **Guards do not replace schema validation.** Well-formed JSON can still violate business rules (e.g., `quantity = 0` or out of stock).
- **Permissions must be checked at the resource level.** Valid login does not grant permission to submit/cancel someone else's order.
- **An invariant** is a property that must always hold, such as non-negative quantities, delivered orders having delivery proof, and an order never being delivered twice from duplicate events.
- **External side effects** like sending emails, calling carriers, or releasing holds must have error and retry strategies; they are not automatically atomic with local database transactions.

### Invalid state transitions are not syntax errors

When an order is already `shipped` and the client requests `cancelled`, the payload may be completely valid JSON. The error lies in **conflict with the current state**, not "unable to parse JSON". This drives HTTP status selection and error response design.

## 5. URI design: stable resource identity, clear actions

### 5.1. Primary URIs by resource

Example URI layout:

```text
POST  /v1/orders                       create draft order
GET   /v1/orders/{orderId}             view status and representation
PATCH /v1/orders/{orderId}             edit allowed fields / simple state transitions
GET   /v1/orders/{orderId}/shipments   view shipments
POST  /v1/orders/{orderId}/shipments   create shipping request if supported
```

**HTTP method and path alone do not determine validity.** PATCH on a `draft` order may allow editing `shippingAddress`, whereas after `submitted` those fields lock or require controlled change workflows. The server must enforce rules per state.

`/v1/orders/{orderId}` continues representing **the same order** across stages. `/v1/orders/{orderId}/shipments` represents related resources, not a new spelling for order state.

### 5.2. Two ways to represent state-transition operations

**Approach A — updating representation with PATCH**

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-rev-7"

{"status":"submitted"}
```

This fits when the API intentionally permits updating the `status` field via PATCH and clearly defines **the transition graph, permissions, and guards**. `If-Match` prevents writing against a stale resource version.

**Approach B — publishing a business action**

```http
POST /v1/orders/ord_2048/submit HTTP/1.1
Content-Type: application/json
Idempotency-Key: submit-ord_2048-req_001

{"expectedRevision":7}
```

Approach B often expresses actions with complex preconditions and external effects more cleanly. `submit` here is an intentionally published **action-oriented endpoint**; it is not a mandatory new resource required in every REST API. If an action creates an object with its own lifecycle (like a cancellation request or shipment), a sub-resource model `/cancellation-requests` or `/shipments` can feel more natural.

**Concurrency note:** `If-Match` is an HTTP precondition applying to **the request's target resource**. For `PATCH /orders/{id}`, the target is the order itself and the order's ETag is the clear choice. For a custom action URI `POST /orders/{id}/submit`, do not **assume** `If-Match` on the action URI matches `/orders/{id}`'s ETag. Example B uses `expectedRevision` under an **application-specific contract**; the server must verify this version atomically.

### 5.3. Do not use DELETE to "cancel" a complex business process

`DELETE /v1/orders/ord_2048` can be understood as removing a resource/link under HTTP semantics, whereas **cancelling an order** may require releasing stock holds, issuing refunds, and emitting events. If consumers must distinguish "deleting a draft" from "cancelling a confirmed order", expose an explicitly named cancellation action or resource instead of equating cancellation with data deletion.

For resources subject to legal/audit retention, "deletion" may mean soft deletion or moving to an archived state; clearly document post-delete GET behavior and retention policies rather than promising physical deletion if the system does not perform it.

## 6. End-to-end HTTP example: create, submit, and confirm an order

### Step 1 — Create draft

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: create-order-customer-17-req-001

{
  "items": [{"sku":"SKU-51","quantity":2}],
  "shippingAddressId": "addr_19"
}
```

Suppose the server creates the resource:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_2048
ETag: "order-rev-1"

{
  "id": "ord_2048",
  "status": "draft",
  "items": [{"sku":"SKU-51","quantity":2}],
  "shippingAddressId": "addr_19"
}
```

`201 Created` confirms draft creation. `Location` supplies the new resource URI; `ETag` is a server-provided representation version identifier. The illustrative ETag here is an **opaque token**: clients must not parse `1` and increment it to guess the next ETag.

### Step 2 — Customer reviews and submits order

The client reads the resource to fetch current status and ETag:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
ETag: "order-rev-7"
Content-Type: application/json

{
  "id": "ord_2048",
  "status": "draft",
  "items": [{"sku":"SKU-51","quantity":2}],
  "shippingAddressId": "addr_19"
}
```

The client sends a conditional update:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-rev-7"

{"status":"submitted"}
```

If guards and permissions pass:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-rev-8"

{
  "id": "ord_2048",
  "status": "submitted",
  "items": [{"sku":"SKU-51","quantity":2}],
  "shippingAddressId": "addr_19"
}
```

This is an **illustrative design**: the server deliberately allows `draft → submitted` via merge PATCH. Exposing the `status` field does not grant clients permission to supply arbitrary values; the server must restrict transitions and reject prohibited changes, even when the body includes other fields.

### Step 3 — Confirmation processing

The authoritative service checks payment and inventory conditions; if valid, it transitions `submitted → confirmed`. Confirmation may happen internally or be exposed as an action endpoint restricted to authorized services. **Never let clients send `paymentApproved: true` and treat it as payment proof**.

When transitioning to `confirmed`, the system must persist the state durably before returning the final outcome. If fund capture or stock reservation occurs via external services, design consistency and compensation behavior for partial failures; a local database transaction does not automatically span external systems.

## 7. Choosing HTTP status codes for each failure type

A good API helps clients distinguish **fix the request, fetch fresh data, wait and retry, or stop due to missing permission**.

| Situation | Typically suitable HTTP status | Client reaction |
|---|---|---|
| Order created successfully | `201 Created` | Follow `Location` or use returned representation |
| State transition completed immediately | `200 OK` with body, or `204 No Content` without body | Update UI per contract |
| Request accepted, processing unfinished | `202 Accepted` | Track operation/resource; do not assume success |
| Malformed JSON / invalid request format | `400 Bad Request` | Fix payload |
| Lacks valid authentication | `401 Unauthorized` | Perform authentication flow |
| Authenticated but lacks permission | `403 Forbidden` | Do not retry indefinitely |
| Resource does not exist or undisclosed per policy | `404 Not Found` | Check identifier/permissions per API guide |
| Transition conflicts with current state | `409 Conflict` | Fetch current state, adjust workflow |
| `If-Match` mismatches current ETag | `412 Precondition Failed` | Re-GET to avoid overwriting |
| API requires precondition on write yet client omits it | `428 Precondition Required` if policy mandates it | Supply valid `If-Match` |
| Syntactically valid payload violates semantics/validation | `422 Unprocessable Content` if contract distinguishes this error type | Fix data/business conditions |
| Too many requests | `429 Too Many Requests` | Respect rate limits, retry with backoff |
| Dependent service temporarily unavailable | `503 Service Unavailable` | Controlled retry if safe |

These are **common design conventions**, not rigid rules. For example, some APIs return `409` for invariant violations even when payloads are well-structured, rather than `422`. What matters is **contract consistency**, stable error codes, and documented remediation guidance.

### Invalid state transition error example

Order is already shipped, yet the client requests cancellation:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-order-transition",
  "title": "Invalid order transition",
  "status": 409,
  "detail": "Cannot cancel an order that has already shipped.",
  "instance": "/v1/orders/ord_2048",
  "code": "ORDER_TRANSITION_NOT_ALLOWED",
  "currentState": "shipped",
  "requestedState": "cancelled"
}
```

`application/problem+json` is the media type of **Problem Details for HTTP APIs**. The fields `code`, `currentState`, and `requestedState` here are **custom extension fields defined by this API**. The `type` URI illustrates error documentation for a hypothetical system, not a built-in universal standard. Never leak internal details or sensitive data to an unauthorized caller.

## 8. Concurrent requests: optimistic concurrency with ETag

Suppose two users both read the `draft` order at version `"order-rev-7"`:

- User A updates the shipping address.
- User B submits the order based on the old state.

Without server concurrency control, the second request could submit an order with an address User B never saw, or overwrite User A's edit.

Using **optimistic concurrency**:

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Order API
    A->>S: GET order
    S-->>A: 200 ETag "order-rev-7"
    B->>S: GET order
    S-->>B: 200 ETag "order-rev-7"
    A->>S: PATCH shippingAddress + If-Match rev-7
    S-->>A: 200 ETag "order-rev-8"
    B->>S: PATCH status=submitted + If-Match rev-7
    S-->>B: 412 Precondition Failed
    B->>S: GET order (re-read)
    S-->>B: 200 ETag "order-rev-8"
```

`If-Match` sets a precondition on **the representation of the target URI**. In practice, use a **strong ETag** suited to guarding updates, and have the server evaluate the condition atomically at write time. A representation's ETag may depend on how the server builds representations; clients should treat it as an opaque string rather than assuming it equals a business revision number.

### `412` and `409` differ

- **`412 Precondition Failed`:** the client sent an `If-Match` precondition based on a stale representation, and the condition no longer holds. This is a **version** conflict.
- **`409 Conflict`:** the request may be against the latest version, yet **the state transition is prohibited** (e.g., `shipped` to `cancelled`).
- Both conflicts can arise in one request; the server evaluates preconditions and errors per HTTP and contract order. **Never treat every status as "retry immediately".**

Re-reading state after `412` does not mean the client should blindly reapply the operation; if underlying data or user intent changed, re-confirm first.

## 9. Atomic execution of validation and state transitions

The following pseudocode expresses server **intent** when transitioning `draft → submitted`:

```typescript
async function submitOrder(
  actor: Actor,
  orderId: string,
  expectedRevision: number
) {
  return database.transaction(async (tx) => {
    const order = await tx.orders.loadForUpdate(orderId);
    if (!order) throw new NotFoundError();

    authorize(actor, "submit", order);          // Specific resource
    if (order.revision !== expectedRevision) {
      throw new StaleRevisionError();           // Map to appropriate error
    }
    if (order.status !== "draft") {
      throw new InvalidTransitionError();
    }

    validateItems(order.items);
    validateShippingAddress(order.shippingAddressId);

    order.status = "submitted";
    order.revision += 1;
    order.statusChangedAt = clock.now();

    await tx.orders.save(order);
    await tx.outbox.insert({
      eventId: newEventId(),
      type: "OrderSubmitted",
      orderId: order.id,
      revision: order.revision
    });
    return order;
  });
}
```

This is **pseudocode**, omitting full error mapping, ETag mapping, detailed authorization verification, or library specifics. It demonstrates key principles:

1. **Read state/version and verify guards under the same concurrency control as the write.** Row locks or database compare-and-swap/conditional updates can be used.
2. **Commit only while all local invariants remain true.** Never "check state then wait a few seconds" before writing if another request can interleave.
3. **Write outbox records in the same transaction** if emitting events post-commit. Never trigger external callbacks/emails before the transaction reliably commits.
4. **Distinguish stale-version errors from invalid-transition errors**, so clients know whether to re-read or change actions.
5. **The server is authoritative.** UIs may hide a "Submit Order" button, yet the server must still validate every incoming request.

When implementations map revisions to ETags, map between **HTTP preconditions** and stored versions properly; do not infer from the code above that clients can slice revision numbers out of ETags.

### Using conditional updates without row locking

Some systems use an equivalent atomic statement:

```sql
UPDATE orders
SET status = 'submitted',
    revision = revision + 1
WHERE id = :order_id
  AND status = 'draft'
  AND revision = :expected_revision;
```

If affected rows equal 0, the server must distinguish whether **the order is missing, unauthorized, stale revision, or invalid state**, rather than always returning a generic `500` or blindly retrying. Guards depending on other tables must be protected via transactions, constraints, or suitable consistency mechanisms.

## 10. Idempotency: preventing a business action from running multiple times

HTTP and networks cannot guarantee the client receives a response even after the server completes work. For example:

1. Client sends `submit`.
2. Server transitions `draft → submitted` and commits.
3. Response is lost due to network failure.
4. Client does not know the operation succeeded and resends.

If repeating the operation makes the server send another email, place another hold, or create another shipment record, data gets duplicated. Contracts should clarify **safe retry rules**:

- **Business-level idempotent behavior:** the same action with the same request identifier produces one final effect, or repeated requests receive the recorded outcome.
- **Idempotency-Key:** client supplies a key for critical creates/transitions; server stores the key alongside caller, payload, outcome, and expiration; matching key + matching payload returns a consistent result per policy, while matching key + differing payload is rejected.
- **Data constraints:** unique constraints, deduplicated event IDs, or business keys prevent duplication at storage level.
- **Distinguishing retries from new actions:** a second `cancel` may return the earlier result, or `409` if policy dictates; clients must know the contract rather than guessing.

`POST` **is not idempotent by default in HTTP method semantics**. An API can still design a POST operation with an idempotency key. Conversely, even though `PUT` is defined as idempotent by HTTP semantics, improper application side effects can still make retries unsafe.

Combine idempotency with concurrency control: **request deduplication** does not replace checking **valid state and revision**, and vice versa.

## 11. State transitions requiring asynchronous processing

Not every step completes inside a short request. For example, cancelling a `confirmed` order may require:

- Verifying the order has not yet been handed to a carrier.
- Requesting release of reserved stock.
- Refunding/voiding payment per policy.
- Recording audit logs and notifying parties.

If external systems respond slowly, **do not return `200` with `status: "cancelled"` when only queuing the cancellation request**. One modeling approach is a dedicated *cancellation request* resource:

```http
POST /v1/orders/ord_2048/cancellation-requests HTTP/1.1
Content-Type: application/json
Idempotency-Key: cancel-ord_2048-request-19

{"reason":"customer_changed_mind"}
```

Response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/orders/ord_2048/cancellation-requests/can_19

{
  "id": "can_19",
  "orderId": "ord_2048",
  "status": "queued",
  "statusUrl": "/v1/orders/ord_2048/cancellation-requests/can_19"
}
```

At this point **the order may still be `confirmed`**. The `cancellation-request` resource has its own lifecycle `queued → running → completed | failed`; once compensation completes, the system transitions `confirmed → cancelled`. If the business must block shipping immediately upon cancellation request, add locking/priority policies or an intermediate state (e.g., `cancellation_pending`) **and expand the main state diagram consistently**.

**`202 Accepted` does not guarantee the work will succeed.** Provide ways to monitor final state and errors, retention duration, permissions to view/cancel the request, and retry rules.

### Race condition between cancellation and shipping

Suppose cancellation and dispatch are triggered nearly simultaneously. Both read `confirmed` and start processing. Without well-designed transaction boundaries:

- Cancellation may refund money.
- Shipping may still hand over goods.
- The API may report a state that contradicts reality.

An **orderable business decision** is needed (reservation/lock/conditional transition/saga with compensation), with transparent intermediate states. Never rely solely on which client clicked a button first.

## 12. Separating lifecycles of related resources

An order need not force a single status enum covering **order, payment, stock reservation, shipment, and return**. These workflows can evolve independently.

```mermaid
flowchart LR
    O["Order<br/>draft/submitted/confirmed/..."] --> P["Payment<br/>authorized/captured/refunded"]
    O --> R["Reservation<br/>held/released/consumed"]
    O --> S["Shipment<br/>created/in_transit/delivered"]
    O --> RT["Return request<br/>requested/approved/completed"]
```

The arrows represent **links between resources/domains**, not that one resource's state can directly mutate another resource's state arbitrarily.

### When to use separate resources?

| Need | Design to evaluate | Reason |
|---|---|---|
| Order has multiple deliveries, each with tracking | `/orders/{id}/shipments` | Shipments have separate identities and lifecycles |
| Order has partial refunds | Refund resource linked to payment/order | Cannot be captured adequately by `order.status = "refunded"` alone |
| Cancellation needs approvals and multi-system steps | Cancellation request resource | Tracks job, errors, and dedicated permissions |
| Users only need overall order stage | Summary `status` field on order | Simple for clients, provided semantics are clear |
| Delivery milestones need separate audit | Shipment status history/events | Avoids bloating orders with every operational step |

An aggregate status like `order.status` can be derived from child resources, yet it must specify **when it updates, which data source is authoritative, and how conflicting sources are resolved**.

### Cancellation and return are two distinct business processes

A `shipped` or `delivered` order should not be switched directly to `cancelled` when the real action is a **return request**. The contract can offer `POST /v1/orders/{id}/returns` to create a return request. This preserves historical truth that the order was delivered and enables managing refunds independently.

## 13. Consistency, events, and state-transition history

Integration APIs often notify other systems when orders change state, for example:

```json
{
  "eventId": "evt_7341",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "aggregateId": "ord_2048",
  "aggregateRevision": 9,
  "occurredAt": "2026-11-20T09:10:00Z",
  "data": {
    "orderId": "ord_2048",
    "status": "confirmed"
  }
}
```

An event emitted after a successful transition must describe **what actually happened**, not the caller's wish. `OrderConfirmed` must not be emitted upon receiving a confirmation request while still awaiting payment or stock checks.

Rules to agree on:

- **Commit before publishing final outcomes.** Saving the order and outbox record in one transaction lets a publisher emit events post-commit; downstream consumers may still process with lag.
- **At-least-once delivery can duplicate.** Consumers must deduplicate by `eventId` or ensure idempotency via business keys.
- **Ordering is not globally guaranteed automatically.** `aggregateRevision` helps consumers detect stale/newer versions or gaps; ordering and replay depend on broker/partitioning.
- **Event schemas are contracts too.** Renaming fields, enum values, or the meaning of `confirmed` can break consumers even when JSON remains valid.
- **Events differ from audit logs.** Events drive integration; audits record who/what/when/why, may contain sensitive data, and require tailored authorization and retention.

Example minimal audit log for an order submission:

| Field | Example | Purpose |
|---|---|---|
| `resourceId` | `ord_2048` | Target modified |
| `fromStatus` / `toStatus` | `draft` / `submitted` | Before/after state |
| `actorId` / `actorType` | `user_17` / `customer` | Who performed action |
| `requestId` | `req_19` | Correlates with request/trace |
| `occurredAt` | UTC timestamp | Processing time |
| `reason` | `customer_submit` | Business reason |
| `revision` | `8` | Post-transition version |

**Do not store tokens, payment card details, or unnecessary sensitive data** in audits/events merely to help debugging. Data requiring integrity verification needs dedicated signing/traceability and access policies.

## 14. Which states should be returned to clients?

Not every internal system state belongs in public contracts. A processing engine might have `payment_recheck_waiting` or `inventory_lock_retrying` for operations. Clients may only need `submitted` and meaningful progress indicators.

### Avoid exposing unstable internal states

Distinguish:

- **Public business states:** `draft`, `submitted`, `confirmed`, `shipped`, `delivered`, `cancelled`, `rejected`.
- **Internal operational states:** retry queues, resource locks, replica lag, worker IDs.
- **Selectively exposed supplemental info:** `estimatedCompletionAt`, `rejectionReasonCode`, `allowedActions` (if applicable).

A response may return:

```json
{
  "id": "ord_2048",
  "status": "submitted",
  "allowedActions": ["cancel"],
  "updatedAt": "2026-11-20T08:32:00Z"
}
```

`allowedActions` is a **hint based on permissions and state at read time**, helping UIs decide which buttons to display. It is **not a guarantee** that the action will succeed later: state may be modified by another process. The server must still authenticate, authorize, and check guards when receiving requests.

### Safe enum evolution design

If clients use `switch(status)` without a fallback branch for unknown values, adding `awaiting_review` can break older clients. Always:

1. Publish value sets and expectations for handling new values.
2. Support graceful fallback states/UI for unknown enum values if allowed by contract.
3. Test existing consumers before adding public states.
4. Use a new contract version or transition period when semantics shift significantly.

Do not rename `cancelled` to `closed` merely due to internal refactoring if existing clients rely on the older contract.

## 15. Testing lifecycles as a graph, not just individual endpoints

Testing only that `POST` returns 200 misses illegal transitions, races, or retry behavior. A thorough test suite should cover:

### 15.1. All valid edges

From every source state, verify allowed actions and postconditions. Example:

| Initial state | Action | Condition | Expected outcome |
|---|---|---|---|
| `draft` | `submit` | Valid items, order owner | `submitted` |
| `submitted` | `confirm` | Payment and inventory pass | `confirmed` |
| `submitted` | `reject` | Valid rejection reason | `rejected` |
| `confirmed` | `ship` | Valid shipment, not yet handed over | `shipped` |
| `shipped` | `deliver` | Confirmation from trusted carrier | `delivered` |

### 15.2. Prohibited edges

Test every source state against disallowed actions, especially:

- `draft → shipped` skipping confirmation.
- `rejected → confirmed` once terminal.
- `delivered → draft`, `delivered → cancelled`.
- `shipped → cancelled` under this illustrative policy.
- Regular customers attempting to invoke `confirm` or `ship` even with valid tokens.
- Replaying the `deliver` event creating no duplicate delivery receipts or corrupt history.

### 15.3. Concurrency and distributed failures

- Two PATCHes with the same `If-Match`: only one mutates the read revision; the other gets an appropriate error response.
- `confirm` and `cancel` arriving near-simultaneously: outcome obeys guards and transaction serialization, never both confirming and cancelling inconsistently.
- Server commits yet response is lost: idempotent retry produces no duplicate side effects.
- Payment service times out: do not assume definite payment failure while uncertain; reconcile properly.
- Publisher delivers an outbox event twice: consumer applies the intended effect only once.
- Out-of-order events: consumer detects stale revisions or triggers resync.

### 15.4. Contract tests

- JSON Schema/OpenAPI for request/response and enum types.
- Status codes `409`, `412`, `428`, and stable Problem Details structure.
- Read/write permissions by actor and resource; never leak other orders' states.
- Older client behavior when adding new states, fields, or actions.
- Performance of guard checks/DB locks under load and impact on p95 latency.

**Model-based tests** can be used: generate random walks across states, asserting every valid transition succeeds and every out-of-graph edge is rejected. This excels once workflows grow beyond a handful of states.

## 16. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Letting clients PATCH `status` to any value | Bypasses business rules and permissions | Server enforces state graph and guards; restricts editable fields |
| Returning `200` for both "accepted" and "completed" | Consumers mistakenly assume work finished | Use `202` and operation resources for background work |
| Returning `500` for prohibited transitions | Clients infinitely retry an impossible request | Choose appropriate contract error like `409` |
| Omitting concurrency control | Lost updates or conflicting steps | ETag/If-Match or atomic revisions, locks when needed |
| Sending email/events before state commit | Broadcasts false info if DB rolls back | Outbox or durable coordination mechanisms |
| Hiding buttons in UI without server checks | Callers can invoke prohibited actions directly | Server-side authorization and guards |
| Using `DELETE` to refund/cancel without clear semantics | Ambiguity and mishandled side effects | Dedicated cancellation/refund actions or resources |
| Exposing too many operational states in public enums | Clients couple to internal details | Separate business states from processing states |
| Replaying events without deduplication | Duplicate deliveries/charges/records | Event IDs, unique keys, idempotent consumers |
| Treating `If-Match` on action URI as order URI's ETag | Misusing HTTP preconditions | Use direct PATCH or explicit revision in action contract |

## 17. Case study

Suppose the API uses the states described in section 2. Answer the next state, HTTP status, or appropriate design approach.

**Q1.** A `draft` order has one valid item; the owner sends a `submit` request with current `If-Match`. Guards pass and the server commits successfully. What should the outcome be?

**Q2.** A `shipped` order receives a cancellation request. JSON and user permissions are both valid, yet business rules forbid cancellation after handover. How should the API respond?

**Q3.** Two clients read ETag `"order-rev-7"`. Client A updates the address and receives ETag `"order-rev-8"`. Client B tries to submit the order with ETag `"order-rev-7"`. What should happen?

**Q4.** The server receives a cancellation request for a `confirmed` order, must call two external systems, and may take one minute. Should it immediately return `status: "cancelled"`?

**Q5.** The shipping service receives the `OrderConfirmed` event a second time due to broker retry. What prevents creating two shipping instructions?

**Q6.** An order is `delivered` and the customer wants to return goods. Should `order.status` simply be changed to `cancelled` for simplicity?

**Q7.** The dev team wants to expose the internal state `inventory_lock_retrying` to the mobile app for convenience. What is the risk?

### Suggested answers

1. **Transition `draft → submitted`** and respond `200 OK` with updated representation/ETag, or `204 No Content` if contract omits body. Persist state and related side effects with proper consistency.
2. **`409 Conflict`** with a stable error code explaining the prohibited transition; avoid `400` merely because the request seems "invalid".
3. **`412 Precondition Failed`** due to stale ETag; the client re-reads the resource, reviews what changed, and decides whether to resubmit.
4. **No.** Consider creating a `cancellation-request` returning `202 Accepted` and a tracking URI; the order becomes `cancelled` only after business preconditions finish.
5. **Deduplication/idempotency**, such as storing processed `eventId`s or a unique constraint by order and task type in the same transaction creating the shipping instruction.
6. **No under this chosen model.** Create a return/refund resource with its own lifecycle to preserve delivery history and accurate business rules.
7. **Leaking operational details into the public contract**, making clients brittle when processing engines change or new internal states are added. Prefer publishing stable business states and necessary progress metadata.

## 18. Pre-release checklist for stateful lifecycle APIs

- [ ] Every state has an **unambiguous business meaning**.
- [ ] Diagram and transition table list **all valid edges**; all other edges are rejected.
- [ ] Every transition has clear actor, guards, side effects, and postconditions.
- [ ] Resource-identifying URIs are stable; actions/sub-resources are used only when carrying distinct semantics.
- [ ] PATCH/POST, `201`/`200`/`202`/`204`, and `409`/`412`/`428` errors are used consistently per contract.
- [ ] Server enforces authorization **by action and resource**, not solely in the UI.
- [ ] Optimistic concurrency or transactions/locks match invariants.
- [ ] Retries have idempotency, handling lost responses and duplicate events.
- [ ] Transitions and outbox/audit share proper commit boundaries; external operations have compensation plans.
- [ ] State model exists for async work, never reporting business completion prematurely.
- [ ] Payment, Shipment, and Return resources have independent lifecycles where genuinely needed.
- [ ] Events and public enums are versioned and tested against older consumers.
- [ ] Tests cover valid edges, prohibited edges, access control, concurrency, and network failures.

**Conclusion:** A resource lifecycle is a **behavioral contract**: defining which states a resource can occupy, who may request transitions to which states, which conditions must hold, and how failed conditions respond. Combining a state machine with meaningful URIs, accurate HTTP statuses, concurrency control, and reliable side-effect handling enables integrated systems to evolve without sacrificing business correctness.
