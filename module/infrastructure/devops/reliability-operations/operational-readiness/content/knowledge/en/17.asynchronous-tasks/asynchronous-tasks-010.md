# Defining Safe Task Stop, Resume, and Revocation Procedures

An asynchronous task can run for a few seconds or several hours: batch processing, data synchronization, report generation, sending notifications, file imports, or multi-step workflows. While a task is running, operators may need to stop it for maintenance, pause it when a dependency overloads, resume it after remediation, or cancel it because business requirements changed.

These operations look simple yet can occur right as a worker writes data, calls external systems, holds a lease, or processes messages. Abruptly killing processes can leave partial data, hold open resources, lose checkpoints, or trigger duplicate runs upon redelivery. Resuming from a bad checkpoint can skip or repeat side effects. Revoking a task already handed to another worker can leave two workers executing concurrently.

Operational design must define what **stop, pause, resume, and cancel/revoke** mean for each task type, data state, and resource. Procedures must coordinate across schedulers, queues, workers, workflow engines, and dependencies; support controlled stopping, safe resumption, execution-authority revocation, and post-operation verification.

## 1. Distinguishing stop, pause, resume, cancel, and revoke

Platforms vary in terminology. Services must define explicit semantics across APIs, runbooks, and operator UIs.

| Action | Operational meaning | Expected outcome |
|---|---|---|
| Stop | Instruct current process to stop claiming or processing further work | Worker halts at a safe point or exits after finishing uninterruptible steps |
| Pause | Temporarily suspend task progress while preserving state to resume later | Next business steps do not run; checkpoints and state are durably saved |
| Resume | Allow a paused task to continue from a verified state | Only one valid execution continues, without repeating side effects |
| Cancel | Mark the business request as no longer needing completion | Task enters cancelled state; active steps follow cancellation policy |
| Revoke | Withdraw execution authority or lease so the current worker can no longer commit results | Old worker cannot keep writing; authority can be safely reassigned |
| Force terminate | Immediately kill the process or execution | Used only when graceful stop fails and risks have been assessed |

Stop generally refers to a worker or process action; pause/resume refers to a task's business lifecycle; cancel expresses a decision to abandon the business goal; revoke strips execution authority. Never overload a single "stop" endpoint for all semantics if callers cannot tell what happened.

A paused task is not cancelled. Stopping a worker does not necessarily cancel its task—the scheduler may reassign the task afterward. Force termination can leave execution state unknown if the process dies mid-commit or mid-dependency call.

## 2. Modeling task lifecycles with a state machine

Before building control operations, define valid states and permitted transitions.

Reference state machine:

| State | Meaning | Common transitions |
|---|---|---|
| Queued | Accepted and awaiting a worker | Running, Cancelled |
| Running | Actively executing on a worker | PauseRequested, CancelRequested, Succeeded, Failed |
| PauseRequested | Pause requested; awaiting a safe stopping point | Paused, Failed |
| Paused | Progress saved; execution halted | ResumeRequested, Cancelled |
| ResumeRequested | Resume requested; awaiting execution authority | Running, Paused |
| CancelRequested | Cancel requested; completing or compensating current step | Cancelled, CompensationRequired, Failed |
| CompensationRequired | Prior side effects need handling before finishing | Compensating, ManualReview |
| Compensating | Running compensating actions | Cancelled, ManualReview, Failed |
| Succeeded | Finished successfully | Terminal state |
| Failed | An execution failed; task may retry if policy permits | RetryScheduled or terminal state |
| RetryScheduled | Waiting for next retry timestamp | Queued, Cancelled |
| Cancelled | Cancelled and verified no remaining work continues | Terminal state |
| ManualReview | Requires authorized human verification or resolution | Resume, Compensating, Cancelled |

Simplified flow:

~~~mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Running
    Queued --> Cancelled: Cancel
    Running --> PauseRequested: Pause
    PauseRequested --> Paused: Safe checkpoint
    Running --> CancelRequested: Cancel
    CancelRequested --> Cancelled: No outstanding side effect
    CancelRequested --> CompensationRequired: Side effect needs compensation
    CancelRequested --> Failed: Cancellation handling failed
    CompensationRequired --> Compensating
    Compensating --> Cancelled: Compensation verified
    Compensating --> ManualReview: Compensation uncertain
    Paused --> ResumeRequested: Resume
    Paused --> Cancelled: Cancel
    ResumeRequested --> Running: Lease acquired
    Running --> Succeeded
    Running --> Failed
    Failed --> RetryScheduled: Retry allowed
    RetryScheduled --> Queued: Retry due
~~~

Production state machines must also explicitly reject invalid transitions: disallow resuming a `Succeeded` or `Cancelled` task; disallow two concurrent resumes from spawning two executions; disallow cancelling a completed task to alter historical outcomes.

States must be durably persisted and transitioned under concurrency control. Never infer state merely from whether a worker process is alive or a queue still holds messages.

## 3. Defining safe stopping points

Not every block of code can be interrupted mid-flight. A task may be:

- Reading a data batch.
- Writing a database transaction.
- Uploading an object or writing files.
- Calling payment or email providers.
- Publishing messages.
- Updating multiple records sequentially.
- Holding locks, leases, or temporary resources.

A **safe stopping point** is a boundary where a task can halt without leaving invalid data states or losing information needed to resume.

A proper stopping point typically guarantees:

1. The current unit of work has committed or rolled back.
2. No open transactions or unreleased resources remain.
3. External side effects are recorded or clearly flagged as uncertain.
4. Checkpoints are durably saved after the corresponding unit's outcome commits.
5. Lease/ownership is updated per protocol.
6. Pause/cancel state is written with versioning to prevent races.

Never save a checkpoint before committing the data it describes. If a worker writes a checkpoint and dies before committing data, resuming skips uncommitted data. Conversely, if data commits before saving the checkpoint, the task may reprocess on resume—requiring idempotency or deduplication.

## 4. Cooperative cancellation instead of arbitrary process interrupts

Cooperative cancellation lets workers periodically check cancellation requests or receive signals via safe channels and stop at controlled boundaries.

A processing loop can:

1. Read task state and cancellation token.
2. Begin a small unit of work.
3. Complete or roll back that unit.
4. Persist outcomes and checkpoint within a suitable transaction.
5. Check for pause/cancel requests.
6. If requested, transition state and release lease.
7. Otherwise, proceed to the next unit.

Pseudocode example:

~~~text
while task.has_more_work():
    if cancellation.is_requested():
        task.persist_safe_checkpoint()
        task.release_execution_lease()
        task.mark_paused_or_cancelled()
        return

    batch = task.read_next_batch()
    process_batch(batch)
    commit_batch_and_checkpoint_atomically()
~~~

This is pseudocode, not a concrete API. `commit_batch_and_checkpoint_atomically()` is achievable only when results and checkpoints live in the same transactional resource. Across multiple systems, rely on outboxes, idempotency, or reconciliation.

Never check cancellation only at task startup. Multi-minute batches need checkpoints between batches or bounded operation timeouts. Never pause mid-way through an un-rollbackable call without mechanisms to resolve uncertain state.

## 5. Graceful stop and worker shutdown

During new deployments or node maintenance, orchestrators send shutdown signals. Workers must execute graceful shutdown:

- Stop pulling new tasks or messages.
- Mark the worker as draining.
- Allow the active unit of work to finish within the grace period.
- Save checkpoints if tasks support pause/resume.
- Commit or roll back open transactions.
- Acknowledge messages only after outcomes are safely persisted.
- Release leases, locks, and connections.
- Log shutdown status and remaining unfinished task counts.
- Exit before the termination grace period expires.

Once the grace period expires, processes may be force-killed. Size maximum single-unit duration below the shutdown grace window or ensure safe retryability.

Never acknowledge messages before committing outcomes. Acking before commit risks losing work on kill; committing before a missed ack causes redelivery, which idempotent consumers must handle safely.

## 6. Pausing a running task

Pausing generally operates at the task level rather than merely stopping processes. A safe flow:

1. Authenticate caller and verify permission to pause the task.
2. Confirm the task supports pausing and its current state allows it.
3. Persist `PauseRequested` via conditional update or compare-and-swap.
4. Signal the worker holding the lease.
5. Worker completes its current unit and saves a checkpoint.
6. Worker releases its lease.
7. Coordinator verifies no active valid execution remains.
8. Transition state to `Paused` and confirm to caller.

A pause API can return `202 Accepted` with task ID and `PauseRequested` state because stopping occurs asynchronously. Report `Paused` only after checkpoints and released execution authority are confirmed.

If a worker stops responding before timeout, the coordinator checks whether the lease remains valid, whether the execution could still commit, and whether revocation is safe. Never mark `Paused` simply upon sending the signal.

### Queue-level pause vs. task-level pause

- Pausing a queue or consumer group stops pulling new work; active tasks may keep running.
- Pausing a specific task locates its active execution and directs that worker to stop at a safe point.
- Pausing a scheduler halts creating or dispatching new tasks; it does not automatically pause already-dispatched tasks.

Runbooks must separate these three scopes so on-call does not accidentally halt an entire workload when intending to pause one task.

## 7. Resuming from checkpoints

Resuming verifies which checkpoint is valid, whether related data still exists, and whether business preconditions still hold.

Before resuming:

- Verify current state is `Paused` or another resumable state.
- Confirm checkpoint version and schema match the worker version.
- Verify outcomes of the last committed batch.
- Confirm dependencies, credentials, and quotas are ready.
- Ensure no old cancellation request remains active.
- Issue a new lease with a fresh fencing token or execution generation.
- Ensure strictly one worker owns the task at a time.

Checkpoints should include:

- Task ID and execution ID.
- Checkpoint version.
- Processed position (offset, cursor, or partition key).
- Business sequence or version.
- Timestamp and outcome of last commit.
- Retry counts and per-step states.
- Minimum state needed to reconstruct progress.

Avoid storing full sensitive payloads inside checkpoints when secure storage references work. Plan schema evolution for checkpoints, as newer worker builds may read checkpoints written by older versions.

## 8. Preventing two workers from resuming the same task

During resume, two requests can arrive concurrently or an old worker may still be finishing. Without ownership enforcement, two executions can process overlapping ranges.

Common protections:

- Conditional state transitions: only one request transitions `Paused` to `ResumeRequested`.
- Unique active execution constraints: at most one active execution per task.
- Time-bounded leases: workers must renew leases to prove active ownership.
- Fencing tokens: each grant increments generation; storage rejects stale tokens.
- Optimistic concurrency: updates guarded by task record versions.

Leases alone do not always suffice. An old worker paused by a network partition can resume writing after its lease expires. Fencing tokens let storage or downstream reject unauthorized writes.

When external dependencies lack fencing, guard side effects with idempotency keys, operation IDs, or an intermediary adapter verifying execution generation.

## 9. Cancelling and handling side effects

Cancellation expresses that a business goal should no longer proceed. It does not automatically undo actions already taken.

For example, an order workflow has:

1. Recorded the order.
2. Reserved inventory.
3. Sent a payment request.
4. Timed out waiting for payment provider response.

If the caller cancels at step 4, the system cannot assume payment failed. The task may transition to `CompensationRequired` or `ManualReview`, query provider status, and release inventory per rules.

Before cancelling:

- Identify current step and completed side effects.
- Check whether the task supports cancellation at this stage.
- Identify required compensating actions.
- Persist the cancellation request and actor.
- Notify the worker and await controlled stopping.
- Verify no execution retains commit authority.
- Mark `Cancelled` only after final state is confirmed.

If a task passes a point of no return, APIs must return explicit states like `CancellationNotSupported` or `ManualReviewRequired`. Never return success merely for receiving the cancel call.

## 10. Compensation is not absolute rollback

Compensation is a new business operation addressing prior side effects. It does not guarantee restoring all systems to their exact starting state.

Examples:

- Releasing an inventory hold if not yet shipped.
- Issuing a refund if the provider confirms funds were captured.
- Sending a correction notice if an email already went out.
- Writing an adjustment entry instead of deleting transaction history.
- Flagging a batch for reconciliation if partial data already exported externally.

Every compensation requires:

- Preconditions permitting execution.
- Its own idempotency key.
- State tracking and retry policy.
- Time bounds.
- Audit records and business references.
- Handling rules when compensation fails or ends uncertain.

Never mark a task `Cancelled` before mandatory compensations finish or transition to `ManualReview` per policy.

## 11. Revoking execution leases and commit authority

Revocation actively strips execution rights from the current worker, going further than a polite stop signal.

A safe revocation flow:

1. Transition task state so the old execution receives no further work.
2. Increment execution generation or fencing token.
3. Invalidate or revoke the old lease.
4. Instruct the old worker to stop and release resources.
5. Configure storage or adapters to reject commits carrying the old generation.
6. Confirm the old execution can no longer write data.
7. Only then grant a lease to a new worker or mark the task stopped.

When an old worker disconnects, coordinators cannot tell whether it died or is partitioned. Never assume "no heartbeat" means "stopped running." Fencing tokens or commit gates are essential whenever two executions could mutate shared data.

Revocation is needed when workers hang, credentials rotate/revoke, or a buggy version is running. Audit every revocation with explicit rationale, especially when tasks may halt mid-side-effect.

## 12. Retries and redeliveries after stopping

Stopped tasks can be re-dispatched by queues or schedulers. Distinguish:

- Retrying the same execution.
- Creating a new execution for the same task.
- Redelivering the same message.
- Resuming from a checkpoint.
- Replaying the full workflow.

These operations have distinct semantics. Generating a new execution ID without keeping the business idempotency key risks repeating side effects.

Design for:

- Stable task IDs per business request.
- Distinct execution IDs per attempt/run.
- Message IDs and deduplication keys for delivery.
- Idempotency keys per side effect.
- Checkpoint versions and fencing tokens.
- Bounded retry policies with backoff and dead-letter/manual review.

Never infinitely retry cancelled tasks or permanent dependency rejections. When commit states are uncertain, query outcomes before re-issuing side-effecting calls.

## 13. Stopping queues, consumers, and schedulers

During maintenance, operators may halt an entire task class rather than cancelling single tasks.

### Stopping new task intake

Consumers stop polling or fetching new messages while finishing active in-flight work. Once in-flight drops to zero or hits a deadline, workers exit.

### Pausing dispatch

Schedulers/coordinators hold tasks in `Queued` without issuing new leases. Tasks already `Running` require separate rules.

### Draining queues

Draining clears backlogs by continuing to process queued items without admitting new ones—the opposite of pausing a queue. Standardize terms so runbooks never confuse operators.

### Emergency stops

During dependency outages, pause dispatch to avoid adding load. Active tasks can pause at checkpoints or finish if finishing fast is safer. Decisions depend on workload type and business impact.

Dashboards must expose `queued`, `leased`, `running`, `paused`, `cancel requested`, `retry scheduled`, `dead-letter`, and `in-flight` counts. Queue depth alone cannot show what workers are still actively executing.

## 14. Deadlines, timeouts, and stop timing

Tasks need deadlines or max runtimes suited to their work type. A single dependency call timeout is not equivalent to the overall task deadline.

Key terms:

- **Operation timeout:** time limit for a specific call/step.
- **Task deadline:** latest timestamp the task retains validity.
- **Pause response timeout:** how long the coordinator waits for a worker to reach a safe point.
- **Graceful shutdown period:** time workers have to drain before forced termination.
- **Lease TTL:** duration execution authority remains valid without renewal.
- **Cancellation grace period:** time allotted for workers to finish cancellation/compensation before escalating.

Coordinate these intervals: lease TTL must exceed heartbeat intervals with margin; unit durations must fit within graceful shutdown windows; deadlines must not stretch silently via retries unless business allows.

On timeout, record accurate states: `timed out`, `cancellation requested`, `execution unknown`, or `compensation required`. Never lump everything under `Failed` before assessing side effects.

## 15. Pausable vs. non-pausable tasks

Not every task can pause mid-way.

| Task type | Pausability | Handling |
|---|---|---|
| Record/chunk batch processing | Usually well-suited | Finish current chunk, commit checkpoint, then pause |
| Large file imports | Pausable with offset/row checkpoints | Stop at record or partition boundaries |
| Report generation | Engine-dependent | Persist query/job state or cancel and regenerate |
| Bulk email sending | Needs per-recipient tracking | Persist progress and deduplicate sends |
| Calling payment providers | Never interrupt mid-request arbitrarily | Await response or query status before cancelling |
| Archive/upload creation | Pausable via multipart/resumable APIs | Save upload ID and part checkpoints |
| Schema migrations | DDL and database dependent | Use migration tooling/transaction semantics; never kill blindly |
| Multi-service workflows | Needs orchestration | Pause at step boundaries; persist Saga/workflow state |

If a task cannot pause mid-run, APIs should state so clearly—allowing operators to stop dispatching new tasks, let active ones finish, or run dedicated cancellation flows.

## 16. Protecting checkpoints and control data

Checkpoints are business-critical control state and must be protected against accidental edits and concurrent overwrites.

Practices:

- Store checkpoints in durable storage.
- Update via transactions or compare-and-swap.
- Tie checkpoints to task ID, execution generation, and schema version.
- Include checksums or validation metadata where useful.
- Restrict read/write permissions.
- Encrypt sensitive fields and omit unnecessary payloads.
- Define retention and cleanup policies for old checkpoints.
- Audit manual resets, rewinds, or checkpoint edits.

Rewinding a checkpoint risks re-executing side effects. Permit only authorized roles with idempotency and reconciliation plans.

Never allow operators to hand-edit checkpoints directly in databases as routine practice. Provide controlled commands or workflows that validate preconditions and emit audit logs.

## 17. Task control APIs and consistency

Pause/resume/cancel APIs must present clear semantics and outcomes. Illustrative design:

~~~http
POST /tasks/task-482/pause
Idempotency-Key: pause-task-482-01
~~~

Example response:

~~~json
{
  "task_id": "task-482",
  "state": "PAUSE_REQUESTED",
  "operation_id": "op-93a1"
}
~~~

The coordinator returns `PAUSE_REQUESTED` once the intent is recorded while awaiting worker confirmation of a safe point. Callers poll status by task ID or operation ID.

APIs should:

- Authenticate callers and authorize by task/tenant.
- Enforce idempotency on retryable control commands.
- Guard state transitions with conditional updates.
- Return current state and operation ID.
- Distinguish `request accepted` from `operation completed`.
- Enforce timeouts and support asynchronous status queries.
- Record actor, reason, timestamp, and correlation ID.
- Prevent repeated calls from spawning duplicate cancellations or compensations.

When pause and cancel requests arrive concurrently, define precedence—cancel typically supersedes pause only if valid transitions hold and side effects are evaluated. Encode precedence in the state machine and test under concurrency.

## 18. Security and control permissions

Pause, resume, cancel, and revoke can interrupt workflows or mutate business outcomes. Enforce scoped authorization.

Sample policy:

- End users may pause/resume their own tasks where supported.
- On-call engineers may pause service workloads during incidents.
- Only service owners or delegates may cancel critical tasks.
- Execution revocation or forced termination requires elevated privileges and audits.
- Financial compensations require business-policy approvals.
- Checkpoint resets or task replays require change records.

Enforce permissions uniformly across APIs, CLIs, dashboards, and automation. Never treat a task ID as a bearer secret proving authorization.

Audit records must include actor, action, task ID, execution ID, before/after state, reason, ticket/incident reference, and outcome. Exclude secrets and sensitive payloads from audit logs.

## 19. Observability for stop, pause, resume, and cancel

Operators need visibility into task state, why stopping is pending, which worker holds authority, and whether side effects occurred.

Useful metrics:

- Tasks by state.
- Pending pause/cancel requests.
- Latency from request to safe stopping point.
- Pause success/failure counts.
- Resume latency and resume counts.
- Active executions per task.
- Lease expirations, revocations, and fencing rejections.
- Graceful shutdown durations and forced termination counts.
- Checkpoint age, checkpoint failures, and resume failures.
- Retries, redeliveries, suppressed duplicates, and dead-letter counts.
- Compensation backlogs and manual review counts.
- Queue depth, in-flight counts, and consumer lag.

Logs/traces should include task ID, execution ID, worker ID, operation ID, state transitions, checkpoint versions, fencing tokens/generations, and correlation IDs. Avoid high-cardinality task IDs as metric labels; keep IDs in logs/traces and aggregate metrics by service, queue, or task type.

Dashboards should answer:

- Which worker currently owns the task?
- Have pause/cancel requests been acknowledged or completed?
- Has the worker reached a safe stopping point?
- What is the latest checkpoint and when did it commit?
- Is the lease active or revoked?
- Are any side effects in an uncertain state?
- How large are compensation or manual review backlogs?

## 20. Runbook for stopping and resuming tasks

Runbooks must begin by identifying task type and current state. Never use the same procedure for batch jobs, payment workflows, and message consumers.

General procedure:

1. Look up task ID, task type, owner, execution ID, and active worker.
2. Check current state (`Queued`, `Running`, `Paused`, `CancelRequested`, etc.).
3. Inspect recent side effects, checkpoints, leases, and retry history.
4. Confirm stop rationale and caller authorization.
5. Select pause, stop dispatch, cancel, revoke, or force terminate per policy.
6. Issue the command and monitor until the target state confirms.
7. Verify checkpoints, transactions, leases, and released resources.
8. For uncertain states, query dependencies and route to reconciliation/manual review.
9. Before resuming, check dependencies, checkpoint schemas, and idempotency.
10. Grant a new lease, resume from the verified checkpoint, and monitor progress.
11. Log audits, notify owners, and update incident/change records.

If a task is executing an uninterruptible step, the runbook must direct waiting for completion or running compensation. Never force-terminate merely to satisfy an immediate-stop goal when doing so risks unknown data states.

## 21. Example: pausing and resuming a batch import

An import job reads a large file and writes database records in 1,000-row batches. Each batch commits inside a transaction alongside a checkpoint storing the last row offset.

When database lock waits spike, on-call requests a pause:

1. Coordinator transitions the task from `Running` to `PauseRequested`.
2. Worker finishes the current batch or rolls back uncommitted work.
3. Worker commits the checkpoint atomically with the batch result.
4. Worker releases its lease and confirms `Paused`.
5. On-call relieves database load and verifies replication lag stabilizes.
6. Release Owner or task owner initiates resume.
7. Coordinator grants a fresh execution generation and lease to a worker.
8. Worker verifies checkpoint version, reads the next batch, and continues.
9. Upon completion, the job reconciles read, written, skipped, and failed counts.

If the old worker lost connectivity after lease expiry yet kept running, fencing tokens must block it from committing new batches. If the final batch committed without saving the checkpoint, transaction boundaries should prevent splits—or else batches must be idempotent for safe reprocessing.

## 22. Example: cancelling a payment workflow

An order workflow sent a payment request to a provider and timed out. The user requests order cancellation.

The system must never immediately mark `Cancelled` and release inventory before confirming whether the provider captured funds.

Procedure:

1. Record `CancelRequested` with an operation ID and idempotency key.
2. Halt scheduling new business steps.
3. Query the payment provider using merchant reference or operation ID.
4. If unpaid, confirm no pending transaction exists and release inventory holds.
5. If paid, execute an approved refund workflow.
6. If the provider cannot determine status, route to `ManualReview` in a safe holding state.
7. Transition to `Cancelled` only after mandatory steps finish or follow policy.

This shows cancellation can be a multi-step business workflow rather than a simple process kill signal.

## 23. Testing stop and resume procedures

Happy paths do not prove pause/resume/cancel safety. Test mid-flight failures and race conditions.

Recommended test cases:

1. Pause mid-batch: worker stops cleanly at a safe point with a valid checkpoint.
2. Pause with open transaction: transaction commits or rolls back cleanly.
3. Cancel `Queued` task: no lease granted; valid state transition.
4. Cancel `Running` task: zero new side effects after cancellation confirms.
5. Concurrent pause and cancel: state machine enforces deterministic precedence without contradictory states.
6. Concurrent resume requests: strictly one execution acquires the lease.
7. Old worker resumes past lease expiry: fencing token blocks commits.
8. Worker crashes after commit before ACK: redelivery causes no duplicate side effects.
9. Worker crashes after saving checkpoint: resumes cleanly from checkpoint.
10. Worker crashes before saving checkpoint: retries neither lose nor duplicate data.
11. Dependency timeout mid-cancellation: transitions cleanly to `Unknown`/`ManualReview`.
12. Compensation failure: task never falsely transitions to `Cancelled`.
13. Graceful shutdown timeout: forced termination leaves zero corrupted data.
14. Checkpoint schema shift: new worker reads older version or rejects safely.
15. Credential or lease revocation: old worker cannot keep writing.

Run fault injection in controlled environments—including network partitions, process kills, database failovers, and broker redeliveries. For production exercises, restrict blast radius and enforce explicit stop conditions.

## 24. Incorporating task control into Operational Readiness Review

ORR must confirm services can stop, resume, and revoke tasks while protecting data, side effects, and resources.

| Review domain | Questions to answer | Suitable evidence |
|---|---|---|
| State machine | Are valid states and transitions defined? | State diagrams, transition tests, and persisted state |
| Safe point | Where do tasks stop and when do checkpoints save? | Design docs, transaction boundaries, and failure tests |
| Pause | On what proof does the coordinator confirm `Paused`? | Pause flows, worker ACKs, and checkpoint records |
| Resume | Are dual executions prevented? | Leases, fencing tokens, conditional updates, and concurrency tests |
| Cancel | How are completed side effects handled? | Cancellation policies, idempotency, and compensation procedures |
| Revoke | Can old workers commit after losing authority? | Fencing tests, storage enforcement, and audits |
| Shutdown | How do workers drain, ACK, and release resources? | Graceful shutdown configs and termination tests |
| Queue/scheduler | How does halting dispatch differ from pausing active tasks? | Queue policies, scheduler configs, and runbooks |
| Recovery | Can checkpoints and retries continue across restarts? | Resume tests, checkpoint versions, and redelivery tests |
| Observability | Are task states, leases, checkpoints, compensations, and backlogs visible? | Dashboards, logs/traces, and alerts |
| Security | Who may pause, cancel, revoke, or force terminate? | RBAC, approval matrices, and audit records |
| Ownership | Who resolves stuck or manual-review tasks? | Service profiles, on-call rotations, and escalations |

Before the review, the Technical Owner should prepare state machine diagrams, checkpoint samples, pause/resume/cancel tests, fencing or single-owner proof, runbooks, and dashboards. Workflows with external side effects must prove idempotency, status lookups, and compensation.

If a task cannot pause or safely resume, ORR must record those limits and fallback procedures—such as halting new dispatches and letting active runs finish. Never promise pause/resume support without evidence.

## 25. Pre-production checklist

1. Stop, pause, resume, cancel, revoke, and force terminate have distinct, documented semantics.
2. State machines define valid states, allowed transitions, forbidden transitions, and terminal states.
3. Safe stopping points are defined per task type.
4. Checkpoints persist durably after corresponding outcomes commit.
5. Cooperative cancellation enforces time bounds and checks at safe points.
6. Graceful shutdown stops intake, drains active work, and releases resources.
7. Pauses confirm only after workers halt with valid checkpoints.
8. Resumes verify checkpoint/schema versions, dependencies, and business states.
9. Leases, fencing tokens, or equivalent guards block concurrent commits by old and new executions.
10. Cancellations handle unknown side effects, idempotency, and compensation.
11. Retries/redeliveries preserve task vs. execution IDs and prevent duplicate side effects.
12. Queue pause, dispatch pause, and task pause have clear boundaries.
13. Deadlines, operation timeouts, lease TTLs, and shutdown grace periods align cleanly.
14. Checkpoints enforce access controls, retention, audits, and schema evolution.
15. Control APIs enforce authorization, idempotency, operation IDs, and clear async states.
16. Dashboards monitor states, pause latency, leases, checkpoints, retries, and compensation backlogs.
17. Race conditions, process kills, network partitions, redeliveries, and compensation failures are tested.
18. Runbooks document pre- and post-action task verification.
19. Owners, on-call rotations, and approvers are confirmed in the service profile.

Safe stop, resume, and revocation procedures rest on durable state, verifiable stopping points, and enforced execution authority. When checkpoints, leases, idempotency, and compensation are designed together, workers can be halted or replaced without losing progress, duplicating side effects, or leaving orphaned unknown tasks in production.
