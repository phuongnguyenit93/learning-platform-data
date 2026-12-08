# Schedule cancellation — Safely cancelling execution schedules

## 1. Objectives and scope

In the **Schedulers** chapter, schedule cancellation is the mechanism for terminating an execution schedule under an explicit business contract. Cancelling a schedule is not merely deleting a cron row or removing a message from a queue. The system must define which runs are prevented, which in-flight work may continue, and from what point the cancellation decision takes effect.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, focusing on protecting business rules against unauthorized operations, bypassed controls, and duplicate effects. The topic connects business invariants, state machines, object-level authorization, transactions, idempotency, and logic-attack testing in scheduling flows.

After this lesson, you will be able to:

- Distinguish cancelling a schedule, cancelling a single run, cancelling a job, and cancelling a business operation.
- Define boundaries between cancel requested, cancellation effective, and cleanup completed.
- Prevent stale messages or cache-holding schedulers from continuing to make business decisions after a schedule is cancelled.
- Coordinate cancellation with execution using transactions and concurrency control mechanisms.
- Design retries, audits, UIs, and tests that accurately reflect cancellation scope.

## 2. Scenario: reported cancelled while tasks keep running

A system lets tenants create recurring billing schedules. The scheduler finds due schedules, creates a run, and pushes a job into a queue. Workers process the job and call a payment provider.

```text
10:00:00  Scheduler pushes run R into queue
10:00:02  User cancels schedule S; UI reports cancelled
10:00:03  Worker picks up R and creates a charge command
```

If the cancel API only deletes the cron configuration while the worker trusts that a queued message was already authorized, a charge command is still created after the user received cancellation confirmation. Another scheduler holding stale cache could also continue emitting jobs.

Conversely, if an operation was already accepted before cancellation, the system may need to complete or reconcile it. Labeling every effect occurring after cancellation timestamp as a bug is also inaccurate if the contract permits completing prior operations.

The core issue is the **business acceptance point**, not solely when a message is emitted or when an external effect finishes.

## 3. Which object is being cancelled?

### 3.1. Four levels to keep separate

| Object | Meaning | Cancellation typically affects |
| --- | --- | --- |
| Schedule | Rule generating runs over time | Future runs or new decisions originating from the schedule |
| Occurrence | A specific scheduled run | One execution slot, e.g., the day-22 processing period |
| Job or attempt | Work assigned to a worker or one retry try | Processing progress, checkpoints, and run ownership |
| Operation | Specific business decision already accepted | Effects such as charging, refunding, or sending notifications |

One schedule can spawn many occurrences; one occurrence can have many attempts; one batch job can create many operations. Cancelling a schedule does not automatically reverse every operation already spawned.

For example, cancelling a report-export schedule prevents new exports, but retention policy and download permissions for already-generated files are separate concerns. Cancelling a billing schedule does not inherently refund collected money or terminate a service contract. Those changes require dedicated workflows and permissions.

### 3.2. Cancelling, pausing, and skipping once

- **Cancel schedule:** terminates the schedule; in this lesson's model, this state is terminal.
- **Pause:** stops creating or accepting work per policy, and may resume later.
- **Skip one occurrence:** does not execute one specific period while keeping others.
- **Cancel operation:** attempts to stop a specific effect according to the operation's capabilities and state.

Do not use a single `enabled = false` flag to overload all of these meanings if the product needs to distinguish them. A "re-enable" endpoint on a cancelled schedule could accidentally revive stale messages or periods that are no longer permitted.

## 4. Define the cancellation contract before implementation

### 4.1. Different commitment levels

| Contract | What is guaranteed | What requires separate handling |
| --- | --- | --- |
| Stop creating new occurrences | Scheduler stops materializing new runs after the cancel point | Previously created jobs may still run |
| Stop accepting new operations | Workers stop accepting new business decisions after the cancel point | Previously accepted operations may continue |
| Attempt to stop in-flight work too | Send and handle stop requests at checkpoints or downstream | Partial completion or unknown outcomes may exist |
| Prevent all external effects past a point | Effect-executing parties also participate in expiration or cancel checks | Cannot be achieved by deleting cron in the app alone |

This lesson uses the **stop accepting new operations** contract: once the cancel transaction commits, no additional operations may be accepted based on that schedule. Previously accepted operations are handled under separate policies—they may continue, be cancelled, or require reconciliation.

This contract is stronger than merely stopping new occurrences, without promising to recall an in-flight network request that already reached a provider.

### 4.2. Effective point and API response

Distinguish three milestones:

```text
cancel_requested_at    = time the system receives or records the cancel request
cancellation_effective = cancel decision committed at the authoritative source
cleanup_completed_at   = cleanup steps completed within defined scope
```

In this lesson's transactional design, cancellation takes effect when the schedule state change commits successfully. A timestamp captured inside the transaction records the decision; it is not itself a precise wall-clock measurement of the commit instant.

Ordering between cancellation and operation acceptance is established via locks or a consistent protocol, not by comparing two timestamps from two machines.

The API can respond immediately after commit that the schedule is cancelled and older work is being handled. If the API merely queues the cancel request and returns, it must report **request received**, not **cancellation effective**.

### 4.3. Questions the contract must answer

1. Are messages already in the queue that have not yet created an operation blocked?
2. Do operations already accepted but not yet sent to the provider continue?
3. Are running batches stopped before each item or only between chunks?
4. How are external failures or timeouts cancelled, reconciled, or continued?
5. Who may cancel and who may view operations still in progress?
6. If a replacement schedule is created, are old periods eligible for catch-up?

Never let the answers depend on which worker happens to pick up a message.

## 5. Business invariants for schedule cancellation

### 5.1. Object-level authorization

```text
actor is permitted to cancel schedule S
AND actor has valid access relationship with S.tenant_id
AND reason and extra conditions for the schedule type are met
```

Permission to create a schedule does not always imply permission to cancel all schedules of that type. A distinct role, approval, or scoped operational permission may be required. The backend must check against the actual schedule rather than trusting `tenantId`, `ownerId`, or `scheduleId` from the request.

An unguessable schedule ID is not an authorization mechanism. Endpoints for viewing cancellation status, viewing remaining jobs, cancelling occurrences, and retrying also need their own authorization checks.

### 5.2. Never accept new operations after cancellation

For schedule S and operation O:

```text
If cancellation(S) precedes acceptance(O)
in the authoritative decision order,
then O must not be accepted based on S.
```

Every path creating operations from a schedule must pass through the same check gate: scheduler, worker, catch-up, manual retry, dead-letter queue replay, and administrative tools.

### 5.3. Never resurrect a schedule or double effects

- `CANCELLED` must not revert to `ACTIVE` due to a stale message or endpoint retry.
- Retrying a cancel request must not start a new lifecycle or overwrite the first cancellation.
- Each occurrence and operation has a business-meaningful stable deduplication identifier.
- Incrementing worker generation or control epoch must not automatically generate a new charge key for the same operation.
- Baseline invariants still hold: limits, object permissions, valid state, and total authorized monetary amounts.

### 5.4. Accepted effects must remain traceable

Do not delete schedules, jobs, operations, or audit records merely to achieve a clean UI state saying "nothing left running." Stopping new spawns and handling already-spawned work are two responsibilities needing separate evidence.

## 6. Data model and state machine

### 6.1. Schedule control data

```text
Schedule
  id
  tenant_id
  owner_ref
  schedule_type
  resource_scope
  lifecycle_state
  rule_version
  control_epoch
  next_due_at
  cancelled_at
  cancelled_by
  cancellation_reason
  cancellation_request_id
  version

Occurrence
  id
  schedule_id
  schedule_control_epoch
  scheduled_for
  business_period_key
  state
  operation_ref

Operation
  id
  occurrence_id
  tenant_id
  business_request_key
  accepted_at
  state
  external_effect_ref
```

`version` supports optimistic/concurrent update control. `control_epoch` identifies the control generation to detect jobs spawned from stale states. `rule_version` describes the timing rule or schedule parameter version. Do not assume these three fields substitute for one another.

`schedule_control_epoch` is the execution condition granted to the occurrence. If the current epoch differs, the worker must apply an explicit policy, typically blocking stale unaccepted work. Carrying the epoch in the message without checking it at the effect-creation point provides no protection.

### 6.2. Schedule lifecycle

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> PAUSED: Pause
    PAUSED --> ACTIVE: Resume per policy
    ACTIVE --> CANCELLED: Cancellation effective
    PAUSED --> CANCELLED: Cancellation effective
    ACTIVE --> COMPLETED: Defined period count finished
    CANCELLED --> [*]
    COMPLETED --> [*]
```

To recreate after `CANCELLED`, create a new schedule under current permissions and approvals, referencing the old schedule if needed for traceability. Never revive the old record via a repeated request.

If pausing and resuming change `control_epoch`, define how occurrences from the prior epoch are handled. Do not automatically catch up old periods merely because the schedule returned to `ACTIVE`.

### 6.3. Schedule state is not the state of every operation

A `CANCELLED` schedule may still link to `PROCESSING` or `UNKNOWN` operations. This is not necessarily a contradiction if they were accepted before the cancellation point.

Represent them separately:

```text
schedule_state = CANCELLED
cancellation_scope = STOP_NEW_ACCEPTANCE
accepted_operations_remaining = 2
cleanup_state = IN_PROGRESS
```

Cleanup state describes only the defined work scope and must not implicitly mean all historical effects were undone.

## 7. Placing the verification gate at the business acceptance point

### 7.1. Deleting timers or messages is only cleanup

An already-fired timer may be running on another node. Messages may sit in queues, worker memory, or be redelivered after timeouts. Brokers may not support exact deletion of already-delivered messages.

Therefore, cancelling timers, removing delayed messages, and purging caches can reduce wasted work, but they are not sole proof that the schedule stopped creating effects.

The mandatory safeguard is where workers accept new operations. This point reads the schedule's authoritative state and coordinates with the cancel transaction.

```mermaid
sequenceDiagram
    actor User as User
    participant API as Cancel API
    participant DB as Authoritative State Store
    participant Queue as Queue
    participant Worker as Worker

    Queue->>Worker: Message for previously created occurrence
    User->>API: Request to cancel schedule
    API->>DB: Lock schedule, verify permissions
    API->>DB: Set CANCELLED, increment epoch, write audit & outbox
    API->>DB: Commit
    API-->>User: Schedule cancelled within committed scope
    Worker->>DB: Lock schedule before accepting operation
    DB-->>Worker: CANCELLED or mismatched epoch
    Worker->>DB: Record suppressed occurrence, create no new operation
```

### 7.2. Locking convention for the example

Assume schedule, occurrence, and operation reside in the same database. Every operation-acceptance path and cancel path locks the same schedule record. Lock ordering is unified:

```text
schedule -> occurrence -> business target object to modify
```

The cancel transaction only needs to lock the schedule and related control data. Never hold locks while waiting on providers or scanning millions of jobs for cleanup.

Cancel permissions and execution permissions also need their own consistency mechanisms. Locking the schedule serializes decisions about the schedule; it does not automatically synchronize with role changes in an independent identity service.

If schedules and operations live in two data domains without a shared transaction, a remote read of `ACTIVE` followed by a local operation write cannot uphold a strict commitment. In that case, an authoritative acceptance gate, a write-side verified version protocol, or an explicitly published weaker contract is required.

## 8. Java example: cancel API with transaction and idempotency

The code below illustrates a Java application architecture. Repositories, domain objects, and events are hypothetical components. Do not treat this as a ready-to-run library to copy verbatim.

```java
@Transactional
public CancellationReceipt cancelSchedule(
        Actor actor, CancelScheduleCommand command) {

    // Tenant comes from an access-verified context.
    Schedule schedule = schedules.lockByIdAndTenant(
            command.scheduleId(), actor.currentTenantId());

    authorization.requireCanCancelSchedule(actor, schedule);

    var previous = cancellationCommands.find(
            actor.currentTenantId(),
            actor.id(),
            command.idempotencyKey());

    if (previous.isPresent()) {
        previous.get().requireSamePayload(command);
        return previous.get().receipt();
    }

    if (schedule.isCancelled()) {
        // Preserve original canceller, reason, and epoch of the first cancellation.
        CancellationReceipt existing = receipts.fromCancelled(schedule);
        cancellationCommands.recordResult(actor, command, existing);
        return existing;
    }

    schedule.requireCancellableState();
    Instant decisionAt = databaseTime.wallClockNow();

    schedule.cancel(
            actor.id(),
            command.reason(),
            command.requestId(),
            decisionAt); // Set CANCELLED and increment control_epoch.

    schedules.save(schedule);
    audit.appendScheduleCancelled(schedule, actor, command, decisionAt);
    outbox.appendScheduleCancellationCommitted(
            schedule.id(), schedule.controlEpoch());

    CancellationReceipt receipt = receipts.fromCancelled(schedule);
    cancellationCommands.recordResult(actor, command, receipt);
    return receipt;
}
```

Key requirements:

- Authorization checks occur before returning replayed results, so an idempotency key never becomes a way to read schedules the actor cannot access.
- `reason` input is length-validated and rendered safely. It is an actor-supplied reason, not an independent system finding.
- There is a unique constraint for the chosen key scope, such as `(tenant_id, actor_id, command_type, idempotency_key)`. Reusing a key with a different payload must conflict.
- On unique conflicts from competing requests, the losing transaction rolls back and then handles replay or conflict; never swallow errors and partially commit.
- `schedule.cancel` only permits transitioning `ACTIVE` or `PAUSED` to `CANCELLED`, never reopening a terminal state.
- Audit, outbox, schedule state, and command result are written in the same transaction. Never return effective cancellation confirmation before the transaction actually commits.
- The timestamp in the receipt describes when the decision was recorded per contract, not proof of ordering between two competing transactions.
- Do not purge all messages or call providers inside this transaction. Cleanup is handled separately and can be retried.

If the product uses optimistic concurrency with `If-Match` or versions, clearly define how to respond when the schedule has changed. Never let an old cancel request accidentally cancel a replacement schedule by matching only a reusable display name.

## 9. Java example: worker blocking occurrences after cancellation

Workers do not accept `isCancelled = false` in a message as truth. Messages only wake up processing; schedule and occurrence data are loaded from the trusted store.

```java
@Transactional
public AcceptanceOutcome acceptScheduledOperation(
        WorkerIdentity worker, OccurrenceRef reference) {

    // The occurrence -> schedule relationship must be immutable.
    var header = occurrences.loadImmutableHeader(reference.occurrenceId());
    Schedule schedule = schedules.lockById(header.scheduleId());
    Occurrence occurrence = occurrences.lockByIdAndSchedule(
            header.id(), schedule.id());

    workerPolicy.requireScheduleType(worker, schedule.type());

    if (occurrence.acceptedOperationId() != null) {
        // Return only the existing operation for separate completion or reconciliation.
        // Do not create a new operation even if the message is redelivered.
        return AcceptanceOutcome.alreadyAccepted(
                occurrence.acceptedOperationId());
    }

    if (occurrence.isSuppressed()) {
        return AcceptanceOutcome.suppressed();
    }
    occurrence.requireAcceptableState();

    if (!schedule.isActive()
            || occurrence.scheduleControlEpoch() != schedule.controlEpoch()) {
        occurrences.suppressIfUnaccepted(occurrence);
        audit.appendOccurrenceSuppressed(schedule, occurrence);
        return AcceptanceOutcome.suppressed();
    }

    Instant decisionAt = databaseTime.wallClockNow();
    duePolicy.requireEligibleNow(occurrence, decisionAt);
    authorization.requireCurrentExecutionBasis(schedule, occurrence);

    // Lock target objects in defined order; do not call external services.
    var target = resources.lockWithinScope(
            schedule.tenantId(), schedule.resourceScope(), occurrence);
    businessRules.requireOperationAllowed(target, occurrence);

    Operation operation = operations.insertAccepted(
            schedule, occurrence, target, decisionAt);

    businessRules.reserveRequiredResources(target, operation);
    occurrences.linkAcceptedOperation(occurrence, operation.id());
    audit.appendScheduledOperationAccepted(schedule, occurrence, operation);
    outbox.appendOperationReady(operation.id());
    return AcceptanceOutcome.accepted(operation.id());
}
```

Requirements that must accompany this code:

- The schedule remains locked until commit. A cancel transaction cannot slip between the status check and operation acceptance.
- `decisionAt` is the due-eligibility check timestamp in this example. Ordering of cancellation and acceptance is protected by locking; never rely on this timestamp to arbitrate contention.
- `requireCurrentExecutionBasis` verifies the execution basis suitable for the schedule type: valid system policy, delegation permissions, or approvals. An `ACTIVE` schedule alone is insufficient to skip business checks.
- `suppressIfUnaccepted` must never erase an already-accepted operation as if it never existed. The `alreadyAccepted` branch must only reference the existing operation.
- Unique constraints are needed for occurrences and business request keys. Inserting the operation, reserving resources, linking the occurrence, auditing, and writing outbox must be atomic.
- Other operation-creation paths, including admin actions or catch-up, must use the same acceptance boundary. Any write path bypassing the schedule lock breaks the commitment.
- If an accepted job has its own cancellation state, completion flows must read and obey that state. Never treat `alreadyAccepted` as permission to ignore operation cancellation.

### 9.1. Two valid contention orderings

```text
Case A — Cancel wins:
  C acquires schedule lock
  C transitions to CANCELLED and commits
  W acquires schedule lock
  W suppresses the unaccepted occurrence

Case B — Operation acceptance wins:
  W acquires schedule lock
  W verifies, creates operation O, and commits
  C acquires schedule lock
  C transitions to CANCELLED and commits
  O proceeds per accepted-operation policy
```

The moment a user clicks a button or a request hits the gateway does not determine the winner. If a cancel request waits on a lock, the UI may remain in a pending confirmation state. Keep transactions short and set appropriate timeouts so cancellation latency is not prolonged.

### 9.2. Why check-then-write is insufficient

The following flow has a check-then-use gap:

```text
Worker reads ACTIVE
API cancels schedule and commits
Worker creates a new operation from the stale read
```

Conditional updates or version checks can replace explicit locks if all necessary mutations are coordinated atomically. However, an `UPDATE schedule ... WHERE version = ?` running after calling a provider cannot recall effects that already happened.

## 10. Caches, multi-node schedulers, and due schedules

### 10.1. Caches are for finding candidates

Schedulers can use caches or read replicas to find schedules that appear due, but materializing occurrences should re-verify authoritative state if avoiding wasted work matters. Even if that step is slightly stale, the operation acceptance gate must still uphold the cancellation contract.

Never use cache TTL as the maximum window during which a cancelled schedule is still allowed to create operations, unless the product intentionally adopts such a delayed contract. The strict contract in this lesson never accepts stale `ACTIVE` caches to bypass the acceptance gate.

Cancel events can purge caches, remove timers, or mark pending jobs, but delayed events must never invalidate a committed `CANCELLED` state.

### 10.2. Leader election does not replace cancellation checks

A node believing it is still the old leader can wake up after losing its lease. It can still emit messages if downstream does not check execution conditions.

The schedule's `control_epoch` detects stale occurrences; the run's generation detects stale workers. Both mechanisms serve different purposes and both must be verified at the effect-acceptance point.

If fencing tokens protect an external system, the receiver must store and reject stale tokens. Merely adding a token number to logs or headers that downstream ignores provides no cancellation guarantee.

### 10.3. Catch-up and schedule replacement

After downtime, a scheduler may look for missed periods to catch up. That mechanism must check current schedule state and never create new operations from a cancelled schedule.

When users create a replacement schedule, do not automatically transfer all unexecuted periods from the old schedule to the new one. If both schedules serve the same business obligation, such as the same billing period, deduplication keys may need to bind to that obligation rather than solely `schedule_id`.

For example, creating a new schedule for an already-charged period must not grant permission to charge a second time merely because the schedule ID changed. This limit is a business invariant and must be enforced at the business layer.

## 11. Accepted operations and effects that cannot be revoked immediately

### 11.1. Do not conflate schedule cancellation with operation cancellation

After a schedule is cancelled, an already-accepted operation may be in various states:

| Operation state | Handling to consider |
| --- | --- |
| Reserved but not yet sent externally | Continue or cancel per operation policy; conditionally release resources |
| Provider call in flight | May have passed the point of no return; do not conclude from schedule state alone |
| Timed out, outcome unknown | Reconcile with stable operation key; avoid creating new effects |
| Succeeded | Preserve evidence; compensation or refund is a separate workflow if permitted |
| Confirmed failed | Update state and release resources per invariants |

If the product offers an "attempt to stop in-flight work" option, check operation-cancellation permissions separately and persist the stop request durably. That may not finish inside the schedule-cancellation transaction.

Never release reserved funds merely because the schedule is `CANCELLED` while the provider may still have processed the call. Releasing early and letting a new operation reuse the limit can exceed the total permitted amount.

### 11.2. Points of no return

For a write wholly within the database, the system can check cancellation state in the same transaction as the change. For sending email, transferring money, or calling another system, determine what the receiver supports:

- Cancelling by operation ID before execution.
- Deadlines verified at the execution point.
- Idempotency keys and status-query APIs.
- Separate compensating operations after effects complete.

If the receiver does not support cancellation and has accepted the request, the application cannot guarantee the effect will not occur merely by changing schedule state.

Never rely on checking "schedule still active" right before a network call to promise no post-cancel effects. The cancel transaction can still commit after the check and before the receiver executes. Stronger guarantees require the receiver to participate in the control protocol.

### 11.3. Long batches must have clear acceptance units

A job spawning 1,000 operations can use two models:

1. Accept each item in its own transaction; schedule cancellation blocks unaccepted items.
2. Accept a concrete batch as one aggregate operation with fixed scope; completing the batch follows a separate contract.

Do not accept an empty job before cancellation and then use it as authority to arbitrarily spawn 1,000 new operations afterward. If each item is a new business decision, each item must pass through the acceptance gate.

Bounding batch sizes and transaction durations helps cancellation take effect within reasonable operational latency. Never hold a schedule lock for hours to finish an entire batch.

## 12. Idempotency and user feedback

### 12.1. Calling cancel multiple times

A cancel request may commit while the response is lost. Client retries must not transition the schedule again or overwrite the original canceller.

```text
Same key, same content -> return existing command result within permitted scope
Same key, different schedule or different critical content -> conflict
Schedule already CANCELLED, new key -> appropriate response; never revive or re-cancel
```

Fingerprints are computed server-side from canonicalized data. Tenant, schedule ID, cancellation scope, and meaning-affecting parameters must be included in comparisons per design. Idempotency never permits bypassing current permission checks to view results.

### 12.2. A scope-accurate status response

After cancellation takes effect, a status-reading endpoint might return:

```json
{
  "schedule_id": "schedule-S1",
  "state": "CANCELLED",
  "cancellation_scope": "STOP_NEW_ACCEPTANCE",
  "decision_recorded_at": "2026-11-22T10:00:02Z",
  "cleanup_state": "IN_PROGRESS",
  "accepted_operations": {
    "observed_at": "2026-11-22T10:00:04Z",
    "processing": 1,
    "result_unknown": 0
  }
}
```

This is illustrative data for a status query; not every field is required in the cancel command's receipt. Idempotent command results describe the initial decision; the status endpoint provides the latest progress within the system's consistency capabilities.

An accurate message for this example would be: "Schedule cancelled. The system will not accept new operations from this schedule. One previously accepted operation is still processing."

Never report "all work stopped" merely because the scheduler no longer displays the schedule. If counts come from an eventually consistent projection, show the observation timestamp or corresponding caveat instead of presenting it as an absolute real-time snapshot.

### 12.3. Retries and resumes must not reopen permissions

Commonly overlooked paths include:

- Retrying failed jobs on an operations dashboard.
- Resuming from a checkpoint.
- Replaying messages from a dead-letter queue.
- Catching up missed periods after downtime.
- Cloning or creating a replacement schedule.

Retrying an existing operation only processes that operation according to its current state. A request to create a new operation from a cancelled schedule must be blocked. Operations staff must never accidentally run with full system privileges merely by clicking a retry button.

### 12.4. Bulk cancellation has its own scope

If the product allows "cancel all schedules for an account," listing and cancelling schedules one by one can create a window where only part is cancelled. Report progress clearly or use a shared control gate checked by every acceptance step if immediate scope-wide guarantees are needed.

Never claim all schedules stopped when only a cancel batch was enqueued. Bulk cancellation permissions and result viewing also require tenant, object, and audit controls.

## 13. Cleanup, auditing, and observability

### 13.1. Cleanup must be safely repeatable

The outbox from the cancel transaction can trigger:

1. Purging caches and deregistering timers.
2. Marking unaccepted occurrences as suppressed.
3. Attempting to remove delayed messages if supported by the platform.
4. Sending job-stop requests per selected scope.
5. Notifying users permitted to view cancellation results.

Each task needs a suitable deduplication identifier, such as schedule, cancellation epoch, and task type. Re-running must never flip the schedule back to `ACTIVE`, mistakenly cancel new unrelated operations, or release resources twice.

Reconciliation tasks can find cancelled schedules with incomplete cleanup to retry. Bulk updates must distinguish unaccepted occurrences from accepted operations; never overwrite both into a single "cancelled" state.

If timer removal fails, workers must still block new operations. If the acceptance gate cannot read authoritative state, never fall back to a stale `ACTIVE` cache to proceed under this lesson's strict contract. Wait for verification and retry within bounds.

### 13.2. Audit logs must be sufficient to arbitrate disputes

Record at minimum:

- Schedule ID, tenant, schedule type, and business scope.
- Actual cancellation requester, authorization basis, and safe reason code.
- Before/after states, versions, and before/after epochs.
- Request ID, idempotency reference, and decision-recording timestamp.
- Affected occurrences, jobs, operations, and their handling outcomes.
- Rejections due to cancelled schedule, stale epoch, or invalid permissions.
- Cleanup progress, operation cancellations, unknown outcomes, and compensations if any.

Successful cancellation audit must bind to the schedule change's commit transaction. A "cancel requested" log line written before commit is insufficient proof that cancellation took effect.

Never use timestamps from multiple machines as sole proof for "the operation was accepted before cancellation." Store the schedule version or epoch verified inside the acceptance transaction, along with links to the operation and cancellation event.

### 13.3. Operational metrics

| Metric | What to watch |
| --- | --- |
| Latency from request receipt to cancel commit | Are locks, long transactions, or auth services slowing cancellation? |
| Occurrences blocked by CANCELLED or stale epoch | Are there backlogged messages, stale caches, or stale schedulers? |
| Operations accepted under an invalid schedule state | Is a write path bypassing the verification gate? |
| Age of incomplete cleanup tasks | Are timer removal, job sync, or notifications stuck? |
| Old operations processing or outcome unknown | Which effects still require tracking post-cancellation? |
| Attempts to create new operations from cancelled schedules | Are there ops tool bugs or abuse attempts? |
| Cancel requests rejected by tenant authorization | Are there out-of-scope access attempts or role misconfigurations? |

An external effect completing after cancellation timestamp does not by itself prove a violation. Determine whether that operation was accepted before or after the cancellation decision in the authoritative order.

## 14. Logic-attack and failure testing matrix

| Scenario | How to reproduce | Result to prove |
| --- | --- | --- |
| Cancel another tenant's schedule | Actor T1 sends T2's schedule ID | Rejected; no state change or sensitive detail leak |
| Missing cancel permission | Actor only has view or creation rights in another scope | Cannot cancel merely by knowing the ID |
| Cancel before due time | Cancel then advance time past the run point | No new operations accepted |
| Message already in queue | Cancel after dispatch, before acceptance | Worker blocks stale message via source state |
| Stale ACTIVE cache | Retain stale cache after cancel commit | Cannot create new operations through acceptance gate |
| Cancel wins lock | Lock and commit cancel before worker | Unaccepted occurrence is blocked |
| Worker wins lock | Accept operation before cancel acquires lock | Only old operation proceeds per policy |
| Cancel transaction rolls back | Induce error before commit | No effective cancellation confirmation returned; audit does not fake success |
| Lost response after commit | Commit cancel then drop connection | Retry returns matching result; does not alter first cancellation |
| Same key, different payload | Change schedule ID or cancel scope | Conflict; does not apply another request's outcome |
| Two concurrent cancel requests | Same schedule, two valid actors | One state transition; clear evidence preserved; no arbitrary epoch bumps |
| Stale scheduler wakes up | Loses lease then resumes emitting work | Messages fail current state or epoch checks |
| Dead-letter replay | Replay old occurrence after cancellation | Does not revive schedule or create new operations |
| Retry old operation | Redeliver job with already-accepted operation | Reuses old operation; no duplicate effects |
| Batch running | Cancel after first item, before next item | Unaccepted items blocked per committed unit |
| Provider timeout | Provider may have processed before cancel | Does not release reservation prematurely; routes to proper reconciliation |
| Cleanup fails | Cannot remove timer or delayed message | Cancellation still blocks new acceptance; cleanup can retry |
| State store error | Cannot read schedule at acceptance gate | Does not rely on stale ACTIVE state to make new decisions |
| Pause then resume | Try using occurrence from prior epoch | Handled per agreed policy; no unintended catch-up |
| Create replacement schedule | Same obligation already processed earlier | Business key or invariant prevents duplicate effects |
| Catch-up after downtime | Schedule cancelled during system outage | No new operations created for missed periods of the cancelled schedule |
| Incomplete bulk cancel | Stop cancel batch mid-way | Status reflects committed subset; never claims all stopped |

Concurrency boundary tests must control lock acquisition ordering using barriers, latches, or transaction coordination mechanisms, rather than long `sleep` calls hoping to trigger a race.

Unit tests suit state transitions and permission decisions. Integration tests must prove locking behavior, unique constraints, rollbacks, audits, and outbox on a real data store. End-to-end API-to-worker tests must cover redelivered messages and retry or catch-up endpoints.

Do not check only the cancel API response. Verify **no unauthorized new operations exist**, no duplicate reservations or effects exist, and older operations continue to be tracked accurately.

## 15. Operational handling when work still appears after cancellation

1. **Verify the contract.** Was the user promised stopped occurrence creation, stopped acceptance, or attempting to stop in-flight operations too?
2. **Verify the cancel decision.** Check whether the transaction committed and what state and epoch exist at the authoritative source; never inspect only caches or scheduler dashboards.
3. **Classify the work.** Separate stale unaccepted messages, already-accepted operations, completed effects, and unknown outcomes.
4. **Find paths bypassing the gate.** Check workers, batches, retries, catch-up, admin tools, and stale schedulers. Isolate any flawed write path.
5. **Preserve evidence.** Keep audit, operation, idempotency, and reconciliation data. Do not delete jobs to hide remaining work.
6. **Safe cleanup and reconciliation.** Conditionally retry cleanup tasks, check the provider, and run authorized compensation workflows if needed.
7. **Fix root cause and reproduce in tests.** Prove the operation-creation path cannot bypass cancellation decisions before full restoration.

If only stale messages remain and get rejected by workers, the cancellation boundary may still be working properly despite slow cleanup. If a new operation was accepted after cancellation preceded it in the decision order, that is an invariant violation needing remediation.

## 16. Practical exercise

Design a recurring billing or notification schedule featuring a create-schedule API, cancel API, scheduler, queue, and workers. Use an emulated external adapter to inject latency, timeouts, and duplicate responses.

Requirements:

1. Clearly select cancellation scope; use the stop-new-acceptance contract as the baseline version.
2. Separate schedule, occurrence, attempt, and operation; define business-meaningful deduplication keys.
3. Enforce cancellation permissions by tenant and object; `CANCELLED` is terminal in the model.
4. Cancellation and acceptance use the same serialization mechanism; no long external calls inside transactions holding the schedule lock.
5. Stale messages, stale caches, retries, and catch-up cannot create new operations from a cancelled schedule.
6. Accepted operations are tracked separately, including unknown outcomes; never undo or release resources arbitrarily.
7. APIs distinguish cancel request received, cancellation effective, and cleanup completed.
8. Audit logs and tests suffice to explain the ordering between a cancel request and a competing operation.

Self-evaluate with these questions:

- If the cancel API commits while all old timers keep emitting messages, what condition actually prevents new effects?
- If a worker read `ACTIVE` before the user cancelled, why does it or doesn't it have authority to create an operation afterward?
- If the provider reports success after cancellation time, what evidence proves this was completing an old operation versus an unauthorized new decision?
- If a replacement schedule is created for the same business period, what prevents processing that period twice?
- If a cancel request loses its response, how could a retry avoid altering the schedule, canceller, or epoch?

A design meeting the goal answers with authoritative state, an acceptance gate, and concrete transaction boundaries. Deleting a schedule from the screen or removing a timer is insufficient proof that execution was safely cancelled.
