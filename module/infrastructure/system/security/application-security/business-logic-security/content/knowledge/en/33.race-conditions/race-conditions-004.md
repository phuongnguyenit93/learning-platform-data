# Parallel state change race

## 1. Two individually valid actions can produce an illegal outcome

In the **Race Conditions** chapter of the business logic security module, a *parallel state change race* is a situation where multiple threads or requests concurrently inspect or modify related state, causing the final outcome to violate a rule that each thread believed it had checked properly.

For example, a fulfillment shipment is in `READY`. The customer may cancel while the shipment has not yet been accepted for dispatch; the warehouse staff may request dispatch while the shipment is still ready. Two actions run concurrently:

```text
Thread A: reads READY → accepts cancellation → releases inventory reservation.
Thread B: reads READY → accepts dispatch → sends request to warehouse system.
```

If both finish, the customer may have been canceled or refunded while the goods are still shipped. The final value of the `state` column might simply read `CANCELLED`, yet the dispatch effect has already escaped externally.

This is a business logic vulnerability even though both callers hold valid accounts. The issue is not merely "overwriting data"; the issue is two mutually exclusive actions both earning the right to produce an effect.

This lesson focuses on invariants, state machines, transactions, object-level permissions, idempotency, and testing concurrent execution schedules. Examples use Java and a transactional database illustratively without depending on a specific framework.

## 2. Distinguishing concurrency bugs often grouped together

| Phenomenon | Example | Invariant to protect |
|---|---|---|
| Lost update | Two threads save stale objects, later save overwrites earlier | Never lose valid changes or overwrite a further-advanced state |
| Check-then-act | Two threads both see `READY`, both perform action | Only an action still valid at the arbitration point is accepted |
| TOCTOU | Permission or state changes between check and use | Checked facts must remain valid across the decision boundary |
| Write skew | Two distinct requests both consume a shared resource | Shared invariant holds even if each individual record looks valid |
| ABA | State moves from `READY` to another state and back to `READY` | Old request must not apply to a new lifecycle merely because state name matches |
| Late callback | Worker returns outcome for a task already superseded | Outcome applies only to the matching intent, version, and processing cycle |

One mechanism may solve part of the problem while missing another. For instance, a unique constraint on idempotency keys prevents resending the same command; it does not arbitrate between a cancel command and a dispatch command with two different keys.

## 3. Write invariants and define the arbitration point

For the shipment example, assume the business chooses the rule: from the same ready state and version, only one branch—cancellation or dispatch acceptance—may be accepted.

| Code | Invariant |
|---|---|
| R1 | One shipment must not accept both normal cancellation and dispatch from the same `READY` version |
| R2 | Every state transition must follow a valid edge with appropriate object-level permissions |
| R3 | A command targeting an old version must not silently carry over to a new version |
| R4 | Shipment state, inventory reservation, command result, and related intent/outbox must commit consistently within the chosen boundary |
| R5 | Only the winner of the decision may create the corresponding intent |
| R6 | Retrying the same intent creates no extra effect; different commands remain subject to state preconditions |
| R7 | Stale workers or late callbacks must not overwrite the current processing cycle |
| R8 | An unknown outcome must not be interpreted as "no effect" for blind re-execution |
| R9 | Shared-resource invariants hold even when commands target two different shipments |

### 3.1. The decision point must have real meaning

You can choose the transaction commit transitioning `READY → DISPATCH_REQUESTED` as the point where the system accepts a dispatch request, and the transaction commit transitioning `READY → CANCELLED` as the point accepting a normal cancellation.

The two transactions must be arbitrated so both cannot commit for the same source version. After dispatch acceptance, cancellation must follow a different workflow if permitted by business rules; never overwrite directly to `CANCELLED`.

"First request to arrive" must be clearly defined if used in product requirements. User clicking first, HTTP arriving at a proxy first, and transaction committing first are three different moments. If the system uses database arbitration order, describe outcomes by that order rather than promising button-click priority the architecture does not guarantee.

### 3.2. Final state alone does not prove safety

After a race, checking only `state IN ('CANCELLED', 'DISPATCH_REQUESTED')` is insufficient. You must inspect state transition history, reservations, command receipts, intents, and external effects.

A `CANCELLED` state can still hide a dispatch command already sent before being overwritten. Safety rules must prevent or coordinate effects, not just pick a final label.

## 4. Design the state machine before handling exceptions

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> READY: Eligible and reservation succeeded
    READY --> CANCELLED: Cancellation accepted
    READY --> DISPATCH_REQUESTED: Dispatch request accepted
    DISPATCH_REQUESTED --> DISPATCHING: Warehouse accepted processing
    DISPATCHING --> SHIPPED: Confirmed dispatched/handed to carrier
    DISPATCH_REQUESTED --> RECONCILING: External outcome unknown
    DISPATCHING --> RECONCILING: Execution confirmation lost
    RECONCILING --> SHIPPED: Reconciliation confirmed shipped
    RECONCILING --> DISPATCH_FAILED: Confirmed unable to complete
```

This diagram illustrates part of the lifecycle; edits, retries, or stopping dispatch require distinct business edges. Never create a generic "any state → client-sent state" route.

| Command | Source state | Accepted outcome | Additional conditions |
|---|---|---|---|
| `CANCEL_READY_SHIPMENT` | `READY` | `CANCELLED` | Cancel permission; matching version; dispatch not yet accepted |
| `REQUEST_DISPATCH` | `READY` | `DISPATCH_REQUESTED` | Dispatch permission; reservation still valid; valid delivery data |
| `CONFIRM_DISPATCH_ACCEPTED` | `DISPATCH_REQUESTED` | `DISPATCHING` | Outcome from trusted source, matching dispatch intent |
| `CONFIRM_SHIPPED` | Appropriate awaiting-confirmation state | `SHIPPED` | Matching intent; verified and deduplicated outcome |
| `RECONCILE_DISPATCH` | `RECONCILING` | Outcome per evidence | Do not guess from timeout; authorized/valid reconciliation source |

Named commands separate actions and permissions far more clearly than a `PATCH /shipments/{id}` endpoint allowing arbitrary edits to a `status` field.

## 5. Why naive protections usually fail

### 5.1. Checking and then saving a stale entity

```java
// Unsafe example lacking an arbitration mechanism.
Shipment shipment = repository.find(id);
if (shipment.state() == READY) {
    warehouseClient.dispatch(shipment);
    shipment.setState(DISPATCH_REQUESTED);
    repository.save(shipment);
}
```

The cancel flow can change state after `find` but before `dispatch`. The warehouse call already produced an effect before the database decided who won. A failed `save` afterward cannot undo the network call.

### 5.2. Adding `@Transactional` alone

A transaction groups database changes into one commit unit, but does not by default serialize every read-check-write sequence. You need an arbitration mechanism matching the invariant and actual isolation level.

Two transactions can still both read an old state without locking, conditional updates, or an equivalent mechanism. External calls outside the database also do not roll back with a Java transaction.

### 5.3. In-memory locks in a single instance

`synchronized`, mutexes, or lock maps within one process coordinate only threads passing through that exact process. Other instances, workers, or admin tools may not participate.

Distributed locking mechanisms also require proper expiration, ownership, and fencing rules. Having "acquired a lock with TTL" cannot be treated as a guarantee that every data store will reject stale workers.

### 5.4. Incrementing version only when changing state name

If a shipping address or reservation is edited in a child table without changing the root version, an old command may still pass the version check. Versions must cover changes affecting action meaning or preconditions, or those dependencies must have their own checked versions/locks.

## 6. Approach A: lock the object then decide inside the transaction

A pessimistic locking flow can look like:

1. Authenticate subject, tenant, and command.
2. Protect necessary permission facts under the system's consistency mechanism.
3. Lock the shipment by tenant and ID.
4. Detect already-committed replay; do not re-execute effects.
5. For a new command, check source state, version, and object-level permissions.
6. Lock the reservation and related resources in a consistent order.
7. Check current invariants, apply state transition and internal changes.
8. Save command result, audit, and outbox in the same transaction.
9. Commit before letting a worker run external protocols.

In this model, the second thread must wait on the shipment record. When allowed to proceed, it evaluates the already-arbitrated state rather than using a pre-read entity.

Locks must be held only during the short transaction containing the decision and changes, not while calling warehouse APIs or waiting for user confirmation. Edit/cancel/worker paths updating the same object must follow compatible locking mechanisms and ordering.

### 6.1. Permissions can also change concurrently

Locking the shipment does not automatically lock memberships, delegations, or policies. If the requirement is that a committed permission revocation must block subsequent action acceptance, permission-change flows and action flows need an appropriate shared arbitration mechanism.

You can use permission guards, lock related facts, or use a version protocol with clear guarantees. A guard is correct only when every path altering permissions participates; a stale role read from cache does not become current permission simply because the shipment is locked.

Do not let a worker's service account expand permissions on behalf of the requester. Distinguish infrastructure authority to execute jobs from business authority granted to and still valid for the principal per policy.

## 7. Approach B: conditional updates and compare-and-set

For simple state transitions, arbitration can use a conditional update. Illustrative SQL, to be adapted to actual schema and database:

```sql
UPDATE shipment
SET state = 'DISPATCH_REQUESTED',
    version = version + 1,
    active_dispatch_id = :dispatch_id
WHERE tenant_id = :tenant_id
  AND id = :shipment_id
  AND state = 'READY'
  AND version = :expected_version;
```

The cancel flow also updates conditional on source `READY` and matching version:

```sql
UPDATE shipment
SET state = 'CANCELLED',
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :shipment_id
  AND state = 'READY'
  AND version = :expected_version;
```

Only updating exactly one row counts as winning the state transition. In a database engine properly arbitrating conditional updates, both branches cannot win for the same source version.

If the updated row count is 0, never overwrite state with an unconditional statement. Handle it as failing to win the transition: the object may have changed, the command may be stale, or the object is invisible in the tenant. Reveal details only after appropriate view-permission checks.

### 7.1. Updating state is not the whole transaction

The SQL above does not check reservations, permissions, expiration, or cross-table conditions. If the winner must update a reservation and emit an outbox record, all must sit within a consistent transaction boundary. If later steps fail before commit, do not leave the state changed on its own.

The loser must not create an intent or call the warehouse. An internal ID may be prepared prior to contention, but only the winner's committed intent may be executed.

### 7.2. ABA: same state name, different lifecycle

```text
At read time: READY, version 17.
Later: READY → another processing step → READY, version 19.
Old command: requests dispatch based on version 17.
```

Checking only `state='READY'` can accept the old command. Checking version or a processing-cycle identifier prevents treating two occurrences of `READY` as the same precondition.

Version must update or be checked alongside invariant references whenever data affecting decisions changes. Do not silently rewrite `expectedVersion=17` to 19 to make a stale intent succeed.

## 8. Java pseudocode: state transition and intent write in the same commit

The example below chooses the shipment-locking approach. This is pseudocode to demonstrate responsibilities, not copy-and-run code.

Assumptions:

- Shipment, reservation, command ledger, audit, and outbox reside in the same transactional database.
- Paths changing permissions and related data follow compatible guard mechanisms and lock ordering.
- `command.kind()` is a server-permitted action enum, not an arbitrary state name from the client.
- Action permission checks are separated from source state checks so replay can return a receipt without re-executing.
- Additional inventory changes, if any, are also locked and written in this transaction per matching invariants.

```java
TransitionReceipt handle(
        AuthenticatedPrincipal principal,
        VerifiedTenantContext tenant,
        ShipmentCommand command) {

    return transactions.required(() -> {
        AuthorizationContext authority = authorization.protectCurrentFacts(
            principal, tenant, command.kind());

        Shipment shipment = shipments.lockByTenantAndId(
            tenant.id(), command.shipmentId())
            .orElseThrow(NotFoundException::new);

        access.requireActionPermission(principal, shipment, command.kind(), authority);

        CommandClaim claim = commandLedger.claimOrLoadWithinTransaction(
            tenant.id(), principal.id(), command.kind(),
            command.idempotencyKey(), fingerprints.forCommand(command));

        if (claim.alreadyCommitted()) {
            return claim.authorizedReceipt();
        }

        shipment.requireVersion(command.expectedVersion());
        transitions.requireAllowedSource(shipment.state(), command.kind());

        Reservation reservation = reservations.lockForShipment(shipment.id());
        businessRules.requireTransitionAllowedNow(
            shipment, reservation, command.kind(), serverClock.instant());

        ShipmentState before = shipment.state();
        ShipmentState target = transitions.targetFor(command.kind());

        reservation.applyAcceptedAction(command.kind());
        shipment.moveTo(target);
        shipment.incrementVersion();
        reservations.save(reservation);
        shipments.save(shipment);

        if (command.kind() == REQUEST_DISPATCH) {
            DispatchIntent intent = intents.recordUniqueDispatchEffect(
                shipment.fulfillmentOperationId(), shipment.id(),
                shipment.version(), claim.operationId());
            outbox.appendDispatchRequested(intent);
        }

        audit.appendTransitionCommitted(
            principal, tenant, shipment,
            before, target, claim.operationId());

        TransitionReceipt receipt = receipts.from(shipment, claim.operationId());
        commandLedger.complete(claim, receipt);
        return receipt;
    });
}
```

`protectCurrentFacts` is a hypothetical domain responsibility: protecting required permission facts inside the decision boundary. It is not a standard Java API name and must not be implemented by reading a stale role and pretending permissions are locked.

`claimOrLoadWithinTransaction` must arbitrate using an appropriate database mechanism and detect the same key with a different fingerprint. If a constraint error renders the transaction unusable, roll back and handle in a valid transaction; do not keep writing in a failed transaction.

`recordUniqueDispatchEffect` binds the intent to a stable dispatch effect identifier. Relying solely on uniqueness by retry count or technical version does not automatically prevent duplicate dispatches. If the business allows multiple shipments/waves, each wave needs its own controlled operation identifier.

If the transaction rolls back, reservation, state, receipt, and outbox all have no effect. If commit succeeds but the response is lost, retrying the same command can retrieve the stored receipt. No direct warehouse calls happen before the transaction decides the winner.

## 9. Idempotency, conflicts, and retries

### 9.1. Two distinct problems

```text
Same command resent:
  → idempotency to avoid creating extra effects.

Two different commands racing for state:
  → state machine + lock/CAS to arbitrate acceptance conditions.
```

A cancel command and a dispatch command with different keys are not duplicates. Both still must compete for the same source conditions. Conversely, locking rows without idempotency leaves clients unsure whether the prior attempt committed when responses are lost.

Idempotency keys should be partitioned by tenant, principal, and action. Fingerprints must include shipment ID, expected version, and fields altering semantics. Same key with a different target, action, or payload is a conflict—never wrongly return the old request's receipt.

### 9.2. When is automatic retry safe?

| Situation | Appropriate behavior |
|---|---|
| Transaction definitely rolled back due to transient error | May retry up to a limit after re-loading and re-checking conditions |
| Another party already moved to an exclusive branch | Return state conflict; never overwrite the winner's result |
| Related content or version changed | Require review or follow explicitly defined retry rules |
| Same command already committed | Return receipt per current permissions, do not repeat effect |
| Same key with different payload | Reject idempotency conflict |
| Timeout after commit command | Reconcile command ledger/state from authoritative source |
| External warehouse outcome unknown | Reconcile by intent/effect ID before deciding to resend |

Technical retries must not turn an old intent into a new intent. For example, a user canceling order version 17 may not know that the address, fees, or terms changed in version 18. Do not silently bump the version in the request.

### 9.3. Do not reconcile from a potentially stale read

If the database committed but the client lost the response, reading a lagging replica may not show the command result yet. That does not prove the operation failed to occur.

The reconciliation path needs read guarantees appropriate for the next decision. If the outcome cannot yet be determined, keep an unknown status or report reconciling; never tell the user to invent a new key to "retry just in case".

Replay must still check permission to view the current result. Knowing a key or operation ID is not proof of authorization to read order details.

## 10. Multiple objects and shared invariants

### 10.1. Reservations must move together with shipment decisions

If canceling updates only the shipment without releasing the reservation, the system may needlessly lock stock. If releasing the reservation commits before the cancel decision, dispatch could proceed against a nonexistent reservation.

When data shares one database, transition shipment and reservation states in the same transaction. Lock objects in a consistent order across all workflows, such as permission guard → shipment → reservation → inventory rows ordered by sorted key.

Exact order depends on the model, but never let one flow hold stock waiting for shipment while another holds shipment waiting for stock without a mitigation strategy. Deadlocks can still occur in complex systems; handle aborted transactions with whole-unit retries when still valid.

### 10.2. Two different shipments can still race for the same stock

Each shipment is properly locked, yet both need the last unit of inventory. Locking shipments individually does not protect the shared quantity.

If dispatch eligibility depends on a shared inventory pool, arbitrate at that resource via locks, conditional updates, or an equivalent invariant-protection mechanism. A pre-transaction `available > 0` check is insufficient.

If a reservation truly reserved stock before the order entered `READY`, you must prove that reservation was atomic and that cancel/dispatch flows cannot consume the same reservation in two mutually exclusive ways. Simply naming a table `reservation` does not create that guarantee.

### 10.3. Dependencies outside the aggregate

Shipping addresses, profile status, or ownership may reside in separate tables. You can use an immutable snapshot accepted for the action, check dependency versions, or lock them as required by business rules.

Do not assume the root version covers all dependencies if child-table updates exist that do not update the root version. Stronger transaction isolation levels also do not replace clearly identifying which facts affect invariants and handling transaction conflicts.

## 11. Stale workers, late callbacks, and resurrected states

### 11.1. Workers must not save entire stale snapshots

A worker reads a shipment at version 17, runs a slow task, and calls `save` on the full entity holding `state=READY`. Meanwhile, the order was canceled or moved to a new processing cycle. The stale save can resurrect the old state or overwrite newer data.

Workers must send a specific command/result tied to the matching intent and version/cycle. The backend validates the transition edge and identifiers before applying. Avoid saving whole entities from stale snapshots.

### 11.2. Leases and fencing tokens

An expired lease only tells the coordinator it may reassign work. The old worker may still be running. A fencing token or monotonically increasing epoch distinguishes the current processing attempt from old ones, but the actual data writer must verify the token atomically.

For instance, recording results may simultaneously require matching `active_dispatch_id`, `worker_epoch`, version, and source state. Checking the epoch once at job start does not stop an old worker from writing after processing authority changed.

If the effect hits an external system, fencing works there only when the target system participates in checking or a gateway enforces equivalent guarantees. A token sitting in application logs does not stop the warehouse from executing a stale call.

### 11.3. Old callbacks can contain evidence of real effects

A callback mismatched with the current cycle must not arbitrarily alter current state. However, if the callback reveals goods were actually dispatched, do not simply discard it and claim no effect occurred.

Record external evidence under the original intent, deduplicate callbacks, and route to reconciliation. Separate "preventing overwrites to current state" from "ignoring old effects that actually happened".

Callbacks must be authenticated per integration protocol and contents verified. A `shipmentId` or `success=true` in a payload alone is insufficient to mark `SHIPPED`.

## 12. The boundary between database and external systems

### 12.1. What does an outbox protect?

Writing an outbox in the same transaction as the decision prevents losing send intent after database commit. It also stops the race loser from leaving behind commands outside the transaction.

Yet relays can redeliver if acknowledgments are lost. The warehouse system must handle idempotently by stable effect identifier or provide appropriate lookup/reconciliation mechanisms.

You cannot conclude "goods were dispatched only once" purely from seeing one row in the outbox table. You must protect intake, execution, and response handling at the system producing the actual effect.

### 12.2. Canceling after dispatch acceptance is a different business operation

Once `DISPATCH_REQUESTED` commits, the normal cancel endpoint must not flip the order straight to `CANCELLED` and release the reservation as if no intent existed.

If business policy permits halting dispatch, build a stop-request workflow: identify the intent, send the appropriate request, track responses, and handle cases where stopping is no longer possible. Never display fully canceled while the warehouse might still ship the goods.

Even if the worker checks state right before the network call, a window still exists between check and external effect. Stronger guarantees require an arbitration protocol at the target system; never treat one final check as proof every distributed race is eliminated.

### 12.3. Compensation is not rolling back the past

If goods were handed to the carrier, changing database state does not bring goods back to the warehouse. You may need recall, return, or another business adjustment with its own permissions, invariants, and deduplication identifiers.

Never delete the command ledger or rewrite history to "start over from scratch". Doing so destroys evidence of accepted effects and can open paths to duplicate execution.

## 13. Testing races under controlled schedules

Set up a shipment in `READY`, version 17, a valid reservation, and two principals with appropriate permissions. Test through the real service/transaction stack used in production, not merely an in-memory Java object.

### 13.1. Minimal schedule

| Step | Cancel flow | Dispatch flow |
|---|---|---|
| 1 | Prepare version 17 command | Prepare version 17 command |
| 2 | Both allowed into contention zone | Both allowed into contention zone |
| 3 | Attempt to win transition | Attempt to win transition |
| 4 | One commits; other waits/loses per mechanism | Must not bypass winner with stale snapshot |
| 5 | Verify outcome, reservation, receipt, intent, outbox | Do not check final state alone |

With CAS, place a barrier after reading stale data and before conditional update to prove both try on version 17. With row locks, place coordination points appropriately so one holds the lock while the other waits; do not force both past a barrier after acquiring the same exclusive lock, or the test can hang itself.

Two truly independent transactions and connections are required. A test accidentally sharing a transaction or using a single-connection pool may fail to produce the schedule under test. Avoid relying on random `sleep` delays as primary evidence.

### 13.2. Properties that must hold

- Only one direct branch from the same `READY`/version is accepted for commit.
- The loser creates no dispatch intent and does not release reservations contrary to the winner's outcome.
- Version and state transition history accurately reflect the decision.
- If cancel wins, no committed dispatch outbox exists for the losing command.
- If dispatch wins, normal cancel does not report fully canceled.
- Retrying the same command creates no extra decisions or effects.

### 13.3. Scenario matrix

| Scenario | Outcome to prove |
|---|---|
| Cancel and dispatch on same source/version | Two exclusive branches never both accepted |
| Reverse which side locks/commits first | Both orderings obey state machine |
| Two dispatch requests, same idempotency key | One effect accepted, matching receipt |
| Two dispatch requests, different keys | Cannot bypass source conditions to create extra dispatch |
| Same key, changed shipment or version | Payload conflict detected, no wrong receipt returned |
| Address edit or reservation racing with dispatch | Versions/dependencies checked per policy |
| Old `READY` vs new cycle's `READY` | Old command blocked by version/cycle |
| Permission revoked before acceptance point | Subsequent action blocked per committed permission mechanism |
| Two instances handling same shipment | Arbitration holds outside one process |
| Error after state change before commit | State, reservation, receipt, and outbox stay consistent |
| Lost response after commit | Reconciles outcome; no new key created to re-trigger effect |
| Relay delivers duplicate messages | Target/reconciliation creates no out-of-contract effect |
| Warehouse executes but response times out | Keeps unknown outcome and reconciles by effect ID |
| Stale worker writes after epoch bump | Write point rejects unauthorized outcome |
| Late callback reports effect occurred | Does not wrongly overwrite state; recorded as evidence and reconciled |
| Two shipments needing last stock unit | Shared inventory invariant remains protected |
| Cross-tenant user alters shipment ID | Cannot alter state or leak metadata |

Inject errors before commit, after commit before response, after sending messages, and after the warehouse creates an effect. These failure points drive different retry decisions; a mock always failing before creating an effect cannot test unknown-outcome handling.

## 14. Audits and observing contention outcomes

Audits should capture tenant, subject, action, shipment ID, source/target state, expected version, committed version, command/operation ID, effect ID, and worker epoch when applicable.

Clearly distinguish:

```text
TRANSITION_ATTEMPTED
TRANSITION_DENIED
TRANSITION_CONFLICT
TRANSITION_COMMITTED
DISPATCH_EFFECT_CONFIRMED
DISPATCH_OUTCOME_UNKNOWN
```

`TRANSITION_COMMITTED` does not confirm goods shipped. `TRANSITION_CONFLICT` does not mean the caller lacked permission. Contention reasons, permission denials, and system errors must be separated for investigation and accurate responses.

Committed events should be recorded within the matching transaction. Rejected or rolled-back attempts need a log path that does not vanish with the business transaction. Do not log integration credentials, tokens, or full recipient details.

Monitor conflict counts on the same object, repeated retries with multiple keys, illegal edge transitions, intent-mismatched callbacks, and reconciliation lag. High conflict rates may signal client bugs or abuse; even a single effect violating the state machine may require serious investigation.

During investigation, correlate state history with commands, reservations, and intents. Timestamps across multiple services do not automatically form an absolute order; use versions, linked IDs, and verified commit points to reconstruct outcomes.

## 15. Design exercise

A system lets customers cancel an order while `READY`, while warehouse staff can click "Ship order". Both endpoints read the entity, check state, then `save`. The dispatch endpoint calls the warehouse right before saving; the cancel endpoint releases the reservation and sends a success email. The system runs three instances and workers auto-retry on timeouts.

Redesign it to satisfy:

1. Cancel and dispatch cannot both win from the same source version.
2. Updates to shipment, reservation, command result, and intent/outbox never diverge after failures.
3. Stale commands never apply to new content or a new `READY` cycle.
4. Retries and duplicate messages never create extra dispatch effects.
5. Canceling after dispatch acceptance goes through a workflow with honest outcomes.
6. Old workers/callbacks never overwrite current state, yet real-effect evidence is still reconciled.
7. Two shipments competing for the last item preserve inventory invariants.

A suitable solution chooses the transaction commit as the acceptance point; locks the aggregate or uses conditional CAS; protects related dependencies; uses a command ledger and stable effect IDs; writes outbox in the same commit; and designs a reconciliation protocol with the warehouse.

A satisfactory design must be able to answer: **"What arbitrates two mutually exclusive changes, and why can the loser no longer create a business effect?"** The answer must reside in transition conditions, transactions, and execution protocols—not merely in the final state value.
