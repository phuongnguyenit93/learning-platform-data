# Compensation action: compensating actions in distributed business workflows

## 1. When multiple local transactions cannot roll back together

An ordering workflow may span multiple services: order, inventory, payment, and shipping. Each service commits its data in a separate transaction. If the final step fails, transactions already committed in earlier services do not automatically roll back with it.

For example, the system has held two products and captured 600,000 VND, yet shipping confirms it rejects creating a shipment. To cancel the order properly under business rules, the system must handle the captured funds and the held inventory.

**A compensation action is a new business operation intended to settle or offset the effect of an earlier operation that already occurred.** Refunding captured funds and releasing an active reservation are two examples. A compensating action has its own transaction, preconditions, execution permissions, and failure modes.

In Business Logic Security, the compensation path is also an attack surface. Attackers may request a refund twice, release already-consumed inventory, change the payout recipient, or exploit timeouts to trigger compensation for an operation that is still proceeding.

Therefore, Distributed Consistency must be approached through business invariants, state machines, object-level authorization, local transactions, and idempotency. The goal is to bring the workflow to a valid state or an explicitly managed exception state, not merely invoke functions named "undo."

## 2. Distinguishing compensation from rollback and retry

| Concept | Meaning | Limitations |
|---|---|---|
| Transaction rollback | Cancels uncommitted changes within a managed transaction scope | Does not recover money already processed by an external system |
| Forward operation retry | Retries the same intent to finish a missing step or fetch the outcome | Must not create a new side effect per attempt |
| Compensation action | Creates a new business effect to handle an existing effect | Can fail, depends on current preconditions, and does not always restore original state |
| Reconciliation | Determines ground truth when party states mismatch or outcomes are unknown | Does not automatically execute all corrective actions |

If a wallet-credit transaction did not commit and rolled back, there is no wallet credit requiring a compensating debit. If a capture at the payment gateway succeeded, rolling back an internal database does not return funds to the customer; a valid refund flow is needed.

Compensation is not necessarily a mathematical inverse. A capture and a refund may differ in timing, fees, and processing conditions. An already-sent email cannot be "unsent"; shipped goods do not return to the warehouse merely by incrementing a counter. Effects that cannot be directly reversed may require return workflows, adjustments, or exception handling.

Do not erase original effect history to pretend it never happened. Compensation records should reference the original effect, reason, and the principal or policy that authorized compensation.

## 3. Running example: cancelling an order after shipping rejects

Hypothetical workflow:

1. Order Service creates order `ord_77`, finalizing total amount 600,000 VND.
2. Inventory Service creates reservation `res_77` for two products.
3. Payment Service captures funds, recording payment `pay_77`.
4. Shipping Service rejects the shipping step with a definitive contractual outcome.
5. The coordinator initiates cancellation and compensation plan `cp_77`.

In the main scenario, there is evidence that the shipping step was rejected and no shipment needs to be kept. If it only timed out, shipping status must be resolved first or handled under an approved risk policy; never equate a timeout with a rejection.

```mermaid
sequenceDiagram
    participant O as Coordinator
    participant I as Inventory
    participant P as Payment
    participant S as Shipping
    O->>I: Hold stock, reservation res_77
    I-->>O: HELD
    O->>P: Capture funds for ord_77
    P-->>O: pay_77 captured successfully
    O->>S: Create shipment
    S-->>O: Definitive rejection
    O->>O: Finalize cancellation plan cp_77
    O->>I: Compensate: release res_77 if still HELD
    I-->>O: Hold-release outcome
    O->>P: Compensate: refund amount belonging to pay_77
    P-->>O: Outcome or refund-pending status
    O->>O: Complete cancellation once required obligations are confirmed
```

The order of releasing holds before refunding in the diagram merely illustrates one plan. Real designs must consider dependencies and policy: confirming shipment cancellation first may be required, or prioritizing customer refunds per SLA. There is no universal rule that compensating in reverse order is always safe.

If two actions are independent under the designed invariants, they may run in parallel. If one action depends on the outcome of another, the plan must preserve that dependency, including across retries.

## 4. Write invariants before writing compensation functions

For the example above, key invariants include:

```text
Successfully refunded amount + budget reserved for unresolved refund commands
    <= amount actually permitted to be refunded on that payment.

Only release quantities belonging to the reservation of the exact order, tenant, and product.

A reservation must never be both consumed for shipment
and released as still-held stock.

One logical compensation action must not produce multiple effects due to retries.

An order may only be marked cancelled with obligations fulfilled
when the corresponding end conditions are actually confirmed.
```

Monetary limits must respect exact business categories. If the system supports multiple partial refund types, adjustments, or disputes, a corresponding total and budget model is needed—never lump every movement into an arbitrary sum.

Authorization conditions must also be clear: who may request cancellation, which coordinator may issue compensation commands, which service has authority to execute them, and which objects may be modified. A message arriving from a trusted service is insufficient to prove every amount or ID inside it is valid.

Values such as captured amount, currency, beneficiary, and reservation quantity must be taken from or verified against trusted data of the original effect. Do not recalculate order price from the current price table and use that price to refund an older payment.

## 5. Every compensation action needs a business contract

A compensation contract should specify:

| Component | Question to answer |
|---|---|
| Original effect | Which specific capture, reservation, or decision is being compensated? |
| Preconditions | Which states, permissions, and reasons permit compensation? |
| Scope | Which tenant, order, customer, integration account, and environment does it belong to? |
| New effect | Exactly which data or external system will change? |
| Deduplication identity | Which retries count as the same action? |
| Final outcome | What evidence confirms compensation finished or is unnecessary? |
| Unknown state | When must the system query, wait, or reconcile? |
| Exceptions | If compensation cannot follow the plan, who handles it and by what process? |

For example, `releaseReservation(res_77)` does not mean always incrementing stock by two units. It means inspecting the specific reservation and creating a release effect only if that hold is still eligible for release.

Similarly, `refundPayment(pay_77)` does not mean transferring 600,000 VND to an account chosen by the caller. It must determine how much remains refundable under the authorized plan and send to the beneficiary permitted by the payment's rules. Any exception changing the payout destination requires a separate controlled process.

If the payment was only authorized (held) rather than captured, the appropriate effect may be voiding the authorization instead of refunding a capture. The compensation contract must distinguish these states according to actual payment mechanics.

## 6. Identities: one logical action, multiple attempts

A plan may contain:

```text
saga_id = saga_77
compensation_plan_id = cp_77

inventory_action_id = ca_release_77
payment_action_id = ca_refund_77

attempt_id = changes on each attempt
```

`payment_action_id` stays unchanged across timeouts or worker restarts. `attempt_id` only traces individual attempts and must never serve as the unique identifier of the refund effect.

An action record may include:

```text
CompensationAction
  tenant_id
  action_id
  saga_id
  plan_id
  action_type
  original_effect_id
  intent_fingerprint
  authorization_reference
  processing_state
  business_result_id
  created_at
  updated_at
```

The fingerprint covers the fields defining intent, such as original effect, compensation type, amount, currency, and authorized allocation share. Same action ID with a different fingerprint must be a conflict; never overwrite the old action and execute new contents.

A unique constraint on action ID within the right tenant prevents retries of the same action from repeating. Constraints or budgets per original effect are still needed: an attacker may rotate the action ID to re-submit compensation requests.

If each reservation has at most one release effect, you can enforce uniqueness on the reservation plus action type. If a payment legitimately allows multiple partial refunds, do not mechanically apply "one refund per payment" uniqueness. Instead, identify each authorized refund allocation and protect the total amount.

Message event IDs also do not replace action IDs. Two different messages can both request executing `ca_refund_77`; message inbox deduplication and effect deduplication handle two separate responsibilities.

## 7. Protecting inventory release with atomic state transitions

In this simple model, reserving decreases `available`; releasing a hold increases `available` back without creating extra physical stock.

A safe compensation flow can look like:

```text
BEGIN TRANSACTION

action = reserveOrFindCompensationActionAtomically(command)
if action already completed:
    verifySameIntentAndCurrentAccess(action, command)
    return savedResult(action)

reservation = loadReservationForUpdate(command.reservationId)
requireTrustedCancellationAuthorization(command, reservation)
requireSameTenantOrderAndReservation(command, reservation)

if reservation.state == HELD:
    quantity = reservation.trustedQuantity
    changeStateConditionally(HELD, RELEASED)
    increaseAvailableStockAtomically(reservation.sku, quantity)
    recordReleaseEffectWithBusinessUniqueness(reservation)
    markCompensationCompleted(action)

else:
    classifyExistingReservationOutcomeWithoutIncreasingStock()

COMMIT
```

This is pseudocode, not a standard API or runnable SQL. The state transition, available quantity, effect record, and action outcome must be written in the same transaction when they share a database.

If the reservation was already released earlier and records confirm the exact effect, retries can receive the result without creating a new effect. If the reservation was already consumed for shipment, never increment `available` as if goods were still in the warehouse. Transition to shipment cancellation, returns, or exception handling reflecting reality.

Reservation auto-expiration paths and order cancellation paths must share the same invariant. If both attempt to release, only one may transition the active hold to released and update available quantity accordingly. State, quantity, and effect evidence must remain consistent; never check status names alone and ignore data discrepancies.

## 8. Compensating refunds must jointly protect permissions, budgets, and ledger

For internal wallets and ledgers in the same database, the refund action can be finalized within a local transaction:

```text
actor = authenticateCallingServiceOrUser(command)
intent = parseAndNormalizeCompensationIntent(command)

result = inDatabaseTransaction:
    action = reserveOrFindActionWithUniqueConstraint(intent)

    if action has a completed result:
        requireSameFingerprint(action, intent)
        requireCurrentPermissionToReceiveResult(actor, action)
        return action.savedResult

    payment = loadOriginalPaymentForUpdate(intent.originalPaymentId)
    authorization = loadTrustedCompensationAuthorization(intent.planId)

    requireObjectPermission(actor, payment, authorization)
    requireAuthorizedPlanMatchesPaymentAndIntent(authorization, payment, intent)
    requireRefundStillAllowed(payment, authorization)

    amount = trustedAuthorizedRefundAllocation(authorization, payment)
    recipient = trustedRefundRecipient(payment)

    consumeRefundBudgetConditionally(payment, amount)
    refund = createRefundWithAuthorizedAllocationUniqueness(payment, authorization)
    creditRecipientAndWriteLedger(refund, recipient, amount)
    recordCompensationAudit(actor, authorization, payment, refund)
    appendOutboxWithStableIdentity(refund)
    saveCompletedActionResult(action, refund)

    return refund.receipt

# Only return success after the transaction has committed.
return result
```

Every update condition must be checked; zero matching rows or constraint violations must prevent the success branch from committing. If writing the ledger or crediting the wallet fails, uncommitted budget changes and success outcomes must roll back as well.

`loadTrustedCompensationAuthorization` does not mean trusting the message body verbatim. The service needs compensation authorization established by policy, bound to the exact plan, object, and required version. If authorization lives in another service, an explicit delegation and coordination mechanism must be designed; a local transaction does not automatically make remote permission changes take effect immediately.

The compensation path must not skip approval steps merely because a worker invokes it. An approved automatic compensation policy may substitute for per-case approval, yet policy preconditions, scope, and usage evidence must still be verified and recorded.

## 9. Compensating through external providers and unknown outcomes

If a refund executes at a payment gateway, the internal transaction does not span that HTTP call. A multi-step model is required:

1. In an internal transaction, create the refund action, reserve budget for the in-flight amount, and write outbox.
2. Worker sends the refund using a stable identity and provider-side idempotency key when supported.
3. Once a definitive outcome arrives, conditionally update the refund record, budget, and compensation action.
4. On timeout or lost response, retain an unknown state, query using verified identifiers, or reconcile.
5. Release held budget only when sufficient evidence exists and termination rules are met.

Do not generate a new action ID or key just because the previous call timed out. Do not issue another refund "to make sure the customer receives it." The provider may have processed the first attempt.

A `REFUND_REQUESTED` status or an acceptance response does not prove the customer received funds. Order status and user-facing messages must accurately reflect what is known, such as "cancelled, refund processing," if product policy allows separating those two milestones.

If the provider lacks sufficient deduplication or lookup support, an error gap remains that cannot be eliminated by an internal action table alone. Keep exceptions for reconciliation rather than claiming end-to-end exactly-once compensation without basis.

## 10. Do not compensate merely because a forward step timed out

Suppose a shipment creation request times out. There are at least three possibilities:

| Actual state of the forward step | Consequence for the compensation plan |
|---|---|
| Shipment not created; definitive rejection exists | Cancellation and compensation may proceed per policy |
| Shipment created but response was lost | Must account for shipment effect; do not release stock as if no shipment existed |
| Undetermined; request may still complete | Must resolve or coordinate cancellation; do not treat timeout as proof of no effect |

A single query returning "not found" also does not always prove no effect is in flight or awaiting commit. Understand the executor's data source, consistency model, and protocol.

The cancellation plan must handle the possibility of a forward step completing late. For example, the coordinator already moved to `CANCELLING`, yet a stale worker still holds the create-shipment command. Merely updating status in the coordinator's database does not stop the shipping service from accepting that command.

Parties must verify permitted state, plan version, ownership, or appropriate fencing at the effect-creation point. A version token works only if the receiver verifies its origin, stores it, and compares it per protocol. Do not trust an arbitrarily large version number sent by a caller.

If a late effect still arrives, record it and route it to a resolution workflow—never discard a success event simply because the saga was marked cancelling. Ignoring external truth can let goods keep shipping while the customer already received a refund.

## 11. State machines for individual actions and the whole workflow

An illustrative compensation-action state machine:

```text
PENDING -> RUNNING -> SUCCEEDED
                  -> RETRY_WAIT
                  -> UNKNOWN
                  -> MANUAL_REVIEW

RETRY_WAIT -> RUNNING
UNKNOWN -> SUCCEEDED / RETRY_WAIT / MANUAL_REVIEW
```

These transitions may occur only with corresponding evidence. `UNKNOWN -> RETRY_WAIT` must not happen merely because enough time elapsed; verify retrying is safe and preserve the exact effect identity.

For a cancellation plan with multiple actions:

```text
ACTIVE -> CANCELLING -> COMPENSATING -> COMPENSATED
                                     -> COMPENSATION_PENDING
                                     -> MANUAL_REVIEW
```

State names are illustrative. What matters is not collapsing "compensation requested," "compensation accepted," "compensation succeeded," and "outcome undetermined" into a single `CANCELLED` value when they carry different meanings for the system's obligations.

A plan may release inventory successfully while the refund remains unfinished. The already-compensated part does not need automatic re-execution; the remaining part must continue recovering. Saga completion must rest on business-defined end conditions, not merely the count of sent messages.

If automatic compensation fails too many times or hits unresolvable conditions, escalate to exception handling with full data. Do not mark success just to clear alerts or drain queues.

## 12. Retries, local transactions, inbox, and outbox

Within each participant, the local effect and the action-completion record should share a transaction when in the same database. If commit succeeds yet response or ACK is lost, redelivery retrieves the existing result instead of re-applying.

Inbox helps recognize already-accepted messages. Outbox durably records outbound tasks or events alongside business data. Both can still result in message redelivery; they must work alongside action IDs, business uniqueness, and conditional state transitions.

If a worker crashes before commit, uncommitted changes must roll back. If it crashes after commit but before ACK, retries must not create extra side effects. If connection drops during commit, keep the same identity to resolve rather than guessing failure.

Retries need limits, appropriate backoff, and failure classification. Transient errors can be retried; invalid permissions, currency mismatches, or already-consumed reservations usually require root-cause handling rather than repeatedly sending the same invalid command.

An expired lease does not prove the old worker stopped. Ownership enforcement and concurrency control are needed at write locations; for external effects, stable identities and external outcome recovery are also required. Do not rely solely on a cache flag to decide who may issue refunds.

## 13. Ways compensation paths are abused

| Abuse scenario | Protection layers needed |
|---|---|
| Re-sending the same compensation command repeatedly | Stable action ID, atomic registration, and outcome replay |
| Rotating action ID to refund the same payment again | Budgets and constraints bound to the original effect or authorized allocation |
| Modifying compensation amount or currency | Cross-check original data and authorized plan |
| Swapping payment or reservation of another tenant | Object-level authorization and trusted tenant mapping |
| Changing refund beneficiary | Beneficiary from original linkage or controlled exception workflow |
| Inducing timeout then requesting compensation while forward step runs | Outcome resolution, cancellation coordination, and late-effect control |
| Replaying release command after goods already shipped | State machine and return workflow instead of arbitrarily incrementing stock |
| Sending same action ID with different payload | Fingerprint verification and conflict rejection, never overwrite |
| Using a service with technical privileges to bypass business approvals | Explicit compensation policies, scope checks, and audit |
| Replaying old events to start a new compensation plan | Origin checks, deduplication, and current state-transition guards |

An authenticated message can still be stale or invalid for the current state. Service authorization, message integrity, and permission to execute the specific effect must be verified as distinct conditions.

## 14. Reconciliation and audit: knowing what remains unfinished

A compensation record must link the plan, original effect, compensation action, attempts, and external system outcomes. That enables answering which captures occurred, which refunds completed, which reservations were released, and which obligations remain open.

Reconciliation should rely on authoritative data: ledger, payment/refund records, reservations, shipping status, and external sources via trusted protocols. Do not inspect only a coordinator flag when a participant may have committed without delivering its notification.

When discrepancies are found, create or resume an authorized corrective action with a clear identity. Never directly edit balances, erase history, or create an unlinked compensation command just to make reports look balanced.

Useful metrics include backlog of compensation actions, age of unknown states, funds held awaiting resolution, fingerprint conflicts, and late effects arriving after cancellation began. Logs should exclude secrets or full sensitive payloads; do not use high-cardinality action IDs directly as metric labels.

Deduplication retention must accommodate retries, late messages, recovery actions, and obligation lifecycles. Deleting an action record does not make original or compensating effects disappear; invariants and durable business references must continue preventing over-compensation.

## 15. Compensation scenario test matrix

Tests must inspect real state and actual side effects, not just the coordinator's response.

| Scenario | Outcome to assert |
|---|---|
| Shipping definitively rejects after hold and capture | Compensation plan targets the exact reservation and payment |
| Sequential or concurrent calls with same action ID | At most one effect per logical action |
| Different message IDs with same action ID | No extra refund or hold release |
| Different action IDs for same refund allocation | Business constraints still block over-refunding |
| Same action ID with altered amount or target | Conflict rejected; original outcome preserved |
| Actor submits ID belonging to another tenant | Cannot read or mutate that tenant's effects unauthorized |
| Client modifies recipient or current price | Compensation stays bound to original data and authorized plan |
| Reservation release racing auto-expiration | Available quantity increases exactly once for that hold |
| Reservation release racing consumption for shipment | Valid ordering; never both ship and release the same stock |
| Worker crashes before local commit | No partial change treated as successful compensation |
| Worker crashes after commit before ACK | Retry retrieves outcome; no duplicate effect |
| Provider already refunded but response was lost | Preserve same identity, query or reconcile; no arbitrary new refund |
| Stock released yet refund status unknown | Plan status reflects the still-open obligation |
| Forward step completes late after cancel command | Record and handle late effect; never ignore business reality |
| Stale worker continues after lease expires | Cannot bypass ownership protocol or create duplicate effects |
| Compensation permission revoked or plan changed | New execution respects corresponding policy and version |
| Deduplication record expires then old command arrives | Invariants and original data still prevent over-compensation |
| Compensation cannot finish automatically | Exception has handling path; never marked false success |

For the order example, verify remaining held reservation quantities, consumed quantities, total captured and refunded amounts, held budgets, and shipping status. A saga marked completed is trustworthy only when those records satisfy the end conditions of the chosen policy.

## 16. Self-check questions

1. Why is compensation not a rollback of committed transactions?
2. When a forward step times out, what evidence is missing before deciding to compensate?
3. Why must each compensation attempt preserve the action ID while allowing a new attempt ID?
4. What mechanisms continue protecting if a caller rotates the action ID?
5. Why must a consumed reservation not be compensated by directly incrementing inventory?
6. When an external refund's outcome is unknown, why must the corresponding budget remain held?
7. When part of a plan has compensated while another part fails, how must the system represent the obligation?

Safe compensation design requires knowing exactly which effect is being compensated, who authorized it, whether current preconditions still hold, and what evidence confirms completion. Treating compensation as a full-fledged business operation restores consistency without opening paths to duplicate refunds, double-credited resources, or bypassed approvals.
