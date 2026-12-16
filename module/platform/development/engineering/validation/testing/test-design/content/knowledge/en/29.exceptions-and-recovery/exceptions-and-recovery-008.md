# Verifying Final State After Recovery

## Purpose and Scope

A failing workflow does not necessarily terminate the instant an exception is thrown. The system may retry a step, recover a transaction, replay messages, undo partial changes, reconcile with a provider, or route a case to a manual handling queue. Throughout that process, intermediate states may change multiple times. A test that verifies only that an exception was caught, a retry ran, or a recovery handler returned without errors does not prove the business returned to a safe state.

What must be verified is the final state after the recovery process finishes according to the contract. That state may be full completion, safely handled failure, compensated state, pending reconciliation with a clear tracking ID, or requiring human intervention. Not every recovery has to turn the original operation into a success. True recovery means bringing the system to a permitted, consistent, explainable outcome—without leaving unintended side effects, lost work, or data stuck in an uncontinuable state.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson focuses on designing tests that verify final state after recovery. Testers must identify target states, invariants that must hold, which component is the source of truth, which side effects must or must not exist, whether pending work is permitted, and when recovery is considered complete. The lesson also covers retries, compensation, reconciliation, eventual consistency, dead-letter queues, repeated recovery, fault injection, and verifying multiple systems without assuming a single distributed transaction spans all of them.

After this lesson, learners will be able to:

- Distinguish final state from intermediate states in a recovery workflow.
- Identify allowed terminal states according to requirements.
- Write business invariants that must hold after recovery.
- Distinguish recovery completion from a handler returning or a retry being invoked.
- Verify durable data after commit, rollback, and compensation.
- Verify side effects that were created, not created, or need compensation.
- Identify the source of truth for each state in a distributed system.
- Test eventual consistency with clear convergence conditions and deadlines.
- Design tests for retries, duplicate recovery, crashes, and reconciliation.
- Verify dead-letter or manual intervention is not misclassified as success.
- Test idempotent recovery and resumability after worker restarts.
- Use fault injection and deterministic synchronization to reproduce failures.
- Store enough evidence to trace final state back to requirements and recovery history.

## 1. What is final state?

### 1.1. Do not equate final state with a function's return value

A recovery handler may return `SUCCESS` while:
- The business record has not committed.
- A message needing replay is still sitting in the queue.
- An external provider executed a side effect, but the local database has not updated.
- Compensation is only half finished.
- A record in `IN_PROGRESS` was abandoned.
- The final event has not yet been processed by the consumer.
- Retries exceeded limits, yet the error was swallowed.

Therefore, a handler's return value is merely one signal. Tests must read durable state and inspect relevant boundaries to verify the final outcome.

### 1.2. Terminal states depend on the business domain

A terminal state is a state where the current process has reached a defined outcome and no further automated steps need to execute within that workflow's scope. Examples:

- `COMPLETED`: operation finished.
- `REJECTED`: request rejected per rules.
- `CANCELLED`: operation cancelled and required effects handled.
- `COMPENSATED`: previous steps compensated per policy.
- `FAILED_FINAL`: failure without automatic retry, recorded.
- `MANUAL_REVIEW`: handed off to an authorized person to handle.
- `RECONCILED`: local state reconciled with external system.

These names are only examples. A system may use different names or have multiple terminal states. Requirements must define which states are allowed for each situation.

### 1.3. Terminal does not mean success

A workflow can recover properly by ending in `REJECTED` or `COMPENSATED`. Examples:
- Payment declined by provider; order must not be marked `PAID`.
- Out of stock after reservation fails; payment authorization is voided.
- A workflow cannot proceed; held resources are released.
- An invalid message moves to dead-letter and creates an incident per policy.

Tests must not demand `SUCCESS` in every case. Expected terminal states must derive from business rules and recovery policies.

### 1.4. Intermediate states are not terminal states

States typically indicating ongoing work:
- `PENDING`.
- `IN_PROGRESS`.
- `RETRY_WAIT`.
- `COMPENSATING`.
- `RECONCILING`.
- `OUTBOX_PENDING`.
- `ACK_PENDING`.
- `LEASED`.

If a workflow can end in an intentional waiting state, such as `MANUAL_REVIEW`, distinguish that state from stuck work. A pending state is only considered a valid outcome when it has an owner, reason, deadline, or follow-up process per contract.

### 1.5. Operation final state and resource state may differ

An operation may reach `COMPLETED`, yet the resource later changes state due to another operation. For example, an order-creation command completed, and then the order was cancelled. When checking recovery, distinguish:
- The outcome of the original operation.
- The current state of the resource.
- State transition history.
- Workflow or saga state.

Do not conclude recovery failed merely because the resource's current state differs from the original outcome if a valid business action happened afterward. Use operation IDs, versions, or event sequences to bound observation scope.

## 2. Identifying allowed terminal states

### 2.1. Start from requirements and recovery policy

Each failure mode must define:
- Trigger condition.
- Steps completed before the failure occurred.
- Side effects that may have happened.
- Allowed recovery actions.
- Target state.
- Disallowed states.
- Completion or handoff conditions.
- Data sources proving the outcome.

Do not assume retries must continue forever or that compensation can always undo everything.

### 2.2. Order placement workflow example

Suppose the flow includes:
1. Reserve inventory.
2. Authorize payment.
3. Create order.
4. Confirm shipment request.

If payment authorization fails:
- Reservation must be released if already created.
- Order must not transition to `CONFIRMED`.
- No shipment request may be created.
- Workflow may end in `REJECTED` or `FAILED_FINAL` depending on policy.
- Audit record must retain the original reason.

If shipment request fails after the order was created:
- Workflow may retry shipment.
- Or cancel order and void payment authorization.
- Or move to `MANUAL_REVIEW` if provider outcome is undetermined.
Terminal state depends on business rules, not solely on exception type.

### 2.3. Failure mode and terminal state matrix

| Failure mode | Recovery action | Potentially valid terminal state | Key invariant |
|---|---|---|---|
| Validation fails before side effects | Stop | REJECTED | Zero business effects |
| Temporary database error | Retry transaction | COMPLETED or FAILED_FINAL | No partial writes |
| Payment decline | Stop, handle business outcome | REJECTED | Not marked PAID |
| Shipment timeout, unknown outcome | Reconcile provider | RECONCILED or MANUAL_REVIEW | No duplicate shipment created |
| Inventory reserved, payment fails | Release reservation | COMPENSATED | No active reservation left |
| Invalid message payload | Dead-letter and alert | QUARANTINED/MANUAL_REVIEW | Message not treated as succeeded |
| Worker crash after commit | Replay/recover | COMPLETED | No duplicated side effects |
| Compensation fails | Retry compensation or manual | COMPENSATION_PENDING/MANUAL_REVIEW | Do not claim compensated |

The table must be adapted to the product's state model. A state like `COMPENSATION_PENDING` is usually not terminal if automatic retries remain; treat it as a handoff outcome only when explicitly specified by policy.

### 2.4. Defining completion conditions

Recovery is considered finished when defined criteria are met:
- State machine is in an allowed terminal state.
- Necessary transactions committed or rolled back.
- Mandatory side effects are confirmed.
- Disallowed side effects are absent.
- No automatic retries or compensations are still running for that operation.
- Remaining pending work is clearly recorded and assigned to a valid owner if policy permits.
- Operation ID traces to outcomes and evidence.

Do not use "no more exceptions" as the sole completion condition.

## 3. Writing invariants for the final state

### 3.1. Invariants describe what must always hold

An invariant is a condition that must hold true in the inspected state, regardless of which recovery path led there. Examples:
- One payment command creates at most one capture.
- A `CANCELLED` order has no active reservations.
- A `PAID` order has a valid payment reference.
- A created shipment links to the right order.
- Total allocated quantity does not exceed inventory.
- A terminal workflow has no executable automatic tasks left.
- Every undetermined external operation has a reconciliation record.

Invariants are usually stronger than asserting a status field. A status may look right while related data is inconsistent.

### 3.2. Entity and relationship invariants

Check:
- Entities exist or do not exist as required.
- Foreign keys and associations are accurate.
- States of related entities are compatible.
- No orphan records exist.
- Versions or sequences increment properly.
- Line items match totals.
- Resource ownership and tenant have not changed.

For example, a `COMPENSATED` order must have no active inventory reservation for that order, though it may retain reservation history in `RELEASED` state for audit.

### 3.3. Quantity and monetary invariants

For financial or inventory transactions:
- Total debits equal total credits per ledger rules.
- Captured amount does not exceed authorized amount per policy.
- Refunds do not exceed refundable amounts.
- Inventory on-hand and reserved are non-negative.
- Total released quantity does not exceed reserved quantity.
- Retries do not create extra ledger entries for the same command ID.

Use decimals or minor units per contract. Do not verify money with floating-point equality when the domain requires exact precision.

### 3.4. History invariants

Final state may look right while history is wrong:
- Order jumped from `CREATED` to `SHIPPED` without `CONFIRMED`.
- Compensation was recorded twice.
- Audit log lacks failure reason.
- Event sequence is out of order.
- Terminal operation continued receiving invalid transitions.

Inspect state history or event logs when ordering and traceability are requirements. Do not assert all internal logs; check only audit evidence belonging to the contract.

### 3.5. Negative invariants

Beyond what must exist, specify what must not exist:
- No second payment capture.
- No active reservation after compensation.
- No `OrderConfirmed` event when order is rejected.
- No retry tasks after `FAILED_FINAL`.
- No message lost between queue and dead-letter.
- No success response for an uncommitted operation.

Negative assertions frequently catch bugs missed by checking only terminal status.

## 4. Identifying sources of truth and observation boundaries

### 4.1. Each state may have a different source of truth

In distributed systems:
- Order state may live in the order database.
- Payment result may be confirmed by the payment provider.
- Message delivery state is managed by the broker.
- Outbox state is managed by the service publisher.
- Inventory state is managed by the inventory service.
- Workflow state is persisted by the orchestrator.

Do not rely solely on a cache or projection as proof if it can be stale. Identify the authoritative source for each invariant.

### 4.2. Reading from authoritative sources

Examples:
- Verify capture via provider operation ID or ledger record.
- Verify transaction rollback by reading the database after the transaction ends.
- Verify event publish via appropriate broker/outbox evidence.
- Verify consumer effect via consumer durable state.
- Verify reservation via inventory service or authoritative storage.

A mock call or "sent" log does not prove a provider executed the side effect. Logs aid investigation but do not replace authoritative state.

### 4.3. Consistency model

Determine what the system guarantees:
- Strong consistency within a single transaction.
- Read-your-writes.
- Eventual consistency.
- At-least-once delivery.
- Ordered processing within a key/partition.
- Any other guarantee specified in the contract.

If projections update asynchronously, tests should not expect results in the exact same millisecond if the contract allows delay. Yet neither should they wait forever; there must be a deadline or SLA.

### 4.4. Reading multiple sources requires correlation

When verifying across systems, link by:
- Operation ID.
- Business command ID.
- Correlation ID.
- External provider reference.
- Aggregate ID and version.
- Event ID or outbox ID.

Do not correlate merely by close timestamps because many operations can occur concurrently. Test fixtures should use distinct IDs and verify exact relationships.

### 4.5. Do not confuse display state with authoritative state

The UI might show "Processing" while the backend finished and the projection has not updated yet. Or the UI shows "Success" from an optimistic update before the server committed. When testing final state, clarify whether you are checking:
- Durable business state.
- API read model.
- UI projection.
- Provider state.
- Workflow state.

If the product promises UI convergence within a timeframe, test that guarantee separately.

## 5. Complete recovery and eventual consistency

### 5.1. Convergence must be proven

In asynchronous systems, final state may be reached after a delay. Tests must verify components converge to compatible states:
- Producer wrote the event.
- Broker received the event.
- Consumer processed the event.
- Projection updated.
- Workflow closed.
- External reference was saved.

A published event does not mean the consumer processed it. An ACKed message does not necessarily prove business state is right if the consumer ACKed prematurely.

### 5.2. Poll on conditions, do not use fixed sleeps

Use polling with an explicit deadline and clear condition:
1. Read authoritative state.
2. Check invariants.
3. If not converged, wait an appropriate interval.
4. Stop when all conditions hold or deadline expires.
5. On timeout, print state at each boundary for diagnostics.

Avoid fixed sleeps assuming every system updated. Long sleeps slow tests; short sleeps cause flakiness.

### 5.3. Deadlines based on contract

Deadlines should derive from SLAs or recovery policies:
- Within what time must consumers process?
- How often does reconciliation run?
- How long can retries last at most?
- Should manual review be created immediately or after timeout?
- What freshness target does the projection have?

If no deadline exists yet, log a requirement gap instead of picking an arbitrary number and treating it as a product commitment.

### 5.4. Check not only that state is reached, but that it stays stable

A projection can briefly look right and then get overwritten by an old event. When ordering/versioning is required, tests must:
- Observe version or sequence.
- Ensure stale events do not regress state.
- Verify duplicate events cause no new effects.
- Check state remains accurate after queues drain or replay finishes.

It may be necessary to inspect state after all related events have finished processing, not just on the first poll that happens to match.

### 5.5. Eventual consistency does not permit invariant violations

Some fields may lag, yet critical safety invariants must always hold. Examples:
- Dashboard updates lagging is permitted.
- Two payment captures for the same command are forbidden.
- Read model may stay pending.
- Ledger must not be written twice.
- Emails may send delayed within SLA.
- Success confirmation email must not send after payment was declined.

Separate conditions allowed to lag from conditions that must hold immediately.

## 6. Verifying transactions, rollbacks, and final commits

### 6.1. After commit

When recovery succeeds via a transaction, re-read the database in a new transaction or fresh connection to confirm durability:
- Primary record exists.
- Related records exist.
- Status and version are accurate.
- Unique constraints hold.
- Outbox/event intent is properly recorded.
- No partial writes exist.

Do not read only in-memory objects or cached persistence contexts.

### 6.2. After rollback

When recovery requires rollback:
- No partially committed rows exist.
- No leftover counter or inventory updates exist.
- No outbox event exists for uncommitted actions.
- No success response was saved.
- Transaction connection returned to pool in clean state.

Use an independent connection to read state after a transaction. A test reading inside the same transaction can see uncommitted data and draw false conclusions.

### 6.3. Retrying transactions

If a database serialization failure or deadlock triggers a transaction retry:
- Each retry must execute the same logical command.
- Failed transactions leave no partial data.
- Only one final transaction commits.
- Off-transaction side effects must not repeat outside policy.
- Retry count and backoff comply with limits.

If a transaction callback contains external calls, retrying the callback can duplicate side effects. Tests must catch this, and architecture should separate external side effects from replayable transaction blocks.

### 6.4. Commit succeeds but response is lost

This is where clients may resend. Tests must verify:
- Business state committed.
- Idempotency record or operation result committed.
- Retry does not create a new resource.
- Response is replayed or current state returned per contract.
- Audit shows multiple attempts for one operation.

## 7. Verifying compensation and business rollback

### 7.1. Compensation is not database rollback

In multi-step workflows, a completed action in Service A may require a compensating action in Service B. Examples:
- Release inventory reservation.
- Void payment authorization.
- Cancel shipment.
- Revoke issued entitlement.

Compensation is a new business action with its own potential failures; it does not erase historical occurrences. Tests must check post-compensation state and ensure audit records accurately retain history.

### 7.2. Compensation is idempotent

Compensation may be retried when workers crash or messages redeliver. The same compensation command must not release the same reservation twice or issue duplicate refunds.

Check:
- Same compensation ID processed multiple times.
- State transitions to `COMPENSATED` once in terms of effective impact.
- Compensation does not run if original step never succeeded.
- Compensation does not exceed original quantity/value.
- Retrying after compensation finished replays the result.
- Compensation failures have clear state and recovery path.

### 7.3. Compensation ordering

If workflow steps have dependencies, compensations generally run in reverse order or per policy. Do not assume every saga must invert strictly; requirements may dictate otherwise.

Example:
- Reserve inventory.
- Authorize payment.
- Create shipment.

If shipment creation fails, policy might cancel shipment request if any, void authorization, then release inventory. Tests should verify before/after ordering only on mandatory steps.

### 7.4. Partial compensation

If voiding payment succeeds while releasing inventory fails:
- Workflow is not yet considered fully `COMPENSATED`.
- State may be `COMPENSATION_PENDING`.
- Retries or manual tasks exist for inventory.
- Already voided payment authorization must not be voided again outside policy.
- Order must not report success.

Tests must verify mixed states are explicitly represented rather than forced into an inaccurate terminal status.

### 7.5. Compensation that cannot fully undo

A sent email cannot be recalled; an emitted notification may have been read. In such cases, compensation may be a corrective action, such as sending a correction notice. Requirements must describe expected outcomes. Tests verify the compensation is emitted properly and audit state explains the initial event.

## 8. Verifying reconciliation with external systems

### 8.1. Why is reconciliation needed?

On timeouts or dropped connections, the local service may not know whether the provider executed the operation. Reconciliation compares local intent against authoritative provider state to decide:
- Confirm success.
- Mark failed.
- Retry safely.
- Execute compensation.
- Route to manual review.

Never deduce provider failure solely because the local service received no response.

### 8.2. Reconciliation data

May require:
- Local operation ID.
- Provider operation ID.
- Idempotency key.
- Amount and currency.
- Resource/customer reference.
- Provider status.
- Timestamp and version.
- Correlation ID.

Tests must verify exact transaction matching and ensure two operations with identical amounts are not cross-matched by mistake.

### 8.3. Reconciliation outcomes

| Local state | Provider state | Outcome to determine |
|---|---|---|
| PENDING_UNKNOWN | Captured | Update local to PAID/COMPLETED |
| PENDING_UNKNOWN | Declined | Transition to FAILED/REJECTED per policy |
| PENDING_UNKNOWN | Not found | Retry or continue querying per policy |
| COMPLETED | Captured | Do not create a new capture |
| COMPLETED | Declined | Detect inconsistency and handle per policy |
| CANCEL_REQUESTED | Captured | May require refund/compensation |
| REFUND_PENDING | Refunded | Close refund operation |
| REFUND_PENDING | Still captured | Retry/reconcile, do not report refund complete |

These are illustrative scenarios; provider states and handling must match the vendor's contract.

### 8.4. Repeated reconciliation

Reconciliation jobs may run multiple times:
- Identical provider results do not produce duplicate updates or events.
- Stale versions do not overwrite newer state.
- Two concurrent jobs do not create duplicate compensations.
- Unknown results stay pending within deadline.
- When provider state changes, transitions are allowed only per state machine.

### 8.5. Do not auto-correct without evidence

If local and provider states conflict, the system should not pick a convenient outcome without policy backing. Tests may expect:
- Marking `RECONCILIATION_REQUIRED`.
- Creating a manual case.
- Preserving original evidence.
- Not emitting success events.
- Not creating compensating side effects without sufficient data.

## 9. Testing retries and repeated recovery

### 9.1. Retries must be bounded and conditional

Tests verify:
- Only retryable-classified errors are retried.
- Clear maximum attempt counts.
- Backoff and deadlines follow policy.
- Retries preserve operation ID/idempotency key.
- Terminal failures are not retried further.
- Exhausted retries move to an observable state.

### 9.2. Recovery handlers may run multiple times

A recovery job may be triggered:
- By recurring schedulers.
- By queue redelivery.
- After worker restarts.
- By operator re-runs.
- By two workers claiming concurrently.

Recovery must be safe when re-run for the same operation ID. Test:
1. Run recovery the first time.
2. Read durable state.
3. Run recovery a second time.
4. Run once more after a simulated restart.
5. Compare state, side-effect counts, and audit.
6. Verify no extra effects occur outside policy.

### 9.3. At-least-once and duplicate recovery

If the queue delivers recovery commands multiple times, consumers need dedup or idempotent transitions. Test duplicate messages:
- Before claim.
- While `IN_PROGRESS`.
- After `COMPLETED`.
- After worker commits but ack fails.

### 9.4. Recovery of recovery

Compensation or reconciliation can fail too. Define:
- Dedicated retry policy.
- Separate state machine or sub-state.
- Escalation.
- Manual owner.
- Deadline.
- Evidence of partial execution.

Never let a workflow stay in "recovering" forever without alerts or an escape path.

## 10. Dead-letter queues and manual intervention

### 10.1. Dead-letter is not business success

Moving a message to a dead-letter queue may be a terminal result for the consumer pipeline, yet the business operation might remain incomplete. Tests must distinguish:
- Message quarantined.
- Business command failed.
- Which side effects occurred.
- Whether a manual case exists.
- Whether replay is possible after fixing data.

Do not mark an order `COMPLETED` just because the message was ACKed after moving to dead-letter.

### 10.2. Manual review is an intentional state

If policy transitions to `MANUAL_REVIEW`:
- Case/ticket exists with operation ID.
- Reason code and evidence exist.
- Responsible owner or queue exists.
- Creation time and deadline exist if specified.
- Automated workflows stop unsafe side effects.
- Operator can decide to resume, compensate, or close.

Tests verify the manual handoff is durably persisted and traceable.

### 10.3. Manual actions and state transitions

Manual actions require:
- Authorization.
- Actor auditing.
- Mandatory reason/comment if required.
- Optimistic version or concurrency guard.
- Valid state transitions.
- Idempotency or command ID if actions can be resent.

Test two operators acting on one case simultaneously, an operator using a stale version, unauthorized users, and repeated actions.

### 10.4. Terminal state with pending manual tasks

A workflow may finish its automated part while a manual task remains. Distinguish two concepts:
- Automation terminal: automation stopped and handed off.
- Business terminal: entire business obligation resolved.

Do not conflate them if dashboards or APIs must display them differently.

## 11. Verifying event order and projections after recovery

### 11.1. Event history and current state

Event logs may keep both initial events and compensation events. Current state must reflect the right aggregate outcome:
- `ReservationCreated`.
- `PaymentAuthorized`.
- `ShipmentFailed`.
- `PaymentVoided`.
- `ReservationReleased`.
- `WorkflowCompensated`.

Tests can verify event sequences and final state. Do not delete original events to pretend side effects never happened.

### 11.2. Duplicate and out-of-order events

Consumers can receive duplicates or out-of-order events per broker guarantees. Test:
- Duplicate events cause no duplicate state transitions.
- Older events do not overwrite newer versions.
- Events arriving before prerequisites are buffered/retried or handled per policy.
- Invalid events are quarantined.
- After processing all related events, projections converge to expected state.

### 11.3. Versions and sequences

Use aggregate version, event sequence, or monotonic revision to verify:
- No required version skipped.
- No event applied twice.
- No older event applied after a newer event.
- Recovery events relate properly to earlier events.

Wall timestamps alone are not always sufficient to determine causality, especially across machines with different clocks.

### 11.4. Projection rebuilds

If projections rebuild from event history, test:
- Replaying all events produces the same business state.
- Duplicate events follow policy.
- Compensation events bring state to expected outcome.
- Invalid events are handled in a controlled way.
- Rebuilding does not re-emit unintended external side effects.

Projection rebuilds must separate read-model updates from command side effects; replaying events to reconstruct a view should never accidentally resend emails or re-capture payments.

## 12. Fault injection testing to verify final state

### 12.1. Placing intentional failure points

Inject faults at:
- Before transaction.
- After claim.
- After first business write.
- Before commit.
- After commit.
- After external provider response.
- Before persisting provider reference.
- After publish, before ack.
- During compensation.
- During reconciliation.
- Before closing workflow.

Each failure point can lead to a different terminal state. Specify expected state and invariants for each point.

### 12.2. Crashes vs. exceptions

In-process caught exceptions may allow cleanup to run. Process crashes or node losses do not execute `finally` handlers. Tests must distinguish:
- Synchronous exceptions.
- Timeouts.
- Connection resets.
- Process termination.
- Worker restarts.
- Broker redeliveries.
- Database failovers.

Do not use a simulated exception to claim crash recovery was tested if the process stayed alive and cleanup code ran.

### 12.3. Testing restarts

After stopping a worker at a failure point:
1. Start a new worker.
2. Read durable operation state.
3. Verify leases/claims can recover.
4. Resume or reconcile per policy.
5. Read final state from authoritative sources.
6. Verify zero duplicate side effects and zero lost tasks.

### 12.4. Deterministic fault injection

Prefer hooks, fake transports, controllable database failures, broker test harnesses, or stateful provider simulators. Avoid random timing or uncontrolled network drops when needing to reproduce an exact failure window.

### 12.5. Failure point and assertion matrix

| Failure point | Expected recovery | Final assertions |
|---|---|---|
| Before commit | Rollback or retry | No partial writes |
| After commit, before response | Replay | Single business resource |
| After provider effect | Reconcile | Single external effect |
| After publish, before ack | Safe redelivery | Single logical consumer effect |
| During compensation | Retry/hand-off | Do not report compensated prematurely |
| During reconciliation | Continue or manual | Do not draw false conclusions |
| After terminal commit | Do not re-run effects | Stable state and audit |

## 13. Designing assertions for final state

### 13.1. Layered assertions

A recovery test may need to verify:
1. API or command result.
2. Workflow state.
3. Durable business records.
4. Relationships between records.
5. External operation state.
6. Outbox/queue state.
7. Audit history.
8. Pending retry/manual tasks.

Not every test needs all layers. Select assertions proving the condition's guarantees, and explicitly note unverified boundaries.

### 13.2. Asserting terminal states and invariants

Examples:
- `workflow.status == COMPENSATED`.
- `order.status == CANCELLED`.
- `reservation.active == false`.
- `payment.authorization.status == VOIDED`.
- `count(active_reservation for order) == 0`.
- `count(payment_capture for command) == 0`.
- `recovery_task.pending == false`.

These are pseudo-assertions; actual schemas and state names must match your product.

### 13.3. Asserting zero unexpected ongoing work

Verify:
- No retry tasks remain for terminal operations.
- No active leases remain.
- No unprocessed outbox items remain if the workflow requires publishing complete.
- No lost or mis-ACKed messages.
- No pending compensations when state is `COMPENSATED`.
- No duplicate scheduled jobs.

If manual review is automation's terminal state, the manual task must exist and automatic retries must halt.

### 13.4. Asserting stability over an observation window

In event-driven systems, state can be reached and then overwritten by an old event. When requirements mandate monotonic state or irreversible terminal states, verify:
- After queues drain, state remains terminal.
- Replaying old events does not regress state.
- Retrying recovery produces no extra side effects.
- Terminal transitions are not altered by stale workers.

Use versioning and deterministic replay rather than waiting an arbitrary duration.

### 13.5. Do not assert out-of-scope data

An order recovery test should not assert the entire system log or unrelated tables. Keep assertions tied to requirements so tests remain easy to diagnose and loosely coupled to implementation structure.

## 14. Practical example: order recovery after payment failure

Suppose the workflow is:
1. Reserve 2 units.
2. Send payment authorization request.
3. Provider returns decline.
4. Recovery releases reservation.
5. Workflow closes in `REJECTED`.

### 14.1. Terminal states and invariants

| Boundary | Expected final state |
|---|---|
| Workflow | REJECTED |
| Order | Must not be CONFIRMED |
| Inventory reservation | RELEASED or no longer active |
| Payment | DECLINED, no capture |
| Shipment | Not created |
| Retry queue | No authorize retries left if decline is terminal |
| Audit | Contains decline reason and release compensation |

### 14.2. Final state test

~~~python
def test_declined_payment_releases_inventory_and_closes_order(system):
    order_id = system.place_order(items=[item("P-1", quantity=2)])
    system.payment_provider.set_next_result("DECLINED")

    system.run_recovery_until_terminal(order_id)

    assert system.workflow_state(order_id) == "REJECTED"
    assert system.order_state(order_id) != "CONFIRMED"
    assert system.active_reservation_quantity(order_id) == 0
    assert system.payment_capture_count(order_id) == 0
    assert system.shipment_count(order_id) == 0
    assert system.pending_automatic_tasks(order_id) == 0
    assert system.audit_has_reason(order_id, "PAYMENT_DECLINED")
~~~

This test must define `run_recovery_until_terminal` with a policy-based deadline. If releasing the reservation is asynchronous, read authoritative inventory state rather than checking only that the release command was sent.

### 14.3. Testing failed compensation

Simulate release reservation timeout:
- Workflow must not transition to `COMPENSATED`.
- Reservation stays in a state needing retry or reconciliation.
- Payment decline remains recorded.
- No shipment created.
- Recovery task saved with retry policy.
- When release succeeds on the next attempt, workflow transitions to terminal state per contract.
- Running recovery again does not duplicate release or audit effects.

### 14.4. Testing crash after release, before saving workflow state

Simulate:
1. Inventory provider confirms release.
2. Worker crashes before writing workflow transition.
3. New worker reads state.
4. Reconciliation confirms reservation is `RELEASED`.
5. Workflow updates.
6. No second release command creating a duplicate effect is sent if provider is non-idempotent.

Tests must simulate provider state persisting across restarts. A mock that resets after a crash does not prove real recovery.

## 15. Practical example: payment timeout reconciliation

Suppose the local service sends capture, the provider executes it, and the response times out. Local state is `CAPTURE_PENDING_UNKNOWN`.

### 15.1. Expected recovery

- Query using provider operation ID or idempotency key.
- If provider reports `CAPTURED`, update local to `PAID`.
- Save provider reference.
- Emit `PaymentCaptured` event per policy.
- Do not send a new capture.
- Close reconciliation task.
- Retrying the same recovery command creates no duplicate captures or events.

### 15.2. Test

~~~python
def test_reconciliation_confirms_capture_without_second_charge(system):
    operation = system.start_capture(order_id="O-9")
    system.provider.complete_capture_but_drop_response(operation.key)

    system.simulate_worker_crash(operation.id)
    system.restart_recovery_worker()
    system.reconcile(operation.id)

    assert system.order_state("O-9") == "PAID"
    assert system.provider_capture_count(operation.key) == 1
    assert system.local_provider_reference(operation.id) is not None
    assert system.payment_captured_event_count(operation.id) == 1
    assert system.reconciliation_state(operation.id) == "RESOLVED"
~~~

If the provider does not support lookups or idempotency, expected recovery may be `MANUAL_REVIEW`. Never automatically retry capture when the prior outcome is undetermined.

## 16. Practical example: event consumer and dead-letter

Suppose the consumer receives `OrderConfirmed`, but the payload lacks an order ID. Policy requires quarantining the message, creating an incident, and leaving order state unchanged.

### 16.1. Expected final state

- Message moves to dead-letter.
- Consumer creates no shipment.
- Order state unchanged.
- Incident record exists with message ID and reason.
- Original message preserved per retention policy.
- No infinite retries on the main queue.
- If message is fixed and replayed, replay has auditing and idempotency checks.

### 16.2. Test

~~~python
def test_invalid_event_is_quarantined_without_business_effect(system):
    message = invalid_order_confirmed_event(order_id=None)

    system.publish(message)
    system.drain_consumer()

    assert system.dead_letter_contains(message.id)
    assert system.shipment_count_for_message(message.id) == 0
    assert system.incident_exists(message.id, reason="MISSING_ORDER_ID")
    assert system.main_queue_retry_count(message.id) == 0
~~~

If the broker dead-letter operation is asynchronous, await the condition via deadline-bounded polling. Checking the dead-letter record does not mean the business workflow is resolved; the incident may require manual review.

## 17. Appropriate test levels

### 17.1. Unit tests

Use unit tests to verify:
- Recovery decisions per failure category.
- Valid/invalid state transitions.
- Compensation plan generation.
- Retry eligibility.
- Mapping from provider status to domain state.
- Terminal-state predicates.
- Preventing terminal states from reverting per policy.

Unit tests do not prove real transactions, brokers, providers, or persistence converge.

### 17.2. Integration tests

Use integration tests to verify:
- Transaction commit/rollback.
- Durable persistence of recovery state.
- Outbox and queue coordination.
- Consumer duplicate handling.
- Retries after worker restarts.
- Compensation with real persistence.
- Reconciliation queries and local state updates.
- Leases, locks, and concurrency.
- Durable state after connections/processes terminate.

### 17.3. Contract tests

Use contract tests to verify:
- Provider response/status semantics.
- External operation lookups.
- Compensation API requests/responses.
- Message schemas and error codes.
- Dead-letter/replay metadata if contractual.
- Statuses and error responses consumers depend on.

Contract tests do not prove the entire workflow converges. Integration tests are required for multi-component coordination.

### 17.4. End-to-end or workflow tests

Use when verifying a critical flow from command to terminal state across multiple services. Keep counts focused because broad tests are slow and harder to diagnose. Dedicated unit/integration/contract tests remain essential for pinpointing causes when workflow tests fail.

### 17.5. Scope selection table

| Condition | Unit | Integration | Contract/E2E |
|---|---|---|---|
| Selecting recovery action by error type | Primary | Optional | No |
| State transition rules | Primary | Persistence state | Contract if public |
| Local transaction rollback | Insufficient | Primary | No |
| Cross-service compensation | Decision logic | Primary | Related API contracts |
| Provider outcome reconciliation | Mapping logic | Primary | Provider contract |
| Consumer dead-letter behavior | Decision logic | Broker integration | Message contract |
| Workflow terminal state | Supporting | Primary | E2E for critical flows |
| Eventual consistency deadline | Insufficient | Primary | SLA/contract when published |
| Manual handoff | Policy logic | Persistence/task integration | API contract if any |

## 18. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Asserting only that handler threw no exception | Misses bad data or side effects | Read durable state and invariants |
| Treating executed retry as successful recovery | Retry may fail or duplicate effects | Verify terminal state |
| Assuming every recovery must end in SUCCESS | Forces wrong business result when reject/compensate is required | Define terminal state per failure mode |
| Checking only status field | Relationships and side effects can still be wrong | Verify related invariants |
| Using cache as source of truth | Reads stale state | Identify authoritative sources |
| Using fixed sleeps for eventual consistency | Slow and flaky tests | Poll condition with deadline |
| Waiting forever for convergence | Masks hung workflows | Enforce clear SLAs/deadlines |
| Treating message ack as business completion | Consumer may ack before committing | Inspect durable consumer state |
| Treating dead-letter as business success | Workflow may remain unhandled | Check incident/manual handoff |
| Treating compensation as rollback | Original side effects still exist in history | Verify compensation and audit |
| Ignoring partial compensation | Reports terminal prematurely | Inspect each resource and pending task |
| Not simulating real crashes | Cleanup paths hide failure windows | Fault injection/process restarts |
| Mocking provider to prove provider effects | Misses external duplicates | Stateful provider simulator or sandbox |
| Non-idempotent recovery | Retrying recovery creates extra side effects | Re-run with same operation ID |
| Not testing stale workers | Old worker overwrites newer results | Fencing/version/concurrency tests |
| Checking state after a single read | State may be overwritten by old events | Check after drain/replay and versioning |
| Not tracing terminal state | Unclear why operation closed | Save reason, operation ID, and audit |

## 19. Workflow for designing post-recovery final-state tests

1. **Read requirements:** identify failure modes and recovery policies.
2. **Decompose conditions:** separate each failure point and recovery action.
3. **Define terminal states:** list permitted outcomes and forbidden states.
4. **Write invariants:** entities, relationships, counts, amounts, events, and side effects.
5. **Identify authoritative sources:** database, provider, broker, workflow store, or ledger.
6. **Identify consistency model:** strong, read-your-writes, or eventual consistency.
7. **Set completion criteria:** terminal predicate and deadline.
8. **Analyze pending work:** retries, compensations, outbox, reconciliation, or manual tasks.
9. **Design failure injection:** before/after claim, write, commit, external effect, and ack.
10. **Design repeated recovery:** retries, redeliveries, worker restarts, and duplicate commands.
11. **Inspect final state:** read via independent connections or clients.
12. **Check positive/negative side effects:** required effects present and forbidden effects absent.
13. **Check history/versions:** valid transitions, audit, and event ordering.
14. **Select test levels:** unit for decisions, integration for persistence/workflows, contract for external boundaries.
15. **Collect evidence:** state snapshots, operation IDs, provider references, and traces.
16. **Evaluate limits:** document unverified guarantees.
17. **Trace:** link tests to requirements, recovery policies, and failure modes.

## 20. Practical templates

### 20.1. Recovery requirement template

| Field | Content |
|---|---|
| Requirement ID | REC-001 |
| Operation ID | Logical operation |
| Failure point | Step where error occurs |
| Failure category | Retryable / Terminal / Unknown |
| Completed steps | Steps finished |
| Possible side effects | Side effects that may have happened |
| Recovery action | Retry / Compensate / Reconcile / Manual |
| Allowed terminal states | Permitted states |
| Forbidden states | Disallowed states |
| Completion condition | Exit criteria |
| Deadline | Per SLA/policy |
| Authoritative source | Where verified |

### 20.2. Terminal invariant template

| Field | Content |
|---|---|
| Invariant ID | INV-REC-001 |
| Requirement ID | REC-001 |
| Terminal state | COMPENSATED |
| Entity conditions | Order state, reservation state |
| Relationship conditions | Foreign key/resource linkage |
| Count/value conditions | Capture count, stock, amount |
| Required side effects | Release event/audit |
| Forbidden side effects | Shipment, duplicate capture |
| Pending work | No auto tasks or has manual task |
| Evidence source | DB/provider/broker/workflow |
| Observation deadline | SLA/policy |

### 20.3. Recovery test case template

| Field | Content |
|---|---|
| Test ID | TC-REC-001 |
| Requirement ID | REC-001 |
| Initial state | Pre-failure state |
| Injected failure | Point and error type |
| Recovery trigger | Retry/restart/reconcile |
| Expected terminal state | Final state |
| Required invariants | Conditions that must hold |
| Forbidden effects | Side effects prohibited |
| Pending work | Remaining task statuses |
| Observation boundary | DB/provider/broker |
| Deadline | Convergence bound |
| Evidence | State snapshot, trace, IDs |

### 20.4. State snapshot template

| Component | Expected | Actual | Source |
|---|---|---|---|
| Workflow | COMPENSATED | Observed value | Workflow store |
| Order | CANCELLED | Observed value | Order DB |
| Inventory | No active reservation | Observed value | Inventory service |
| Payment | VOIDED | Observed value | Provider/ledger |
| Outbox | Drained | Observed value | Outbox store |
| Manual task | None | Observed value | Case management |

### 20.5. Failure evidence template

| Field | Content |
|---|---|
| Failure ID | REC-FAIL-001 |
| Requirement/Condition | REC-001 |
| Operation ID | Logical command |
| Failure injection point | Before/after commit or external call |
| Recovery attempts | Count and timestamps |
| Expected terminal state | Required state |
| Actual state | Observed state |
| Violated invariant | Failing condition |
| Pending work | Retry/compensation/manual |
| Authoritative evidence | DB/provider/broker |
| Trace references | Correlation and event IDs |
| Classification | Product defect / Environment / Requirement gap |

### 20.6. Terminal-state review template

| Question | Result |
|---|---|
| Is terminal state permitted by requirements? | Yes / No |
| Do all business invariants hold? | Yes / No |
| Are mandatory side effects confirmed? | Yes / No |
| Are forbidden side effects absent? | Yes / No |
| Were authoritative sources read? | Yes / No |
| Did eventual consistency converge within deadline? | Yes / No / N/A |
| Are automatic retries/compensations still pending? | Yes / No |
| Does manual handoff have an owner and evidence? | Yes / No / N/A |
| Is repeated recovery safe? | Yes / No |
| Are audit and correlation complete? | Yes / No |
| Are evidence limitations documented? | Yes / No |

## 21. Pre-handoff checklist

- [ ] Failure modes and recovery policies are defined.
- [ ] Allowed terminal states are clearly listed.
- [ ] Intermediate states are not mistaken for terminal states.
- [ ] Recovery completion is distinguished from handler return or retry invocation.
- [ ] Business invariants are explicitly written.
- [ ] Both required conditions and forbidden conditions are verified.
- [ ] Entities, relations, counts, amounts, and versions are verified.
- [ ] Authoritative sources for each state are identified.
- [ ] Caches/projections are not used as sole proof when potentially stale.
- [ ] Consistency models and convergence deadlines are documented.
- [ ] Transaction commits/rollbacks are read from independent connections.
- [ ] Compensations are verified step by step.
- [ ] Partial compensation is not reported complete.
- [ ] Reconciliation verifies the exact provider operation.
- [ ] Unknown outcomes are not treated as definite failures.
- [ ] Retries and repeated recoveries create no duplicate side effects.
- [ ] Crashes/restarts are tested at critical failure windows.
- [ ] Dead-letters create incidents or manual handoffs per policy.
- [ ] Manual tasks have owners, reasons, and authorization.
- [ ] Duplicate/out-of-order events do not regress state.
- [ ] Projections are checked after related events finish processing.
- [ ] No unexpected automatic tasks remain in terminal states.
- [ ] Pending manual work is explicitly surfaced if permitted.
- [ ] Tests use deterministic synchronization/polling without arbitrary sleeps.
- [ ] Every assertion traces to requirements and boundaries.
- [ ] Evidence suffices for investigation without leaking sensitive data.
- [ ] Test limitations are documented.

## Conclusion

Recovery testing must prove the system reached a permitted final outcome and that all business invariants hold. That outcome may be `COMPLETED`, `REJECTED`, `COMPENSATED`, `RECONCILED`, or a handoff state like `MANUAL_REVIEW` per policy. A handler returning success, a retry executing, or a message being ACKed does not prove the workflow recovered.

Define terminal states, sources of truth, required or forbidden side effects, pending work, and convergence deadlines. Verify durable data across transactions, providers, brokers, and workflow stores; use fault injection to cover crash windows; run recovery repeatedly to verify zero duplicate effects. For eventual consistency, wait conditionally with deadlines and check state after related events finish processing. Every test should tie final state to invariants, failure modes, and concrete evidence so outcomes are traceable.
