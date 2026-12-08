# Discount reversal: reversing discounts safely upon cancellation or refund

## Objectives and scope

Discount reversal is the process of adjusting or offsetting the effect of a discount when the original transaction is cancelled, returned, refunded, or modified under published policy. In business logic security, the goal is to preserve the proper relationship between money captured, goods retained, discounts enjoyed, and promotion usage entitlements.

A "reverse discount" operation can touch multiple ledgers: order discount allocations, monetary refunds, voucher usage counts, campaign budgets, and multi-party funding shares. Each ledger has its own rules. Changing voucher status does not equal refunding money; refunding money does not automatically equal re-granting a voucher.

This lesson sits within application business rule protection: designing invariants, state machines, object-level authorization, transactions, idempotency, and testing paths users might abuse.

After this lesson, you will be able to:

- Distinguish releasing a reservation from offsetting a recorded promotion redemption.
- Calculate refund limits from the original transaction and stored discount allocations.
- Design voucher re-grant rules without creating extra uses outside policy.
- Handle duplicate requests, concurrent requests, and unknown refund outcomes.
- Build logic attack test scenarios for reversal flows.

## 1. Clarifying what is being reversed

### 1.1. Four operations commonly conflated

| Operation | Meaning | Example |
| --- | --- | --- |
| Release reservation | Drop a hold when the promotion was never formally consumed | Payment window expires, returning a held voucher slot |
| Reverse redemption | Record that a prior promotion usage has been offset | Full cancellation of a paid order under a policy allowing use restoration |
| Refund payment | Return part or all of captured funds | Customer returns an item whose post-discount price was 80,000 VND |
| Restore entitlement | Restore or re-issue a promotion usage right | Granting a replacement entitlement linked to the reversed redemption |

There are also campaign budget adjustments or merchant funding reconciliations. These are secondary effects and must not be inferred automatically from an API named "reverse discount".

An API flipping `coupon.used = false` cannot express the cases above. If a voucher is shared across a campaign, such a flag can also reopen the promotion for the wrong person or erase usage history across many orders.

### 1.2. Business reversal differs from transaction rollback

Database rollback cancels uncommitted changes within a transaction. Once money has been captured through a payment system or an entitlement has been used in another transaction, resetting a few columns cannot rewind the entire world.

Instead, record an explicit compensating action with an ID, reason, and link to the original record:

~~~text
Redemption R1: voucher V1 used on order O1
Adjustment A1: offsets part or all of R1 due to order refund
Entitlement E2: replacement right created from A1, if policy permits
~~~

History `R1` continues to exist. That lets the system explain who benefited, why an adjustment occurred, and where the new entitlement originated.

## 2. Foundational example: refunds must tie to actual captured funds

Consider an order containing only merchandise, with no tax, shipping fees, or mixed payment methods:

~~~text
Pre-discount price:   1,000,000 VND
Order discount:         200,000 VND
Captured amount:        800,000 VND
~~~

If the customer cancels the entire order after payment capture, the refund for this transaction is at most 800,000 VND, minus any amounts already refunded or held for other refund requests. Never refund 1,000,000 VND and also restore a 200,000 VND voucher merely because a UI displays "original price".

If policy permits restoring the promotion, that is a separate decision. Restoring an entitlement may be valid, yet never increases the refundable money from the original transaction.

When an order includes taxes, fees, points, wallet balances, or gift cards, separate each component. Money a customer deposited into a wallet differs in nature from a promotional discount. Never dump everything into a `discount` field and apply one shared refund formula.

## 3. Lock down policy before writing APIs

No single discount reversal policy fits every business model. Security lies in consistently enforcing the chosen, published policy.

### 3.1. Minimum decision matrix

| Scenario | Money handling | Promotion handling to specify |
| --- | --- | --- |
| Order expires, unpaid | No refund occurs | Release hold if entitlement was not consumed |
| Payment authorized but uncaptured | Void authorization per payment state | Release or offset per redemption recording milestone |
| Captured, full order cancelled | Refund remaining refundable captured funds | Whether to restore entitlement; conditions and expiration |
| Partial item return | Compute from accepted returned item units | Keep or adjust benefit; typically do not restore full use yet |
| Store fails to deliver | Refund unfulfilled portion | Whether restoration policy differs from customer-initiated cancellation |
| Request rejected or confirmed refund failure | Do not record success | Do not reopen entitlement prematurely; release hold under right conditions |
| Provider outcome unknown | Hold pending-verification status | Do not treat timeout as failure or success |

A "once per customer" campaign must answer clearly: does cancelling an order restore that use? If yes, what is the limit on restoration cycles or anti-abuse conditions? A cancel-and-rebuy loop can comply with "only one active order" while still violating "subsidize only once".

### 3.2. Threshold eligibility after returns

Suppose a promotion gives 100,000 VND off orders from 500,000 VND. A customer buys 600,000 VND and returns 400,000 VND. There are at least two ways to handle this:

1. Preserve original discount allocations: refund the post-discount price of the returned items.
2. Recalculate promotion eligibility on the retained items per published return policy.

The second approach can yield a smaller refund than the first. The system must retain sufficient policy versions to explain the outcome; never silently apply current campaign configuration to old orders.

If the amount to claw back exceeds what can be deducted from this refund, do not turn the refund amount negative and automatically charge extra. A dedicated process authorized by policy and permissions is required, or automated processing must stop for review.

In the calculation examples below, assume policy preserves original allocations. This is an illustrative assumption, not a mandatory rule for all services.

## 4. Persist enough data to enforce rules

### 4.1. Entities and roles

| Entity | Critical data |
| --- | --- |
| Order pricing snapshot | Prices, quantities, currency, policy version, taxes/fees, and discounts at order lock |
| Discount allocation | Allocation of each discount source per line item or item unit |
| Redemption | Beneficiary, original order, campaign version, amount or uses consumed |
| Return claim | Item units requested, accepted, and processed for return |
| Refund operation | Order, original payment transaction, amount, status, reason, deduplication key |
| Reversal ledger | Signed offset entries linked to original allocations or redemptions |
| Entitlement | Promotion usage right and lineage of any restored entitlement |
| Outbox / inbox | Outbound tasks and received events for safe retry handling |

One need not create the exact number of tables above. What matters is that data captures distinct responsibilities with stable linking keys.

A single `reversed = true` on the order is usually insufficient for multiple partial returns. Conversely, a flag per item unit can help if policy processes each unit at most once; it still needs links to the refund and execution status.

### 4.2. Snapshots must be server-generated

At order lock, the server persists verified pricing data. In a refund request, the customer submits only the items to return and a reason. Fields like the following are not authoritative sources:

~~~json
{
  "orderId": "O1",
  "items": [{"orderItemId": "I1", "quantity": 1}],
  "claimedRefundAmount": 1000000,
  "claimedDiscountAmount": 200000,
  "restoreCoupon": true,
  "originalPrice": 1000000
}
~~~

The server may ignore or reject out-of-schema monetary and entitlement fields. Never use them to compute refund amounts, choose entitlement owners, or bypass approvals.

Order and line-item identifiers must also be verified. A valid `orderItemId` belonging to a different order must not be accepted merely because it exists in the database.

## 5. Invariants that must always hold

The formulas below apply to a single payment capture transaction in the same currency, excluding payment disputes. If chargebacks or external adjustments exist, incorporate those obligations into the reconciliation model rather than treating the entire amount as still refundable.

### 5.1. Refund monetary invariants

Let:

- `C`: successfully captured and refundable amount of the original transaction.
- `F`: sum of confirmed successful refunds.
- `P`: sum of amounts currently held for active refund requests, including unknown-outcome requests.
- `x`: new refund amount being considered for acceptance.

~~~text
C >= 0
F >= 0
P >= 0
F + P <= C

Reserve for x only when:
x > 0 and F + P + x <= C
~~~

This check must run alongside the reservation write inside a transaction or equivalent atomic mechanism. Reading the balance, checking in application code, and writing in another transaction opens a race allowing two requests to both exceed the limit.

Transaction-level caps alone are insufficient. Individual item units or claims also need their own bounds so the same item cannot be refunded twice while still staying under the order total.

### 5.2. Discount allocation invariants

Under a preserve-allocation policy:

~~~text
Sum of discounts allocated to units = original discount of corresponding scope
0 <= unit discount <= eligible price of that unit
Unit post-discount price = pre-discount price - allocated discount
~~~

If multiple discount layers exist, store application order and each layer's contribution. Never arbitrarily sum percentages. Total offsets against an allocation must never exceed the recorded amount, even across multiple partial refunds.

Taxes and fees require separate allocation policies. Never derive tax obligations simply by subtracting discounts from list prices.

### 5.3. Entitlement and budget invariants

- A restored entitlement must derive its owner from the original transaction, never from the request body.
- Each restoration trigger creates at most the number of entitlements permitted by policy.
- Restoring from the same source repeatedly must return the existing result or be rejected.
- Never mark the original redemption as "never used"; history must remain traceable.
- If budget is returned per policy, total budget returned never exceeds the consumed share of the corresponding source.
- Releasing a hold and refunding consumed budget are two distinct transitions; never apply both to the same usage share.

Add unique constraints on business keys such as `(source_redemption_id, restoration_kind)` when each redemption may be restored at most once per kind. For multi-part restorations, lock the source record and cap the total; a simple unique constraint cannot protect summed amounts on its own.

## 6. Computing partial refunds from committed allocations

### 6.1. Two-line-item example

An order has two eligible lines:

| Line | Pre-discount price | Allocated discount | Post-discount price |
| --- | ---: | ---: | ---: |
| A | 700,000 | 140,000 | 560,000 |
| B | 300,000 | 60,000 | 240,000 |
| Total | 1,000,000 | 200,000 | 800,000 |

If the customer returns A, the merchandise refund is 560,000 VND, prior to separately specified components. The customer keeps B with its allocated 60,000 VND benefit.

If returning A immediately re-issues a full 200,000 VND voucher, the customer both keeps the benefit on B and receives a full new entitlement. This can be a vulnerability if policy only permits restoration once the entire original transaction is reversed.

Offsetting 140,000 VND in the discount ledger does not mean the customer receives an extra 140,000 VND in cash. That is an adjustment to the returned item's benefit; the merchandise refund already reflects the post-discount price.

### 6.2. Rounding must be fixed down to the refundable unit

Three identical items, 100,000 VND each, share a total discount of 100,001 VND. One valid integer allocation is:

| Unit | Discount | Post-discount price |
| --- | ---: | ---: |
| U1 | 33,334 | 66,666 |
| U2 | 33,334 | 66,666 |
| U3 | 33,333 | 66,667 |
| Total | 100,001 | 199,999 |

A deterministic allocation method:

1. Compute weighted shares by eligible price using exact arithmetic.
2. Take the integer floor in the currency's smallest unit.
3. Distribute remainders using a stable rule, such as largest fractional remainder then unit ID.
4. Persist the result; subsequent returns read back that persisted allocation.

Never divide evenly and round independently on each refund. Nor let clients arbitrarily pick remainders. If individual units lack IDs, the server must deterministically select and mark allocated shares by quantity under lock.

Use integers in smallest currency units or fixed-scale decimal types. Avoid binary floating-point numbers for summing money and enforcing bounds.

## 7. Use separate state machines with linked conditions

Do not use a single status field to represent return claim, refund payment, and voucher state. A return claim might already be approved while the payment gateway is still processing; money and promotion entitlements cannot necessarily move to final states yet.

Example refund operation states:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Accept and reserve refund capacity
    PENDING --> SUCCEEDED: Refund confirmed successful
    PENDING --> UNKNOWN: Outcome undetermined
    PENDING --> FAILED_CONFIRMED: Confirmed not refunded
    UNKNOWN --> SUCCEEDED: Reconciled as successful
    UNKNOWN --> FAILED_CONFIRMED: Reconciled as definitively failed
~~~

`PENDING` covers accepted work without a final outcome yet. `UNKNOWN` indicates insufficient evidence to determine external effects. Both hold `P` inside the refund cap.

### 7.1. State transition conditions

| Transition | Conditions and effects |
| --- | --- |
| Create `PENDING` | Valid claim, authorized, within cap; reserve refund money and corresponding item units |
| `PENDING → UNKNOWN` | Timeout, disconnect, or inconclusive result; continue holding capacity |
| `PENDING/UNKNOWN → SUCCEEDED` | Reliable evidence for the exact refund operation; move reserved money to refunded |
| `PENDING/UNKNOWN → FAILED_CONFIRMED` | Evidence the operation did not refund and cannot execute late; release held capacity |
| `SUCCEEDED → SUCCEEDED` | Read existing result, produce no extra side effects |
| Final state → prior state | Forbidden merely due to late or replayed events |

An HTTP error code or timeout does not prove money was not refunded. Even if staff must reopen an operation, reopening must bind to the same operation and verified external state.

If cancelling prior to dispatch is supported, ensure the task was genuinely never dispatched and no worker can still send it after releasing holds. Deleting an outbox row while a worker already read it provides no such guarantee.

### 7.2. Promotion entitlement states

A simple model might use:

~~~text
RESERVED → CONSUMED
RESERVED → RELEASED
CONSUMED → PARTIALLY_REVERSED → FULLY_REVERSED
~~~

This tracks promotion usage, not payment state. Not every business needs all of these states.

If restoration is allowed only after full cancellation completes, grant conditions could be:

~~~text
All eligible units have been accepted for return or cancellation
AND required refunds are confirmed successful
AND no related obligations remain pending
AND original redemption policy permits restoration
AND no restoration entitlement exists yet for this trigger
~~~

A store might opt for early re-issuance in some cases. If so, explicitly model the pre-issued entitlement, its usability conditions, and rollback handling if the refund flow fails. Never merely swap the condition from "refunded" to "request received".

## 8. Secure processing flow from API to payment system

### 8.1. Authentication and object-level authorization

An authenticated request can still target the wrong order. The server must check:

- Order belongs to the tenant or store the principal is authorized to manage.
- Customers request only for their own orders; staff need permissions matching refund type and store scope.
- Line items belong to the exact order, exact seller in multi-seller orders, and within remaining returnable quantities.
- Delivery status, return window, and approval steps satisfy policy.
- Permissions to "approve refund", "execute refund", and "restore entitlement" are checked where each effect occurs.

Hiding UI buttons does not protect APIs. If workflow requires approval, the execution endpoint must validate an active approval record for the exact object and amount. Changing amounts or return items after approval must invalidate the old approval or require a new version to be approved.

Even when returning the result of an old idempotency key, verify permission to read that operation. Deduplication keys are not proof of ownership.

### 8.2. Transaction to create a refund operation

The pseudocode below illustrates validation and write boundaries. Function names denote responsibilities to implement, not any specific framework API.

~~~text
requestRefund(actor, orderId, command, idempotencyKey):
    requireValidShape(command)
    fingerprint = canonicalFingerprint(orderId, command)

    begin transaction

        order = lockOrder(orderId)
        authorizeRefundRequest(actor, order)

        previous = findIdempotency(
            tenant = order.tenantId,
            actor = actor.id,
            operation = "REQUEST_REFUND",
            key = idempotencyKey
        )

        if previous exists:
            requireSameFingerprint(previous, fingerprint)
            commit
            return authorizedResult(previous)

        claim = lockApprovedReturnClaim(command.claimId)
        requireClaimBelongsToOrder(claim, order)
        requireApprovalMatchesCurrentClaim(claim)
        requireClaimIsNotAlreadyBoundToAnotherRefund(claim)

        source = lockOriginalPayment(order, command.paymentReference)
        requireSourceBelongsToOrder(source, order)

        units = lockReturnableUnits(claim)
        amount = calculateFromStoredAllocations(units, order.policySnapshot)
        requireMoneyCurrencyMatches(amount, source)
        requireUnitsNotAlreadyReservedOrRefunded(units)
        requireWithinPaymentLimit(source, amount)
        requireReversalWithinOriginalAllocations(units)

        operation = insertRefund(
            sourcePayment = source.id,
            claim = claim.id,
            amount = amount,
            status = PENDING
        )

        reserveRefundCapacity(source, operation)
        reserveUnitsAndReversalAllocations(units, operation)
        bindClaimToRefund(claim, operation)

        insertIdempotencyMapping(idempotencyKey, fingerprint, operation)
        insertOutbox("SUBMIT_REFUND", operation.id)
        appendAudit("REFUND_ACCEPTED", actor, operation)

    commit

    return operation
~~~

Key requirements of the example:

- All relevant write paths, including admin tools, obey the same locking discipline and invariants.
- Locking the order serializes operations on that order in this model; resources shared across orders still require separate protection.
- Locks or conditional updates must cover both reserved monetary capacity and reserved item quantities.
- Database constraints prevent one claim from spawning two refunds even if the client rotates idempotency keys.
- If lock ordering spans multiple resources, use a consistent order to reduce deadlocks; transaction retries must preserve business identifiers.
- For orders paid via multiple payment transactions, split refunds by source and enforce each source's limit. Order-wide total limits do not replace per-source limits.

Conditional updates or optimistic locking can replace pessimistic locks provided limit checks and effect writes are atomic. A read before the transaction does not meet that requirement.

### 8.3. Calling external services via outbox

Never hold database locks across network waits. The local transaction persists the operation, holds, and outbox first; a worker processes the job after commit.

~~~text
Local transaction
    └─ Refund PENDING + reserve capacity + outbox

Worker
    └─ Submit refund request using stable operation identifier

Response / callback / reconciliation
    └─ Transaction finalizing outcome + reversal ledger + restoration conditions
~~~

If a worker crashes after the payment service accepts the request but before saving the response, retries must reuse the exact same external refund identifier. Rely on deduplication and status-query capabilities actually supported by the provider, including key retention windows.

An outbox does not itself create "exactly-once execution" at the provider. It prevents losing committed intents; target-side deduplication, status polling, and reconciliation handle external side effects.

If the provider lacks reliable deduplication, never automatically create a new refund simply because the first attempt received no response. Keep the unknown state and transition to verification before deciding the next step.

### 8.4. Finalizing outcomes and recording reversals

Upon confirmed success:

~~~text
begin transaction
    authenticate and reconcile event with provider, account, and operation
    lock operation and related records
    if operation already SUCCEEDED:
        record event seen if needed; create no extra side effects
    if valid state transition:
        move reserved money from P to F
        mark item units as refunded
        record reversal matching exact original allocations
        evaluate entitlement and budget restoration conditions
        persist local effects and audit
commit
~~~

If entitlements live in the same database, they can be created with a unique constraint in this transaction. If managed by another service, write an outbox task with a stable business key; the receiver must deduplicate and verify origin. Until complete, track pending restoration status separately.

Deduplicating by `provider_event_id` helps but is insufficient: providers may emit multiple events with different IDs for the same refund. Operation state-transition guards and business keys must still prevent double reversals.

Late events must not regress `SUCCEEDED` to `PENDING` or release capacity as a failed refund. If final data conflicts, log and reconcile rather than guessing based on event arrival order.

## 9. Two-layer idempotency

### 9.1. Request layer

A key is typically scoped to tenant, principal, operation type, and client-sent key. Store:

~~~text
scope
idempotency_key
request_fingerprint
refund_operation_id
created_at
~~~

Fingerprint is computed from normalized business fields, such as order, claim, claim version, and request scope. The server still calculates money itself. Never let JSON property ordering or irrelevant metadata change key semantics.

Response contracts should be clear:

| Subsequent call | Outcome |
| --- | --- |
| Same key, same payload | Return same operation and current status |
| Same key, different payload | Reject conflict, e.g. HTTP 409 |
| New key, same already-bound claim | Return existing operation per contract or reject; never create another refund |
| Different principal guessing the key | Still must pass authentication and object-level authorization |

After idempotency cache retention expires, claim, item, and capacity invariants must still hold. Never rely on key TTL to protect a transaction that might be replayed days later.

### 9.2. Business-effect layer

Customers may intentionally rotate keys on every call; staff may act through another admin channel. Therefore locks and limits independent of requests are required:

- Which refund operation a claim is already bound to.
- Which item units are held or refunded.
- How much of an original allocation remains reversible.
- Which restoration entitlements a source redemption has already spawned.
- How much refundable capacity remains on a payment transaction.

Idempotency prevents replaying one intent into multiple effects. It does not decide whether a new intent is valid.

## 10. Abuse paths to proactively block

### 10.1. Refunding list price while keeping the discount benefit

**Action sequence:** buy with a voucher, request refund at list price or tamper with the amount field in the request.

**Flaw:** trusting client data or using current prices instead of the committed snapshot.

**Guard:** recalculate on the server from stored allocations, enforcing monetary and item limits. Checking only the order total can still over-refund one item and leave too little to refund remaining items.

### 10.2. Restoring vouchers immediately upon request submission

**Action sequence:** submit a return request, receive restored voucher, spend it on another order, then cancel the return request.

**Flaw:** treating return intent as proof the original transaction was reversed.

**Guard:** bind entitlement issuance to a well-defined business milestone; if early issuance is chosen, model and bound pre-issuance risk explicitly.

### 10.3. Splitting refunds to multiply entitlements

**Action sequence:** return items one by one in a multi-item order; each callback reopens a full voucher.

**Flaw:** treating every refund as an independent trigger to restore a full use.

**Guard:** aggregate reversed amounts on the original redemption; lock restoration source and check full-reversal or proportional rules per policy.

### 10.4. Two concurrent requests both reading stale capacity

Suppose 100,000 VND remains refundable. Two different requests for 70,000 VND each both read the balance before writing. Checking only in memory lets both succeed for a total of 140,000 VND.

**Guard:** atomically check and reserve capacity. Once one request holds 70,000 VND, the next sees only 30,000 VND available, even before the first completes at the payment gateway.

### 10.5. Exploiting timeouts to issue a second refund

**Action sequence:** provider accepted the refund, API timed out, system released capacity and created a new operation on user retry.

**Flaw:** equating "unknown" with "no side effect".

**Guard:** retain `UNKNOWN` status, query the same operation and external identifier, and hold capacity until a sufficiently certain conclusion is reached.

### 10.6. Buying over threshold then returning most items

**Action sequence:** add items to exceed a voucher threshold, then return the extra items.

**Flaw:** system lacks an explicit post-refund threshold policy, or different endpoints apply different rules.

**Guard:** define policy and persist versions; compute refunds identically across customer APIs, admin tools, and background jobs. If the business lets buyers retain allocated benefits, that is accepted by design rather than automatically an attack.

### 10.7. Loop of using and cancelling single-use promotions

**Action sequence:** use a per-customer limited promotion, cancel order to restore, repeat to hold promo slots or farm spawned gifts.

**Flaw:** restoring uses without considering secondary benefits and the purpose of campaign limits.

**Guard:** enforce cycle limits, execution milestones, and eligibility rules per policy. Check gifts, reward points, or bundled subsidies if they could survive cancellation. Rate limiting only slows traffic; it does not replace this rule.

## 11. Edge cases requiring dedicated design

### 11.1. Orders discounted to zero dong

Free orders can still consume promotion uses, inventory, or budget. Cancelling such orders may require reversing records and restoring entitlements even with no money to refund.

The `x > 0` condition in the invariants applies when creating a monetary refund. Do not use it to block all return or cancellation flows on zero-payment orders. Process cancellations, reversals, and entitlements per business logic; never fabricate a fake refund transaction just to trigger callbacks.

### 11.2. Expired vouchers

A restored entitlement may keep its original expiration date, receive a new validity window per policy, or not be restored at all. That decision must be documented and explainable.

Never reset the original voucher to active indefinitely. If the campaign has stopped, a replacement entitlement must not bypass campaign limits unless policy permits.

### 11.3. Multi-seller or multi-sponsor orders

A discount may be funded by the marketplace, store, or partner. On return, reversals must follow original allocations and funding sources rather than returning the whole order discount to an arbitrary budget.

Likewise, staff of store A must not refund items or restore entitlements for store B's portion merely because both belong to one parent order ID.

### 11.4. Editing prices or promotions after order lock

Every post-lock change requires an identifiable adjustment and clear precedence rules. If a refund already reserved against an old snapshot, price edits must not silently shift the basis beneath that operation.

Lock the pricing version per operation or require recalculation and re-approval before dispatch. Never rewrite history to make past refunds look as though they were computed under new prices.

## 12. Logic attack testing

Tests must traverse business processing paths and verify final persisted data. Checking only HTTP 200 or 409 does not reveal whether unintended refunds, entitlements, or budget inflation occurred.

### 12.1. Scenario matrix

| Scenario | Observed outcome required |
| --- | --- |
| Cancel before capture | Releases exact hold, makes no refund call |
| Full cancel of 1,000,000 VND order with 200,000 VND discount | Total refund <= 800,000 VND; entitlement follows exact policy |
| Return A in two-line example | Merchandise refund 560,000 VND; no full entitlement granted if ineligible |
| Return units in different orders | Total refund matches fixed allocations; never inflated by re-rounding |
| Tamper amount and restore flag in body | Does not alter server-calculated values or bypass authorization |
| Use line item from another order | Rejected; changes no state or balances |
| Customer or staff accessing wrong tenant | Cannot read or execute out-of-scope operations |
| Bypass approval step | Creates no refund command or restored entitlement |
| Modify claim after approval | Old approval cannot execute new contents |
| Same key, same payload | Same operation; single refund and single set of side effects |
| Same key, different payload | Conflict; writes no extra hold |
| Different key, same claim | Does not create a second refund |
| Two valid claims racing for same capacity | Only total within limit is reserved |
| Two requests both returning same unit | At most one request holds or refunds that unit |
| Replayed callback or different event ID for same refund | Never increments refund, reversal, or entitlement twice |
| Worker crash after provider accepts command | Retries same operation, creates no independent refund |
| Timeout followed by late success | Holds capacity while unknown; finalizes success once |
| Stale event arrives after `SUCCEEDED` | Never downgrades status or releases money again |
| Partial refund followed by remaining refund | Sum of reversals equals original; restores at exact milestone up to allowed count |
| Confirmed definitive refund failure | Releases exact hold; records no success or invalid restoration |
| Zero-dong order | Handles cancellation and entitlements without fake monetary refunds |
| Restoring expired voucher | Obeys chosen validity window and policy version |
| Re-call after idempotency retention expires | Claim and allocation invariants still prevent duplicate effects |
| Campaign config changed after purchase date | Old orders use original snapshot or recorded adjustments |

### 12.2. Designing meaningful concurrency tests

To test the 100,000 VND limit with two 70,000 VND requests, coordinate two threads close to the check-and-reserve point and let them contend. After both finish, query balances and operations.

Outcomes to prove:

~~~text
Sum of holds + sum of refunds <= captured amount
No item unit belongs to two active refunds
No two restored entitlements share the same single-use source trigger
No reversal exceeds original allocation
~~~

Do not rely on adding a random sleep and hoping a race occurs. Tests should control synchronization points or at least run coordinated contention so the race genuinely executes.

### 12.3. State-sequence testing

Beyond isolated cases, build sequences:

~~~text
purchase -> discount -> pay -> request partial return
-> receive duplicate callback -> retry request -> return remainder
-> reconcile -> attempt using restored entitlement
~~~

Check invariants after every step rather than only at the end of the sequence. Under a preserve-allocation policy, different ways of splitting a set of items across multiple refunds must sum to the same total for that set. If a campaign has per-return fees or order-dependent rules, model that expectation explicitly rather than applying this property mechanically.

These tests also uncover admin paths or background jobs that bypass logic enforced by customer APIs.

## 13. Auditing and reconciliation to catch missing effects

Every operation should trace back to the order, claim, payment capture, redemption, and original allocation. Audit records log actor, action, reason, policy version, before/after states, and provider identifiers where applicable.

Questions the data must answer:

- Why did the customer receive this exact amount?
- Which item units have been refunded, and which are held?
- Under which condition was a voucher re-issued and where was it spent?
- Which funding share had budget returned?
- Which operations took external effect yet remain unfinalized internally?
- Are any internal refunds mismatched with the provider or have pending entitlement reversals?

Periodic reconciliation identifies stalled operations, status mismatches, orphaned holds, and incomplete restorations. Fixing discrepancies must go through identifiable, deduplicated, audited business actions. Never directly update balances or re-enable vouchers merely to make numbers look balanced.

## 14. Design self-review

Before considering a discount reversal flow ready for implementation, verify:

1. Is the system releasing holds, offsetting redemptions, refunding money, or re-granting entitlements at each step?
2. Which data source determines amounts and who is authorized to approve?
3. Are original order prices, allocations, and policies stored with enough granularity for partial returns?
4. Which invariants are atomically protected by transactions and data constraints?
5. Does changing idempotency keys create extra effects for the same claim?
6. When the provider executed an action yet the response was lost, how does the system hold limits and verify?
7. Can entitlement restoration milestones be exploited before cancellation or return finishes?
8. After multiple partial refunds, can total money, total reversals, and created entitlements all be explained?

A sound design traces every effect from the original transaction to compensating records, preserves limits under duplicate or concurrent operations, and defines a clear path for unknown outcomes.
