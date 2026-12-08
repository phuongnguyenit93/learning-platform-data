# Promotion cancellation — Safely cancelling a promotional campaign

In the **Promotions** chapter, cancelling a promotional campaign is not merely flipping an `active` flag to false. A campaign may already have issued quotes, reserved budget, granted discounted purchasing rights, issued gifts, or awarded points. If cancellation is not synchronized with those effects, the system may keep granting stopped offers, refund usage limits twice, or charge amounts different from the price the customer confirmed.

In business logic security, cancellation must be treated as a state-transition command with authorization, preconditions, rules for handling existing commitments, and an audit trail. The objective is to protect invariants across campaigns, benefit entitlements, orders, payments, and rewards.

This lesson uses a hypothetical store policy. Whether to honor holds created before cancellation or restore code uses after refunds is a business decision that must be declared explicitly; no single default fits every system.

After this lesson, you should be able to:

- Identify the exact object being cancelled and the scope of effects to handle.
- Design state machines for campaigns and benefit holds.
- Prevent races between cancellation, benefit issuance, payments, and limit restoration.
- Protect object-level authorization, atomicity, and idempotency.
- Write test scenarios for abuse paths caused by out-of-order cancellations.

## 1. One word “cancel” can refer to different operations

| Operation | Affected object | What must not be assumed automatically |
| --- | --- | --- |
| Cancel campaign | Promotion or campaign | Every already-discounted order is cancelled |
| Remove code from cart | Offer intent and unconfirmed quote | Consumed usage counts are automatically restored |
| Release hold | Budget or usage reservation | External payment definitely failed |
| Cancel unpaid order | Order and open payment flow | Reconciliation with payment gateway can be skipped |
| Refund paid order | Refund and order monetary allocation | Prices must be recalculated using current promotion policy |
| Reverse benefit | Points, cashback, spawned vouchers, or gifts | Issued history can be deleted without an offsetting ledger entry |

For example, a cancelled campaign may still have valid `PAID` orders purchased prior to cancellation. Conversely, an order cancelled while the campaign remains `ACTIVE` may need to release budget so other customers can use it.

Commands should be named explicitly, such as:

~~~text
cancelPromotion
removePromotionFromCart
releasePromotionReservation
cancelOrder
requestRefund
reversePromotionReward
~~~

These commands may relate, yet should not be collapsed into a single “cancel” endpoint guessing every effect from a few client-sent flags.

## 2. Questions to settle before implementation

A request to “stop this code immediately” is insufficient to design safe behavior. Align on:

1. Are we stopping code issuance, new holds, or also the redemption of existing holds?
2. May unreserved quotes still be used?
3. May valid holds created before cancellation still be paid within their old deadline?
4. How are confirmed orders whose payment outcome is still pending handled?
5. Do already-paid orders retain their committed price and benefits?
6. Upon order cancellation or refund, under what rules are budget and usage rights restored?
7. How are already-granted points, gifts, or cashback clawed back?
8. Who may cancel, who may invoke emergency revocation, and is approval required?
9. Does the API report “new grants blocked” or “all compensation tasks completed”?
10. Can a cancelled campaign be reopened under the same ID?

In particular, cancelling a campaign must never become a backdoor to silently increase prices on confirmed orders or charge customers extra. If a commitment must be changed, a dedicated workflow for confirmation, payment cancellation, or refund matching the current state is required.

## 3. Example policy to follow throughout

The store runs campaign **WELCOME100**:

| Attribute | Hypothetical rule |
| --- | --- |
| Eligibility | Eligible item subtotal at least 1,000,000 VND |
| Benefit | Fixed 100,000 VND discount |
| Budget | 2,000,000 VND across reserved or consumed discounts |
| Per-customer limit | Each customer has at most one active hold or one consumed use |
| Quote | Informational estimate only; reserves neither entitlement nor budget |
| Hold (reservation) | Exists server-side, bound to exact customer, cart, version, and policy |
| Hold deadline | 5 minutes to start an accepted payment attempt |
| Standard cancellation | Blocks new holds; honors valid existing holds |
| Pre-payment order cancel | Releases only after confirming no payment can still complete |
| Post-payment refund | Does not auto-restore single-use right or campaign budget in this example |
| Illustrative reward points | 100 points in `PENDING` after payment, available only after order completion per policy |
| `CANCELLED` state | Permanent terminal state for this campaign ID |

The budget and post-refund usage rules here serve as a consistent example. If the business wants to restore them, a separate restoration command must be specified and enforced, with campaign state checks and deduplication.

### 3.1. Time of cancellation

Suppose at **10:00:00, UTC+07:00**, the cancellation command commits successfully:

- Customer A created a valid hold at 09:59:00, payment-start deadline 10:04:00.
- Customer B only got a quote at 09:59:30, with no hold.
- Customer C already paid at 09:58:00.
- Customer D requests a hold after cancellation committed.

Under the standard policy:

| Subject | After cancellation |
| --- | --- |
| A | May start payment with existing hold within committed deadline |
| B | Cannot convert old quote into a new hold for this campaign |
| C | Retains paid order price and handles benefits per order lifecycle |
| D | Cannot be granted a new hold |

If A validly started payment at 10:03:00, do not simply release the hold at 10:04:00 while payment outcome remains unknown. Once a payment attempt is attached to a hold, the workflow must track the authoritative payment result rather than applying the unused hold TTL.

### 3.2. Do not use client-sent timestamps to decide

Timestamps help explain events to humans, yet proof of “held before cancellation” must come from server-protected state transition ordering, such as versions or an admission epoch.

Never accept the following fields as entitlement proof:

~~~json
{
  "promotionId": "WELCOME100",
  "requestedAt": "2026-11-22T09:59:59+07:00",
  "alreadyReserved": true,
  "honorOldPrice": true
}
~~~

Callers can tamper with all of them. Only a real server-side reservation record for the right subject and state proves an active commitment.

## 4. Separating campaign state from cancellation job progress

### 4.1. Campaign state machine

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SCHEDULED: Schedule
    DRAFT --> CANCELLED: Cancel draft
    SCHEDULED --> ACTIVE: Schedule reached and still valid
    SCHEDULED --> CANCELLED: Cancel before launch
    ACTIVE --> PAUSED: Pause
    PAUSED --> ACTIVE: Resume per permission
    ACTIVE --> ENDED: End per schedule
    PAUSED --> ENDED: Effective time expired
    ACTIVE --> CANCELLED: Cancel campaign
    PAUSED --> CANCELLED: Cancel campaign
~~~

`PAUSED` allows resuming per policy. `CANCELLED` in this model is terminal: there is no `CANCELLED → ACTIVE` transition. To run another campaign, create a new campaign ID and evaluate benefit eligibility anew.

`ENDED` indicates scheduled termination; `CANCELLED` indicates cancellation prior to or during operation. Whether an API handles a cancel command on an `ENDED` campaign with rejection or a no-op must be documented. Never rewrite history to “cancelled” and erase the original termination reason.

A scheduled job may only activate `SCHEDULED` for the exact version. Old jobs must never move a `CANCELLED` campaign to `ACTIVE`.

### 4.2. Campaign state and compensation progress are two separate things

New issuance may already be blocked while follow-up tasks remain:

- Clearing display caches.
- Sending notifications.
- Reconciling pending payment attempts.
- Revoking benefits under a separate emergency workflow.
- Summarizing affected orders.

Do not keep the campaign `ACTIVE` merely because notifications have not finished sending. Conversely, do not report “all revocations completed” immediately after writing a single event.

A response can clearly separate:

~~~json
{
  "promotionId": "WELCOME100",
  "campaignState": "CANCELLED",
  "newReservationsBlocked": true,
  "cancellationOperationId": "pcancel-42",
  "followUpState": "PENDING"
}
~~~

The API returns `newReservationsBlocked = true` only after the authoritative admission fence has been durably updated. Clearing caches or publishing a single event is insufficient to prove that.

## 5. Standard cancellation vs. emergency revocation

| Handling mode | Meaning | Required conditions |
| --- | --- | --- |
| `STOP_NEW_RESERVATIONS` | Block new commitments, honor valid old commitments | Hold-creation point must check cancellation fence |
| `REVOKE_UNUSED_RESERVATIONS` | Revoke holds that have not started payment | Separate permission, explicit revocation rules and notice; never auto-raise price |
| Revocation involving in-flight transactions | Stop or compensate a transaction already sent to another system | Async workflow, reconciliation, and decision per payment state |
| Reviewing paid transactions | Inspect a completed commitment | Dedicated workflow; never treat campaign cancellation as authority to charge more |

This lesson's example uses `STOP_NEW_RESERVATIONS`. The next two modes are not arbitrary parameters that someone with standard cancel rights may pass via `force = true`.

If emergency revocation exists due to misconfigured discounts or suspected fraud, document:

- Who may request, who must approve, and which scope is affected.
- That only reservations without an active payment attempt may be directly released.
- When starting payment must be blocked, authorizations voided, or refunds issued.
- Which data and evidence determine state.
- When manual handling is required if benefits cannot be auto-revoked.

Bulk revocations need an operation ID and per-object progress tracking. Never use a single “done” boolean to mask failed compensations.

## 6. Critical security invariants

### 6.1. Scope and authority

- Cancellation only affects campaigns in the exact tenant and scope managed by the caller.
- Permission to view or edit promotional copy does not grant permission to cancel a campaign.
- Standard cancellation permission does not grant permission to refund, restore codes, or debit points.
- Approval, if required, must bind to the exact campaign, version, mode, and cancellation scope.
- Changing scope or mode after approval requires re-evaluation.

### 6.2. Entitlement and pricing

- Once the cancellation fence commits, no new holds are granted for the campaign under the example policy.
- An unreserved quote cannot masquerade as an existing commitment.
- A hold binds only to the exact customer, cart, version, and server-accepted conditions.
- Never reprice confirmed orders merely because campaign state changed.
- Never transition a `RELEASED` or `REVOKED` reservation to `CONSUMED` from a stale callback while skipping reconciliation.

### 6.3. Budget and effects

- Held budget and consumed budget are non-negative.
- Sum of held and consumed budget does not exceed the limit.
- A reservation is released or consumed at most once via a valid state transition.
- Repeated cancellations do not produce extra refunds, extra uses, or extra clawback entries.
- Never both restore reuse rights and keep the benefit of a transaction cancelled against policy.

### 6.4. Audit trail and recoverability

- Cancellation does not delete data proving an offer was applied.
- Every compensation effect traces back to the originating cancellation command or business event.
- Failed tasks can retry without duplicating effects.
- Never declare the overall workflow completed while any payment or refund outcome remains indeterminate.

## 7. Minimum data for enforcement and investigation

Do not rely solely on a `promotion` table with an `active` column. Distinguish at least the following record types:

| Record type | Key fields |
| --- | --- |
| Promotion | `tenantId`, `promotionId`, state, version, `admissionEpoch`, cancellation policy, cancel timestamp and actor |
| Reservation | `reservationId`, `promotionId`, customer, cart and version, policy version, grant-time epoch, discount amount, currency, deadline, state |
| Order snapshot | Original price, actual discount, line-item allocations, net payable, linked reservation and payment attempts |
| Cancellation operation | `operationId`, mode, reason, scope, requester, approval, job state |
| Budget or usage ledger | Holds, consumptions, releases, and deduplication keys |
| Reward ledger | Granted benefits, available portion, used portion, and clawback entries |
| Outbox and inbox | Events to publish, received events, and durable processing states |

In this model, `admissionEpoch` increments whenever the new-entry fence changes. It helps detect stale grant data usage. However, storing an epoch in a token does not protect the system by itself: the decision point must verify it against authoritative state.

Never delete a promotion after cancellation if orders or ledgers still reference it. It may be hidden from display catalogs while keeping historical policy and decision data needed for reconciliation.

## 8. Preventing races between cancellation and hold issuance

### 8.1. Vulnerable pattern

~~~text
Offer-grant request:
  read cache: campaign = ACTIVE
  check eligibility
  create reservation

Cancel request:
  write campaign = CANCELLED
  emit cache-invalidation event
~~~

If the first request read `ACTIVE` before cancellation, it can create a reservation after cancel already returned success. Faster cache invalidation only narrows the race window; it cannot protect the invariant.

Reading state prior to a transaction and reusing that state inside the transaction suffers from the same flaw.

### 8.2. A single authoritative coordination point for new grants

When data sits in a single database, both reserve and cancel paths can share the same locked record or conditional update protocol.

~~~text
RESERVE:
BEGIN
  lock promotion by tenant and promotionId
  confirm new grants are currently allowed
  check eligibility and required versions
  reserve budget and customer slot via conditional update
  insert reservation with current admissionEpoch
COMMIT

CANCEL:
BEGIN
  lock same promotion by tenant and promotionId
  verify authorization and cancellation request
  transition state to CANCELLED
  increment version and admissionEpoch
  record cancellation operation, audit, and outbox
COMMIT
~~~

These two paths have an explicit ordering:

| Database-enforced ordering | Outcome |
| --- | --- |
| Reserve holds lock and commits first | Reservation is an existing commitment; cancel applies policy to it |
| Cancel holds lock and commits first | Reserve then reads CANCELLED and rejects new grant |
| Reserve errors or rolls back | No commitment created, even if client received an earlier successful estimate |

When the client clicked or when an HTTP request started does not determine who wins. Decisive ordering is the state-transition order enforced by the authoritative system.

Establish a shared lock ordering across all paths touching promotion, reservation, order, and ledger. Never let offer granting lock promotion before order while cancellation locks in reverse without deadlock handling.

### 8.3. When multiple services participate

A consumer receiving a cancel event seconds later cannot guarantee “new grants blocked as soon as cancel API returns success” if it still issues entitlements from a local stale copy.

Options:

- Centralize reservation creation in a single authoritative service.
- Require grant tokens with a fencing token and validate the fence at commit time.
- Design another protocol with provable commit ordering.

If choosing eventual consistency and accepting a delay window, document that exact contract instead of claiming immediate blocking of new grants.

When the authoritative source cannot be reached, reject or defer new grants per API contract. Never assume the campaign is still `ACTIVE` simply because a cache entry has not been cleared.

## 9. Cancellation flow with authorization, versioning, and idempotency

### 9.1. Requests only convey intent

A standard cancel command can be:

~~~http
POST /promotions/promo-100/cancellations
Idempotency-Key: cancel-request-42
Content-Type: application/json

{
  "expectedVersion": 18,
  "reasonCode": "BUSINESS_STOP",
  "reason": "Stop campaign per approved decision"
}
~~~

The server derives tenant and actor from authenticated context, ignoring self-declared `userId`, `tenantId`, or roles in the body.

Never let a standard endpoint accept over-privileged fields like:

~~~text
forceRefundAll = true
restoreAllUsage = true
ignoreApproval = true
cancelledAt = client-chosen timestamp
targetCustomerId = arbitrary account
~~~

If an emergency mode exists, use a dedicated contract and permission, checking real approval records. Hiding buttons in the UI does not block direct API calls.

### 9.2. Java pseudocode for the final write path

The snippet below is skeleton code describing the contract; repositories, transactions, and authorization checks are hypothetical components, not a standalone application.

~~~java
CancellationResult cancelPromotion(
        Actor actor,
        CancelPromotionCommand command
) {
    return transaction.required(() -> {
        Promotion promotion = promotions.lockByTenantAndId(
                actor.tenantId(), command.promotionId());

        authorization.requireCanCancel(actor, promotion);

        IdempotencyReceipt receipt = idempotency.beginOrLoad(
                actor.tenantId(),
                actor.id(),
                "CANCEL_PROMOTION",
                command.requestKey(),
                command.semanticPayloadHash());

        if (receipt.isCompleted()) {
            return receipt.savedResult();
        }

        if (promotion.isCancelled()) {
            CancellationResult existing =
                    cancellationResults.forPromotion(promotion.id());

            idempotency.complete(receipt, existing);
            return existing;
        }

        promotion.requireVersion(command.expectedVersion());
        approvalPolicy.verifyIfRequired(actor, promotion, command);

        // Policy comes from server, never from client force flags.
        CancellationPolicy policy = promotion.cancellationPolicy();
        Instant now = clock.instant();

        CancellationOperation operation =
                promotion.cancel(policy, actor.id(), now, command.reason());

        promotions.save(promotion);
        cancellationOperations.save(operation);
        audit.append(operation.auditRecord());
        outbox.append(operation.cancellationEvent());

        CancellationResult result = operation.acceptedResult();
        idempotency.complete(receipt, result);
        return result;
    });
}
~~~

Critical contracts of the skeleton code:

- `lockByTenantAndId` locks the exact campaign within tenant scope; never load globally and forget scope verification.
- `requireCanCancel` verifies object-level authorization, even before returning a prior cancellation result.
- `semanticPayloadHash` is computed server-side from meaningful content; never trust a client-supplied hash.
- `beginOrLoad` detects key reuse with differing payloads and prevents two branches from completing effects simultaneously.
- Returning existing results on an already-`CANCELLED` branch fits only identical standard cancellation semantics; never turn it into a new emergency revocation request.
- If the campaign is not yet cancelled but `expectedVersion` is stale, reject with conflict so callers reload state.
- `cancel` validates the state transition edge and increments version and `admissionEpoch` exactly once.
- State, operation, audit, outbox, and idempotency result persist atomically.
- Any failure prior to commit leaves no “half-cancelled” state.

Never invoke payment gateways or email services inside the transaction holding the campaign lock. Record intent into the outbox and process after commit.

### 9.3. Two deduplication layers

| Layer | Protects against |
| --- | --- |
| Idempotency by key, caller, tenant, and command type | Network retries duplicating the same request |
| Business state preconditions and unique constraints | New keys cancelling or releasing the same object twice |

For an already-cancelled standard campaign, an equivalent command with a different key may return the same business result without incrementing the epoch or emitting another cancel event.

Idempotency keys for compensation steps must be sufficiently specific, such as:

~~~text
(cancellationOperationId, reservationId, RELEASE_RESERVATION)
(refundRequestId, orderId, REFUND_PAYMENT)
(reversalRequestId, rewardGrantId, REVERSE_REWARD)
~~~

Never use `promotionId` alone as the key for all refunds: many customers may need independent refunds. Nor use monetary amount alone as the key, since two distinct valid refund requests can share the same amount.

## 10. Benefit entitlement state machine

~~~mermaid
stateDiagram-v2
    [*] --> HELD: Reserve entitlement and budget
    HELD --> PAYMENT_PENDING: Start valid payment
    HELD --> RELEASED: Expire or release before payment
    HELD --> REVOKED: Unused revocation under dedicated permission
    PAYMENT_PENDING --> CONSUMED: Confirm valid payment
    PAYMENT_PENDING --> RELEASED: Confirm terminal failure
    PAYMENT_PENDING --> CANCEL_PENDING: Order cancellation requested
    CANCEL_PENDING --> RELEASED: Confirmed funds cannot be captured
    CANCEL_PENDING --> CONSUMED: Detected funds were captured
~~~

In this model:

- `HELD` is reserved entitlement not yet bound to a payment attempt.
- `PAYMENT_PENDING` means an authorized payment attempt has started.
- `CONSUMED` preserves the history of benefits attached to a paid transaction.
- `RELEASED` or `REVOKED` is never a license to reuse that reservation.
- `CANCEL_PENDING` is an in-flight cancellation request awaiting outcome, not proof that funds were not captured.

If `CANCEL_PENDING` transitions to `CONSUMED` because payment succeeded, order cancellation must continue with an appropriate refund request. Never erase the payment outcome or force it back to `RELEASED` to match the initial intent.

Standard campaign cancellation does not move all reservations to `CANCEL_PENDING`. That state is for cancelling in-flight transactions or dedicated revocation workflows.

### 10.1. Validating old holds after cancellation

Under a policy honoring existing holds, starting payment checks:

1. Real reservation belongs to the exact customer, cart, and tenant.
2. Reservation was validly issued prior to the cancellation fence per server data.
3. State is `HELD` and payment-start deadline has not expired.
4. Cart and amounts still match the committed snapshot.
5. Recorded cancellation policy permits honoring this commitment type.
6. Transition `HELD → PAYMENT_PENDING` succeeds exactly once.

Do not check merely whether the campaign is `ACTIVE`, as that rejects old commitments permitted by policy. Nor ignore campaign state entirely, as that might accept an out-of-scope or revoked hold.

Modifying quantities, items, or addresses that alter commitment conditions must go through dedicated update rules. Never allow a 100,000 VND discount hold from a qualifying cart to be transferred to another non-qualifying cart.

## 11. Releasing budget and usage rights without creating double benefits

Let:

~~~text
L = budget limit
R = reserved budget
C = consumed budget
A = available budget against limit = L - R - C
~~~

Invariants:

~~~text
R >= 0
C >= 0
R + C <= L
~~~

When a reservation is consumed, move its amount from `R` to `C`. When an unconsumed hold is validly released, decrement `R` exactly once. Every adjustment must tie to a successful state transition of that exact reservation.

Example with a 2,000,000 VND limit:

| Step | R | C | A |
| --- | ---: | ---: | ---: |
| Before processing | 300,000 | 700,000 | 1,000,000 |
| Release one 100,000 hold | 200,000 | 700,000 | 1,100,000 |
| Consume another old 100,000 hold | 100,000 | 800,000 | 1,100,000 |

After a campaign is cancelled, an increase in `A` does not permit issuing new offers. Available budget and active issuance status are two independent conditions.

### 11.1. State transition and monetary update in the same transaction

~~~text
BEGIN
  lock reservation and related resources in consistent order

  if reservation is already RELEASED:
      return already-released result, do not decrement R again

  require current state permits release
  confirm no payment attempt has an unresolved outcome

  set reservation to RELEASED
  decrement R by the exact held amount of the reservation
  update customer slot per policy
  write ledger and outbox with unique effect key
COMMIT
~~~

Never “decrement R” and record the state in a separate transaction. If the request crashes between steps, a retry can decrement R a second time.

A unique constraint on event ID is insufficient if two distinct events both request releasing the same reservation. Both object-level invariants and business-effect keys are required.

### 11.2. Restoring usage rights after order cancellation

Under the example policy:

- Unpaid order confirmed uncollectible: release slot.
- If campaign remains `ACTIVE`, customer may request a new hold under current conditions.
- If campaign is `CANCELLED`, freed slots still do not permit re-issuance.
- Order paid then refunded: does not automatically reopen consumed slots.

Never use a generic `used = false` flag for every case. Track whether a code is held, consumed, released, or explicitly restored by a separate decision.

Cancelling and recreating a campaign under a new ID also needs an appropriate entitlement-identity policy. If the business wants “each customer gets welcome offer once” across campaigns, the limit key must bind to the welcome entitlement rather than only campaign ID.

## 12. Compensations, payments, and late events

### 12.1. Do not confuse a cancel request with successful cancellation

This sequence can occur:

~~~text
1. System sends payment request.
2. Customer requests order cancellation.
3. System sends payment cancel request.
4. Gateway request times out.
5. Gateway captured funds before receiving cancel request.
~~~

If step 4 causes the system to immediately release budget and restore the code, the customer can both keep a paid order and reuse the offer.

Keep the transaction in a reconciliation-needed state. Upon confirming capture, record the real outcome and proceed with refunding if cancellation remains valid.

Payment APIs typically restrict cancellation by resource state. For example, Stripe documentation allows cancelling a PaymentIntent only in specific states; you cannot assume any transaction is cancellable merely because the app received a cancel command. [Stripe — Cancel a PaymentIntent](https://docs.stripe.com/api/payment_intents/cancel).

### 12.2. Retryable compensation flows

An in-flight transaction revocation flow may look like:

~~~text
REQUESTED
→ block new payment starts on the revoked object
→ EXTERNAL_PENDING
→ query or receive authoritative outcome

If confirmed uncaptured and uncapturable:
  release reservation, budget, and matching resources

If confirmed captured:
  record payment
  create refund request per policy
  claw back related benefits via dedicated ledger entries

If outcomes conflict or remain unclear:
  RECONCILE_REQUIRED or MANUAL_REVIEW
~~~

Each step carries a stable effect key and persisted result. If an external call succeeded yet internal persistence failed, retries must query or use provider idempotency keys to reconcile rather than initiating an arbitrary new transaction.

The `COMPLETED` scope of an operation must be defined. For `STOP_NEW_RESERVATIONS`, completion may mean new grants are blocked and defined follow-up tasks finished, without waiting for every customer with an old hold to check out. For bulk revocations, track outcomes across the revoked target set.

### 12.3. Receiving a webhook does not mean applying effects blindly

A webhook handler must:

1. Verify authenticity per provider protocol.
2. Map accurately to provider account, tenant, payment attempt, and order.
3. Persist the event or enqueue durably before acknowledging receipt.
4. Deduplicate at event level and guard state transitions at object level.
5. Never revive an older state merely because an event arrived late.
6. Reconcile the live resource when an event alone cannot prove the outcome.

Stripe documentation notes webhooks can arrive duplicated and out of order. Thus, HTTP arrival order at the application cannot replace business state-transition rules. [Stripe — Webhooks](https://docs.stripe.com/webhooks).

Do not assume sorting by payload timestamps suffices. Only use sequence numbers or versions for ordering if the provider genuinely guarantees their semantics.

## 13. Paid orders, reward points, and physical gifts

Standard campaign cancellation only blocks new commitments. It does not auto-claw back points or gifts from historical orders. Benefit reversal requires a separate business trigger, such as order cancellation, return/refund, or an approved revocation decision.

OWASP describes scenarios where customers initiate a transaction to earn points and then cancel or reduce purchase value without the system adjusting points accordingly. This is a direct example of retaining benefits when workflows do not complete as required. [OWASP WSTG — Testing for the Circumvention of Work Flows](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/10-Business_Logic_Testing/06-Testing_for_the_Circumvention_of_Work_Flows/).

### 13.1. Refund only what was actually paid

Suppose an order using WELCOME100 has:

| Line | Original item amount | Allocated discount | Net paid item amount |
| --- | ---: | ---: | ---: |
| A | 600,000 | 60,000 | 540,000 |
| B | 400,000 | 40,000 | 360,000 |
| **Total** | **1,000,000** | **100,000** | **900,000** |

To stay focused on promotions, this example omits shipping fees or other charges.

If cancelling and refunding the entire paid order, refundable item value is **900,000 VND**, not 1,000,000 VND. The 100,000 VND discount is not money the customer paid.

If refunding only line A, that line's refund basis is 540,000 VND. Do not recalculate using whatever campaign configuration exists at refund time, as the campaign may already be cancelled.

Under the hypothetical policy of not repricing retained lines, line B continues carrying net paid 360,000 VND. If the business requires clawing back the discount when retained items drop below threshold, specify calculation and collection rules upfront. Never deduct an unexpected charge or initiate an extra debit simply because remaining items fall under 1,000,000 VND.

Storing discount allocations at confirmation time protects:

~~~text
Sum of allocated discounts = Actual discount
Total succeeded refunds + amounts held for pending refund requests
    <= Eligible net paid amount
~~~

For concurrent refund requests, hold refundable caps atomically. Checking total refunded prior to sending external requests cannot prevent two concurrent refunds from exceeding the cap.

### 13.2. Pending points

With 100 `PENDING` points after payment, when the order is validly cancelled before points become available:

- Record benefit invalidation per policy.
- Block `PENDING → AVAILABLE` transitions afterward.
- Bind invalidation to the original order and reward grant.
- Retries create no additional clawback entries.

Jobs maturing points to available must verify current grant state and order completion conditions. A late “order paid” event must never re-grant points already voided by an order refund.

Grant state changes and offsetting entries can follow the ledger model while preserving issuance and revocation history. Never delete the grant record and erase proof that points were ever issued.

### 13.3. Already-spent points

Suppose 100 points matured to available, the customer spent 40, leaving 60. If policy requires clawing back all 100 points, deducting up to 60 and marking clawback complete misses 40 points.

Model the unrecovered portion explicitly, for example:

~~~text
Benefit to claw back:   100 points
Recoverable points:      60 points
Outstanding liability:   40 points
~~~

The 40-point deficit can be tracked in a liability ledger, restrict future redemptions, or route to manual review per policy. Never automatically convert points into a monetary charge without explicit business workflow and authorization.

Balances, liabilities, and entries must bind to the exact customer and grant. Never let callers pass another `customerId` to deduct someone else's points or shift liability to another account.

### 13.4. Gifts and cashback

For promotions with physical gifts:

- Not yet picked/shipped: block or cancel fulfillment request per warehouse-confirmed state.
- Being packed: require confirmation that packing stopped before returning inventory.
- Delivered: handle gift return or exception per policy; never increment stock as if undelivered.
- Repeated cancel requests must not restock inventory multiple times.

If cashback was already transferred through an external system, changing an internal status flag will not bring the money back. A separate compensation command with verified outcome and reconciliation is needed.

Never let both “revoked via API” and “revoked via webhook” record two clawbacks for one benefit.

## 14. Typical abuse paths

### 14.1. Cancelling and reusing a code while the old transaction can still settle

**Flaw:** reopening the slot immediately upon cancel request, before knowing the payment attempt outcome.

**Consequence:** customer creates a new hold while the old transaction still succeeds and retains the discount.

**Control:** `CANCEL_PENDING` does not release slots; await authoritative outcome and protect transitions with conditional updates.

### 14.2. Using an old quote to bypass cancellation fences

**Flaw:** checkout trusts `total` or `quoteId` without checking commitment type.

**Consequence:** an estimate-only quote is accepted as a pre-existing reservation.

**Control:** distinguish quotes from reservations; verify real records, versions, scope, and commitment-honoring policies.

### 14.3. Spoofing client timestamps or state

**Flaw:** trusting `requestedAt`, `alreadyReserved`, or `state = HELD` from requests.

**Consequence:** customer makes a new request appear accepted prior to cancellation.

**Control:** decide using server data and protected state-transition ordering, not self-declared timestamps.

### 14.4. Cancelling another tenant's campaign

**Flaw:** loading promotion by global ID and checking only whether caller holds a marketing role.

**Consequence:** a narrow-scope admin account can disrupt another organization's operations.

**Control:** enforce object-level and tenant authorization consistently across direct APIs, admin UIs, and internal jobs.

### 14.5. Abusing support permissions for bulk clawbacks

**Flaw:** a single endpoint lets support staff pass `force = true` to escalate from stopping new grants to issuing refunds or deleting benefits.

**Consequence:** unauthorized impact without modifying code or exploiting other technical flaws.

**Control:** separate permissions, modes, and approvals; final write path re-verifies actual scope.

### 14.6. Earning points, cancelling, and repeating

**Flaw:** granting available points before the order satisfies completion criteria, with no reversal ledger.

**Consequence:** users accumulate points via incomplete orders.

**Control:** separate `PENDING` and `AVAILABLE` points, lock state transitions, record clawbacks, and control code usage across the lifecycle.

### 14.7. Cancelling twice to inflate budget or refunds

**Flaw:** each call decrements total held budget or issues a new refund request.

**Consequence:** negative budget, inflated usage rights, or refunds exceeding net paid.

**Control:** atomic state transitions and ledger writes; deduplicate both per request and per business effect.

### 14.8. Stale jobs or events reviving a campaign

**Flaw:** scheduled job writes `ACTIVE` without checking state; consumer overwrites new snapshot with stale event.

**Consequence:** a cancelled campaign is unintentionally reopened.

**Control:** conditional state-transition edges, monotonically increasing versions for system-controlled internal events, and reconciliation upon detecting gaps or conflicting states.

### 14.9. Hoarding budget and abandoning checkout

**Flaw:** reservations lack deadlines or are not safely released when payment has not started.

**Consequence:** abusers tie up budget so legitimate customers cannot use it.

**Control:** TTL on `HELD`, per-subject hold limits, appropriate rate limits, and idempotent expiration workers. These measures must not release `PAYMENT_PENDING` holds solely on old TTL expiration.

## 15. Logic attack test specification

The table below specifies required checks for the example policy. This is instructional material, not results of an executed test suite.

| Scenario | Setup | Required proof |
| --- | --- | --- |
| Standard cancellation | Cancel ACTIVE campaign version 18 | Transitions to CANCELLED, increments version and epoch once, writes audit and outbox |
| Retry same key | Resend same key and payload after success | Returns old operation, creates no extra events or effects |
| Same key, different payload | Change reason or scope while keeping key | Reports conflict, does not apply old result to new command |
| Different key, same business intent | Cancel already-CANCELLED campaign again | Does not increment epoch again or release anything extra |
| Stale version | Uncancelled campaign edited after caller read it | Rejected as conflict per `expectedVersion` |
| Wrong tenant | Use another organization's campaign ID | Rejected, leaks no private config details |
| Missing revocation authority | User with standard cancel rights sends force-refund param | Rejected for out-of-scope privilege |
| Reserve racing cancel | Synchronize two transactions contending for same fence | Either reserve commits first or is blocked after cancel; no stale-read grant branch |
| Stale quote | Quote created pre-cancel without reservation | Cannot create reservation post-cancel per example policy |
| Valid old hold | Valid `HELD` pre-cancel, cart unchanged | Permitted to initiate payment under old commitment |
| Spoofed timestamp | Send `requestedAt` pre-cancel on new request | Not treated as an old reservation |
| Expired hold | No payment attempt before deadline | Cannot be reused; released exactly once |
| Pending payment | `PAYMENT_PENDING` exceeds original `HELD` TTL | Not released based on old TTL alone |
| Cart edit | Modify items or values after holding offer | Cannot use old commitment on mismatched transaction |
| Success callback after cancel request | Gateway confirms capture while `CANCEL_PENDING` | Records real outcome and triggers refund workflow; never both reopens slot and keeps benefit |
| Duplicate callback | Replay same success event | Consumes reservation only once |
| Two event IDs, same effect | Both ask to release same reservation | `R` decrements only once |
| Budget release | `R = 300,000`, release 100,000 reservation | `R = 200,000`; retry stays `200,000` |
| Freed budget post-cancel | Release increases available budget | Does not issue new holds while campaign is `CANCELLED` |
| Stale schedule job | Cancel `SCHEDULED` then run old activation job | Does not transition `CANCELLED` back to `ACTIVE` |
| Paid order | Cancel campaign after order paid 900,000 | Preserves historical price and does not auto-claw back all benefits |
| Full order refund | Refund example order paid 900,000 | Total item refund does not exceed 900,000 |
| Line A refund | Refund only line with net paid 540,000 | Uses committed allocation; does not refund 600,000 original price |
| Pending points | Cancel order before maturity then run old job | Invalidated points are never granted |
| Spent points | Need 100 points clawed back with only 60 left | Records 40 deficit per policy; never falsely marks clawback complete |
| Crash after commit | Commit cancel before publishing event | Outbox recovers delivery; new-grant fence remains effective |
| External timeout | Unknown whether payment cancel succeeded | Remains in reconciliation state; does not guess to reopen entitlement |

### 15.1. State-model-based testing

Sequences can be generated from operations including:

~~~text
quote
reserve
cancelCampaign
startPayment
requestOrderCancellation
paymentSucceeded
paymentFailed
releaseReservation
requestRefund
refundSucceeded
reverseReward
retryPreviousCommand
deliverOldEvent
~~~

After each step, assert invariants instead of checking only HTTP statuses:

- No new reservations after the cancellation fence.
- Never two active or consumed uses violating per-customer limits.
- Budgets remain non-negative and within caps.
- Refunds never exceed eligible paid amounts.
- Each benefit is granted or clawed back at most the permitted number of times.
- Final states never regress from stale events.
- Pricing and benefit decisions trace back to snapshots and ledgers.

Specifically run opposing orderings: reserve before cancel vs. cancel before reserve; payment success before vs. after cancel request; expiration-job release racing payment start.

Never rely solely on random sleeps as proof in concurrency tests. Deliberately synchronize or force contention at the protected critical section to verify both branches meet cleanly.

### 15.2. Distinguishing HTTP outcomes from financial invariants

Two requests may both receive success responses without producing two effects: one may be the stored result of the prior execution.

Conversely, a timeout error does not mean the effect failed to happen. Tests must inspect campaign, reservation, budget, order, refund, and reward ledger records after retries or reconciliation.

## 16. Observability, auditing, and error recovery

### 16.1. Auditing cancel commands

Record:

| Data | Purpose |
| --- | --- |
| `tenantId`, `promotionId` | Identify exact scope |
| `actorId` and effective permissions | Prove actor was authorized |
| `operationId` and request fingerprint | Link retries and follow-up tasks |
| `previousState`, `newState`, version, `admissionEpoch` | Prove state transition |
| Server-side `cancelledAt` | Explain business timestamp |
| mode, `reasonCode`, `approvalId` | Explain policy and authority |
| Revocation target set or criteria | Bound emergency workflow scope |
| Completed, failed, and reconciliation-needed effects | Avoid equating command acceptance with all follow-up work complete |

Never log authentication tokens, webhook secrets, or plaintext secret codes into audits. For free-text reasons, bound length, sanitize control characters appropriately, and omit unnecessary sensitive data.

Cancellation must never delete its own audit. Later edits to reason fields, if permitted, must preserve change history.

### 16.2. Anomaly detection metrics

Signals worth tracking include:

- Reservations created bypassing the cancellation fence.
- Illegal state transitions or callbacks for already-released reservations.
- Same customer repeating hold, cancel, and reorder cycles.
- Negative budgets or discrepancies between ledger totals and summary counters.
- Multiple idempotency keys targeting the same business effect.
- Revocation or refund tasks stuck in `RECONCILE_REQUIRED` too long.
- Activation jobs or caches attempting to use stale versions post-cancel.
- Mismatches between captured funds, refunds, and order snapshot net paid totals.

High retries may stem from flaky networks or a failing consumer. Evaluate alongside states and traces to separate operational faults from abuse.

### 16.3. Periodic reconciliation and controlled remediation

Reconciliation can compare:

~~~text
Sum of HELD or payment-pending reservation amounts
    ↔ reserved budget

Sum of consumed discounts per policy
    ↔ consumed budget

Pending cancel or refund requests
    ↔ live provider status

Reward grants and clawback entries
    ↔ order business state
~~~

Specify explicitly which states enter each sum. In this example, refunds do not restore consumed budget, so a `REFUNDED` order retains its consumed discount history.

When discrepancies appear, create an authorized adjustment with a reason rather than directly editing summary figures to hide the origin. Support tools and data-fix scripts must preserve the same deduplication invariants and object-level authorization.

## 17. Applied exercises

### Exercise 1: Write an unambiguous cancellation contract

Initial request: “Cancel campaign immediately; handle customers currently checking out reasonably.”

Rewrite this into a policy answering:

1. Are quotes treated as honored commitments?
2. Which reservations are honored?
3. Where is the ordering decision point between reserve and cancel?
4. How long do unresolved payment attempts hold resources and how are they reconciled?
5. What does the API return once new grants are blocked while follow-up jobs remain unfinished?
6. Who may escalate from standard stop to emergency revocation?

### Exercise 2: Analyze a double-benefit vector

A system uses this flow:

~~~text
POST /orders/{id}/cancel
  set order = CANCELLED
  set coupon.used = false
  increase available budget
  send cancel request to payment gateway
~~~

Explain why calling the external gateway last fails to prove prior changes are safe. Redesign it to handle all three cases: gateway confirms cancelled, gateway confirms captured, and gateway returns no clear outcome.

Then introduce two concurrent cancel requests and one late success callback. Identify which records must be locked or conditionally updated.

### Exercise 3: Map compensation effects

An order has a 100,000 VND discount, 100 `PENDING` points, and an unshipped gift. The campaign is cancelled while the order stays valid.

First, explain why standard campaign cancellation does not automatically claw back these three benefits. Next, suppose the customer cancels the order and is approved: build a table for each benefit showing clawback condition, confirmation source, deduplication key, and failure handling.

### Exercise 4: Build a controlled race

Design two tests:

- Reserve holds the lock before cancel starts.
- Cancel commits before reserve checks the fence.

For each test, describe final states of the campaign, reservation, budget, and customer slot. Do not merely state “one request succeeds, one fails”; prove no benefit entitlement violates policy.

## 18. Key takeaways

Promotion cancellation requires an explicit contract defining the cancelled object, when new grants stop, and how existing commitments are treated. Cancelling a campaign, releasing reservations, cancelling orders, and issuing refunds are related operations with distinct state-transition conditions.

The server must enforce object-level authorization, guard reserve/cancel races at an authoritative point, and persist state alongside ledgers atomically. Caches, client-supplied timestamps, or a single “cancelled” flag cannot replace these controls.

Once external side effects exist, retryable compensation and reconciliation workflows are needed. Historical prices, quotas, points, and gifts must follow committed policy with an audit trail sufficient to explain every decision.
