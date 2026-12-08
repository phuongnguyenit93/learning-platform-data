# Fulfillment eligibility

## 1. Fulfillment eligibility is an asset-protection decision

**Fulfillment** is the process of executing obligations committed to the customer: picking and shipping inventory, issuing software licenses, sending redemption codes, or activating an entitlement. **Fulfillment eligibility** answers the question: given the current data and policy, is the system allowed to begin executing this specific obligation?

This is a business logic security decision. An API that has already authenticated the caller can still leak assets if it allows:

- Shipping goods when payment has not been confirmed.
- Dispatching an unapproved order.
- Shipping more than the purchased quantity or re-fulfilling an already fulfilled portion.
- Using another order's reservation to pull inventory.
- Fulfilling a cancelled or blocked order.
- Re-issuing codes, licenses, or entitlements when a request is sent in duplicate.
- Bypassing checks because a downstream system is slow or unresponsive.

In the **Fulfillment Rules** chapter, eligibility is the control gate before assets leave the system. This gate must combine business invariants, state machine, object-level authorization, transactions, and idempotency.

An overarching principle of this lesson:

> An "eligible" result is only useful when the execution action is bound to the exact data that was checked and cannot be executed beyond authority, beyond quantity, or repeatedly.

## 2. Separating three commonly conflated questions

| Question | Example | Primary mechanism |
| --- | --- | --- |
| Who is allowed to request fulfillment? | Can staff at warehouse A release an order belonging to store B? | Authentication and object-level authorization |
| Is the order eligible for fulfillment? | Has it been paid, approved, and had stock reserved according to rules? | Business invariants and policy |
| Has the right to fulfill already been claimed or used? | Is another request currently releasing the same quantity? | Transactions, claims, and deduplication |

Having operational permissions does not mean every order is eligible. Conversely, an eligible order does not allow every user to execute it.

For example:

```text
Staff has FULFILLMENT_RELEASE permission
    but order is unpaid
    => deny due to business condition.

Order is paid and approved
    but staff belongs to a different warehouse
    => deny due to object-level authorization.

Both staff and order are valid
    but the quantity has already been claimed by another request
    => must not create another fulfillment task.
```

The order owner may have permission to view or request cancellation of the order, but that ownership does not automatically allow them to confirm warehouse release or issue licenses.

## 3. Defining scope before writing predicates

### 3.1. Baseline model for this lesson

To keep the conditions clear, first consider a simplified model:

- Physical goods, prepaid, single full capture.
- An approval step is required before fulfillment.
- The entire remaining fulfillable quantity is released in a single shipment.
- Orders, recorded payment data, and reservations in the Java example reside in the same database.
- Commands sent to the warehouse or carrier are emitted asynchronously after commit.
- The `FULFILLMENT_REQUESTED` state means the system has accepted and recorded the fulfillment request, not yet confirmed delivery.

Main flow:

```mermaid
flowchart TD
    A[Request order fulfillment] --> B[Authenticate and check authorization on order]
    B --> C[Load authoritative data]
    C --> D[Evaluate business conditions]
    D -->|Not met| E[Deny with reason code]
    D -->|Cannot verify yet| F[Wait for verification or reconciliation]
    D -->|Met| G[Claim quantity and record request in transaction]
    G --> H[Commit together with audit and outbox]
    H --> I[Worker sends task using stable identifier]
```

If the business supports partial deliveries, multiple captures, postpaid billing, or dropshipping, the model must be extended accordingly. Do not use a generic predicate like `paid && inStock` for all fulfillment models.

### 3.2. Eligibility must be bound to a specific action

Saying "the order is eligible" is too broad. You need to specify:

```text
Eligible to do what?
    releasePhysicalItems
    issueLicense
    activateSubscription
    requestCarrierPickup

For what scope?
    orderId
    lineId and quantity
    warehouseId
    fulfillment method

Based on which version?
    orderVersion
    policyVersion
    related evidence and claims
```

An order may be eligible to be prepared in the warehouse, but not yet eligible to be handed over to a carrier. Printing labels, creating waybills, packing, and shipping must not be treated as a single event if those steps have different conditions.

## 4. Which data is allowed as the basis for decisions?

| Data | Authoritative source | What must not be trusted directly |
| --- | --- | --- |
| Caller, tenant, and warehouse scope | Authentication context together with authorization data | Arbitrary `actorId`, `tenantId`, `warehouseId` in request body |
| Items, prices, and finalized quantities | Server-side order and valid revision | Client-declared prices or quantities to decide release |
| Payment | Transaction record verified against the payment source | Success redirect or a `paid=true` flag |
| Approval | Approval record bound to the approved data | `approvedBy`, `approvalPassed` sent by the client |
| Reserved stock | Reservation in the inventory-owning system | An `inStock` flag in cache or on the UI |
| Already fulfilled portion | Fulfillment claims/requests and line-level ledger | Remaining quantity calculated by the client |
| Address and delivery method | Server-validated and finalized snapshot | Changing address after approval without re-checking |
| Blocking holds | Control state in the corresponding authoritative source | `skipChecks` or `force=true` parameters without policy |

Fields in the request can express **intent**: which order, the quantity to fulfill, the desired warehouse. The server must still validate and map that intent to resources within the proper scope.

Not all data read from the server is reliable enough for a final decision. A read model or cache may lag behind the source of truth. You must distinguish which source is only for display and which source is used to grant execution rights.

## 5. Expressing eligibility with invariants and reason codes

### 5.1. Condition groups

In the baseline model, a request is only accepted when **all** mandatory condition groups evaluate to true:

```text
canRelease =
    actorCanReleaseThisOrder
    AND orderAllowsFulfillment
    AND approvalIsValid
    AND paymentIsSufficient
    AND requestedQuantitiesAreValid
    AND reservationsCanBeConsumed
    AND destinationAndMethodAreValid
    AND noBlockingHold
```

The right to fulfill must also be successfully claimed within the transaction. A predicate returning `true` does not replace the claim step.

| Group | Example condition | Illustrative reason code |
| --- | --- | --- |
| State | Order is `APPROVED`, not cancelled, no active full-order request | `ORDER_NOT_RELEASABLE` |
| Approval | Approval applies to the exact business data revision | `APPROVAL_STALE` |
| Payment | Full capture confirmed, matching currency, no reversal/refund obligations undermining required coverage | `PAYMENT_NOT_ELIGIBLE` |
| Quantity | Positive quantity, not exceeding remaining fulfillable amount | `QUANTITY_EXCEEDS_REMAINING` |
| Inventory | Reservation matches order, line item, warehouse; unexpired and consumable | `RESERVATION_NOT_USABLE` |
| Delivery | Address and method comply with current applicable policy for the command | `DELIVERY_METHOD_NOT_ALLOWED` |
| Blocking flags | No mandatory hold prevents fulfillment | `FULFILLMENT_ON_HOLD` |

Do not use OR logic between independent conditions just to reduce operational errors. "Approved **or** paid" often allows shipping an order that has only satisfied half of the workflow.

### 5.2. Missing data is different from failed conditions

Distinguish three outcomes:

- **ALLOW**: sufficient basis to proceed to the claim step within the designed consistency boundary.
- **DENY**: evidence exists that a condition is not met.
- **DEFER**: mandatory condition cannot yet be verified; requires waiting for data, retrying, or reconciliation.

For example, an unresponsive payment source does not prove the order is paid or unpaid. For a mandatory payment condition, the appropriate outcome may be `DEFER`, while not emitting a warehouse release command.

```java
enum EligibilityOutcome {
    ALLOW, DENY, DEFER
}

record EligibilityDecision(
        EligibilityOutcome outcome,
        List<String> reasonCodes,
        long orderVersion,
        String policyVersion) {
}
```

This is an illustrative data type for internal decisions. User-facing responses should filter reasons by authorization: customers do not necessarily need to see details of anti-fraud rules or internal control configurations.

### 5.3. Do not use a total score to replace mandatory conditions

A system may have a risk score, but a low score must not automatically waive conditions such as "paid", "authorized principal", or "do not over-ship".

Policy can be organized into two layers:

```text
Mandatory invariant layer:
    tenant, authorization, state, quantity, payment, claim

Policy-driven decision layer:
    shipping route, manual review threshold, warehouse selection
```

Layering prevents a sales-incentive or priority-handling configuration from inadvertently opening a bypass around asset controls.

## 6. Payment and order value must share the same context

### 6.1. Do not check only a paid flag

In the prepaid example, a valid payment must be bound to:

- The exact order and server-created payment attempt.
- The exact merchant or receiving account.
- The exact currency.
- The finalized order total on the server.
- A transaction state recognized by policy as sufficient for fulfillment.
- Any recorded refunds, refund obligations, and related blocking flags.

Authorization and capture are different milestones. A business can choose the milestone appropriate to the payment method and risk level, but it must be explicitly stated in policy. In the baseline model of this lesson, only verified captured funds are recognized.

If a refund obligation has been created due to cancellation or reduced fulfillment obligation, you must not continue using the original captured amount as the basis to release additional goods. A record showing "previously paid in full" may no longer reflect current fulfillment capacity.

### 6.2. Order edits can invalidate previously met conditions

For example:

```text
Version 8:
    total amount due = 800,000 VND
    captured = 800,000 VND
    approved

Customer adds an item:
Version 9:
    total amount due = 1,100,000 VND
    captured is still 800,000 VND
```

An eligibility result at version 8 cannot authorize fulfilling version 9. Modifications must either be blocked at that stage or go through an order-edit, additional-payment, and re-approval workflow.

Money should be represented in the smallest currency unit by currency convention or an exact decimal type. Do not use binary floating-point numbers to decide "paid in full". Totals must be calculated server-side from verified components, with appropriate rounding rules and numeric bounds checks.

Postpaid or credit-limit models require a separate authoritative condition. Do not let a client-supplied `paymentMethod=INVOICE` field become a way to bypass payment.

## 7. Quantities must be controlled per order line

### 7.1. Do not infer remaining quantity from aggregate status

An order may have multiple lines, multiple warehouses, and multiple shipments. An order-level `fulfilled=false` flag does not tell you which lines have already been claimed or shipped.

For an order line, define:

- `orderedQty`: valid ordered quantity.
- `cancelledQty`: portion cancelled prior to fulfillment.
- `activeClaimQty`: portion held by an active fulfillment request, not yet recorded as completed.
- `completedQty`: portion completed according to the system-defined business milestone.

The quantities `activeClaimQty` and `completedQty` must not double-count the same unit of goods.

```text
remainingQty =
    orderedQty
    - cancelledQty
    - activeClaimQty
    - completedQty

0 < requestedQty <= remainingQty
```

When a claim completes, the quantity is moved from `activeClaimQty` to `completedQty`; do not add to the completed total while forgetting to decrement the active claim.

For example:

```text
Ordered 5, cancelled 1, active claim 2, completed 1:
    remainingQty = 5 - 1 - 2 - 1 = 1

New request asks to release 2:
    must deny.
```

The claim must be created before the worker calls the warehouse. If you only deduct quantity after receiving a delivery confirmation, the window between dispatching the command and receiving confirmation allows another request to claim the same units.

### 7.2. Conditional quantity update

A claim operation can be guarded as follows:

```sql
UPDATE order_lines
SET active_claim_qty = active_claim_qty + :claim_qty,
    version = version + 1
WHERE id = :line_id
  AND order_id = :order_id
  AND tenant_id = :tenant_id
  AND version = :expected_line_version
  AND :claim_qty > 0
  AND :claim_qty <= (
      ordered_qty
      - cancelled_qty
      - active_claim_qty
      - completed_qty
  );
```

The application accepts the claim only if exactly one row is updated. If a request includes multiple lines and the model requires full-order fulfillment, a failure on any line must roll back all claims for that request.

The SQL above illustrates the quantity limit; it does not check payment, approval, warehouse authorization, or order state on its own. It must be part of the overall transaction protocol.

The line list must be normalized before checking:

- Reject zero, negative, or out-of-range numeric quantities.
- Disallow a `lineId` belonging to a different order.
- Reject or merge duplicate lines using overflow-checked addition.
- Do not let the same line appear twice and be checked each time against the same stale `remainingQty`.
- Check units of measure; do not equate "box" and "piece" without conversion rules.

### 7.3. Returns do not automatically restore fulfillment quota

A customer returning an item does not implicitly grant permission to ship another item from the old order. The fulfilled quantity remains historical fact.

If there is an exchange or replacement shipment, create a replacement obligation with a separate reason, quota, and identifier. If you simply subtract returned items from `completedQty`, abusers can use the return flow to repeatedly reopen shipping rights.

Similarly, release a claim only when it is confirmed that external side effects did not occur or have been safely cancelled. A warehouse timeout is not enough to conclude a claim failed.

## 8. Stock on hand is not enough: there must be a usable reservation

### 8.1. Available stock and reservations are two different facts

`availableStock >= requestedQty` in a single read only indicates stock appeared available at that moment. Another request may take that inventory immediately after the check.

A reservation should represent at minimum:

```text
reservationId
tenantId
orderId / lineId
sku or product variant
warehouseId
reservedQuantity
state
expiresAt
version or concurrency control identifier
```

A valid reservation must:

- Belong to the exact order and line item.
- Match the product, warehouse, and organizational scope.
- Have sufficient quantity in the matching unit of measure.
- Not be expired or already released.
- Not already be assigned to another fulfillment request.
- Be transitionable to allocation/claim per the inventory-owning system's protocol.

Using order A's reservation for order B is still wrong even if both orders buy the same SKU. If reallocation is allowed, there must be a separately controlled business command.

### 8.2. Checking and consuming reservations must happen together

Within a single database, a transaction can lock the reservation and transition it from `HELD` to `ALLOCATED` for `fulfillmentRequestId`. This reserves stock for the task, not yet proof that goods have left the warehouse.

The job that releases expired reservations must follow the same protocol:

```text
Fulfillment release flow:
    if reservation is HELD and not expired:
        transition to ALLOCATED for request

Expiry flow:
    if reservation is HELD and expired:
        transition to RELEASED
```

Only one flow may modify the same reservation under those conditions. Do not let an expiry job return an `ALLOCATED` reservation to available stock just because the initial hold timestamp has passed.

The expiration check timestamp must be clearly defined. Do not use a client-supplied timestamp; also do not hold a check result across a long wait before consuming it. For databases with multiple time functions, choose the appropriate semantics for the decision timestamp.

Once the allocation commits, the hold validity shifts to the fulfillment workflow. Expiration of the original reservation does not automatically cancel an accepted task.

### 8.3. If inventory belongs to another service

Locking the `orders` row does not lock a reservation in the inventory service.

One coordination approach is to ask the inventory service to **confirm or bind the reservation to the same stable task identifier**. The contract must specify:

- Who owns the right to allocate and release stock.
- What a repeated call with the same task ID returns.
- Whether a reservation can still expire after confirmation.
- If a subsequent step fails, what reconciliation and compensation are used.
- When task success is unknown, who is responsible for querying the outcome.

Do not treat an `available=true` response from a network call as a guaranteed reservation. A local transaction also cannot roll back an allocation already committed in another service.

## 9. Preview results are not an execution license

### 9.1. The gap between check and use

The UI may call:

```http
GET /orders/{orderId}/fulfillment-eligibility
```

and receive:

```json
{
  "outcome": "ALLOW",
  "orderVersion": 18,
  "policyVersion": "fulfillment-policy-7"
}
```

Immediately after the response, the order could be cancelled, placed on hold, have its address changed, or have another request claim the quantity. Therefore, the response above is an **eligibility check for display**, not an indefinite shipping right.

The execution command must still read and re-verify within the synchronous boundary:

```http
POST /orders/{orderId}/fulfillment-requests
Idempotency-Key: d536a2c1-...

{
  "expectedOrderVersion": 18
}
```

In a full-order fulfillment model, the server builds the plan from valid line items. If the API supports selecting quantities or warehouses, those selections must be re-validated against authorization and remaining fulfillable quantity.

### 9.2. Versions must cover decision-affecting data

Incrementing `order.version` only on status name changes is not enough. Changes that can invalidate eligibility must be guarded by versioning or corresponding locking mechanisms:

- Modifying order value, items, or quantities.
- Partially cancelling an obligation.
- Changing address or delivery method.
- Adding a hold.
- Changing approval validity.
- Creating a new claim or recording a relevant payment change.

If using the root order version as the coordination point, all related write paths must participate in that protocol. If using separate versions for payment, reservation, and approval, the claim step must protect those versions or use the owning source's protocol.

A signed token containing `eligible=true` only proves the token was created by the issuer and has not been tampered with. It does not prove underlying data has not changed, has not been revoked, or that the right in the token has not been used. If designing a single-use permit, you must bind scope, expiration, version, and consume the permit atomically.

## 10. Illustrating transaction boundaries in Java

The following snippet is an illustrative business skeleton, not a standalone runnable application. It uses a single-database, full-order release model and assumes repositories enforce proper locking/update contracts.

```java
@Transactional
public ReleaseResult requestFulfillment(
        Actor actor,
        ReleaseCommand command) {

    Order order = orders.findForUpdate(
                    actor.tenantId(), command.orderId())
            .orElseThrow(OrderNotFoundException::new);

    access.requireCanRelease(actor, order);

    if (order.version() != command.expectedOrderVersion()) {
        throw new OrderConflictException("ORDER_VERSION_CONFLICT");
    }

    // Lock in a consistent order across all related write paths.
    List<OrderLine> lines = orderLines.lockByOrder(order.id());
    PaymentSnapshot payment = payments.lockForOrder(order.id());
    List<Reservation> heldStock =
            reservations.lockForOrder(order.id());

    FulfillmentPolicy policy = policies.resolveForRelease(order);
    Instant now = trustedClock.instant();

    EligibilityContext context = new EligibilityContext(
            actor, order, lines, payment, heldStock, policy, now);

    EligibilityDecision decision = eligibility.evaluate(context);
    if (decision.outcome() != EligibilityOutcome.ALLOW) {
        throw new FulfillmentNotEligibleException(decision);
    }

    // Plan constructed server-side from verified data.
    ReleasePlan plan = planner.fullRemainingOrder(context);
    UUID requestId = requestIds.newId();

    fulfillmentRequests.insertPending(
            requestId, order.id(), plan, policy.version());

    // Each claim must check affected row count;
    // any failure rolls back the entire transaction.
    orderLines.claimAllOrThrow(requestId, plan);
    reservations.allocateAllOrThrow(requestId, plan, now);

    orders.markFulfillmentRequestedOrThrow(
            order.id(), order.version());

    audit.appendReleaseAccepted(
            requestId, order.id(), actor.id(),
            order.version() + 1, policy.version(), now);

    outbox.appendFulfillmentRequested(
            requestId, order.id(), plan, now);

    return new ReleaseResult(
            requestId, order.id(), "RELEASE_PENDING",
            order.version() + 1);
}
```

Mandatory requirements of this implementation:

1. `markFulfillmentRequestedOrThrow` only transitions from an allowed state, checks version, and increments version.
2. `claimAllOrThrow` enforces quantity limits using protected data, rather than blindly trusting a pre-built plan.
3. `allocateAllOrThrow` verifies the exact reservation, quantity, state, expiration, and task identifier.
4. All changes to the order, claims, reservations, request, audit, and outbox commit together or roll back together.
5. Exceptions for rule violations are configured to trigger rollback.
6. Cancellation, order-edit, payment, hold, and reservation flows must coordinate with the corresponding synchronization protocol.
7. Changes to the active policy have clear versioning rules; a new blocking flag must not be ignored just because a preview used an older policy.
8. The API idempotency layer is implemented at the appropriate result-recording boundary; the snippet does not yet show that layer.
9. No remote warehouse release or carrier calls are made inside this transaction.

Row locks do not replace constraints for rows that do not yet exist. For example, if a flow can insert a new hold without locking the order or participating in the shared protocol, locking existing hold rows in the fulfillment transaction may not prevent that insert.

In a multi-service environment, do not copy this snippet and call repositories over HTTP inside the transaction. Remote data must be replaced with authoritative claim/reservation protocols, stable identifiers, and proper reconciliation processes.

## 11. Contention between fulfillment, cancellation, and expiration

Suppose the order is `APPROVED`, has no claims, and the reservation is still `HELD`.

| Winner | Valid outcome |
| --- | --- |
| Fulfillment claim wins | Order transitions to fulfillment-requested; reservation becomes allocation; standard cancellation must be blocked |
| Cancellation wins | Cancelled portion cannot be claimed; no fulfillment outbox for that portion |
| Expiry wins | Reservation is no longer usable; fulfillment must be denied or wait for re-reservation |
| Add hold wins | Fulfillment command must see the hold or detect the version change before committing |

"Winning" here refers to a decision committed under the shared protocol. If a transaction wins a lock and later rolls back, another transaction may proceed per database rules.

The key point is to record **accepted fulfillment intent** before sending external commands. If you leave the order cancellable until the warehouse reports delivery complete, the customer could cancel while goods are already shipped.

Once a fulfillment request is accepted, cancelling requires a workflow that confirms stopping the task at the warehouse/carrier. Do not release claims simply by flipping the order status back.

## 12. Idempotency must protect both the API and the executor

### 12.1. Retrying the same request

A client may resend a request due to a timeout. The same idempotency key and payload must resolve to the same accepted business outcome.

Key scope can be defined as:

```text
tenant + caller/client scope + operation + idempotency key
```

The payload fingerprint must include the exact target and intent:

```text
orderId
expectedOrderVersion
normalized line/quantity list if partial fulfillment is supported
requested warehouse or fulfillment method if applicable
```

Required rules:

- A unique constraint prevents two concurrent requests from claiming the same key.
- Same key with a different order or payload must be rejected.
- Access authorization is checked before returning the stored result.
- `fulfillmentRequestId`, the successful API result, and local state changes are recorded consistently.
- A retried request after commit must return the already-created request; do not generate a new business request.
- If a new key is used, quantity limits and the state machine still prevent duplicate fulfillment.

In the Java example, `requestIds.newId()` is only called for a new command determined by the idempotency layer. It is not an identifier regenerated arbitrarily on each client retry.

When idempotency records expire, the state machine, claims, and ledger must still prevent over-fulfillment. Key retention duration must not become the expiration of the entire duplicate-shipping defense.

### 12.2. Outbox alone does not make external side effects exactly-once

A worker might successfully send a command to the warehouse and crash before marking the outbox entry as sent. On the next run, it will resend.

Therefore:

```text
API retry:
    uses the client's idempotency key.

Outbox retry:
    uses the same committed fulfillmentRequestId/commandId.

Warehouse or entitlement provider:
    receiving the same identifier returns the previous result
    or handles it with an equivalent deduplication mechanism.
```

Do not generate a new idempotency key for each worker send attempt. If the external party does not support deduplication, lookup by reference code, reconciliation, and a workflow for resolving uncertain tasks are required.

Do not promise "never double-ships" based solely on a `SENT` status in the outbox. That property also depends on the protocol of the party actually shipping goods or issuing entitlements.

### 12.3. Timeout is an unknown outcome state

When no response is received from the warehouse:

- Do not assume the task did not run.
- Do not return the claim to available quantity for another request to take.
- Do not create a new task with a different identifier just to retry.
- Keep the link to the original task and query/reconcile.

Only if the warehouse definitively confirms it did not execute and has cancelled the task may the system release the claim along an allowed state transition. If goods were already shipped, follow the corresponding recall, return, or exception-handling workflow.

## 13. Rules for changes after eligibility has been reached

### 13.1. Approval must be bound to the approved data

Do not store only `approved=true`. You may need to store:

```text
approvalId
approvedBusinessRevision
approvedBy
approvedAt
policyVersion
approval scope
```

Distinguish technical versions from business content revisions. Writing a log entry does not necessarily invalidate approval; changing items or order value can. Invalidation conditions must be explicitly defined, not left to ad-hoc intuition per endpoint.

If data within the approval scope changes, edits must be blocked or approval must be invalidated and re-approval required. Do not simply bump `order.version` and still treat the old approval as valid.

### 13.2. Policy versions support decision reproducibility

You should know which rule set a decision used, but do not assume an old policy always retains the right to proceed.

Distinguish:

- Terms locked with the order and permitted to be grandfathered by policy.
- Mandatory conditions that must be checked at execution time.
- New blocking controls that must take effect for tasks not yet accepted.
- Already-accepted tasks that must be stopped via a separate recall workflow.

For example, a change prohibiting shipments from a locked-down warehouse must be enforced by the authoritative control source. An eligibility token issued the previous day is not enough to bypass that change.

### 13.3. Post-commit holds require a task-stop workflow

There is a practical boundary between:

```text
Before fulfillment is accepted:
    hold participates in eligibility decision and blocks claims.

After fulfillment is accepted:
    requires a task pause/cancel command and confirmation from the executor.
```

Once the outbox entry is created, updating a `hold=true` flag does not automatically recall a command already being processed by the warehouse. The system must manage the fulfillment request lifecycle, coordinate command dispatch, and receive stop confirmation.

If the business requires an extra check right before handover, place a control gate at that step with the appropriate protocol. A fresh flag read right before a network call still leaves a concurrency gap; a guaranteed stop must rely on cooperation from the party with execution authority.

## 14. Extending to partial shipments and digital entitlements

### 14.1. Partial fulfillment

When partial shipments are allowed, eligibility shifts from order-level to a **plan of line items and quantities**.

Additional requirements:

- Quota tracking per line, not just an aggregate status.
- Payment allocation or coverage rules for the portion being shipped.
- Reservations per warehouse and per quantity slice.
- Cancellation rules for the unfulfilled portion.
- Tracking multiple tasks with distinct identifiers.
- Status aggregation from the fulfillment ledger.

Whether total captured payment covers a slice must be calculated server-side per allocation policy. Do not let the client attach the entire captured amount to each individual shipment so that the same money "covers" multiple shipments beyond the allowed scope.

If an API allows "accepting eligible lines", the response must explicitly state which lines were claimed and which were rejected. Do not silently fall back from an "all-or-nothing" contract to partial fulfillment when one line is out of stock.

### 14.2. Licenses and redemption codes

For digital goods, the asset to protect may be an entitlement or redemption code:

```text
Paid
+ valid product and recipient
+ remaining grantable quota
+ not revoked or blocked
+ atomic claim/grant
```

A unique constraint such as `(order_line_id, entitlement_slot)` can help prevent granting two assets for the same entitlement slot, depending on the model.

Distinguish **issuing the asset** from **sending the notification**. Resending an email containing the same license is not issuing a new license. Notification retries should reference the already-issued asset rather than generating a new code on every send.

If codes are issued by another service, use a stable issuance identifier and reconcile on timeout, similar to warehouse release requests.

### 14.3. Replacement or reshipment

Replacement fulfillment requires separate permissions and obligations:

```text
replacementRequestId
originalFulfillmentId
reason
approvedQuantity
approvedBy
claim/completion history
```

Do not reopen the full quantity of the original order just because a staff member marks "customer reported missing item". The replacement workflow must clearly scope limits and record what was re-issued.

## 15. Audit and operations must have visibility into decisions

### 15.1. Data explaining why fulfillment was allowed

A fulfillment acceptance record should include:

```text
fulfillmentRequestId, commandId
tenantId, orderId
actorId, actorType
orderVersion / businessRevision
claimed lineId and quantity
warehouse or fulfillment method
reservation/allocation references
payment evidence references
approval reference
policyVersion
acceptedAt
correlationId
```

Use references to evidence rather than copying tokens, sensitive payment details, or full payloads into logs.

Success audits must be written in the same transaction as fulfillment acceptance. Logs for rejected attempts must use an appropriate mechanism so they are not lost due to business transaction rollback.

Task identifiers in audit, outbox, and the warehouse system must be linkable to one another. When a duplicate shipment is reported, you need to trace from an order to each claim and external side effect.

### 15.2. Signals to monitor

- Repeated attempts to fulfill unpaid or unapproved orders.
- Same caller probing multiple out-of-scope orders.
- Claims rejected for exceeding remaining quantity.
- Rising `DEFER` rates due to unavailable source data.
- Reservations expiring while tasks have unknown outcomes.
- Requests stuck in `RELEASE_PENDING` beyond expected duration.
- Multiple resends of the same task returning different result identifiers from the external system.
- Mismatches between audit, claims, and aggregate status.

During incident response, do not use "force eligible" to bypass all conditions. If a business-approved exception exists, it must be a command with explicit scope, conditions, authorization, reason, and audit. Core invariants like correct tenant and no over-fulfillment must still be protected.

## 16. Abuse-case testing matrix

Tests must read post-commit data and observe side effects. An API returning an error while still leaving an unrolled-back claim or release command is still a critical bug.

| Scenario | Test method | Required outcome |
| --- | --- | --- |
| Payment bypass | Call fulfillment without a valid transaction | No claim, no allocation, no fulfillment outbox |
| Spoofed paid state | Send `paid=true` or call payment success page directly | Not recognized as paid |
| Wrong amount/currency | Transaction does not match finalized order | Disallowed under prepaid policy |
| Existing refund obligation | Use captured funds already earmarked for refund to request shipment | Do not count that amount as unencumbered coverage |
| Approval bypass | Order has captured payment but no approval | Denied |
| Stale approval | Edit content within approval scope then fulfill | Blocked or requires re-approval |
| Wrong tenant | Tenant A user sends tenant B's orderId | No access or modification of assets |
| Wrong warehouse | Staff not authorized for the selected warehouse | Denied by object-level authorization |
| Cancelled order | Replay request from before cancellation | No new fulfillment task generated |
| Scoped reservation spoof | Use reservation from another order, SKU, or warehouse | No allocation |
| Expired reservation | Execute after inventory hold deadline | Old reservation cannot be used |
| Stale preview | Preview ALLOW, add hold, then send release command | Final command blocked or detects version change |
| Invalid quantity | Send 0, negative, huge number, or wrong unit | Rejected before writing side effects |
| Duplicate lines | Send same lineId multiple times to exceed quota | Normalized/rejected; total claim does not exceed remaining |
| Concurrent claims | Two requests with different keys both take remaining quantity | Total claimed never exceeds obligation |
| One line fails | Full-order multi-line request where one line lacks reservation | Roll back all claims in the request |
| Retry same key | Resend after timeout with identical payload | Same requestId; no extra claim |
| Key payload swap | Same key but different order, warehouse, or quantity | Rejected due to different fingerprint |
| Key swap for extra goods | Send new command when goods are already claimed | Do not re-grant already-held portion |
| Worker resend | Send succeeds then crashes before marking outbox | Retry same task; no new business request created |
| Warehouse timeout | Unknown whether warehouse executed | Do not auto-release claim; await reconciliation |
| Cancel/expiry contention | Race cancel, expiry, and release on same resource | Only consistent outcome per protocol |
| Return then re-request | Record return and call release on old order | Original shipping quota not automatically restored |
| Resend code email | Retry notification after license was issued | References existing license, does not issue new asset |

### 16.1. Testing transactions and failure points

Actively inject failures after each critical write step:

```text
after creating fulfillment request
after claiming the first line
after allocating reservation
before writing outbox
before commit
after commit but before client response
```

Expectations:

- Pre-commit failure leaves no partial accepted task behind.
- Post-commit failure does not cause retries to create a second task.
- No external command is emitted from a rolled-back transaction.
- Success audit corresponds to state that actually committed.

These are scenarios to test in the actual implementation; this lesson does not assume that merely seeing a `@Transactional` annotation proves them.

### 16.2. Coordinated concurrency testing

Use two real transactions with synchronization primitives to force races:

```text
release vs release
release vs cancel
release vs reservation expiry
release vs add hold
release vs edits invalidating approval
```

Re-read data after both finish. For each line, check the invariant:

```text
cancelledQty >= 0
activeClaimQty >= 0
completedQty >= 0

cancelledQty + activeClaimQty + completedQty <= orderedQty
```

Also verify that requests, allocations, audit, and outbox match the accepted winner.

Run these tests against the target database engine or an environment with equivalent concurrency semantics. Mock repositories do not prove the effectiveness of locks, unique constraints, or conditional updates.

### 16.3. Action-sequence testing

Sequences to observe:

```text
preview ALLOW -> add hold -> release
release -> timeout -> retry same key
release -> warehouse timeout -> retry same requestId -> reconcile
partial claim -> cancel remaining -> request exceeding quota
approve -> edit order -> release
issue license -> email fails -> resend email
```

The goal is to prove that a condition that was once true does not become a permanent entitlement, and a single effect is not multiplied simply because messaging systems redeliver.

## 17. Design self-review questions

1. Which action is eligibility authorizing, and for which line items and quantities?
2. Which data is display-only, and which data is truly authoritative for granting execution rights?
3. Where are tenant, store, and warehouse permissions verified on the exact target objects?
4. Which conditions are mandatory, and which can defer verification?
5. Is there any gap between check and claim where cancellation, hold, or expiry can slip in?
6. Do claims, reservations, requests, audit, and outbox share the same commit outcome?
7. Can a new request with a different key re-claim an already-claimed obligation?
8. When the warehouse has executed but the response is lost, which identifier locates the outcome?
9. Do post-approval changes invalidate prior evidence?
10. Are returns, replacements, and notification resends kept separate from initial fulfillment rights?

A sound design pinpoints where execution rights are accepted, which resources are locked at that point, and how side effects are tracked to completion. The eligibility gate protects assets when its decision is bound to authoritative data, atomic claims, and a traceable fulfillment lifecycle.
