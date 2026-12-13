# Fulfillment cancellation

Fulfillment cancellation is the process of stopping part or all of a preparation and delivery commitment. This is not merely an operation that updates a `status` column: goods may already have been picked from shelves, packed, placed into a shipping run, or handed over to a carrier; funds may only have an authorization hold or may already have been captured.

In the **Fulfillment Rules** chapter, cancellation needs to protect several business rules simultaneously: do not both cancel and dispatch the same portion of goods, do not release inventory holds twice, do not refund more than the allowed portion, and do not let users act on orders beyond their authorization. This topic connects business invariants, state machines, object-level authorization, transactions, idempotency, and logic-attack testing.

After this lesson, you will be able to:

- Determine when a cancellation request is still valid and who is authorized to submit or approve it.
- Distinguish between accepting a request, confirming a delivery stop, recovering stock, and processing funds.
- Design safe state transitions when cancellation races against picking or dispatch.
- Handle partial cancellations, retries, and duplicate events without creating duplicate business effects.
- Build auditing and testing for failure scenarios across multiple services.

## 1. What is being cancelled and how far does it go?

### 1.1. Distinguishing business objects

An order may generate multiple fulfillments, with each fulfillment containing a portion of the quantity of one or more order lines. A fulfillment may also involve multiple packages or multiple handovers depending on the model.

| Object | Role | Example |
| --- | --- | --- |
| Order | Order-level purchase commitment | Order O-100 purchases 10 items |
| Order line | Ordered item and quantity | Line L1 consists of 10 units of SKU-A |
| Allocation/reservation | Inventory portion reserved for the commitment | Warehouse W1 holds 6, warehouse W2 holds 4 |
| Fulfillment | Execution plan for delivering a portion of goods | F1 delivers 4, F2 delivers 6 |
| Shipment/package | Package or shipping leg | Package P1 has been handed over |
| Cancellation request | Intent to cancel a specific scope | Cancel 3 units belonging to F2 |
| Refund obligation | Validly incurred refund obligation | Refund the amount for the 3 confirmed-cancelled units |

Do not infer that cancelling F2 means cancelling the entire order O-100 or being allowed to refund the entire order amount. Conversely, an "order cancellation" API must decompose the intent into the fulfillment parts that remain eligible and clearly report the portion that cannot be cancelled.

### 1.2. Cancellation, delivery interception, and return are different workflows

- **Fulfillment cancellation:** stops the delivery commitment for the portion of goods that can still be safely stopped.
- **Shipment interception or recall:** attempts to stop the portion of goods that has passed the dispatch gate; requires confirmation from the party currently controlling the goods.
- **Return:** handles goods that have already been delivered or have entered a delivery workflow that can no longer be cancelled under standard policy.

A request named `cancel` must not automatically turn already-delivered goods into sellable inventory. If the cancellation threshold has passed, the system must reject according to policy or open the appropriate exception workflow with its own state and evidence.

### 1.3. Accepting a request does not mean cancellation succeeded

For example, HTTP `202 Accepted` may only indicate that the request has been persisted for processing. That result does not prove that the warehouse has stopped packing, the carrier has stopped accepting the package, or the funds have been refunded.

A useful response should contain:

```json
{
  "cancellationId": "C-203",
  "decision": "PENDING",
  "requestedQuantity": 3,
  "confirmedQuantity": 0,
  "statusUrl": "/cancellations/C-203"
}
```

Clients must interpret the result according to the API contract and not treat every `2xx` status code as a completed cancellation. The status lookup API must also enforce authorization checks on the cancellation and the associated order.

## 2. State model and non-bypassable boundaries

### 2.1. Fulfillment state and cancellation state should be separated

An illustrative fulfillment flow:

```text
READY -> PICKING -> PACKED -> DISPATCH_COMMITTED -> SHIPPED -> DELIVERED
```

An illustrative cancellation decision flow:

```text
PENDING -> STOPPING -> CONFIRMED
   |          |
   +----------+----> REJECTED
   |
   +---------------> NEEDS_REVIEW
```

Meaning of the states:

| Cancellation state | Meaning |
| --- | --- |
| `PENDING` | Request has been stored; there is not yet sufficient evidence to assert that the goods will not be dispatched |
| `STOPPING` | The authoritative party has blocked new dispatch progression for the portion of goods and is completing the stop |
| `CONFIRMED` | Confirmed that the portion of goods will no longer continue to be delivered under that fulfillment |
| `REJECTED` | Cancellation of the requested scope is not accepted; has a clear business reason |
| `NEEDS_REVIEW` | Insufficient information or conflict requiring controlled handling |

This is a suggested model, not a mandatory list of states for every system. State transitions must be defined per fulfillment type, and clients must not be allowed to arbitrarily submit a target state.

For warehouse workflows requiring physical confirmation, `STOPPING` only transitions to `CONFIRMED` after stop evidence has been obtained according to procedure. If a dispatch task is found to have been committed before the stop gate took effect, it must be resolved according to the authoritative outcome; do not confirm cancellation merely because a stop command was sent.

### 2.2. Defining the dispatch commit gate

In this lesson, `DISPATCH_COMMITTED` is the point at which the authoritative system commits the dispatch authority for a portion of goods. Beyond this point, the illustrative policy does not allow standard cancellation; further interception must go through an exception workflow.

This gate must be defined by a verifiable event tied to warehouse operations and handover authority. Generating a shipping label or printing a pick slip does not automatically mean the goods have left the warehouse.

Conversely, if in reality a package has already been handed over yet the system still allows cancellation because a webhook has not arrived, the protection boundary has been misplaced or insufficiently enforced.

### 2.3. A confirmed cancellation may still have follow-up work

The following should be tracked separately:

```text
cancellation_decision = CONFIRMED
inventory_recovery   = PENDING
refund_status        = PROCESSING
```

The state above can be valid: the warehouse has guaranteed it will not continue delivery, while the goods are being moved back to an appropriate location and the payment service is processing the refund.

Do not report "refund succeeded" when only a refund task has been created. Likewise, do not revert an order back to delivery simply because a refund task failed; cancelling the delivery commitment and fulfilling the monetary obligation are two separate decisions.

## 3. Invariants to protect

### 3.1. Quantity conservation for each order line

For a line with confirmed quantity `N`, the illustrative model partitions that quantity into four buckets:

```text
N = Q_open + Q_cancel_pending + Q_cancelled + Q_dispatch_committed

Q_open >= 0
Q_cancel_pending >= 0
Q_cancelled >= 0
Q_dispatch_committed >= 0
```

Where:

- `Q_open`: not yet dispatch-committed and not claimed by an active cancellation request.
- `Q_cancel_pending`: portion currently undergoing cancellation processing, without a final conclusion.
- `Q_cancelled`: portion whose delivery commitment cancellation has been confirmed.
- `Q_dispatch_committed`: portion that has passed the dispatch commit gate, including goods that may already have been delivered.

Not all `Q_open` quantity is eligible for cancellation: item type, cutoff time, authorization, and workflow state must also be evaluated. Returns and reorders are separate business workflows and must not automatically decrease `Q_dispatch_committed` to reopen old cancellation rights.

Each unit or allocation part must belong to exactly one bucket in the authoritative model. In a distributed system, the replica in the order service may lag behind the warehouse; confirmed state must be distinguished from speculation based on a projection.

### 3.2. A portion of goods must not be both cancelled and dispatch-committed

The key rule is mutual exclusion on the **same allocation part**, not merely on the order's total quantity:

```text
cancel(part) and commitDispatch(part)
cannot both be accepted as valid final outcomes
```

A fulfillment may be split to cancel 3 and dispatch 3. However, it is impossible to cancel those exact 3 units and still let the old dispatch task deliver them.

The allocation part or split fulfillment part must be uniquely identified after splitting. Storing only a `cancelledQuantity` counter on the order without knowing which portion of goods is affected makes arbitration and reconciliation much harder.

### 3.3. Each effect must be executed only once

A confirmed cancellation may produce multiple effects:

```text
STOP_FULFILLMENT
RELEASE_RESERVATION
RECOVER_PICKED_STOCK
VOID_AUTHORIZATION or CREATE_REFUND_OBLIGATION
NOTIFY_CUSTOMER
```

Each effect requires a durable identifier, for example:

```text
(tenant_id, cancellation_id, allocation_part_id, effect_type)
```

Retries or duplicate events must not release the reservation, return stock to sellable inventory, or create a refund obligation a second time.

Do not place a unique constraint across the entire `order_id`, because an order can have multiple valid partial cancellation requests. Also do not conclude that two requests with the same quantity are the same request: you must know whether they target the same intent and the same portion of goods or different remaining portions.

### 3.4. No privilege escalation and no computing money from untrusted data

Each cancellation decision must be bound to the tenant, owner or authorized role, fulfillment object, and valid business reason.

The refund amount must be computed by the server from the original pricing and payment documents, the confirmed-cancelled quantity, and the applicable policy. The client must not decide the amount by sending `refundAmount` or arbitrarily specifying a destination payout account outside allowed workflows.

## 4. Cancellation eligibility policy and object-level authorization

### 4.1. Eligibility must be an explicit business decision

| Dimension | Example check |
| --- | --- |
| Identity | Authenticated user or valid guest-order access mechanism |
| Scope | Correct tenant, order, order line, fulfillment, and allocation part |
| Role | Order owner may cancel within allowed scope; support staff hold corresponding permissions |
| Progress | Has not passed the policy's dispatch commit gate |
| Quantity | Positive, does not exceed the remaining quantity eligible for cancellation request |
| Item type | Custom-made goods or in-progress services may require separate rules |
| Approval | Exceptions or threshold overrides require the proper approval level |
| Approved contents | Warehouse, goods portion, quantity, and basis have not changed after approval |

Rules regarding deadlines or item types must be decided on the server. Do not rely on the cancel button being visible in the UI or an `isCancellable` field sent back by the client.

If decisions need to be explained over time, store the policy version used. Do not let the same cancellation change its basis depending on newly updated configuration without explicit handling rules.

### 4.2. Every entry point must uphold the same invariants

It is not only the customer-facing API that needs checks. Support portals, admin jobs, event consumers, batch processors, and warehouse integrations can all become bypass paths.

A support agent who has permission to view orders does not necessarily have permission to cancel after dispatch commit. A service authorized to process messages does not necessarily have permission to switch tenants or confirm cancellations across all warehouses.

If exception privileges exist, scope, reason, and approval must be restricted by policy. Do not use a `force=true` flag to bypass all checks on inventory, money, and deduplication markers.

### 4.3. Replays must also undergo authorization checks

When receiving the same idempotency key again, the system may return the previous result, but it must still authenticate the caller and verify they are allowed to read that result. A guessable key must not become a way to retrieve someone else's order information.

Error details must also respect access boundaries. There is no need to disclose whether an order exists or its delivery progress to someone who has no rights on the order.

## 5. Safe cancellation request intake flow

### 5.1. Input data should express intent

An illustrative command:

```json
{
  "orderId": "O-100",
  "fulfillmentId": "F-2",
  "lines": [
    { "orderLineId": "L-1", "quantity": 3 }
  ],
  "reasonCode": "CUSTOMER_CHANGED_MIND"
}
```

The idempotency key may be passed via a header according to the API contract. IDs still need to be looked up and checked for relationships: F-2 must belong to O-100, L-1 must fall within the appropriate fulfillment scope, and all objects must belong to the authorized tenant.

The actor identity, execution tenant, dispatched quantity, reserved quantity, and refund amount are retrieved from authoritative server sources. Duplicate lines in a request must be normalized or rejected; do not allow two lines with the same `orderLineId` to bypass limit checks if each line is evaluated independently.

### 5.2. The intake transaction should not produce final effects prematurely

The following is **pseudocode** for the case where asynchronous warehouse confirmation is required:

```text
requestCancellation(context, command, idempotencyKey):
    principal = authenticate(context)
    validatePositiveQuantitiesAndBounds(command)
    authorizeOrderAndFulfillment(principal, command)
    normalized = normalizeAndResolveLineReferences(command)
    fingerprint = businessFingerprint(normalized, principal.scope)

    response = transaction:
        request = claimIdempotency(
            principal.scope,
            idempotencyKey,
            fingerprint
        )

        if request.alreadyExists:
            require request.fingerprint == fingerprint
            require principal may read request.cancellation
            return request.savedAcceptanceResponse

        lock order lines and allocation parts in stable order
        recheck ownership, policy and current local states
        require requested quantities fit eligible unclaimed quantities

        cancellation = createCancellation(PENDING)
        claim quantities for this cancellation
        increment relevant aggregate versions

        appendCancellationAudit(cancellation, principal)
        appendOutbox(
            type = TRY_STOP_FULFILLMENT,
            cancellationId = cancellation.id,
            exactAllocationParts = selectedParts,
            expectedVersions = selectedParts.versions
        )

        response = buildPendingResponse(cancellation)
        saveAcceptanceResponse(request, response)

    return response after successful commit
```

This transaction neither releases inventory nor refunds money yet. It durably records the intent, the claim on the requested quantity, and the message to be sent.

If the warehouse is an independent system, a claim in the order service does not guarantee winning the race against dispatch commit at the warehouse. The state remains `PENDING` until the authoritative source arbitrates and responds.

When the entire decision and warehouse data reside in the same database, cancellation can be confirmed directly within the transaction if all conditions are satisfied. Not every model must go through a message broker; what matters is that the consistency boundary encompasses the mutual-exclusion decision.

### 5.3. Idempotency has two layers of responsibility

**Request layer:** unique within an appropriate scope, such as `(tenant_id, caller_id, idempotency_key)`; the fingerprint binds the key to the exact normalized payload.

**Business layer:** the cancellation and each effect have their own identifiers, while quantities on allocations are controlled through state and transactions.

The same key with a different payload must report a conflict. The same cancellation resubmitted with a different key must not regenerate effects that have already completed. A new intent to cancel a different portion must still check remaining quantities and permissions.

The intake response can preserve the same cancellation ID on replay; the status endpoint provides the latest progress. Do not create a new cancellation merely because the first response was lost.

## 6. The race between cancel and dispatch: choosing the right arbitration point

### 6.1. Locks must protect the same piece of data

If the same database manages the dispatch gate and cancellation rights:

```text
Cancellation transaction          Dispatch transaction
-------------------------------   -------------------------------
Lock allocation part              Lock same allocation part
Verify not dispatch-committed     Verify not blocked/cancelled
Transition to STOPPING            Transition to DISPATCH_COMMITTED
Increment version                 Increment version
Commit                            Commit
```

One side must wait or receive a conflict. The later side reads the new state and decides according to the state machine; it must not continue using data read prior to locking.

Optimistic locking or conditional updates may be used instead of explicit locks. In that case, the affected row count must be checked and conflicts handled by re-reading the decision; do not treat an update affecting 0 rows as a success.

### 6.2. Locking in the order service cannot lock an independent warehouse

A dangerous scenario:

```text
T1: Order service reads fulfillment = PACKED.
T2: Warehouse commits dispatch and begins package handover.
T3: Order service changes state to CANCELLED.
T4: Inventory service releases hold; payment service creates refund.
T5: Customer receives both the delivered goods and the refund.
```

The solution requires a party with authority to decide the dispatch gate for that exact portion of goods. If the WMS manages this gate, the cancellation command must be arbitrated by the WMS against the dispatch command, rather than merely updating a replicated state in the order service.

When the WMS confirms a stop, it must ensure new dispatch tasks will no longer be accepted and already-issued tasks are handled per procedure. Simply sending a "stop" message and immediately confirming cancellation in another service does not provide that guarantee.

### 6.3. Versions and fencing tokens must be checked at the point of execution

A design can use a revision or fencing token to prevent stale tasks from continuing:

```text
Allocation part A:
    version = 8
    state = PACKED

WMS accepts stop:
    state = STOPPING
    version = 9

Stale dispatch task carrying token/version 8:
    rejected at the execution gate
```

Incrementing the version only in the coordinator's database is insufficient if scanners, warehouse workers, or handover systems still accept the old token.

If an old dispatch command was already accepted by the authoritative gate before the stop, one cannot infer it did not happen simply because no response has arrived yet. If devices operate offline, the system must have a sufficiently strong stop-and-confirmation procedure; when the outcome is unknown, keep a pending state or handle as an exception instead of concluding cancellation succeeded.

Timed leases or locks also do not automatically revoke work already accepted externally. The execution side must be designed to genuinely verify that dispatch authority is still valid.

### 6.4. Timeout means unknown outcome

A stop command timeout can occur before the warehouse receives the command, after it has stopped but before replying, or while the result has not yet been synchronized.

Therefore:

- Retry with the same request and effect identifiers.
- Query the outcome from the authoritative source.
- Maintain the block on conflicting decisions within the confirmed scope.
- Transition to `NEEDS_REVIEW` if the outcome cannot be safely determined within the allowed timeframe.

Do not automatically confirm cancellation, release inventory, or create a new dispatch command solely because a timer expired.

## 7. Inventory: stopping delivery does not mean goods are immediately sellable again

### 7.1. Releasing the exact reservation and remaining valid quantity

When a cancellation is confirmed, the corresponding reservation or allocation portion must be located. Do not release by decrementing a global counter without knowing which reservation is being freed.

If a portion has already been dispatched or released earlier, the additional quantity released must be based on the remaining amount. Retries of `RELEASE_RESERVATION` use the same effect identifier and do not create a second movement.

Under a common inventory model:

```text
available = on_hand - reserved

Release un-dispatched reservation q:
    delta_on_hand = 0
    delta_reserved = -q
```

Releasing a hold is not receiving new stock. Adding to `on_hand` when cancelling goods still inside the warehouse will create phantom inventory.

### 7.2. Goods already picked from shelves need a proper recovery workflow

A cancelled package may be sitting in the packing area, needing label removal or quality inspection before being reallocated.

If item condition and location are inventory dimensions, items may need to move from a picked bin to an inspection bin before returning to a sellable bin. During that time, reducing the reservation must not cause ineligible quantity to appear as immediately sellable stock.

The design may maintain a recovery hold, move between status buckets, or release only upon sufficient evidence. Choose an approach aligned with the actual `available` formula; do not assume releasing a reservation is always safe in every location.

Recovery movements must link to the cancellation and the relevant physical operation. Do not use an arbitrary adjustment to make balances match while losing the audit basis.

### 7.3. Cancelling after dispatch has been recorded must not arbitrarily reverse inventory

If goods have already been dispatch-committed or have left the warehouse, returning them to stock requires proof that the goods actually came back or that control was recovered under the business model.

Reversing the sign of a dispatch movement without that confirmation can cause the system to resell the exact same item that is in transit. The recall or return workflow must manage the receipt event, item condition, and the quantity eligible for restocking.

## 8. Payments: revoking delivery authority and handling money must be properly linked

### 8.1. Distinguishing authorization, capture, and refund

| Payment state | Potentially appropriate action after cancellation is confirmed |
| --- | --- |
| Not yet authorized or captured | Do not create a refund for uncollected funds |
| Authorization only | Reduce or void the authorization portion per integration capability and policy |
| Captured | Create a refund obligation for the eligible amount |
| Capture or refund outcome unknown | Reconcile the outcome; do not guess and execute another attempt |
| Multiple captures or multiple payment methods | Allocate the obligation to the right payment sources according to rules |

Capture can race against authorization voiding. The payment service must arbitrate based on authoritative state and provider results; a stale `paymentStatus` copy in the order is insufficient to decide.

### 8.2. Computing from original documents and confirmed-cancelled portion

Original price, allocated discounts, taxes, shipping fees, captured amount, and prior refunds all affect the amount to process.

Illustrative policy example:

```text
Order line: 10 items, price 100,000 VND/item.
Line discount: 100,000 VND, evenly allocated.
Net item value of line: 900,000 VND.
Fully captured; no prior refunds.
Confirmed cancellation of 3 items.
Corresponding item amount: 3 x 90,000 = 270,000 VND.
```

The example calculates only the item portion of the line. Rules for taxes, shipping fees, promotions, and rounding must be defined separately from the original documents and applicable policy. Do not use the current catalog price to refund a transaction finalized at a different price.

Monetary amounts must use the smallest currency unit or an exact decimal type per the currency system. Allocation rules must ensure the parts sum up to the document total, even when exact even division is not possible.

### 8.3. One refund obligation may have multiple technical attempts

There should be a `refund_obligation_id` bound to the cancellation and monetary component. Multiple technical retries still execute the same obligation rather than creating a new business refund.

An important bound on the allocated monetary portion:

```text
available_to_claim_for_refund
    = captured_amount
    - succeeded_refund_amount
    - amount_reserved_by_other_unresolved_refund_obligations
```

The refund budget must be claimed inside a transaction of the payment service so two workers do not concurrently consume the remaining funds. Pending or unknown-outcome obligations must still count as reserved; do not release them merely due to a timeout.

When calling the provider, use the integration's appropriate deduplication mechanism and preserve the link between the obligation, attempt, and external transaction. If the outcome is unknown, query or reconcile before issuing a new key that could create an additional refund.

### 8.4. Refund failure does not automatically reopen fulfillment

Once cancellation is confirmed and the goods have been stopped, a payment failure should trigger retries or operational work. Do not automatically lift the dispatch block to "compensate" for a refund error.

If the customer wants to buy again, that is a new intent requiring authorization, pricing, inventory, and payment checks under the proper workflow. Resetting a `status` column back to `READY` can cause old commands to rerun, lose the audit basis, or create conflicting monetary obligations.

## 9. Multi-service orchestration and failure recovery

### 9.1. Using outbox/inbox to prevent loss and duplication

Within each service, local state changes and writing to the outbox must occur in the same transaction. Consumers must record that they have processed the message and apply local effects within their own transaction.

```text
Order service:
    save cancellation + quantity claim + outbox TRY_STOP

WMS:
    arbitrate stop/dispatch + save decision + outbox STOP_RESULT

Order/coordinator:
    apply result + outbox follow-up tasks

Inventory / Payment:
    apply effect by distinct identifier + save result + outbox
```

The outbox prevents messages from being lost between commit and publish, yet messages can still be delivered multiple times. Consumers must deduplicate by business effect rather than merely expecting the broker to deliver exactly once.

An inbox keyed by `event_id` is helpful, but if the same effect is emitted as two events with different IDs, constraints on the cancellation and effect type are still needed to prevent duplicate impact.

### 9.2. Do not regress state on stale events

Events can arrive out of order. A late `PACKED` event must not move an already `CANCELLED` portion of goods back into delivery preparation.

Per-aggregate versions or sequences help detect stale data and gaps. Handling must fit the event type: an event carrying a delta may not be safely ignored just because a higher version has already been seen. It may be necessary to buffer, reload state from the authoritative source, or recover missing events.

Cancellation outcomes must be bound to the exact allocation part, request attempt, and relevant revision or decision. Do not accept an old confirmation and apply it to a portion of goods that has already been reallocated in a new workflow.

### 9.3. Compensation is not always the inverse operation

If quantities were only claimed in the order service but the warehouse rejects the cancellation, the pending quantities may need to return to the bucket matching the actual state. If the warehouse already committed dispatch, that portion must reflect the dispatch-committed state; do not blindly return it to `Q_open`.

If cancellation was confirmed, a failed refund creates an obligation requiring continued handling. If goods have already returned to the recovery area, do not automatically move them back to the old package just because a downstream message failed.

Each compensation step must have its own preconditions, effect identifier, and audit record. Do not mechanically run a list of APIs in reverse.

### 9.4. Retain deduplication data long enough

Retry durations, delayed events, backup restores, and manual handling can outlast the TTL of an idempotency cache.

Request keys may have their own retention policy, but cancellation identifiers, allocation states, and applied effects must persist throughout the business lifecycle. Do not let cache eviction allow an old cancellation to release stock or issue a refund again.

Reconciliation jobs are needed for stuck cancellations, missing WMS results, unfinished refund obligations, and failed outbox records. These jobs continue using the same business identifiers rather than creating a new intent on every run.

## 10. Partial cancellation example and required reporting

Line L1 has 10 units. 4 are already dispatch-committed; 6 remain uncommitted. The customer requests to cancel 3 of the remaining units.

| Step | Q_open | Q_cancel_pending | Q_cancelled | Q_dispatch_committed |
| --- | ---: | ---: | ---: | ---: |
| Before request | 6 | 0 | 0 | 4 |
| Claimed 3 for cancellation request | 3 | 3 | 0 | 4 |
| Warehouse confirms cancelling the exact 3 claimed | 3 | 0 | 3 | 4 |
| Remaining 3 are validly dispatch-committed | 0 | 0 | 3 | 7 |

Each row still sums to 10. The 3 cancelled units must have a separate allocation part identifier from the 3 units that continue to dispatch.

In the end, the order can have an aggregate result of partially cancelled while continuing delivery for the remainder. Do not mark the entire order `CANCELLED` while 7 units remain on the fulfillment branch.

If the pricing policy from the payment example applies, the item amount corresponding to 3 units is 270,000 VND. Creating the refund must be based on the 3 confirmed-cancelled units, not on the 6 that were open or the 10 of the entire line.

### Case where the warehouse already committed dispatch earlier

If the warehouse had already dispatch-committed the exact 3 units requested before receiving the stop command, the authoritative source may reject cancelling that portion. The orchestration service must update according to the real decision, resolve the pending claim, and clearly report the reason.

While no decision has been received, the response still reflects pending. Do not release the reservation or create a refund for the requested portion that has not been confirmed merely because the user clicked cancel.

### Case where only part of a cancellation request is accepted

If a request targets multiple allocation parts, the API contract must clearly specify:

- **All or nothing:** only confirm when the entire scope is guaranteed to be stopped under a supported mechanism.
- **Partial acceptance:** return separate outcomes per part, cancelled quantity, and rejected quantity.

Do not promise full atomicity across multiple independent warehouses if the system lacks a protocol guaranteeing it. When temporarily pausing multiple parts for coordination, partial failures must be handled explicitly; reopening already-paused parts must also obey actual state and business conditions.

## 11. Audit and accountability

A useful audit must link the initial intent, the warehouse decision, and the inventory and payment effects.

| Data group | Suggested contents |
| --- | --- |
| Identifiers | Tenant, order, fulfillment, allocation part, cancellation |
| Actors | Initiator, executing service, exception approver |
| Scope | Order line, requested quantity, confirmed quantity, and rejected quantity |
| Basis | Reason code, applied policy, approval bound to exact contents |
| State transition | Before/after, version, decision-making party |
| Causality | Command/event ID, correlation ID, causation ID |
| Effects | Movement ID, reservation effect, refund obligation, and outcome |
| Timestamps | Request time, authoritative decision time, recording time |

Distinguish the audit of an **attempt** from the audit of a **committed decision**. A rejected request is not a successful cancellation and must not appear as an inventory-release effect.

Do not log tokens or sensitive payment data in the audit. Free-text note fields must be length-limited and treated as data when displayed. Read permissions for history, exports, and payment links must also follow tenant and object scope.

Signals to monitor include:

- A cancellation is `CONFIRMED` yet dispatch commit still occurs for the same allocation part.
- Released quantity exceeds remaining reservation, or an effect appears multiple times.
- Refund obligation exceeds the allowed monetary portion or is recreated with a new ID.
- Requests stuck in `PENDING`/`STOPPING` too long, missing warehouse results, or missing recovery tasks.
- Support actions frequently using exception privileges, altering scope after approval, or splitting requests to evade thresholds.
- Conflicting states across order, WMS, inventory, and payment at the same reconciliation point.

Do not resolve alerts by editing history or setting final states just to make reports look clean. Preserve the evidence and execute a documented remediation process.

## 12. Testing logic abuse and failure points

Each test case must verify the response, state machine, quantities, reservations/movements, monetary obligations, and audit. Checking only the HTTP status code will miss many bugs.

| Scenario | Expected outcome |
| --- | --- |
| Switch order or fulfillment to another user's/tenant's object | Rejected within authorization scope; no result leaked via replay |
| Mix a valid order with a fulfillment or order line not belonging to that order | Reject invalid object relationship |
| Negative, zero, oversized quantities, or duplicate lines in request | Does not bypass total quantity checks; no rule-violating effects |
| Same key and payload sent multiple times, including concurrently | Same cancellation, no duplicate claim or second effect |
| Same key but modified goods portion or quantity | Payload conflict, new intent is not applied |
| Resend same cancellation/effect with a different event ID or key | Does not release inventory or create a refund obligation again |
| Two cancellation requests competing for remaining quantity | Total claimed and cancelled quantities do not exceed allowed portion |
| Cancellation racing with dispatch commit on the same allocation part | Only one final decision accepted at the authoritative source |
| Dispatch task using stale token after WMS blocked for cancellation | Blocked at execution gate, not just at the order API |
| Warehouse already dispatch-committed while order projection still shows `PACKED` | Does not confirm cancellation based solely on stale projection |
| Timeout before warehouse returns result | Keeps unknown state, retries with same identifiers, and reconciles |
| Outbox write failure inside intake transaction | Rolls back both the new request and its corresponding claim |
| Commit succeeds then response is lost | Retry retrieves the old cancellation |
| Consumer crashes after applying effect but before ack | Redelivery does not apply the effect again |
| Duplicate or out-of-order webhooks/events | Does not regress state, miscount quantities, or double-refund |
| Goods in packing area not yet eligible for resale | Does not increase available stock without justification |
| Refund timeout or late callback | Does not create a new obligation to retry an unknown-outcome payout |
| Modify quantity after approval or use `force=true` without authority | Does not bypass policy and does not reuse approval on altered contents |
| Refund fails after cancellation is confirmed | Fulfillment remains stopped; monetary obligation continues under controlled handling |

Race cases must be coordinated so two tasks hit the same check point; sequential execution does not prove concurrency safety. Faults must be injected before commit, after commit but before response, and between service steps.

Valid paths must also be tested: partial cancellation, multiple fulfillments, multiple warehouses, guest orders, and properly authorized support agents. Overly broad deduplication can prevent operators from performing valid partial cancellations.

## 13. Applied exercises

### Exercise 1: Displayed state is not proof that delivery stopped

The order service currently sees F1 as `PACKED`. It receives a cancellation request, changes F1 to `CANCELLED`, and sends two messages to release inventory and refund money. At the same time, the WMS has already dispatch-committed the package, though the event has not reached the order service yet.

Identify the threatened invariant and propose how to change the flow.

**Solution hint:** The same portion of goods can be both dispatched and cancelled with a refund. The order service used a stale replica as proof of a final decision. Store the cancellation in a pending state, let the WMS arbitrate at the dispatch gate, and only trigger appropriate effects according to the outcome. While the outcome is unknown, continue reconciliation; do not treat a timeout or sending a message as proof of successful cancellation.

### Exercise 2: Quantity accounting and preventing duplicate refunds

A line has `N = 8`, `Q_dispatch_committed = 3`, `Q_cancelled = 2`, `Q_cancel_pending = 1`. A new request asks to cancel 3 more. At the same time, a consumer receives a duplicate cancellation confirmation event for the already-cancelled 2 and attempts to create a new refund obligation.

Determine the quantity not in the above buckets and the two points that must be blocked.

**Solution hint:** `Q_open = 8 - 3 - 2 - 1 = 2`. The new request asking for 3 cannot be accepted in full; depending on the contract, reject it or return the allowed portion/offer without letting counters go negative. The consumer must look up the effect/obligation already bound to the old cancellation and must not create an additional refund for the same portion of 2. Changing the event ID or retrying must not increase the cancelled quantity or the refundable budget.

A safe fulfillment cancellation design must preserve the chain of basis from an authorized request, through the stop decision at the dispatch-control boundary, to inventory and monetary effects applied exactly once. Parts with unknown outcomes must continue to be represented and handled as unfinished work.
