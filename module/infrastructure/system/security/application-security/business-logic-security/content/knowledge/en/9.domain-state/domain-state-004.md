# Terminal Domain State

## 1. A Terminal State Is a Lifecycle Commitment

An expired inventory reservation must not be reused to confirm a sale. A refund command that already succeeded must not be submitted as a new command merely because the client retried. A revoked decision must not come back to life when an old message arrives late.

These requirements relate to **terminal domain state**: an ending state within a defined business lifecycle. From this state, the object can no longer advance through the normal transitions of that same lifecycle.

In the **Domain State** chapter of **Business Logic Security**, terminal states must be treated as boundaries protecting entitlements and side effects. They establish which decisions are finalized, which rights have been consumed or terminated, and which actions are no longer permitted.

A label like `COMPLETED`, `FAILED`, or `CLOSED` in an enum does not create that boundary on its own. The system must enforce transition conditions, concurrency control, duplicate-effect prevention, and historical integrity.

After this lesson, you should be able to:

- Determine which states are truly terminal within the model's scope.
- Distinguish closing a lifecycle from immutability of all data or irreversibility of all effects.
- Prevent late requests and stale events from causing unauthorized transitions or creating new entitlements.
- Design concurrency handling at the moment an object closes.
- Test scenarios involving retries, expiration, compensation, and unknown outcomes.

## 2. Define Scope Before Calling a State Terminal

An object may finish one lifecycle while still remaining relevant to other workflows.

| Object and Scope | Potentially Terminal States per Policy | What Must Not Be Inferred |
|---|---|---|
| Inventory reservation | Consumed, released, expired | That the associated order cannot be returned or adjusted |
| Single refund execution attempt | Verified final success or final failure | That timeout equals final failure |
| Content approval request | Approved, rejected, or withdrawn depending on lifecycle | That every process treats "rejected" as uneditable and unresubmitable |
| Data export job | Completed, cancelled, or finally failed | That the output file persists forever or anyone can download it |
| Order | Closed under the defined order lifecycle | That separate return, dispute, or reconciliation workflows no longer exist |

A state is terminal only when the model explicitly states no normal transitions leave it within that scope.

If a rejected request can still be edited and resubmitted on the same object, `REJECTED` is not terminal in that model. If each submission is its own version or request, the old review round can terminate while a new one begins.

### 2.1. Separate Multiple State Dimensions When Needed

An order can concurrently hold:

~~~text
orderLifecycle: CLOSED
paymentStatus: CAPTURED
returnCaseStatus: OPEN
refundExecutionStatus: PENDING_RECONCILIATION
~~~

This can be a valid state if the lifecycles and relationships are clearly defined. A single `status` column used for everything easily creates wrong conclusions such as "the order is closed so refund reconciliation is no longer needed."

Each dimension needs an authoritative owner, transitions, and relevant invariants. Splitting into multiple columns does not guarantee correctness on its own: forbidden combinations must still be blocked.

### 2.2. Ending a Lifecycle Does Not Mean All Data Becomes Immutable

After a reservation has been consumed, the system might append a correlation ID or additional audit notes. That does not necessarily revive the reservation.

Separate:

- The finalized decision content and committed side effects.
- Supplemental metadata that does not alter the decision's meaning.
- A new authoritative business action, such as an adjustment or compensation.

Never allow a "edit notes" endpoint to simultaneously change quantities, owners, payment fields, or terminal status. Permitted field lists and write permissions must reflect this boundary.

### 2.3. Terminal Does Not Mean No New Real-World Events Can Happen

A payment recorded as succeeded may later face a reversal or dispute. A closed order may still generate a support request.

Represent new events via appropriate workflows and ledgers rather than rewriting history as if the earlier outcome never happened.

Conversely, if the system still does not know whether a command succeeded, declaring it terminal prematurely builds a false foundation for subsequent decisions.

## 3. Running Example: Inventory Reservation Lifecycle

Consider a reservation in tenant `T1`, reserving stock for customer `C42`:

~~~text
reservationId: R-42
tenant: T1
customer: C42
SKU: P1
quantity: 4
state: ACTIVE
expiresAt: server-determined timestamp
version: 7
~~~

Illustrative states:

| State | Meaning | Terminal in Reservation Lifecycle? |
|---|---|---|
| `ACTIVE` | Holds right to use 4 units | No |
| `CONSUMED` | Reservation was used to allocate stock to a specific order | Yes |
| `RELEASED` | Reservation was released per valid request | Yes |
| `EXPIRED` | Reservation was released under expiration condition | Yes |

`CONSUMED` here represents business inventory allocation; it does not assert physical shipment or payment capture.

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Reservation created
    ACTIVE --> CONSUMED: Valid confirmation while active
    ACTIVE --> RELEASED: Release per permission and policy
    ACTIVE --> EXPIRED: Valid expiration processing
    CONSUMED --> [*]
    RELEASED --> [*]
    EXPIRED --> [*]
~~~

There is no edge from `EXPIRED` back to `ACTIVE` in the base model. If the customer wants to reserve stock again, a new reservation checking current stock and permissions is required.

### 3.1. Invariants

~~~text
Only ACTIVE may be consumed or released in the base flow.
One reservation has at most one terminal outcome.
Consumption, release, and expiration must never collectively produce multiple effects.
Executed quantity and scope must match the authoritative reservation.
One reservation allocates only its authorized quantity to the right order.
Retries do not create extra holds or allocations.
Stale events never return a terminal state back to ACTIVE.
~~~

Each invariant must apply across every write path: APIs, workers, expiration jobs, batch processes, and admin tools.

### 3.2. Impact on Inventory Counters

Let:

- `A`: available quantity.
- `H`: held quantity.
- `C`: allocated quantity from consumed reservations.

In a closed model with no restocks, returns, or out-of-scope adjustments:

~~~text
A + H + C = K
~~~

When holding 4 units:

~~~text
A decreases by 4
H increases by 4
~~~

When consuming the reservation:

~~~text
H decreases by 4
C increases by 4
A unchanged
~~~

When releasing or expiring:

~~~text
H decreases by 4
A increases by 4
C unchanged
~~~

If both consumption and expiration paths apply their effects, the system could both allocate goods and return 4 units to available stock. A valid-looking final state label is insufficient if downstream counters or commands were applied twice.

## 4. Designing Conditions for Closing an Object

For each transition to a terminal state, specify all conditions clearly:

| Condition | Question |
|---|---|
| Actor | Who is authorized to execute or trigger it? |
| Scope | Do tenant, customer, SKU, and related objects match? |
| Source state | Is it still in a permitted source state? |
| Content | Do quantities, amounts, or recipients match the decision? |
| Time | At what point do expiration rules apply? |
| Side effects | Which records, ledgers, or commands must accompany it? |
| Concurrency | What guarantees only one transition wins? |
| Retries | How are repeated requests or messages handled? |

### 4.1. Expiration Time Must Have Clear Semantics

In this example, policy permits consumption if the server time checked under concurrency control is strictly less than `expiresAt`. At or after that point, no new consumption is allowed.

Expiration jobs can run late. A record still showing `ACTIVE` does not prove the reservation is still consumable. Time must also be checked per policy.

Conversely, a client clock reporting expiration does not automatically alter inventory counters. Release must be recorded consistently at the authoritative source.

Never promise a timestamp means "all services have updated simultaneously" if the architecture does not guarantee that. Specify where validity is decided and how other parties observe it.

### 4.2. Never Treat Terminal State as a Caller-Chosen Target Value

An API like:

~~~json
{
  "reservationId": "R-42",
  "state": "CONSUMED",
  "quantity": 400,
  "customerId": "C99"
}
~~~

must never assign those fields directly onto an entity and treat the operation as valid.

Use intent-based commands, such as requesting to consume a reservation for an order. The server loads the locked quantity, checks relationships, permissions, expiration, and source state.

The customer owning a reservation does not have authority to pick arbitrary outcomes or increase quantities. Ownership is one precondition; it does not replace other invariants.

## 5. Closing an Object Must Be Atomic with Local Effects

If `CONSUMED` is saved first and the process crashes before allocating stock, the reservation appears completed while the effect is missing.

If stock is allocated first and the process crashes before closing the reservation, retries can allocate again.

Within a single database model, keep related updates in the same transaction:

~~~text
verify permissions and preconditions
  -> atomically claim transition from ACTIVE to terminal outcome
  -> update held and allocated or available counters
  -> persist unique side-effect record
  -> write outbox if needed
  -> commit
~~~

Exact code ordering may vary, but never commit terminal state and local effects separately if invariants require them together.

A transaction annotation alone does not ensure concurrency safety. Use mechanisms such as row locking, conditional updates, or versioning consistently across every write path.

## 6. Controlling Concurrency at the Terminal Boundary

Two threads can read `ACTIVE` simultaneously:

~~~text
Flow A: customer confirms consuming the reservation.
Flow B: job processes expiration.
~~~

If checking and updating are separated, A may allocate goods while B returns the same quantity to available stock.

Only one party may win the right to execute a terminal transition. Options include:

- Lock the record, reload, and validate preconditions under the lock.
- Conditional update on source state and version.
- Optimistic locking, handling conflicts by re-evaluating.
- Other transactional models fitting the database and invariants.

### 6.1. Conditional Update Pattern

~~~sql
UPDATE reservation
SET state = 'CONSUMED',
    consumed_by_order_id = :order_id,
    closed_at = :accepted_at,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :reservation_id
  AND state = 'ACTIVE'
  AND version = :expected_version;
~~~

Proceed only if affected rows equal 1. Placeholders represent bound parameters.

This pattern illustrates state and version guards. It does not by itself resolve permissions, expiration, order relationships, or stock counters. Those must be checked under an appropriate consistency mechanism; the Java example below illustrates checking under locks.

If affected rows equal 0, never proceed to allocate stock or pretend the state update succeeded. Read or return outcomes per contract without leaking unauthorized objects.

### 6.2. Terminal State Must Not Be Overwritten by Stale Data

An object read while `ACTIVE` becomes stale once another transaction closes the reservation. An unguarded save can write `ACTIVE` along with stale fields back to storage.

Avoid full-entity update mechanisms that ignore authoritative version or state. Even an operation updating only notes must not accidentally overwrite changed lifecycle fields.

Inspect ORMs, direct SQL, batch jobs, and scheduled tasks. Guards present on only one path do not protect the lifecycle.

### 6.3. Lock the Right Shared Objects

Locking the reservation prevents two terminal outcomes on that same reservation if every path participates properly. It does not by itself stop two distinct reservations from exceeding total inventory or over-allocating beyond one order's demand.

Shared budgets and relationships also need atomic primitives or corresponding locks. When locking multiple records, use a consistent lock ordering and keep transactions brief to minimize contention.

On deadlock or conflict, retries must reload and re-evaluate current facts. Never reuse a pre-error `ACTIVE` conclusion.

## 7. Java Illustration: Consuming a Reservation and Closing the Lifecycle

The following is **architectural skeleton code**, not a standalone runnable application. It illustrates related data participating together in a local transaction. Repositories, authorization, and inventory primitives must be implemented per contract.

~~~java
record ConsumeReservationCommand(
        String reservationId,
        String orderId,
        String idempotencyKey) {}

record AllocationReceipt(
        String allocationId,
        String reservationState) {}

public AllocationReceipt consumeReservation(
        ActorContext actor,
        ConsumeReservationCommand command) {

    validateCommand(command);

    return transactions.required(() -> {
        var order = orders.lockByTenantAndId(
                actor.tenantId(), command.orderId());
        permissions.requireCanAccessOrder(actor, order);

        var reservation = reservations.lockByTenantAndId(
                actor.tenantId(), command.reservationId());
        permissions.requireMayConsumeReservation(actor, reservation, order);

        var scope = operationScopes.forReservationConsumption(actor);
        var replay = idempotency.claimOrReplay(
                scope,
                command.idempotencyKey(),
                fingerprints.forConsumption(command));

        if (replay.isPresent()) {
            return replay.get();
        }

        var now = serverClock.instant();
        reservation.requireActiveAndUnexpiredAt(now);
        order.requireCanAcceptReservation(reservation.snapshot());

        var allocation = allocations.createUniqueForReservation(
                reservation.id(),
                order.id(),
                reservation.stockKey(),
                reservation.quantity());

        inventory.consumeHeldOrThrow(
                reservation.stockKey(), reservation.quantity());

        reservation.consume(order.id(), allocation.id(), now);
        order.acceptAllocation(allocation);
        reservations.save(reservation);
        orders.save(order);
        outbox.appendReservationConsumed(allocation.id());

        var result = new AllocationReceipt(
                allocation.id(), "CONSUMED");

        idempotency.complete(scope, command.idempotencyKey(), result);
        return result;
    });
}
~~~

Mandatory contracts:

1. Actor and tenant are authenticated; relationships to both order and reservation are verified. Never trust client-supplied owners or quantities.
2. Both repositories genuinely protect records inside the transaction. Other flows use compatible lock ordering; no write path bypasses guards.
3. Permission checks before replay protect reading the outcome. They must not be conflated with state preconditions meant only for fresh execution, because the first execution validly transitioned the state.
4. `claimOrReplay` enforces scope, fingerprint, and uniqueness constraints, handling key-reuse with different payloads as well as concurrent requests. Aborted transactions must complete rollback before rereading or retrying.
5. Current time is captured after concurrency control on the reservation, then applied per the example's validity rule.
6. `requireCanAcceptReservation` checks matching SKU, demand, scope, and order state. Owning both objects does not prove the caller may pair them.
7. `createUniqueForReservation` prevents one reservation from producing extra allocations outside policy. A unique constraint provides data-layer protection, not merely a Java existence check.
8. `consumeHeldOrThrow` updates counters consistently on shared storage, not just an in-memory object.
9. Allocation, counters, terminal state, order, outbox, and idempotency result commit or roll back together.
10. If the reservation is already terminal and this is a fresh request, the example flow refuses to create a new effect. APIs may offer reading the current result or an equivalent idempotent contract if explicitly designed.

Never call external providers or external warehouses inside this transaction assuming local rollback will undo external effects. If allocation requires external calls, use stable identifiers and an orchestration process with its own states.

`CONSUMED` confirms the reservation lifecycle was used to create an allocation. It does not by itself confirm payment or completed delivery.

## 8. Idempotency Once an Object Is Terminal

Repeated requests can arrive after state has changed. The system must distinguish re-reading an existing outcome from creating a new transition.

| Scenario | Acceptable Contract Handling | What Not to Do |
|---|---|---|
| Same key, same payload after `CONSUMED` | Return stored result after permission check | Re-allocate or decrement held stock again |
| Same key, different order | Report conflict | Use old result as authorization for new order |
| New key for already `CONSUMED` reservation | Return current outcome or reject new effect | Create a second allocation |
| Consuming `EXPIRED` reservation | Reject or require creating a new reservation | Flip back to `ACTIVE` and proceed |
| Re-releasing `RELEASED` | Return stable state or report no-op per contract | Increment available stock again |
| Stale message requests `ACTIVE` | Ignore invalid update and log appropriately | Revive terminated privilege |
| Need to reverse allocation | Open authorized adjustment operation | Manually change `CONSUMED` back to `ACTIVE` |

Idempotency does not require every distinct request to return the same HTTP status code. It requires business effects not to multiply beyond the contract when the same intent is resent.

Uniqueness per reservation or decision defends against rotating keys. The state machine defends action validity. Both mechanisms complement each other.

### 8.1. Cache Expiration Does Not Reopen Used Rights

If idempotency keys are retained only for a limited window, domain constraints and terminal records must still block reusing the reservation afterward.

Never allow cache eviction or process restarts to enable creating a new allocation from an old right.

Never reuse an old reservation identifier for a new hold. A new hold has current conditions, current inventory budget, and its own history.

### 8.2. Terminal Results Are Not Public Read Privileges

Knowing a `reservationId` or request key does not automatically grant permission to read the order, owner, or allocation outcome. Tenant and relationship checks still apply on replays or status queries.

If read access is revoked per policy, data may be withheld from the current caller. That does not re-execute or automatically reverse committed effects.

## 9. Late Events and Unknown Outcomes

### 9.1. Ignoring Stale Events Must Be Based on Semantics

A consumer receiving an `ACTIVE` version 7 event after having applied `EXPIRED` version 8 must not revert the projection back to `ACTIVE`.

Compare object scope, origin, and versions or defined ordering rules. Message arrival time does not prove an event is the newest fact.

If an event triggers side effects rather than only updating projections, uniqueness and execution guards are still needed at the execution point. A projection showing the right state does not by itself stop a worker from sending duplicate commands.

### 9.2. Never Ignore Significant Real-World Events Just Because of a "Terminal" Label

Suppose a refund command was marked failed, yet the provider later confirms funds were transferred. Do not simply discard the success notification and keep an inaccurate ledger.

Verify the event and resolve the discrepancy: did the prior failure genuinely meet final criteria, or was it closed erroneously? Corrections require history, reconciliation, and proper authority.

A transaction reversal arriving after success may also be a new business event to record, not a stale message to ignore. Depending on the model, it belongs to a related lifecycle or proves the "terminal" state was defined too broadly.

### 9.3. Timeouts Are Not Final Failure States

States such as the following typically require continued handling:

~~~text
PENDING_EXTERNAL_RESULT
PENDING_RECONCILIATION
OUTCOME_UNKNOWN
~~~

Exact names depend on the system. The meaning is insufficient evidence to finalize success or failure.

If marked `FAILED` immediately on timeout and budget is released, a retry may trigger a second side effect while the first actually succeeded. Keep stable command identifiers, preserve related holds, and query or reconcile per contract.

A terminal state must rest on defined business conditions, not merely exhausting internal retry counts.

### 9.4. Expiration Jobs Must Not Trust Stale Snapshots

If the product allows extending an `ACTIVE` reservation, a job may have snapshotted an older `expiresAt` before a valid extension completed.

The job must re-check authoritative state, deadline, and version under consistency controls. Never mark `EXPIRED` purely because a stale list indicated the object was due.

Any extension must also have its own policy, limits, and guards. Never permit extending a terminal reservation as a way to resurrect expired rights.

## 10. Compensation and Starting New Flows Instead of Reviving History

Terminal states do not remove the business need to alter outcomes. They require those changes to have their own model and authority.

### 10.1. Cancelling an Order After Reservation Consumption

If an order is cancelled after creating an allocation, do not revert the reservation from `CONSUMED` to `ACTIVE`. Doing so could:

- Cause the same reservation to be consumed again.
- Erase traces of the allocation that once existed.
- Desynchronize counters and emitted events.
- Allow reusing old deadlines or conditions.

Instead, create an allocation release or adjustment operation referencing the original allocation, with appropriate preconditions and uniqueness.

Only return stock to available when process evidence supports it. Physically dispatched goods do not automatically return to the warehouse simply because order state changed.

If extending the model to return quantity to available, extend the ledger and invariants too. For example, where `C` is total historical allocated quantity and `R` is total validly restored quantity:

~~~text
A + H + C - R = K
~~~

This is only one illustrative extension when no other stock-in or adjustment sources exist. `R` requires documentation and bounds so the same allocation cannot be restored multiple times. Never tweak formulas in tests while omitting actual protections.

### 10.2. Retrying After a Confirmed Final Failure

If the business permits a new attempt after a verified final failure, the old attempt keeps its old result. The new attempt receives a distinct identity, preconditions, and clear link to the overall intent.

Never create extra entitlements merely because a new attempt exists. Aggregate caps, already-succeeded amounts, and pending portions must remain protected.

In particular, an unknown outcome is insufficient to declare an old attempt finally failed and spawn a new command. This is a crucial distinction between technical retry of the same command and a newly authorized business attempt.

### 10.3. If the Product Genuinely Permits Reopening the Same Object

Some workflows allow reopening a closed case. In that case, model transitions, actors, preconditions, and versions explicitly.

Within the lifecycle that includes reopening, `CLOSED` is not terminal in the sense of having no normal outbound transitions. Each processing round can be separated into a sub-lifecycle with its own terminal outcome.

Never claim a state is an immutable endpoint while leaving a `reopen=true` API that skips every guard. Naming and contracts must stay consistent.

### 10.4. Correcting an Erroneously Finalized Outcome

A bug may cause terminal data not to reflect reality. Investigate, reconcile, and correct through an authorized process with reason codes and before–after history.

Preserving history does not mean keeping an incorrect balance or factual state forever. The goal is never hiding what happened while avoiding unauthorized new effects during correction.

## 11. Archival, Deletion, and Restoration Must Not Re-Grant Authority

A terminal reservation may be archived or data-minimized per policy. However, absence of a record must never turn into permission to execute again.

### 11.1. Identify Minimum Evidence to Retain

Depending on the model, you may need:

- Reservation identifier and tenant scope.
- Terminal outcome, version, and effect reference.
- Uniqueness key of consumed allocation or intent.
- Evidence needed to handle retries and reconciliation.
- Link to any adjustment operation.

Do not retain all personal data indefinitely by default. Combine retention policies with preserving anti-reuse properties using minimal appropriate facts.

If minimal markers or tombstones record closed objects, they must also be protected and consulted by creation or execution contracts. A tombstone table that callers never check prevents nothing.

### 11.2. Do Not Let Reverse Sync Revive Closed State

Sources that may hold stale copies:

- Caches.
- Search indexes.
- Import files.
- Backlogged messages.
- Backups.
- Bidirectional sync tools.

The authoritative source must enforce versioning and transition rules. An import file containing `ACTIVE` must not overwrite a terminal state merely because it ran later.

After a backup restore, restore decisions and effects that took effect after the backup point per recovery plans. Do not let workers execute new effects from stale records when external commands may already have completed.

### 11.3. Never Treat Clearing Terminal Flags as Harmless Maintenance

Fields like `closedAt`, `consumedBy`, or `terminalVersion` can serve as proof of side effects. A "data cleanup" tool clearing them can break idempotency or traceability.

Distinguish editing metadata that does not alter meaning from erasing protective conditions. Admin permissions and direct SQL remain inside the trust model, not automatic exemptions from lifecycle rules.

## 12. Testing Terminal States

Start from the state machine and test both permitted and forbidden transitions.

| Scenario | Action in Test Environment | What to Prove |
|---|---|---|
| Valid termination | Consume eligible `ACTIVE` reservation | Exact allocation, state, and counters |
| Consume after expiration | Use `ACTIVE` past deadline | No new allocation created against policy |
| Consume `EXPIRED` | Call API after job closed it | Never reverts to `ACTIVE` or allocates |
| Release `CONSUMED` | Call cancel on used hold | Does not return stock to available via old path |
| Retry same request | Lose response after commit, then resend | Same outcome, no duplicate side effect |
| New key | Use a different key on closed reservation | No new entitlement created |
| Same key, different order | Replay key against another target object | Conflict handled; allocation not misapplied |
| Concurrent consume and expire | Two transactions touch same reservation | Exactly one final outcome and one effect type wins |
| Stale entity | Read `ACTIVE`, another tx closes it, save stale copy | Terminal state is not overwritten |
| Edit metadata | Update notes post-terminal | Does not alter quantity, subject, or finalized outcome |
| Out-of-order message | Apply terminal then receive old `ACTIVE` | Does not revive projection or side effects |
| Job uses stale deadline | Validly extend, then run stale job | Job evaluates against current facts |
| Mid-transaction failure | Fault between state and counters or outbox | No partial local result commits |
| Unknown external effect | External executes, response lost | Does not finalize failure and mis-regrant rights |
| Compensation | Cancel allocation via new flow | Preserves reservation history; does not restore old right |
| Import or restore | Load old data containing `ACTIVE` | Does not re-execute completed side effects |
| Wrong actor or tenant | Use terminal ID belonging to another subject | Neither reads outcome nor mutates illegally |

### 12.1. Inspect More Than One Status Column

After each scenario, check:

- What state and version is the reservation in?
- How many allocations exist and which orders do they belong to?
- Do `A`, `H`, and `C` (or adjustment model) balance?
- How many outbox entries and downstream side effects occurred?
- Were actor permissions and true identity preserved?
- Is there an appropriate trace of rejected or re-processed transitions?

A system can end in `CONSUMED` yet have previously returned inventory to available stock. Checking only `state == CONSUMED` misses this bug.

### 12.2. Testing Concurrency and Time

Use independent requests or database sessions with synchronization primitives to force true contention. Two sequential requests do not prove guards hold under concurrency.

If using barriers, never place a barrier where the first thread already holds a lock blocking the second thread from reaching the barrier. The test itself can deadlock outside the scenario under test.

Use a controllable clock for deadlines while establishing authoritative check timestamps. Avoid sleeping and hoping a job finished.

Read consistent snapshots or observe at controlled settled points. Mixing `A` from before a transition with `H` from after it produces false failures.

### 12.3. Generating Operation Sequences

You can generate sequences such as:

~~~text
reserve
  -> extend if permitted
  -> consume or release
  -> retry
  -> replay old message
  -> run expiration job
  -> attempt stale entity save
~~~

After every commit, verify there is no transition from terminal back to an actionable state in the base model, no duplicate allocations, and that totals still hold.

Save seeds, operation sequences, and observed facts whenever a counterexample occurs. Passing runs provide evidence only for observed histories; combine with testing database mechanisms and all related write paths.

## 13. Operational Observability and Reconciliation

Traces should link:

~~~text
reservationId
  -> stateTransitionId + version
  -> allocationId
  -> orderId
  -> outboxEventId
  -> downstreamExecutionId
~~~

Log actor, tenant, before–after state, reason, and required server timestamps. Never place credentials or unnecessary personal data in logs.

Signals warranting investigation:

- One reservation having more allocations than policy allows.
- Stock allocation effects without valid state transitions.
- `ACTIVE` appearing after the same reservation already reached terminal.
- Held or available counters diverging from detail records.
- Frequent forced state transitions via admin tools.
- Objects closed while external commands have unknown outcomes.
- Late events causing consumers to roll back versions.

Never bulk-patch states simply to silence alerts. Find root cause, verify actual impact, and use an authoritative adjustment process.

Reconciliation supports detection and recovery. It does not replace atomic guards at closure points or unique constraints where entitlements are created.

## 14. Design Profile for a Terminal State

For every state called terminal, concisely answer:

| Item | Question to Document |
|---|---|
| Lifecycle scope | Which object or processing attempt has ended? |
| Meaning | Which rights were consumed, released, or terminated? |
| Evidence | Which facts suffice to finalize the outcome? |
| Entry | Which actors and preconditions may close it? |
| Coupled effects | Which records, ledgers, and outbox items must stay consistent? |
| Retries | How are same-key, new-key, and duplicate messages handled? |
| Late events | What is ignored, and what needs reconciliation or a new workflow? |
| Data edits | Which fields may be appended without changing outcome meaning? |
| Compensation | If consequences must change, what new workflow is used? |
| Retention | What minimum evidence must be kept to block re-granting rights? |
| Testing | Which races, faults, and write paths must be verified? |

Such a profile quickly exposes states named "completed" that lack sufficient conditions to truly be considered terminal.

## 15. Implementation Patterns That Break Terminal Boundaries

| Implementation Pattern | Problem | Improvement Direction |
|---|---|---|
| Enum has terminal states without guards | Callers still mutate freely | Commands and conditional state transitions |
| Only hiding buttons after closure | API remains directly callable | Server-side enforcement |
| Close first, update ledger later | Can commit halfway | Local transaction and appropriate outbox |
| Stale entity saves all fields | Can overwrite back to `ACTIVE` | Versioning, conditional updates, or locking |
| Relying solely on idempotency cache | Cache expiration allows re-execution | Domain constraints and durable uniqueness |
| Assigning `FAILED` on timeout | Finalizes outcome while unknown | Unknown state and reconciliation |
| Ignoring all post-terminal messages | May drop real events or mis-closed evidence | Semantic classification and discrepancy handling |
| Reverting to `ACTIVE` to compensate | Re-grants old rights and erases history | Referenced adjustment or new lifecycle |
| Treating terminal as "no edits allowed" | Blocks legitimate supplemental notes | Separate metadata from decision content |
| Restoring backup then running workers immediately | Old records may replay effects | Recover evidence and reconcile before serving |

## 16. Self-Check Exercises

### Exercise 1: Expired by Time but Still ACTIVE

The expiration job has not run yet. A consume request arrives after `expiresAt`, and the code checks only `state == ACTIVE`.

**Answer hint:** `ACTIVE` alone does not prove validity. Time must be checked per policy at an authoritative moment under concurrency control. A late job does not extend reservation validity.

### Exercise 2: Order Cancelled After Allocation

An order is cancelled after the reservation became `CONSUMED`. A developer changes the reservation back to `ACTIVE` so the customer can reuse it later.

**Answer hint:** This revives a consumed right and can create a new allocation from old conditions. Use a substantiated allocation release or adjustment process, keep reservation history, and create a new hold if granting new rights.

### Exercise 3: Retry After Idempotency Cache Expires

An old consume request is resent with a new key after the cache evicted the earlier entry.

**Answer hint:** The state machine and reservation-level uniqueness must block a second allocation. Cache only helps recognize requests within its window; it is not the sole proof that a right was used.

### Exercise 4: Success Notification After FAILED State

An external command was marked `FAILED` due to timeout. Later, proof of success arrives.

**Answer hint:** Verify and reconcile rather than ignoring simply because the state was called terminal. Timeout is insufficient to finalize failure. Correct the discrepancy with history while checking whether a new command was already sent or budget wrongly released.

## 17. Key Takeaways

A terminal state ends a clearly defined lifecycle using sufficient conditions and evidence to finalize rights or outcomes. It does not imply all data is immutable or all future events lose meaning.

State guards, object-level permissions, content binding, transactions, concurrency control, and uniqueness must work together to hold the terminal boundary. Retries, jobs, stale messages, imports, and admin tools must all abide by it.

The core question is: **When the system declares an object finished, what has genuinely been finalized, and what mechanisms stop old rights or effects from being reused while still properly handling new events?**
