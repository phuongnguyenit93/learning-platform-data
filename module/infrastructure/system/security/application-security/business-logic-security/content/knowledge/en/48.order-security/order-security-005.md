# Order cancellation policy

In the **Order Security** chapter, order cancellation is a business security operation: the caller asks the system to terminate fulfillment obligations, release resources, and potentially issue a refund. An authenticated API using HTTPS with no SQL injection can still be exploited if a customer cancels someone else's order, bypasses deadlines, cancels after delivery, or receives duplicate refunds.

This lesson focuses on protecting cancellation rules through business invariants, state machines, object-level authorization, transactions, and idempotency. The states, deadlines, and amounts below belong to a hypothetical e-commerce system; they are design examples, not universal policies applicable to every store.

## 1. Learning objectives

After this lesson, you will be able to:

- Translate "customers may cancel orders before shipment" into verifiable and enforceable conditions.
- Separate cancellation request permission, cancellation acceptance conditions, cancellation outcome, and refund outcome.
- Design transition paths resistant to races among cancellation, shipment, and payment.
- Handle repeated requests, retries, callbacks, and failures across multiple services without duplicate refunds or restocking.
- Build test cases demonstrating business logic abuse rather than testing only a single successful API call.

## 2. Why is order cancellation a security boundary?

Suppose an application has the endpoint:

```http
POST /orders/ord_1001/cancellations
Authorization: Bearer <access-token>
Idempotency-Key: 01-example-cancel-key
Content-Type: application/json

{
  "reasonCode": "CHANGED_MIND",
  "expectedOrderVersion": 12
}
```

Even legitimate users can actively alter `orderId`, send multiple concurrent requests, call admin endpoints, or replay old requests. Common bugs arise when the backend assumes "logged in" means "allowed to cancel this object," or assumes "checked the status" means "the status will not change before writing."

Unsafe implementation example:

```java
// Illustrative buggy example; do not use in production.
Order order = orderRepository.findById(request.orderId());
if (!order.status().equals("SHIPPED")) {
    paymentGateway.refund(request.refundAmount());
    inventory.increase(request.quantity());
    orderRepository.setStatus(order.id(), "CANCELED");
}
```

This snippet has multiple independent gaps:

1. Fails to bind the order to the logged-in session's customer and tenant.
2. Allows cancelling any state other than `SHIPPED`, including `DELIVERED` or `CANCELED`.
3. Trusts the refund amount and quantity sent by the client.
4. Fails to prevent the order from transitioning to shipment after the check step.
5. Can succeed in calling refund and then fail before updating the order; retries will refund again.
6. "Increasing inventory" does not prove a specific reservation was held and eligible for release.

The core issue is the validity of the chain of business effects, not merely request syntax.

## 3. Turning policy into clear decisions

### 3.1. Describing a concrete policy

For the hypothetical system in this lesson, choose a baseline policy:

- Customers may only request full cancellation of orders they own within the current tenant.
- Confirmed or preparing orders may be considered for cancellation if not past the deadline and fulfillment has not committed to an irreversible handover.
- Orders already handed over to a carrier or delivered follow the return workflow, not the standard cancellation API.
- If coordination with a warehouse or carrier is needed, the API only records the request; cancellation outcome is confirmed afterward.
- Authorized-only payments are voided per provider capabilities. Captured payments are evaluated for refund based on actual captured funds and finalized entitlements.
- Refunds may complete after order cancellation is confirmed. The UI must present the two outcomes separately.
- Staff exception permissions, if any, must be defined separately and must not bypass monetary limits or create duplicate effects.

"Before shipment" must be defined using a milestone backed by trusted data, such as when the warehouse commits handover. Never use vague UI labels as security conditions.

### 3.2. Separating the questions in a cancellation decision

| Question | Trusted data source | Example condition |
|---|---|---|
| Who is requesting? | System-authenticated security context | Customer, support agent, internal process |
| Are they authorized for this order? | Tenant, order owner, assignment scope | `order.customerId == actor.customerId` |
| Is the order still eligible? | Order state, fulfillment, deadline | Preparing, has not crossed handover boundary |
| Which policy applies? | Stored policy version and validity rules | `cancelPolicyVersion = 3` |
| Which obligations must be reversed? | Payment ledger, reservation, promotions, points | Void authorization, refund, release reservation |
| Has this request already been handled? | Idempotency and cancellation records | Return outcome of prior accepted request |

Do not collapse everything into an expression like `isAdmin || status != SHIPPED`. That expression both obscures policy and lets staff permissions accidentally bypass financial invariants.

### 3.3. Locking down time and policy versions

Cancellation deadlines must be computed or stored from backend data. For example:

```text
cancelDeadline = confirmedAt + policy_duration
allow_cancel_initiation when decisionTime < cancelDeadline
```

Explicitly specify `<` vs `<=`, display timezone, time precision, and when `decisionTime` is sampled. One option is taking time from the database after locking the order and before deciding. Under this choice, a request arriving before the deadline but processed after the deadline may be rejected; the product must accept that convention.

Never rely solely on the phone's clock, a client-declared `requestedAt`, or the moment an unauthenticated server received the request. If receipt time should take precedence, a durable, authenticated, replay-protected intake mechanism with clear semantics is required.

Store the policy version or locked terms on the order. Current store policy changes must not automatically rewrite terms on all past orders. Any retroactive change must be a deliberate business decision with explicit rules and auditing.

## 4. Defining business invariants before writing endpoints

An invariant is a condition that must remain true across every execution path, including legacy endpoints, background jobs, retries, and operations tools.

| Invariant | Typical enforcement |
|---|---|
| Only permitted subjects can act on orders within the right tenant | Tenant-scoped queries and object-level authorization |
| Only enumerated states may initiate cancellation | Allow-listed state machine |
| Once cancellation is accepted, no new shipment is initiated for the same items | Shared locking or conditional updates with fulfillment flow |
| Cancellation is confirmed only after resolving in-flight fulfillment work | Warehouse coordination protocol and external state reconciliation |
| Total refunded plus pending-refund held amounts never exceed refundable captured funds | Ledger, refund budget locking, and data constraints |
| Each reservation is validly released at most once | Conditional reservation state transition |
| Repeated requests create no new cancellations or financial effects | Idempotency and business uniqueness constraints |
| Every critical decision is traceable | Audit written in same transaction as business change |

Two complementary layers of defense:

- **Application checks** express policy and return clear errors.
- **Data-layer constraints and atomic operations** protect against concurrent requests and alternate call paths.

For example, an `if (remainingRefundable >= amount)` outside a transaction does not protect refund funds. Two jobs can observe the same balance and both consume it.

## 5. Designing a state machine instead of arbitrarily editing status columns

### 5.1. Separating related lifecycles

Order cancellation, fulfillment, and payment are related, yet are not a single state.

| Domain | Illustrative states | Distinction to preserve |
|---|---|---|
| Order | `CONFIRMED`, `PREPARING`, `CANCEL_REQUESTED`, `CANCELED`, `SHIPPED`, `DELIVERED` | Where the order stands in its business lifecycle |
| Cancellation | `PENDING`, `CONFIRMED`, `REJECTED`, `REVIEW_REQUIRED` | Whether the cancel intent has a definitive outcome |
| Payment | `UNPAID`, `AUTHORIZED`, `CAPTURED` | Whether funds were truly captured or merely authorized |
| Refund | `RESERVED`, `SUBMITTED`, `SUCCEEDED`, `FAILED_FINAL`, `UNKNOWN` | Whether the refund is consuming budget or awaiting verification |

A `CANCELED` order can still have a `SUBMITTED` refund. This can be valid if shipping has definitively stopped and the refund obligation is executing. The UI must not display "refunded" merely because the order state is `CANCELED`.

Conversely, if it is unknown whether the parcel was handed over, do not mark `CANCELED` just for nicer UX. Keep the request pending or flagged for review alongside reconciliation.

### 5.2. State transition diagram for the example

```mermaid
stateDiagram-v2
    [*] --> CONFIRMED
    CONFIRMED --> PREPARING: Start preparing
    CONFIRMED --> CANCEL_REQUESTED: Accept cancel request
    PREPARING --> CANCEL_REQUESTED: Accept cancel request
    PREPARING --> SHIPPED: Commit shipment per fulfillment protocol
    SHIPPED --> DELIVERED: Confirm successful delivery
    CANCEL_REQUESTED --> CANCELED: Confirm fulfillment stopped
    CANCELED --> [*]
    DELIVERED --> [*]
```

The diagram shows the happy path of the example policy. If an external system already shipped before receiving the stop command, keep the cancellation record for investigation and reconciliation; only an authoritative recovery action may move the order back to reflect reality, such as `SHIPPED`. Never allow customers to pick recovery states or silently treat cancellation as succeeded.

Accompanying rules:

- `CANCEL_REQUESTED` acts as a fence blocking new shipment initiation inside internal systems.
- Fulfillment flows must check that fence using the same synchronization protocol as cancellation.
- Shipments already dispatched past the fence require stopping, confirming, or dispute handling; changing local status does not recall them.
- `CANCELED` is written only after sufficient evidence satisfies cancellation completion criteria.
- Repeated requests on an already-cancelled order return the existing cancellation; never re-run refunds or restocking.

### 5.3. Allowable transition list

Express transitions using a table or dedicated function:

```text
mayStartCancellation(CONFIRMED) = true
mayStartCancellation(PREPARING) = true
mayStartCancellation(SHIPPED) = false
mayStartCancellation(DELIVERED) = false
```

This is only the state precondition. Acceptance also requires authorization, deadline, policy, and fulfillment-commitment checks. For any new state not yet in the table, deny initiation by default until defined.

Do not expose a generic endpoint accepting `{ "status": "CANCELED" }` for callers to alter lifecycles directly. Route business intent through `requestCancellation` and `confirmCancellation` commands with dedicated permissions, data, and conditions.

## 6. Object-level authorization and exception permissions

### 6.1. Separating authentication, authorization, and business conditions

Three checks answer three distinct questions:

```text
authenticate(actor)
authorizeCancellationRequest(actor, order)
evaluateCancellationPolicy(order, fulfillment, payment, policy, decisionTime)
```

For customers:

```text
actor.tenantId == order.tenantId
actor.customerId == order.customerId
actor is allowed to perform cancellation request action
```

Obtain customer identity and tenant from the authenticated context. Do not trust `customerId`, `tenantId`, `isAdmin`, `refundAmount`, `cancelDeadline`, or `policyVersion` declared by the request body.

Tenant-scoped queries narrow the lookup scope, but object-level authorization is still required. Within the same tenant there can be many customers, staff members, and assignment scopes.

### 6.2. Support staff do not have unlimited authority

If exceptions exist, permissions must be sufficiently granular:

| Action | Illustrative permission | Constraint that still holds |
|---|---|---|
| Submit request on behalf of customer | `order.cancel.on_behalf` | Exact tenant and assigned scope |
| Request post-deadline exception | `order.cancel.request_override` | Record reason and approval workflow if policy requires |
| Approve exception | `order.cancel.approve_override` | Exact object, exact request, no self-approval if prohibited |
| Initiate refund | `payment.refund.create` | Never exceed budget or duplicate effects |

Deadline override permission does not automatically allow cancelling an already-delivered parcel. If such a case requires a return or compensation, invoke the proper workflow.

When approval is granted, the approval record must bind to the order, cancellation scope, data version, and exception terms. Never accept an `approved: true` flag from the client. If the order changes state after approval, the backend must still re-verify execution conditions; an old approval is not a license to bypass invariants.

### 6.3. Check authorization even when replaying results

An idempotency record does not replace authorization. Every call—including a request merely retrieving a previous result—must verify that the current actor is still allowed to access the object.

Do not let users guess idempotency keys to read someone else's responses. Design error messages so details of unauthorized orders are not disclosed; choosing between `403` and `404` to hide existence should be consistent across the API.

## 7. Transactions and contention with fulfillment

### 7.1. Check-then-act flaws

Two requests can interleave:

```text
T1 - Cancel: reads PREPARING, evaluates as cancellable
T2 - Ship:   reads PREPARING, evaluates as shippable
T2 - Ship:   begins handover and writes SHIPPED
T1 - Cancel: writes CANCELED based on previously read data
```

The outcome can be an order that is both shipped and cancelled. Checking a second time in code still fails if another request can interleave between the check and the write.

### 7.2. Locking or conditional updates

In a relational database, transactions and row locks can be used. The SQL below illustrates the idea; adapt to the actual database:

```sql
BEGIN;

SELECT id, tenant_id, customer_id, status, version, cancel_deadline
FROM orders
WHERE tenant_id = :trusted_tenant_id AND id = :order_id
FOR UPDATE;

-- Application verifies authorization, policy, deadline, and fulfillment commitments.
-- Processes modifying these commitments must participate in the same locking protocol.

UPDATE orders
SET status = 'CANCEL_REQUESTED', version = version + 1
WHERE tenant_id = :trusted_tenant_id
  AND id = :order_id
  AND status IN ('CONFIRMED', 'PREPARING')
  AND version = :expected_version;

-- Must verify exactly one row was updated.
-- Write cancellation, idempotency, audit, and outbox inside this transaction.

COMMIT;
```

The shipping flow must also lock the object or use compatible conditional updates. If a worker only reads stale status and calls the carrier without re-verifying shipping eligibility, locks on the cancel endpoint create no guarantee.

Optimistic locking can substitute for pessimistic locking, but when an update fails, reload and re-evaluate policy in an appropriate retry. Never reuse a "cancellable" conclusion from a stale data version.

If deadlines or cancellation eligibility depend on other tables, locking only the `orders` row suffices only if all writers to related data respect that protocol. When locking multiple rows, establish a consistent lock order to reduce deadlocks.

### 7.3. Distinguishing local commitment from external effects

A fulfillment protocol might work as follows:

1. Worker locks the order, checks it is still shippable, and records a shipping intent with a distinct identifier.
2. Worker sends the external request with that identifier after commit.
3. When cancellation arrives, the system sees the in-flight shipping intent and acts per policy: rejects or accepts cancellation in a verification-pending state.
4. Confirm cancellation only when it is established that the associated shipping task has not succeeded or has been validly stopped.

An older command already sent to a carrier may proceed despite local status changes. Fencing tokens only work if the executing party actually checks them; an integer `version` in the database does not automatically invalidate an external request.

Never hold a database transaction open across a long network call. If the provider executed the request before a connection timeout, rolling back the database does not roll back the external world. Use durable intents, stable identifiers, pending states, and reconciliation.

## 8. Idempotency: preventing duplicates at both request and effect levels

### 8.1. Scope and request fingerprint

An idempotency key identifies one API call intent. A reasonable scope in the example is:

```text
(tenantId, actorId, operation, idempotencyKey)
```

For `operation = REQUEST_ORDER_CANCELLATION`, store a fingerprint of the normalized payload:

```text
fingerprint = hash(apiVersion, orderId, reasonCode, expectedOrderVersion)
```

Include every field that alters business meaning in the fingerprint. For partial cancellations, add line items, quantities, and normalized ordering. Never put access tokens into fingerprints or audit logs.

| Scenario | Expected behavior |
|---|---|
| Same key, same fingerprint, result exists | Check current permission, then return stored result |
| Same key, different fingerprint | Reject because key was used for a different intent |
| Same key, prior request in progress | Initiate nothing new; return in-progress status or retry guidance |
| Different key, order already has accepted cancellation | Return existing cancellation per policy, create no new side effects |
| Lost response after commit then retry | Retrieve durable result without re-initiating |

Do not store keys solely in a single instance's in-memory cache. Deduplication decisions must survive restarts and work when requests hit different instances.

### 8.2. Idempotency needs transactions and unique constraints

Within the example's scope, the cancellation-acceptance transaction should write together:

- New order state and version.
- Accepted cancellation record.
- Idempotency record and replayable response.
- Audit and outbox event.

A unique constraint on the idempotency key scope prevents two requests from both creating records. Another constraint prevents multiple accepted cancellations for the same cancellation scope. In the full-order-cancellation example with one final acceptance, that scope is the order; systems allowing partial cancellations or retries after rejection need a different scope model.

If two transactions contend on the same key, the losing transaction may have to roll back and read the result in a fresh transaction depending on DB semantics. Never catch a unique-constraint error and keep using a broken transaction. Transient pre-commit failures should allow safe retries rather than being permanently saved as a success outcome.

### 8.3. Distinguishing response replay from reading current state

Suppose the first call returned `202 Accepted` before the refund ran. Later the order is cancelled and the refund completes. When retrying the same key, the API may return the original `202` response and the same `cancellationId`; the client uses a status-read endpoint to see the latest outcome.

This is a valid contract if documented clearly. Never have an endpoint sometimes replay the original response and sometimes synthesize a new one in ways clients cannot distinguish.

### 8.4. Effect deduplication independent of key lifetime

Keys can expire. Afterward, business state and data constraints must still prevent creating a second refund for the same obligation or releasing the same reservation again.

Clients can also deliberately change keys every request. Therefore, business effects need identifiers, such as:

```text
refundOperationId = unique identifier of the refund obligation belonging to cancellation
reservationReleaseId = identifier of the specific reservation release operation
```

Never use each HTTP request's key as a new refund identifier. Retrying the same obligation must preserve the same `refundOperationId` and corresponding provider key.

## 9. Refunds, inventory, and promotions are separate obligations

### 9.1. Calculating amounts from server-managed data

Never refund based on a client-declared `refundAmount` or current catalog prices. Use the order snapshot and payment ledger:

```text
Item A:                         300,000 VND
Item B:                         200,000 VND
Allocated discount:              50,000 VND
Captured shipping fee:           30,000 VND
Total captured amount:          480,000 VND
```

If the example policy allows a full refund with no prior or held refunds, the refund obligation is `480,000 VND`—not `500,000 VND` from list prices and not current catalog prices at cancellation time.

Represent money in smallest units and currencies matching the payment system; never use binary floating-point for monetary arithmetic. Never add amounts of different currencies into one balance.

For a single payment and currency, define:

```text
C = total confirmed captured amount available to refund
S = sum of succeeded refunds
R = sum held for in-progress or unknown-outcome refunds
B = C - S - R

S + R <= C
newRefund <= B
newRefund <= remaining_refundable_obligation_under_policy
```

When a refund succeeds, move its amount from held `R` to succeeded `S` within the same data transaction. Never leave it in `R` while also adding to `S` without closing the hold, nor release `R` prematurely when the outcome is still `UNKNOWN`.

All refund paths—including customer support, returns, and order cancellation—must share the same budget mechanism. If each endpoint keeps its own counter, the overall system can still refund more than captured.

If multiple payment methods were used, each needs its own ledger and limits. Restoring loyalty points or vouchers is not the same as refunding to a payment gateway.

### 9.2. Resolving capture vs. cancel races

Cancelling an order while payment is `AUTHORIZED` does not guarantee a capture will never arrive afterward. A capture may have been sent to the provider before the local system received the result.

The payment flow must:

- Check the cancellation fence before initiating a new capture.
- Record in-flight captures with a stable identifier.
- Treat late capture-confirmation callbacks as real facts requiring reconciliation.
- Create a single refund obligation if the order is already cancelled while the capture truly succeeded.

Never ignore all callbacks arriving after `CANCELED`; doing so can hide debited funds. Nor should duplicate capture callbacks automatically create multiple refunds.

### 9.3. Restocking by reservation

Example reservation:

```text
reservationId = res_77
orderId = ord_1001
sku = SKU_A
quantity = 2
status = HELD
```

Conditionally transition `HELD -> RELEASED` and adjust available quantity in the same transaction if sharing a database. When inventory is separate, send a release command with a stable identifier; the inventory side also needs deduplication.

A retry seeing `RELEASED` is an already-achieved outcome, not a reason to add two more items. If the reservation was already consumed or goods already left the warehouse, never turn it directly back into sellable stock by simple addition; require a warehouse workflow confirming goods returned to sellable condition.

### 9.4. Preventing cancellation from becoming a promotion exploit

Policy must clearly define:

- Are single-use vouchers restored upon cancellation and under what conditions?
- Which wallet receives refunded points, and how are bonus points earned from the order clawed back?
- Does partial cancellation break promotion thresholds or free-shipping eligibility?
- Which fees are refundable under the locked terms?

Each obligation needs an identifier and deduplication. Never restore a voucher use twice merely because both order and payment emit cancellation events.

Repeated-abuse monitoring can add rate limits or risk evaluation. Such measures support policy, rather than replacing access control and atomicity of funds, stock, and promotions.

## 10. Partial cancellation requires its own model

If a product only supports full cancellation, explicitly reject requests specifying a partial scope. Never silently ignore `items` and cancel the entire order.

When line-level cancellation is supported, every unit of quantity must belong to exactly one partition at evaluation time: cancelled, held for cancellation, shipped, committed to ship, or still actionable. With non-overlapping partitions:

```text
qCanceled + qCancelPending + qShipped + qShipPending <= qOrdered

qCancelable = qOrdered
             - qCanceled
             - qCancelPending
             - qShipped
             - qShipPending

0 < qRequestedCancel <= qCancelable
```

These formulas are invariants of the illustrative model. Systems with returns, replacements, or backorders must define additional appropriate partitions and relations.

Additional checks:

- Line items must belong to the authorized order.
- Merge or reject duplicate line items before summing quantities.
- Reject negative, zero, overflowing, or remaining-exceeding quantities.
- Reserve cancelled quantities inside the transaction so two requests cannot consume the same units.
- Apply allocated discounts, fee rules, and rounding consistently.
- Bind approvals and fingerprints to the exact lines and quantities.

For instance, an order has items A and B sharing an allocated discount. If the customer cancels B and receives the undiscounted price, they could retain A with an unjustified discount. This is a cancellation pricing policy problem, unsolvable by merely checking `quantity > 0`.

## 11. Coordinating multiple services with outbox and durable state

### 11.1. Transactional outbox protects intent emission

Inside the cancellation-acceptance transaction, write an outbox event alongside business data:

```text
eventType: OrderCancellationRequested
eventId: evt_9001
tenantId: tenant_1
orderId: ord_1001
cancellationId: cancel_3001
orderVersion: 13
```

A worker reads the outbox after commit and orchestrates stopping fulfillment. Once stopping is confirmed, the next transaction transitions cancellation to `CONFIRMED`, order to `CANCELED`, and writes appropriate stock-release, refund, or promotion obligations.

Outbox avoids committing state while forgetting to emit work if the process crashes right afterward. Outbox events can still be delivered multiple times; consumers must deduplicate by `eventId` and by business obligation identifier. Two events with different IDs can still refer to the same obligation.

### 11.2. Handling timeouts when calling providers

A safe sequence for refunds can be:

1. Reserve refund budget and record `refundOperationId` in the database.
2. After commit, worker calls provider using the corresponding stable identifier.
3. On a definitive result, update the ledger via valid state transitions.
4. On timeout when it is unknown whether the provider executed, retain `UNKNOWN` or an appropriate reconciliation-pending state.
5. Query the provider or process a trusted callback before concluding and releasing budget holds.

If the provider supports idempotency, retries must reuse the exact old key, amount, and currency per provider contract. Never generate a new key after a timeout. If the provider lacks reliable deduplication or lookup, do not automatically resend an uncertain financial operation; handle via reconciliation or operations.

### 11.3. Duplicate or out-of-order callbacks

Callbacks must be authenticated per the integration mechanism, mapped to a known transaction, and verified for key properties such as identifier, amount, currency, and receiving account.

Never use a callback containing only `orderId` to accept a refund that was never created. Never let an old failed callback overwrite a confirmed success state. For conflicting information, query and reconcile instead of applying a "last callback wins" rule.

### 11.4. Compensation failures also need policy

A saga does not automatically guarantee every step is reversible. If an order is cancelled while a refund experiences transient failure, keep the refund obligation and retry or escalate to operations; never reopen the order to hide a payment failure.

If inventory already released the reservation and cancellation then turns out impossible to complete, never assume stock is still available to restore the order. A defined, authorized recovery workflow checking current inventory and fulfillment commitments is needed.

## 12. Pseudocode for the application service

The following describes processing order at the design level, not directly compilable Java code. Transactions, locks, and unique constraints must be implemented according to the project's database and framework.

```java
CancellationReply requestCancellation(
        AuthenticatedActor actor,
        OrderId orderId,
        CancelCommand command,
        String idempotencyKey) {

    validateAllowedFieldsAndLimits(command, idempotencyKey);

    return transactions.execute(() -> {
        Order order = orders.lockByTenantAndId(actor.tenantId(), orderId)
                .orElseThrow(this::notFound);

        // Current permissions are required even when only replaying a prior result.
        authorization.requireCanRequestCancellation(actor, order);

        RequestScope scope = RequestScope.of(
                actor.tenantId(), actor.id(),
                "REQUEST_ORDER_CANCELLATION", idempotencyKey);
        Fingerprint fingerprint = canonicalFingerprint(orderId, command);

        StoredRequest previous = idempotency.find(scope);
        if (previous != null) {
            requireSameFingerprint(previous, fingerprint);
            return previous.originalReplyOrProcessingReply();
        }

        // Claiming must be backed by a unique constraint. If contention fails,
        // roll back and read result in a new transaction per DB protocol.
        idempotency.claim(scope, fingerprint);

        Cancellation existing = cancellations.findAcceptedForWholeOrder(order.id());
        if (existing != null) {
            CancellationReply reply = replyForExisting(existing);
            idempotency.complete(scope, reply);
            return reply;
        }

        requireExpectedVersion(order, command.expectedOrderVersion());
        PolicySnapshot policy = policies.forOrder(order);
        FulfillmentCommitments commitments = fulfillment.loadUnderOrderProtocol(order);
        Instant decisionTime = databaseClock.currentDecisionTime();

        policy.requireEligible(actor, order, commitments, decisionTime);

        Cancellation cancellation = cancellations.createPending(
                order, actor, command.reasonCode(), policy.version());

        orders.transitionToCancelRequested(order);
        audit.recordCancellationAccepted(actor, order, cancellation, decisionTime);
        outbox.appendCancellationRequested(order, cancellation);

        CancellationReply reply = accepted(cancellation.id());
        idempotency.complete(scope, reply);
        return reply;
    });
}
```

Key takeaways from this code:

- `lockByTenantAndId` uses the actor's tenant, then authorization further checks owner and action permission.
- Replays with the same key are resolved before rechecking deadline or expected version. An already-accepted request does not become a new request merely because time passed; current access permission must still be checked.
- A new request with a different key when an accepted cancellation already exists simply receives the existing cancellation. It does not overwrite the old reason or add side effects.
- Handling an existing cancellation this way is an intentional semantic choice of the example. If the API treats a differing payload as a conflict, return a clear error rather than silently overwriting.
- `fulfillment.loadUnderOrderProtocol` requires all writers of fulfillment commitments to share the synchronization mechanism; the method name alone creates no guarantee.
- Never call payment or inventory providers from inside this transaction.
- Audit, outbox, cancellation, and idempotency response commit together or roll back together.

`@Transactional` is only effective when properly applied through framework proxies and real data boundaries. It does not turn HTTP calls into distributed transactions or replace unique constraints.

## 13. API contract and status experience

An accepted-for-processing response might be:

```http
HTTP/1.1 202 Accepted
Location: /orders/ord_1001/cancellations/cancel_3001
Content-Type: application/json

{
  "cancellationId": "cancel_3001",
  "cancellationStatus": "PENDING",
  "refundStatus": "NOT_STARTED"
}
```

Status-reading endpoints must also check tenant and permissions on the order/cancellation. Unpredictable identifiers help reduce enumeration, but do not replace authorization.

Illustrative error codes for an API contract:

| Case | Possible response choice |
|---|---|
| Request has unsupported fields or invalid reason | `400` with stable error code |
| Unauthenticated | `401` |
| Unauthorized or hiding order existence | `403` or `404` per consistent convention |
| State no longer allows cancellation | `409` with code `ORDER_NOT_CANCELABLE` |
| Same key with different payload | `409` with code `IDEMPOTENCY_KEY_REUSED` |
| Order version no longer matches | `409`, or `412` if using corresponding HTTP conditional contract |
| Accepted, awaiting coordination | `202` with tracking identifier |

These are design choices for the example, not an assertion that every system must use identical status codes. What matters is that clients can distinguish permanent errors, conflicts, in-progress states, and final outcomes.

Hiding the cancel button helps users understand policy, yet direct requests must still be controlled by the backend. If the UI displays "cancellable" from stale data, the backend has every right to reject and return a reason matching the current state.

## 14. Testing business logic attack scenarios

### 14.1. Scenario matrix

| Scenario | Test method | Outcome to prove |
|---|---|---|
| Cancel another customer's order | Change `orderId` to another order in same tenant | Order, money, and stock unchanged; unauthorized details not leaked |
| Cross-tenant cancel | Use valid ID from another tenant | Cannot read or write that order |
| Privilege spoofing | Send extra `isAdmin`, `approved`, `customerId` | Does not influence authorization or policy |
| Amount tampering | Add `refundAmount` larger than captured value | Field rejected or ignored per schema; ledger unchanged |
| Cancel after deadline | Change client clock, replay unaccepted request | Decision relies on chosen server time source |
| Replay after deadline | Retry key of request accepted before deadline | Returns old result after permission check; no new action |
| Cancel shipped order | Call API directly even though UI hides button | Does not enter normal cancellation flow |
| Undefined new state | Put order in a state absent from allow-list | Not automatically cancellable |
| Duplicate with same key | Multiple requests with same payload run concurrently | One accepted outcome and one business cancellation |
| Change payload same key | Change order or reason after first request | Conflict; result not reused for different intent |
| Rotate keys repeatedly | Multiple keys for same order | No extra refund or reservation release |
| Lost response after commit | Drop connection then retry | Retrieves stored result |
| Cancel races with ship | Control interleaving between two transactions | Cannot simultaneously commit conflicting outcomes in local protocol |
| Dispatched shipping command | Provider processes slowly while cancel requested | Awaits verification; never confirms cancel while shipping outcome unknown |
| Late capture | Capture confirmation arrives after cancellation | Records capture and creates single refund obligation when needed |
| Refund timeout | Provider succeeded before local response lost | Holds budget, reconciles; never sends new refund with new key |
| Duplicate/out-of-order callbacks | Deliver events repeatedly and out of schedule | No duplicate refund; stale info never overwrites success |
| Duplicate stock release | Deliver same release command multiple times | One reservation released once |
| Two refund paths | Support and cancellation concurrently hold budget | `S + R <= C` always holds |
| Partial cancel bad quantities | Duplicate lines, negatives, exceeding cancellable amount | Never exceeds valid quantities and amounts |
| Stale approval | Order changes after staff approval | Re-evaluates execution conditions; approval does not bypass invariants |
| Permission revocation | Actor loses permission then retries old key | Out-of-permission data not replayed |
| Process crash | Stop worker after provider success, before local commit | Recovers via stable identifier and reconciliation |

### 14.2. Concurrency tests must control execution schedules

Never rely solely on `sleep` hoping a race occurs. Use barriers or latches in test suites to force two threads to the desired decision point.

Example with cancellation and fulfillment sharing the order-locking protocol:

```text
Setup: order PREPARING, no shipping or cancellation intent yet.

Schedule A:
  1. Cancel flow holds lock, creates cancellation and CANCEL_REQUESTED fence.
  2. Ship flow attempts to initiate shipping intent and must wait.
  3. Cancel commits.
  4. Ship flow reads new state and must not dispatch shipping command.

Schedule B:
  1. Ship flow writes shipping commitment per chosen protocol and commits.
  2. Cancel flow reads that commitment.
  3. Cancel is rejected or transitions to await stop/reconciliation per policy.
  4. Must not conclude cancellation succeeded from stale state.
```

For external effects, use a mock provider with breakpoints before receiving the command, after execution, and before returning the response. Restart workers, redeliver outbox events, and reorder callbacks to test recovery.

### 14.3. Invariant-based assertions

Beyond HTTP status codes, verify:

- Number of accepted cancellations for the exact scope.
- Number of refund obligations and total held/used budget.
- Number of actual refund transactions on the mock provider, along with provider key identifiers.
- Reservation states and available stock after multiple deliveries of the same event.
- Traceability of audits and outbox intents across restarts.
- Zero stock or monetary effects when authorization fails.

Do not merely count HTTP calls to the provider. A safe retry may call multiple times with the same identifier while creating only one real transaction; what must be protected is the business effect.

## 15. Auditing, monitoring, and backlog handling

Audits should answer who requested, which policy applied, data at decision time, and which effects remain pending.

Useful fields include:

```text
tenantId, orderId, cancellationId
actorId, actorType, action, reasonCode
policyVersion, orderVersionBefore, orderVersionAfter
decisionTime, decision, failureCode
approvalId, refundOperationId, reservationId
correlationId, eventId
```

Limit note lengths and avoid logging tokens, card details, or secrets. Never default to logging raw request bodies just for auditing.

Monitor operational signals:

- Many cancellation requests targeting orders outside the actor's or tenant's scope.
- Frequent reuse of the same key with differing payloads.
- Long-pending cancellations, `UNKNOWN` refunds, unprocessed outbox items.
- Divergence between local orders and warehouse, carrier, or provider states.
- Anomalies in voucher restorations, points, and refunded amounts.

Staff resolving backlogs need authorized, audited business commands. Editing a `status` column directly bypasses ledgers, reservations, and outbox, making the system look right in one table while corrupting remaining obligations.

## 16. Misconceptions to avoid

| Misconception | Correct understanding |
|---|---|
| Having a JWT means allowed to cancel | JWT identifies the actor; permission depends on order, tenant, and action |
| Checking `status != SHIPPED` is enough | Need an allow-listed transition table and concrete policy conditions |
| `@Transactional` solves every race | All writers must share the same protocol; external HTTP calls do not roll back with the DB |
| Having an idempotency key prevents duplicate refunds | Need deduplication at financial obligations and providers even if clients swap keys |
| Timeout means the provider did nothing | Outcome may be unknown; preserve state and reconcile |
| Order cancelled means money refunded | Cancellation lifecycle and refund lifecycle must be modeled separately |
| Admins can bypass everything | Exceptions need scope; monetary limits and deduplication still hold |
| Incrementing stock means restocked | Must release only the exact reservation or confirm goods returned to stock |

## 17. Practice exercises

### Exercise 1: Writing an enforceable policy

A store allows cancellation within 20 minutes of confirmation if the warehouse has not committed handover. Support agents can request a time exception, but someone else must approve it.

Specify:

1. States allowed to initiate cancellation and the meaning of the handover boundary.
2. Source of `decisionTime`, the rule at exact minute 20, and how policy versions are stored.
3. Object-level permissions for the customer, support agent, and approver.
4. Data the approval must bind to and conditions rechecked at execution time.

Hint: a deadline override approval does not equate to permission to mark an already-shipped parcel as unshipped.

### Exercise 2: Analyzing failure after timeout

The provider refunded `480,000 VND` for `refundOperationId = refund_1`, but the worker crashed before saving the local outcome. A new worker reads the outbox and continues.

Describe:

- Durable data required before the first call.
- Why `refund_2` must not be generated merely because the prior call timed out.
- How budget is held while the outcome is unknown.
- How callbacks or reconciliation conclude the refund and release the corresponding budget hold.

Hint: worker execution attempts can exceed one; refund transactions for the same obligation must be bounded by identifiers and ledger records.

### Exercise 3: Proving a race is prevented

Design two controlled test schedules: cancel wins before ship, and ship commits before cancel. For each schedule, state which transaction holds locks, what data is read after waiting, and which external command is permitted to be dispatched.

Hint: if your answer only describes locks on the cancel endpoint without specifying the shipping worker's behavior, the design has not proven the invariant.

## 18. Implementation checklist

- [ ] Requests contain only allowed intent and data; amounts, order owner, policy, and deadlines come from the backend.
- [ ] Authorization binds actor, tenant, order, and action on every relevant endpoint.
- [ ] State machine permits only explicitly defined transitions.
- [ ] Time source, deadline evaluation point, and policy version have consistent semantics.
- [ ] Cancellation, shipment, and capture all respect corresponding concurrency protocols.
- [ ] Accepted cancellation, idempotency, audit, and outbox commit atomically within their database boundary.
- [ ] Refunds have ledgers, budgets, stable identifiers, and handling for unknown outcomes.
- [ ] Reservations, vouchers, and points have dedicated deduplication mechanisms.
- [ ] UI distinguishes request receipt, confirmed cancellation, and completed refund.
- [ ] Tests cover unauthorized access, concurrent requests, duplicate event deliveries, late callbacks, and mid-step crashes.
- [ ] Reconciliation and backlog resolution workflows exist using authorized, audited commands.

A well-protected order cancellation policy preserves permissions, state, and financial obligations across every supported execution schedule. One successful API call is only part of the picture; what must be proven is that the system cannot be steered into conflicting cancel, ship, refund, or restock outcomes.
