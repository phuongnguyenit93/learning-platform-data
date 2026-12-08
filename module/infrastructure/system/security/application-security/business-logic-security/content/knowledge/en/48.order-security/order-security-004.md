# Order state transitions

## 1. Why is order state a security boundary?

In the **Order Security** chapter, order state transitions are where business rules directly meet data acted upon by multiple parties: customers, operations staff, payment gateways, warehouses, and shipping carriers. A system can block SQL injection and fully authenticate users yet still be exploited if a customer calls an API directly to move an unpaid order into a shipping state.

For example, showing an "Approve order" button only to staff in the UI does not stop a customer from replaying a request and setting `status` to `APPROVED`. Similarly, checking "order not yet shipped" before canceling is unsafe when another request is concurrently moving the same order to the shipping step.

Protecting state transitions means the server accepts a **business command** only when all of the following hold simultaneously:

- The actor is authorized for that exact order within the exact organizational scope.
- The current state allows that command to execute.
- Business conditions still hold at the time of the update.
- The state transition decision and related local data changes execute atomically.
- Repeated requests or events produce no additional business side effects.
- The system records sufficient evidence to explain who did what and why the command was accepted.

This lesson focuses on these conditions to prevent approval bypass, shipping before sufficient payment, unauthorized cancellations, and duplicate side effects.

## 2. Distinguishing states, commands, and events

These three concepts serve different roles:

| Concept | Meaning | Example |
| --- | --- | --- |
| State | A business fact currently recognized by the system | `PAID`: valid payment recorded |
| Command | A request to perform an action, which may be rejected | `approveOrder`, `cancelOrder` |
| Event | A record that an occurrence took place, requiring source verification and deduplication | `PaymentCaptured`, `ShipmentCreated` |

A customer may request to cancel an order, but cannot self-confirm that a refund has been issued. A webhook reporting payment success is an input requiring verification; it must not automatically allow arbitrary state transitions.

An easily abused design:

```http
PATCH /orders/7b52...
Content-Type: application/json

{
  "status": "SHIPPED",
  "paid": true,
  "approvedBy": "manager-01"
}
```

This request mixes caller intent with facts that only the server has authority to establish.

A design expressing business intent more clearly:

```http
POST /orders/7b52.../cancel
Idempotency-Key: 6ff2b413-...

{
  "expectedVersion": 12,
  "reason": "CUSTOMER_REQUEST"
}
```

The server obtains the actor from the authentication context, loads the order, checks authorization, checks state, and decides the outcome. Fields such as `paidAmount`, `approvedBy`, `tenantId`, `shipmentId`, and the target state are not mass-assigned from the payload.

Action-based endpoints help clarify policy, but endpoint naming does not create security. A generic endpoint would still have to enforce all the exact same rules on the server.

## 3. Build the state machine before writing scattered conditionals

### 3.1. An illustrative order model

Suppose a store enforces a prepaid flow requiring order approval before requesting shipment:

- `PENDING_PAYMENT`: awaiting payment; order value has been locked by the server.
- `PAID`: payment matching the order has been confirmed.
- `APPROVED`: business approval is complete.
- `SHIPMENT_PENDING`: shipment creation request accepted; awaiting result from the shipping system.
- `SHIPPED`: valid evidence exists that goods were handed over per system conventions.
- `DELIVERED`: delivery confirmed.
- `CANCELLED`: fulfillment obligation cancelled per cancellation workflow.

This is a model for the lesson. Postpaid orders, split payments, partial shipments, or digital goods require dedicated models and conditions.

```mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT
    PENDING_PAYMENT --> PAID: confirmPayment
    PAID --> APPROVED: approveOrder
    APPROVED --> SHIPMENT_PENDING: requestShipment
    SHIPMENT_PENDING --> SHIPPED: confirmShipment
    SHIPPED --> DELIVERED: confirmDelivery
    PENDING_PAYMENT --> CANCELLED: cancelOrder
    PAID --> CANCELLED: cancelOrder
    APPROVED --> CANCELLED: cancelOrder
```

Transitions not appearing in the model are denied by default. For example, `PENDING_PAYMENT → SHIPPED` and `CANCELLED → APPROVED` are disallowed.

The `SHIPMENT_PENDING` state represents a critical milestone: the system has accepted the intent to ship, so normal cancellation via the standard cancellation flow is no longer allowed. If the business supports voiding waybills or recalling shipments, a separate workflow with carrier confirmation must be defined.

Business state should not be inferred merely from "a shipping label was created." In this example, `confirmShipment` requires proper handover evidence; label creation may happen earlier.

### 3.2. The state transition table is a business contract

| Command | From state | To state | Valid actor | Required conditions |
| --- | --- | --- | --- | --- |
| `confirmPayment` | `PENDING_PAYMENT` | `PAID` | Trusted payment processor | Matching transaction, order, receiving account, amount, and currency; not yet processed |
| `approveOrder` | `PAID` | `APPROVED` | Staff authorized to approve within order scope | Payment still meets policy; passes risk, inventory, and separation-of-duties checks if applicable |
| `requestShipment` | `APPROVED` | `SHIPMENT_PENDING` | Authorized service or operations staff | Valid inventory hold, finalized shipping data, no payment hold flags |
| `confirmShipment` | `SHIPMENT_PENDING` | `SHIPPED` | Authenticated warehouse/carrier integration | Matching shipment request, matching waybill, and sufficient handover evidence |
| `confirmDelivery` | `SHIPPED` | `DELIVERED` | Trusted delivery confirmation source | Matching waybill; event not conflicting or replayed |
| `cancelOrder` | `PENDING_PAYMENT`, `PAID`, `APPROVED` | `CANCELLED` | Order owner or staff with cancel permission | Within cancellation window; shipment request not yet accepted; refund obligation recorded if captured |

In this model, payment is illustrated as a single full capture. If the system supports multiple transactions, checks must evaluate the sum of valid payments and refunds/reversals under policy rather than relying on a `paid = true` flag.

The transition table must reflect actual rules. Which step checks inventory depends on when the business reserves stock; a stale inventory read cannot substitute for a valid reservation.

## 4. Write business invariants to avoid missing conditions

A **business invariant** is a condition that must always hold within the defined business scope. The state machine describes allowed paths; invariants explain why a transition is permitted.

Key invariants in the example:

1. Only approved orders may accept a shipment request.
2. Payment confirmation must bind to the server-locked order value; customer payloads do not dictate the collectible amount.
3. Access to an order is always bounded by organization, ownership, or operational scope.
4. Once `SHIPMENT_PENDING` is recorded, normal cancellation flows cannot move the order to `CANCELLED`.
5. One cancellation creates at most one refund obligation corresponding to the captured amount within the example's scope.
6. Every successful transition must have an audit record and necessary integration events saved in the same transaction.
7. Foundational data must not be modified in ways that invalidate an existing approval while preserving shipping rights.

The last invariant is frequently overlooked. If staff approved an order worth 1,000,000 VND and the customer then changes the address, items, or order value, the old approval may no longer apply. The system must forbid edits at that stage or explicitly model an amend-and-reapprove workflow.

A transition condition can be expressed as:

```text
Allow requestShipment when:
    actor has permission to ship the exact order
    AND order.state = APPROVED
    AND order.version = expectedVersion
    AND approval remains valid for current data version
    AND payment still satisfies policy
    AND reservation remains valid
    AND no shipping hold flag exists
```

Conditions requiring strong consistency must be verified under the same synchronization mechanism as the data they protect. If approvals, reservations, or payments live in separate records, locking or checking the version of the `orders` row alone may not protect them.

For data owned by other services, a local database transaction cannot guarantee system-wide atomicity. Matching reservation agreements, versions, identified commands, and reconciliation processes are required.

## 5. Object-level authorization at every step

Knowing a user has role `CUSTOMER` or `ORDER_OPERATOR` is insufficient. You must determine what that user may do on **that specific order**.

Example cancellation policy:

```text
customer:
    same tenant
    AND is order owner
    AND order is still cancellable
    AND within cancellation window

operator:
    same tenant
    AND has ORDER_CANCEL permission
    AND order belongs to assigned store/region scope
    AND satisfies operational cancellation policy
```

An organization-scoped order load query might look like:

```sql
SELECT id, tenant_id, customer_id, state, version
FROM orders
WHERE id = :order_id
  AND tenant_id = :authenticated_tenant_id;
```

`authenticated_tenant_id` must be established from a trusted context with verified membership; never take it directly from the body to determine access scope. After loading the order, the server still checks ownership or operational scope.

Practical notes:

- Unpredictable UUIDs do not replace authorization checks.
- Webhooks must map from the authenticated integration account to the right organization and transaction.
- Approvers must not self-approve orders they created if policy requires separation of duties.
- Background jobs and admin tools must also go through state transition rules.
- Retries must re-verify authentication and permissions before returning old results, preventing leaks of orders the caller no longer has access to.

Returning `403` or `404` depends on resource-hiding policy. The core point is never disclosing data or allowing edits merely because the caller knows the order ID.

## 6. Prevent race conditions with atomic updates

### 6.1. Why "read, then check, then update" is not enough

Suppose an order is in `APPROVED`:

```text
Request A: reads APPROVED, concludes it can cancel.
Request B: reads APPROVED, concludes it can request shipment.
Request B: updates to SHIPMENT_PENDING.
Request A: updates to CANCELLED.
```

If both requests update without constraining state or version, the system might emit a shipment request while ending up showing the order as cancelled. Separating `SELECT` and `UPDATE` inside the same transaction does not automatically prevent this either; proper concurrency control is required.

### 6.2. Conditional updates using state and version

One approach is compare-and-set: update only if state and version still match.

```sql
UPDATE orders
SET state = 'CANCELLED',
    version = version + 1,
    cancelled_by = :actor_id,
    cancelled_at = :now
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND state IN ('PENDING_PAYMENT', 'PAID', 'APPROVED')
  AND version = :expected_version;
```

Competing shipment request on the same record:

```sql
UPDATE orders
SET state = 'SHIPMENT_PENDING',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND state = 'APPROVED'
  AND version = :expected_version;
```

The application proceeds only when **exactly one row** is updated. When both start from the same version, only one transition can win under database concurrency control; the other request must handle the conflict or concurrency error returned by the DBMS.

If zero rows are updated, never treat it as default success. The state may have changed, the version may be stale, or the order may lie outside permitted scope. Error responses must follow the policy against leaking resource existence.

The SQL above illustrates only state and version protection. It does not replace ownership checks, cancellation deadlines, payment checks, or other invariants. Related data must be read and protected within the appropriate consistency boundary.

### 6.3. Pessimistic locking and optimistic locking

Row locking, such as `SELECT ... FOR UPDATE`, can be used when multiple conditions must be read before updating:

```sql
SELECT *
FROM orders
WHERE id = :order_id
  AND tenant_id = :tenant_id
FOR UPDATE;
```

The transaction holds the lock, checks permissions and invariants, and writes changes. Competing update paths must follow the same locking/update protocol; an arbitrary write path can still break business rules.

| Mechanism | Effect | Key considerations |
| --- | --- | --- |
| Row locking | Serializes competing operations on the locked row | Keep transactions short; lock related records in consistent order |
| Optimistic locking | Detects changed data via version | Must check affected row count or handle conflict exceptions |
| State predicate in `UPDATE` | Disallows updating from an invalid source state | Does not by itself protect invariants stored in other records |
| Unique constraint | Prevents duplicate records per business identifier | Does not by itself determine whether a state transition is valid |

In particular, a condition like "no active shipment request exists" may involve a row that does not exist yet. Locking an existing row does not necessarily prevent inserting a new row into another table. Coordinate via parent order locks, shared version updates, unique constraints, or an isolation level suited to the DBMS.

On deadlocks or serialization failures, perform bounded retries only for operations designed to be safely retried. Never automatically retry by reading a new version and ignoring the user's original intent and preconditions.

## 7. Illustrating a cancellation flow in Java

The snippet below illustrates business boundaries, not a complete application. The repositories and policies are assumed components to be implemented per the database and framework in use.

Assume a single full capture, asynchronous refund processing, and inventory managed in another system:

```java
@Transactional
public CancelResult cancelOrder(
        Actor actor,
        UUID orderId,
        long expectedVersion,
        CancelReason reason) {

    // Load and lock scoped by trusted tenant.
    Order order = orders.findForUpdate(actor.tenantId(), orderId)
            .orElseThrow(OrderNotFoundException::new);

    // Check object-level permission on the order, not just role.
    policy.requireCanCancel(actor, order);

    if (order.version() != expectedVersion) {
        throw new OrderConflictException("ORDER_VERSION_CONFLICT");
    }

    if (!CANCELLABLE_STATES.contains(order.state())) {
        throw new OrderConflictException("ORDER_TRANSITION_NOT_ALLOWED");
    }

    Instant now = clock.instant();
    cancellationRules.requireAllowed(order, reason, now);

    long previousVersion = order.version();

    // Repository runs conditional UPDATE and checks affected rows.
    int changed = orders.markCancelled(
            order.id(),
            actor.tenantId(),
            previousVersion,
            actor.id(),
            reason,
            now);

    if (changed != 1) {
        throw new OrderConflictException("ORDER_CONCURRENTLY_CHANGED");
    }

    if (order.hasCapturedPayment()) {
        refundRequests.createOnceForCancellation(
                order.id(),
                order.captureId(),
                order.capturedAmount(),
                order.currency());
    }

    audit.appendTransition(
            order.id(),
            order.state(),
            OrderState.CANCELLED,
            actor.id(),
            previousVersion + 1,
            reason,
            now);

    outbox.appendOrderCancelled(
            order.id(),
            previousVersion + 1,
            order.reservationId(),
            now);

    return new CancelResult(
            order.id(),
            OrderState.CANCELLED,
            previousVersion + 1);
}
```

Implementation contracts of the example:

- `markCancelled` still checks tenant, version, and source state set as in the earlier SQL.
- `orders`, `refundRequests`, `audit`, and `outbox` participate in the same database transaction; failure to write any required part must roll back the entire transaction.
- Exceptions in the example are configured to trigger transaction rollback.
- `createOnceForCancellation` is protected by an appropriate unique constraint, such as `(order_id, capture_id)` for a full cancellation refund obligation in this model.
- Reservation-release consumers and refund workers must both handle duplicates safely.
- The API idempotency layer wraps this business logic and coordinates storing local results; the example omits that layer.

Never call the refund gateway or shipping carrier directly while holding database locks expecting a rollback to undo external services. An external call may have succeeded even if the local transaction fails or the client times out.

In the example, the order transitions to `CANCELLED` alongside creating a refund obligation. This does not mean funds have already returned to the customer's account.

## 8. Preventing duplicate submissions with idempotency and business constraints

### 8.1. Distinguishing three types of duplicates

| Type | Example | Handling approach |
| --- | --- | --- |
| Retry of the same command | Client times out and resends cancel request | Idempotency key and stored result |
| Replayed event | Payment gateway delivers webhook multiple times | Inbox/deduplication by source event identifier |
| Same intent with a new key | Caller changes idempotency key to cancel or refund again | State machine and business constraints in the database |

Idempotency keys do not replace the state machine. If the caller changes the key, the system must still prevent re-approving from the wrong state, creating extra shipments, or over-refunding.

### 8.2. Key scope and command identity

An idempotency record typically needs:

```text
scope:
    tenant + caller/client scope + operation + idempotency key

request identity:
    orderId + expectedVersion + normalized business payload

stored result:
    processing state + business outcome + response to return
```

Distinguish two data layers:

- **Key scope** has a unique constraint to prevent two concurrent requests from claiming the same key.
- **Fingerprint** binds the used key to the exact resource and command contents.

If a key was used to cancel order A, a request reusing the key for order B or with a changed cancellation reason must be rejected for content mismatch. Never return a stored response without first checking authentication, scope, and resource access.

Processing flow:

1. Authenticate, scope the key, and check resource access permission.
2. Compute a stable fingerprint from the normalized command.
3. Claim the key via an operation protected by a unique constraint.
4. If the key exists, verify the fingerprint and return the prior result or in-progress status per API contract.
5. If new, execute the state transition and store the idempotency result.
6. For purely local operations, commit order state and success result in the same transaction.

Two requests with the same key must never both execute business logic before saving responses. If a `PROCESSING` record is committed in a separate transaction, a mechanism to detect dead workers and recover safely is required; never let keys get stuck forever or automatically re-run unreconciled external effects.

For a new request sent with a different key to an already-cancelled order, the contract may return `ORDER_ALREADY_CANCELLED` or return a "cancelled" result per API convention. Both must ensure no extra refund, transition audit, or shipping event is created. A record of rejected retry attempts can be written to a separate log stream.

### 8.3. Key retention is not the final line of defense

After an idempotency record expires, order state and durable business identifiers must still prevent duplicate effects. For shipments, refunds, or captures, use stable task identifiers and uniqueness rules at the system owning the effect.

For example, a refund retry worker always uses the same `refundRequestId` created during the cancellation transaction. When calling the payment gateway, pass this identifier via the gateway's idempotency mechanism if supported. A timeout is not proof a refund did not occur; query or reconcile before creating a new business request.

## 9. Coordinating transactions with external systems

### 9.1. Transactional outbox

A local transaction can atomically:

```text
APPROVED -> SHIPMENT_PENDING
+ create stable shipmentRequestId
+ write RequestShipment outbox
+ write transition audit
COMMIT
```

After commit, a worker reads the outbox and sends the request to the shipping system. Only upon receiving valid handover evidence does the system perform `SHIPMENT_PENDING → SHIPPED`.

Outbox avoids committing state while losing the integration intent due to a process crash. It does not guarantee the receiver receives the message exactly once. A worker may send successfully and crash before marking it sent, so the next run can still resend.

The receiver needs deduplication by `eventId` or stable task identifier. If the external service does not support idempotency, reference-lookup and reconciliation mechanisms are required; never assume retries alone guarantee zero duplicates.

### 9.2. Do not arbitrarily roll back after a timeout

If a shipment creation request times out, do not immediately revert `SHIPMENT_PENDING` back to `APPROVED` and create a new request. The carrier may have received the first request.

Keep the request identifier, check the outcome, and retry the same task per the partner's protocol. If the business allows exiting a waiting state after a definite failure, add a recovery edge with explicit conditions, particularly evidence that no active shipment exists.

When reversing an effect that already occurred, use compensating operations such as voiding a waybill, requesting a recall, or issuing a refund. Updating a status string in the database does not undo the external world.

### 9.3. Separating order, payment, and fulfillment lifecycles

A single `status` field struggles to express all facts simultaneously:

```text
orderState   = CANCELLED
refundState  = PENDING
shipmentState = NOT_REQUESTED
```

This can be a valid combination: the order cancellation has been accepted while the refund is pending.

Conversely, `orderState = CANCELLED` combined with a new shipment request created after cancellation is a signal requiring investigation. The system must define cross-lifecycle invariants rather than assuming multiple status fields automatically guarantee consistency.

## 10. Handling webhooks and late-arriving events

### 10.1. Do not trust browser payment redirect pages

A browser return URL like `/payment/success?orderId=...` is not proof that funds were captured. Users can call that URL directly or alter parameters.

Before accepting a payment event, the handler must verify per the provider's protocol:

- Event origin and message integrity, e.g., via signature over the exact request data.
- Transaction belongs to the configured merchant account and integration environment.
- Transaction identifier matches the server-created payment attempt for the exact order.
- Amount and currency satisfy the locked order value.
- Transaction state qualifies as captured under policy.
- Event/transaction identifier has not previously caused the same business effect.

A webhook with a valid signature can still arrive late, be replayed, or no longer match the order's current state.

### 10.2. Payment arriving after cancellation

Consider two processing orders:

```text
Case A:
    Payment capture confirmed first.
    Order cancelled afterward.
    => Cancellation flow sees the capture and creates a refund obligation.

Case B:
    Order cancelled while still pending payment.
    Payment capture confirmation arrives later.
    => Keep order CANCELLED; record the actual capture and process refund/reconciliation.
```

In Case B, never transition `CANCELLED → PAID` merely because a webhook reports success. Nor should the webhook be completely ignored: funds may actually have been debited.

A handling protocol can be:

1. Deduplicate the event and record the transaction under the source's identifier.
2. Synchronize on the order using the chosen lock or versioning mechanism.
3. If the order is still `PENDING_PAYMENT` and conditions match, transition to `PAID`.
4. If the order is already `CANCELLED`, preserve the order lifecycle and create a refund obligation or reconciliation case per policy.
5. Store the event handling result and local tasks in the same transaction.

Transaction identifiers need uniqueness constraints in the proper scope, such as provider account plus transaction ID. One source may emit multiple event types for the same transaction; deduplicating by `eventId` and preventing duplicate effects by transaction serve two distinct purposes.

Cancellation and capture-confirmation flows must share the same synchronization protocol on the order. If one flow writes only to a payment table bypassing this mechanism, the example could still miss a refund obligation.

### 10.3. Out-of-order shipping events

A delivered event can arrive before a handover event because messaging systems operate independently. Never apply a "later-arriving event overwrites earlier state" rule.

Options to define in the integration contract:

- Store the event in an inbox and wait for prerequisite data.
- Query the authoritative status at the carrier.
- Route conflicting cases into a reconciliation workflow.
- If an intermediate step may be inferred from delivery evidence, explicitly model that rule and test it separately.

Do not use payload timestamps as the sole ordering proof. Consider emitter, waybill ID, provider rules, and causal relationships. Internal order versions also cannot be compared directly with sequence numbers from an external system lacking shared conventions.

## 11. Data constraints and audit trails

### 11.1. The database is a defense layer

Useful constraints depending on the model:

- `version` is non-negative and increments whenever protected data changes.
- `state` accepts only defined values.
- Inbox event IDs are unique per emitter scope.
- Idempotency keys are unique per defined operation and caller scope.
- Capture, refund request, and shipment request identifiers have appropriate deduplication constraints.

A `CHECK (state IN (...))` constraint only protects the set of allowed values; it does not validate transition edges. `SHIPPED` is in the valid set, yet updating directly to it from `PENDING_PAYMENT` violates business rules.

If triggers or stored procedures enforce transitions, design how authorization context is passed and verified. A trigger checking state does not automatically know whether the actor is authorized to approve orders for that store.

### 11.2. Audits must explain decisions

For a successful state transition, record:

```text
orderId, tenantId
fromState, toState, command
actorId, actorType
orderVersion
occurredAt
reasonCode
correlationId, commandId
eventId or related integration identifier when present
```

The actor must come from the authentication context or verified service identity. Never accept client-declared `actorId` as ground truth.

Success audit records must accompany the order update transaction. Unauthorized attempts, tampering, or invalid transition attempts must be logged via an appropriate security logging mechanism; logging them inside a transaction that then throws and rolls back can lose the trail.

Restrict audit modification/deletion, control read access, and avoid putting tokens, secret keys, or sensitive payment data into logs. Store references to evidence instead of copying entire payloads.

Alerts can be based on:

- Repeated attempts to transition from invalid source states.
- One account attempting actions on multiple out-of-scope orders.
- Unusually high concurrent conflicts on the same order.
- Orders stuck in `SHIPMENT_PENDING` or overdue refund obligations.
- Payment events arriving after cancellation or waybills conflicting with the order lifecycle.

A single conflict can be normal concurrent usage. Analysis must incorporate context rather than assuming every `409` is an attack.

## 12. Designing API responses so clients handle outcomes properly

Responses should distinguish business outcomes from asynchronous task statuses. For example, after cancelling a captured order:

```json
{
  "orderId": "7b52...",
  "orderState": "CANCELLED",
  "version": 13,
  "refundState": "PENDING",
  "commandId": "cancel-91..."
}
```

This reports success of the cancellation acceptance, not confirmation that funds have been refunded.

Common error categories:

| Case | Illustrative response | Client behavior |
| --- | --- | --- |
| Unauthenticated | `401` | Re-authenticate |
| Unauthorized | `403` or `404` per policy | Do not blindly retry with different identifiers |
| Stale version or invalid source state | `409` with business error code | Reload data and re-evaluate action |
| Invalid payload | `400` or `422` per contract | Fix request data |
| External task in progress | `202` if API returns async acceptance | Track status via provided identifier |

An API may return `200` if cancellation committed and the response clearly notes the refund is pending; it may also return `202` when the contract only acknowledges task acceptance. What matters is accurately describing what actually completed.

When a client experiences a timeout, it should retry with the same idempotency key or look up the command result under granted permissions. Generating a new key and resending repeatedly can create multiple independent commands.

## 13. Testing from an abuser's perspective

Tests must inspect order state, monetary/inventory records, audits, and emitted events. Checking only HTTP status codes can miss an API returning an error while still creating a refund or outbox record.

### 13.1. Scenario matrix

| Scenario | Test action | Required outcome |
| --- | --- | --- |
| Bypass payment | Call approve/ship command on `PENDING_PAYMENT` order | Rejected; no state change or shipping task created |
| Bypass approval | Call `requestShipment` when order is `PAID` | Rejected for missing `APPROVED` step |
| Forge trusted values | Send `paid=true`, `total=1`, `approvedBy` in payload | Server facts unchanged; command still undergoes full checks |
| Wrong owner | Customer B cancels customer A's order | Rejected; no data leaked beyond policy |
| Wrong organization | Tenant A user acts on tenant B's order | Rejected even with valid `orderId` |
| Wrong operational scope | Store A staff approves store B's order | Rejected by object-level authorization |
| Disallowed self-approval | Order creator self-approves when prohibited | Rejected |
| Stale approval | Modify key data after approval then request shipment | Edit blocked or re-approval workflow required |
| Stale request | Send `expectedVersion` predating a just-committed change | Conflict; newer change not overwritten |
| Retry same command | Send same key and fingerprint | Consistent result returned; business effect occurs once |
| Key abuse | Same key but different `orderId` or payload | Rejected for content mismatch |
| Rotate key to repeat effect | Re-cancel or re-request shipment with new key | No duplicate refund obligation or illegal shipment request |
| Cancel racing with ship | Two transactions contend on `APPROVED` order | Only one edge commits; side effects match the winner |
| Late payment after cancel | Valid webhook arrives when order is `CANCELLED` | Order not resurrected; capture recorded and refunded/reconciled |
| Forged or mismatched webhook | Wrong signature, merchant, currency, amount, or attempt | Payment not recognized for the order |
| Duplicate webhook | Deliver same event multiple times | Captured amount not inflated; no duplicate tasks |
| Out-of-order events | Send delivered notice before handover notice | Inbox/reconciliation flow applied; no blind overwrite |
| Outbox write failure | Inject failure writing required event | State transition in same transaction rolls back |
| Worker crash after send | Send external task then stop before marking complete | Resending creates no duplicate effect per integration protocol |
| Refund timeout | Simulate gateway refunded but response lost | Reconcile/retry with same identifier; no arbitrary new refund |

### 13.2. Intentional concurrency testing

To test cancellation racing with shipment:

1. Create an `APPROVED` order with a shared initial version.
2. Open two genuinely independent transactions or requests.
3. Use a test synchronization mechanism so both threads are ready to contend simultaneously.
4. Run one cancellation thread and one shipment-request thread concurrently.
5. Wait for both to finish, then read post-commit data.

Two valid outcomes:

```text
Cancellation wins:
    order = CANCELLED
    no shipment request created by the losing transaction
    refund obligation exists if payment was captured

Shipment request wins:
    order = SHIPMENT_PENDING
    exact accepted shipment task exists
    cancellation flow rejected; no refund obligation created by failed cancellation
```

If the winner rolls back, the other may proceed per the system's concurrency rules. What must be proven is that no two conflicting committed outcomes can coexist.

Tests should run against the target DBMS or an environment with matching locking and constraint behavior. Mock repositories cannot fully simulate transaction contention. Avoid using `sleep` merely hoping to trigger a race; coordinating execution points makes scenarios reproducible.

### 13.3. Command-sequence testing

In addition to individual cases, generate random command sequences and check invariants after each step:

```text
confirmPayment -> approve -> cancel -> requestShipment
cancel -> latePayment -> replayLatePayment
approve -> requestShipment -> cancel -> confirmShipment
```

An invalid sequence must be rejected at the violating step without corrupting previously committed facts. For instance, after a successful cancellation, a shipment request command must not create an outbox record; a late-arriving payment webhook must still be handled financially.

Invariants used for testing should rely on history and business data, not merely comparing state names numerically. `CANCELLED` is not simply "greater than" or "less than" `SHIPPED`.

## 14. Common design mistakes

| Mistake | Why it is dangerous | Fix |
| --- | --- | --- |
| Letting clients send arbitrary target states | Can bypass prerequisites and approvals | Accept business commands; server decides valid edges |
| Hiding buttons only in the UI | Users can call APIs directly | Enforce authorization and invariants on the server |
| Checking role without checking the order | Right role can still act on wrong resources | Check tenant, ownership, and operational scope |
| Reading state then updating unconditionally | Two requests can act on stale data | Lock or update conditionally by state and version |
| Calling external services and relying on rollback | Local transaction cannot undo external effects | Persist durable intent, outbox, idempotency, and reconcile |
| Using a client-passed `paid` flag | Caller can claim payment succeeded | Verify transaction with authoritative payment source |
| Treating idempotency as sufficient | New keys still create new commands | Combine invariants, state machine, and business constraints |
| Using "force update status" for incidents | Bypasses rules and desyncs downstream systems | Build recovery commands with conditions, permissions, and audit |
| Treating cancelled status as refunded | Masks remaining financial obligations | Track refund lifecycle separately |
| Letting each endpoint write its own rules | APIs, jobs, and admin tools can diverge | Share one state-transition business layer |

Admin tools should not have arbitrary "set status" privileges bypassing policy. If exception handling is needed, design specific commands requiring a reason, evidence checks, and additional approval per enterprise policy.

## 15. Design self-review

Before considering a state transition flow safe enough, answer:

1. Who is permitted to execute the command on this exact order, and where is that permission verified?
2. Which transition edges are permitted, and what prerequisites cannot be bypassed?
3. Is the data used for the decision guaranteed to still be valid when the transaction commits?
4. If cancellation and shipment run simultaneously, what mechanism prevents two conflicting outcomes?
5. If a request, webhook, or worker reruns, what data prevents duplicate effects?
6. If an external service succeeded but the response was lost, which identifier does the system reconcile by?
7. If payment arrives after cancellation, what handles recording and resolving the funds?
8. Can audits explain the decision without relying on client-declared information?

A safe state machine is a contract enforced across APIs, background jobs, webhooks, and operations tools. Diagrams have protective value only when object-level authorization, invariants, transactions, and deduplication all uphold that exact contract.
