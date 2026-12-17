# Cleanup on Error and Preserving Valid State

When an operation fails, a program must not merely report an error. It must also return resources and state to a condition that the rest of the system can understand and safely continue processing. An opened file must be closed; an acquired lock must be released; an uncommitted transaction must be rolled back; a partially initialized worker must be stopped; a temporary file must be handled; and partially modified state must be restored or clearly marked incomplete.

**Cleanup** releases or terminates resources created during execution. **Recovery** restores the program or system to a valid state after failure. The two often go together, yet they are not the same: closing a handle is cleanup; restoring data to a consistent version is recovery.

This lesson belongs to the **Error Handling and Recovery** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime within this scope refers to the runtime of **programs and software in general**, independent of any single programming language. Examples use pseudocode and common models; exact mechanisms for exceptions, cleanup scopes, transactions, cancellation, and resource ownership depend on the specific language, runtime, operating system, and services used.

## 1. Why Is Cleanup Needed on Error?

A task typically consumes multiple resources:

- Memory and buffers.
- File handles, sockets, and connections.
- Mutexes, semaphores, and synchronization primitives.
- Database transactions, cursors, or sessions.
- Workers, threads, processes, and tasks.
- Temporary files, lock files, or device resources.
- Reservations, leases, or resources granted by external services.

If an error branch exits a function without cleanup, the system may suffer:

- Leaks of memory, handles, threads, or connections.
- Unreleased locks blocking other workers.
- Open transactions holding locks indefinitely.
- Partially written data treated as complete.
- Workers continuing to access freed objects.
- Temporary files or intermediate state mistaken for official output.
- Retried tasks producing duplicate side effects because the prior run did not terminate cleanly.

Cleanup is not merely "closing things that were opened". It must preserve the invariants required by the program.

## 2. Valid State and Invariants

An **invariant** is a condition that must always hold at points where the system publishes state or allows other components to observe it.

Examples:

- A handle has only one owner responsible for closing it.
- A transaction commits only when all validation steps succeed.
- An order cannot simultaneously be in `PAID` and `CANCELLED` states.
- A worker must not use a buffer after the buffer has been freed.
- An official config file is always a complete file, never a partial write.
- A resource is marked `AVAILABLE` only when no worker still owns it.

When an error occurs, the key question is: **which state is still guaranteed, which state may have changed, and what can the system safely publish as valid?**

### 2.1. Cleanup Does Not Automatically Restore All State

Closing a socket frees a resource, yet does not undo a message already sent over that socket. Closing a file frees the handle, yet does not erase bytes already written. Releasing a mutex allows other workers to proceed, yet does not fix data left erroneously updated.

Therefore distinguish:

| Activity | Goal | Example |
| --- | --- | --- |
| **Cleanup** | End ownership and release resources | Close file, release lock, stop worker |
| **Rollback** | Undo uncommitted changes within a reversible scope | Roll back database transaction |
| **Compensation** | Issue a counter-action for an already occurred side effect | Issue a refund after booking fails |
| **Recovery** | Restore the system to a valid or continuable state | Recover from journal or snapshot |
| **Reporting** | Record errors and outcome state | Log primary error and cleanup errors |

A thorough workflow may require all five activities.

## 3. Resource Lifecycle

Resources typically follow a lifecycle:

1. Uncreated or unallocated.
2. Requested or allocated.
3. Initialized and valid.
4. In use.
5. Closed, released, or returned.
6. Unreferenced and reclaimable.

~~~mermaid
stateDiagram-v2
    [*] --> Unacquired
    Unacquired --> Acquiring
    Acquiring --> Active: acquire succeeded
    Acquiring --> Failed: acquire failed
    Active --> Releasing: cleanup started
    Releasing --> Released: release succeeded
    Releasing --> CleanupFailed: release failed
    CleanupFailed --> Releasing: retry / recovery if appropriate
    Released --> [*]
    Failed --> [*]
~~~

Actual states can be more complex. An acquire operation may fail after creating partial resources; a release operation may complete partially and return an error. The program must know which state a resource is in before deciding cleanup.

### 3.1. Ownership Must Be Explicit

**Ownership** answers who is responsible for ending a resource's lifetime.

Examples:

- A function that opens a file and returns its handle may transfer ownership to the caller.
- A worker pool owns the workers it spawns and is responsible for stopping/joining them.
- A request scope owns temporary buffers used solely within that request.
- A session owns a connection until the session closes.

When ownership is ambiguous, two opposite bugs emerge:

- **Leak:** no component takes responsibility for cleanup.
- **Double release:** multiple components believe they are the owner and close/free the same resource.

### 3.2. Borrowed vs. Owned Resources

- **Owned resource:** the current component is responsible for releasing it or explicitly transferring ownership.
- **Borrowed resource:** the component only borrows it for use; it must not unilaterally release it.

A function receiving a borrowed handle should never close it unless the API contract explicitly transfers ownership. This rule applies equally to memory buffers, file handles, locks, connections, and objects.

## 4. Scoped Cleanup

Cleanup should bind to the resource's lifetime scope:

| Scope | Examples | Cleanup Timing |
| --- | --- | --- |
| **Expression / operation** | Temporary buffer for one transformation | Immediately after operation |
| **Block / function** | Local file handle or lock | Upon leaving block or returning from function |
| **Request / task** | Context, transaction, and cancellation registration | When request finishes or is canceled |
| **Session / connection** | Socket, subscription, and session state | When session closes |
| **Worker / component** | Queue, worker threads, timers | When component stops |
| **Process / service** | Listeners, global pools, runtime subsystems | During service shutdown |
| **System / external lease** | Reservations or resources leased from services | Upon release or lease expiration |

Short-lived resources should be cleaned up in the tightest scope possible. Holding a file or lock longer than necessary increases leaks, contention, and shutdown errors.

## 5. Cleanup Order: Typically Release in Reverse Order

If resource B depends on A, the program usually creates A first and then B. During cleanup, B must terminate before A.

Example:

1. Create connection.
2. Start transaction on connection.
3. Open cursor in transaction.
4. Read data via cursor.

Reasonable cleanup order:

1. Close cursor.
2. Commit or roll back transaction based on outcome.
3. Close connection if the current owner is responsible.

~~~mermaid
flowchart TD
    A["Acquire connection"] --> B["Begin transaction"]
    B --> C["Open cursor"]
    C --> D["Perform operation"]
    D --> E["Close cursor"]
    E --> F["Commit or roll back"]
    F --> G["Close connection"]
~~~

This is the **last acquired, first released** principle. It works well when dependencies form a chain or stack. For complex dependency graphs, determine a proper topological order rather than applying reverse order mechanically.

### 5.1. Why Keep Dependencies Alive Until the End?

You cannot roll back a transaction if the connection already closed in a way that aborted it unexpectedly. You cannot stop a worker before sending a stop signal if the worker is waiting on a queue. You cannot free a buffer before asynchronous I/O completes.

Cleanup must follow dependencies:

- Stop generating new work.
- Wait for or cancel in-flight work using the resource.
- Release dependent resources.
- Finally release foundational resources needed by other components.

## 6. Cleanup When Initialization Fails Midway

A component may require multiple initialization steps:

~~~text
initialize():
    allocate buffer
    open file
    create worker
    register event subscription
    load configuration
    mark component ready
~~~

If event subscription fails, the buffer, file, and worker have already been created. The program must clean up every successfully acquired resource; never assume initialization is all-or-nothing without explicit tracking.

### 6.1. Tracking Initialization Progress

A general approach tracks state or ownership per resource:

~~~text
state = {
    buffer: NOT_ACQUIRED,
    file: NOT_OPEN,
    worker: NOT_STARTED,
    subscription: NOT_REGISTERED
}

try:
    buffer = allocate_buffer()
    state.buffer = ACQUIRED

    file = open_file()
    state.file = OPEN

    worker = start_worker()
    state.worker = RUNNING

    subscription = subscribe()
    state.subscription = REGISTERED

    state.component = READY
catch error:
    cleanup_acquired_resources(state)
    report_initialization_failure(error)
~~~

This pseudocode is illustrative. A runtime can express ownership via objects, scope guards, cleanup stacks, or internal state instead of manual flags.

### 6.2. Mark READY Last

Components should publish `READY` status only after all mandatory steps succeed. If another worker can observe the component mid-initialization, it might invoke an invalid state.

Explicit states help:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> INITIALIZING
    INITIALIZING --> READY: all required steps succeeded
    INITIALIZING --> CLEANING_UP: a step failed
    CLEANING_UP --> FAILED: cleanup completed
    CLEANING_UP --> DEGRADED: resources remain needing handling
    READY --> STOPPING
    STOPPING --> CLOSED
    FAILED --> [*]
    DEGRADED --> [*]
    CLOSED --> [*]
~~~

`FAILED` and `DEGRADED` differ in meaning: a component can fail initialization yet finish cleanup cleanly, or still hold unreleased resources requiring monitoring/retries.

## 7. Automatic Scoped Cleanup

Many runtimes and languages automatically invoke cleanup when leaving an execution scope:

- Destructors or deterministic disposal.
- `finally` blocks.
- `defer` or scope guards.
- Resource contexts or structured resource management.
- Runtime-managed cleanup stacks.

Names and semantics vary, yet all tie release actions to scope lifetime to avoid forgetting cleanup on error branches.

### 7.1. Principles of `finally`

A `finally`-style construct runs cleanup whenever control exits a region, whether by success or error, per runtime semantics.

~~~text
resource = acquire()

try:
    perform_operation(resource)
finally:
    release(resource)
~~~

If `acquire()` fails before yielding a valid resource, cleanup must not invoke `release` on a nonexistent handle. Place the `try/finally` block after successful acquisition or check resource state.

### 7.2. RAII and Deterministic Disposal

**RAII (Resource Acquisition Is Initialization)** binds resource ownership to an object's lifetime. When the owning object exits its lifetime per runtime semantics, cleanup runs.

This model helps:

- Express ownership in program structure.
- Reduce manual cleanup branches.
- Clean up in nested scope order.
- Curb leaks on exceptions or early returns.

RAII is a common term in certain ecosystems; equivalent concepts exist as `using`, context managers, disposable scopes, or scope guards elsewhere.

### 7.3. `defer` and Cleanup Stacks

A `defer` mechanism registers actions to execute upon exiting scope:

~~~text
file = open_file(path)
defer close_file(file)

lock = acquire_lock(state)
defer release_lock(lock)

perform_work(file, state)
~~~

If registered in the order above and the runtime executes them in reverse order, the lock is released before the file is closed—usually desirable if work inside the lock still needs the file.

However, not every `defer` or cleanup registry shares the exact same rules. Verify execution timing, ordering, exception handling inside cleanup, and whether cleanup runs if the process is killed.

## 8. Cleanup on Return, Exceptions, and Multiple Error Branches

A function can exit scope via multiple paths:

- Normal completion.
- Early return.
- Propagated exception or error.
- Cancellation.
- Timeout.
- `break`/`continue` or equivalent control transfers.

If cleanup sits only at the end of a function, early exits skip it. Scoped cleanup centralizes release responsibility.

~~~mermaid
flowchart TD
    A["Acquire resource"] --> B["Perform operation"]
    B --> C{"Outcome"}
    C -- "Success" --> D["Build result"]
    C -- "Early return" --> E["Exit scope"]
    C -- "Exception / error" --> E
    C -- "Cancellation / timeout" --> E
    D --> E
    E --> F["Registered cleanup"]
    F --> G["Return result or propagate error"]
~~~

Crucially, cleanup runs on every exit path handleable by the runtime and error type. Force-killed processes, power loss, or kernel crashes may bypass cleanup code.

## 9. Cleanup Must Not Lose the Original Error

A primary operation fails, and then cleanup fails too. The program must preserve both pieces of information.

Example:

1. Writing data fails because storage is full.
2. During cleanup, closing or flushing the handle also reports an error.
3. If the cleanup error overwrites the write error, operators lose the primary cause.

A helpful policy:

- Preserve the **primary error** (the error that caused the operation to fail).
- Record **cleanup errors** separately.
- Continue cleaning up independent resources if safe.
- Aggregate errors or attach cleanup errors as secondary details.
- Report success only when every required condition is met.

~~~text
primary_error = operation()

for cleanup_action in cleanup_actions:
    try:
        cleanup_action()
    catch cleanup_error:
        record_secondary_error(cleanup_error)

if primary_error exists:
    report(primary_error, secondary_errors)
else if secondary_errors not empty:
    report_cleanup_failure(secondary_errors)
else:
    report_success()
~~~

Pseudocode illustrates the concept. Some cleanup actions depend on prior ones; if a prior action fails, the program may need to halt dependent cleanup steps or switch to another recovery path.

### 9.1. Do Not Halt All Cleanup After the First Error

If closing one resource fails, independent remaining resources should not necessarily be abandoned. If flushing a file fails, you may still need to close sockets, release locks, and stop workers.

Conversely, if a later cleanup step depends on an earlier one, do not proceed blindly. Classify:

- Independent cleanup: can continue.
- Dependent cleanup: run only if prerequisites succeeded.
- Hazardous cleanup under unknown state: log and transition to recovery.

### 9.2. Cleanup Should Not Raise Uncontrolled Exceptions

Cleanup usually runs while already on an error path. If cleanup throws a new error that aborts unwinding mid-way, other resources may go unreleased. Some runtimes/constructs enforce specific rules for exceptions inside destructors or `finally` blocks.

Design cleanup with clear contracts: whether errors are returned, logged, or propagated; never let one cleanup error accidentally mask the primary error or skip remaining releases.

## 10. Idempotent Cleanup

**Idempotent cleanup** can be invoked repeatedly without causing additional corruption or releasing the wrong resource.

For example, a component might receive two concurrent shutdown requests. If both call `close` on the same handle, behavior depends on the API; double-close errors or closing a reused handle can occur.

An idempotent design can:

1. Atomically transition state from `ACTIVE` to `STOPPING`.
2. Let only one caller take ownership of cleanup.
3. Let other callers observe `STOPPING`/`CLOSED` without repeating release actions.
4. Publish `CLOSED` or `CLEANUP_FAILED` once cleanup finishes.

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> STOPPING: first caller claims cleanup ownership
    STOPPING --> CLOSED: release succeeded
    STOPPING --> CLEANUP_FAILED: cleanup error occurred
    CLEANUP_FAILED --> STOPPING: controlled retry
    CLOSED --> CLOSED: repeated close request
~~~

Idempotency does not mean every raw release call is safe to invoke repeatedly. It means the API or wrapper manages state so repeated calls cause no erroneous effects.

### 10.1. Avoiding Double-Close and Handle Reuse

Some systems reuse numeric handle IDs after closure. If two threads hold copies of an integer handle, Thread A closes it, the OS reassigns that ID to another resource, and Thread B closes its stale copy, Thread B accidentally closes the new resource.

The fix is centralized ownership management, synchronized closing, and proper handle invalidation. Setting a local handle to a sentinel value is insufficient if multiple threads hold unsynchronized copies.

## 11. Rollback: Undoing Uncommitted Changes

**Rollback** returns a transaction or change scope to its pre-commit state, provided the mechanism supports undoing.

Database transaction example:

~~~text
begin transaction

try:
    debit account A
    credit account B
    write transfer record
    commit
catch error:
    rollback
    report error
~~~

If any step fails before commit, rollback cancels the transaction's changes so account A is not debited without crediting account B.

### 11.1. Commit Point

The **commit point** is when changes are published as complete per system contract. Before commit, changes are provisional; after commit, the system treats them as official with corresponding durability guarantees.

Not every operation has a single commit point. A workflow spanning multiple services may involve multiple independent commits.

### 11.2. Rollback Has Limits

Rollback can undo only changes still under the system's control. A database transaction can roll back uncommitted writes inside its scope. Yet if the program already sent an email, published a message to an external system, or actuated hardware, database rollback cannot retract those side effects.

Define transaction boundaries clearly before claiming an operation is fully rollbackable.

## 12. Compensation for Non-Rollbackable Side Effects

**Compensation** is a business action performed to offset a side effect that already occurred and cannot be physically undone.

Booking workflow example:

1. Reservation succeeds.
2. Payment succeeds.
3. Resource provisioning request fails.

Database rollback cannot automatically refund money or cancel external reservations. The workflow may need to:

- Issue a refund request.
- Cancel the reservation.
- Persist `COMPENSATION_PENDING` status.
- Retry compensation until confirmed.
- Alert operations if compensation cannot complete.

This forms part of the saga pattern or multi-step workflows.

### 12.1. Compensation Is Not Turning Back Time

A sent email cannot be yanked out of a recipient's inbox. A message already processed by a consumer does not vanish just because the producer rolls back. Compensation emits a new action to mitigate or balance the prior effect.

Thus, compensation itself can fail, arrive late, or restore business state only approximately. Track compensation progress as a dedicated task.

~~~mermaid
flowchart TD
    A["Step 1: reserve"] --> B["Step 2: pay"]
    B --> C["Step 3: provision resource"]
    C --> D{"Succeeded?"}
    D -- "Yes" --> E["Complete workflow"]
    D -- "No" --> F["Mark compensation needed"]
    F --> G["Refund payment"]
    G --> H["Cancel reservation"]
    H --> I["Record compensation completed"]
~~~

Compensation order typically reverses succeeded steps, though business rules may vary. Clearly design which steps can be compensated and which require manual intervention.

## 13. Preserving State When Updating Data

An operation may write data in parts. If an error occurs midway, the system must not expose a half-old, half-new state to readers without explicit rules.

Common techniques:

- **Temporary state:** build the result in staging space and publish upon completion.
- **Copy-on-write:** create a new version, keeping the old one intact until ready.
- **Atomic replace:** swap a name/entry with the completed artifact via an atomic primitive.
- **Transactions:** group mutations into one commit/rollback unit.
- **Journal/WAL:** record intents or ordered changes for crash recovery.
- **Versioning:** attach versions to detect stale data or conflicting updates.

### 13.1. Writing Files via Temporary Files

Instead of overwriting a primary file in place, an application can:

1. Create a temporary file on the same filesystem/volume if atomic rename is required.
2. Write the complete new contents.
3. Verify data and flush/sync per durability requirements.
4. Rename the temporary file to replace the target name.
5. Sync the parent directory if required by the platform contract.
6. Clean up the temporary file if the process fails before commit.

~~~mermaid
flowchart TD
    A["Valid primary file"] --> B["Create temporary file"]
    B --> C["Write and validate new contents"]
    C --> D{"Ready to commit?"}
    D -- "No" --> E["Delete/keep temp file per recovery policy"]
    D -- "Yes" --> F["Rename / atomic replace"]
    F --> G["Primary file points to new version"]
~~~

Atomic rename and durability across power loss are separate properties. Understand the specific filesystem and API semantics before relying on this workflow.

## 14. Resource Cleanup in Concurrent Programs

In multithreaded programs, cleanup must coordinate with threads that might still be using the resources.

For example, a component owns:

- A task queue.
- A worker pool processing tasks.
- Buffers shared by workers.
- Event subscriptions receiving new work.

Freeing buffers before workers stop lets workers access expired memory. Closing the queue while producers still enqueue risks races or dropped tasks.

### 14.1. Safe Shutdown Sequence

A common sequence:

1. Transition component to `STOPPING`.
2. Stop accepting new work or cancel subscriptions.
3. Block producers from enqueuing more tasks.
4. Drain, cancel, or persist queued tasks per policy.
5. Signal workers to stop.
6. Wait for workers to exit or hit a deadline.
7. Free buffers and state used by workers.
8. Close queues, connections, and underlying resources.
9. Publish `CLOSED`.

~~~mermaid
flowchart TD
    A["STOPPING"] --> B["Stop producers / unsubscribe"]
    B --> C["Drain or cancel queue"]
    C --> D["Signal workers to stop"]
    D --> E["Join / await workers"]
    E --> F["Free state and buffers"]
    F --> G["Close underlying resources"]
    G --> H["CLOSED"]
~~~

Exact ordering depends on the queue and worker model. Some systems keep queues open so workers finish trailing items; some wake workers with sentinel messages; some cancel I/O prior to joining.

### 14.2. Never Free Resources While Borrowers Remain

Before releasing a shared resource, prove no worker, callback, I/O request, or subscription still uses it. Techniques include:

- Joining threads or awaiting tasks.
- Reference counting.
- Ownership transfer.
- Cancellation and completion acknowledgment.
- Quiescence or grace periods.
- Read-copy-update (RCU) or equivalent in specialized systems.

Setting a `STOPPED` flag alone does not prove all workers have ceased using the resource.

## 15. Cleanup on Cancellation and Timeouts

Cancellation is a valid task exit path, not necessarily a system error. Yet cancellation can arrive at any API-permitted moment.

A task might currently be:

- Holding locks.
- Inside an open transaction.
- Waiting on I/O.
- Owning buffers pinned by the kernel.
- Having sent an external side effect.
- Mid-way through multi-step state updates.

Upon cancellation, the program must reach a safe stop point, clean up resources, and report the outcome.

### 15.1. Cooperative Cancellation

With cooperative cancellation, tasks periodically poll cancellation requests at safe points and exit cleanly.

~~~text
while work_remaining:
    if cancellation_requested:
        cleanup_local_resources()
        return CANCELLED

    process_next_chunk()
~~~

Checking between chunks bounds cancellation latency while avoiding unsafe mid-operation interruptions.

### 15.2. Cancellation in Asynchronous I/O

Issuing a cancel request does not mean I/O stops instantaneously. You may need to await a completion/cancellation acknowledgment before reusing buffers or closing handles.

States may include:

- `SUBMITTED`: request submitted.
- `CANCEL_REQUESTED`: cancellation requested.
- `COMPLETED`: operation completed.
- `CANCELLED`: system confirmed cancellation.
- `FAILED`: operation failed.

A cancel request may arrive too late if the operation already finished. Applications must handle races between completion and cancellation per API contract.

### 15.3. Timeouts Do Not Automatically Release Resources

A timeout merely notes that a time limit expired. It does not automatically close sockets, roll back transactions, or stop workers. Pair timeouts with cancellation/cleanup actions and determine how far side effects progressed.

## 16. Errors Occurring During Cleanup Itself

Cleanup is an operation and can fail:

- Closing or flushing a file reports an error.
- Rolling back a transaction loses the connection.
- Releasing a lease fails due to network errors.
- A worker fails to stop before the deadline.
- Unsubscribing fails while callbacks are still running.
- Deleting a temp file fails due to permissions or filesystem state.

Never assume cleanup always succeeds merely because it sits in `finally` or a destructor. Automatic cleanup guarantees execution opportunity, not release success.

### 16.1. Classifying Cleanup Failures

| Type | Potentially Appropriate Handling |
| --- | --- |
| Transient, retryable | Retry with backoff and limits |
| Completed yet response lost | Check status before retrying to avoid duplicate side effects |
| Unsafe to retry | Record state needing recovery |
| Local resource still held | Retain reference/owner for retry or hand off to cleanup supervisor |
| Unknown outcome | Mark `UNKNOWN`/`RECONCILIATION_REQUIRED` instead of assuming success |

### 16.2. Cleanup Supervisors

Some systems hand hard-to-release resources to a longer-lived manager such as a cleanup supervisor or reaper. This component retries releases, tracks leases, sweeps temp files, or reclaims dead workers.

This helps when short-lived requests cannot wait long enough to retry. However, supervisors need clear ownership lists, retry caps, metrics, and safeguards against cleaning up reassigned resources.

## 17. Cleanup When a Process Crashes or Is Killed

Normal cleanup code runs only while the runtime can still execute. These events bypass cleanup:

- Forceful process kill.
- Power loss or machine reset.
- Kernel crash.
- Abrupt runtime termination.
- Disconnected devices or hosts.

The OS reclaims process-bound resources like address spaces and handles on exit, yet does not automatically undo external side effects. Uncommitted transactions may roll back when database connections drop, yet sent messages or executed device commands do not disappear.

### 17.1. Recovery After Restart

If state must survive crashes, in-memory cleanup is insufficient. Durable recovery mechanisms are required:

- Write-ahead logs or journals.
- Database transaction logs and crash recovery.
- Checkpoints/snapshots.
- Durable queues.
- Time-bounded leases so resources expire automatically.
- Idempotency keys for safe retries.
- Reconciliation jobs aligning state across services.

### 17.2. Persisting Intent Before Side Effects

A workflow can persist intent before calling an external service:

~~~text
persist operation = PENDING
call external service with idempotency key
persist operation = SUCCEEDED or FAILED
~~~

If the process crashes after the external call ran but before `SUCCEEDED` is saved, on restart the system can reconcile via idempotency keys or status queries to avoid repeating the side effect.

Without idempotency or status lookup, the outcome is unknown and requires reconciliation rather than blind retry.

## 18. Transactional Cleanup and Multi-Step State

A multi-step workflow may track states:

~~~text
NEW
  -> PREPARING
  -> PREPARED
  -> COMMITTING
  -> COMMITTED
~~~

On failure:

~~~text
PREPARING / PREPARED -> ABORTING -> ABORTED
COMMITTING -> UNKNOWN / RECONCILIATION_REQUIRED
~~~

`UNKNOWN` is critical when the system cannot tell whether an external service committed. Marking `FAILED` immediately is wrong if the side effect succeeded.

### 18.1. Prepare/Commit Phases

Some workflows use a prepare phase to verify resources and preconditions before committing. In distributed systems, protocols like two-phase commit involve coordinators and participants, carrying their own overhead and failure modes.

Do not force distributed transactions solely for cleanup. For many business workflows, sagas and compensation fit better; choose based on consistency requirements, latency, and service capabilities.

## 19. Preserving State When a Step Fails

When designing a multi-step operation, a state table helps:

| Step | Prior State | On Success | On Failure |
| --- | --- | --- | --- |
| Acquire resource | `NOT_ACQUIRED` | `OWNED` | Keep `NOT_ACQUIRED` or `PARTIAL` if API had side effects |
| Validate input | `OWNED` | `VALIDATED` | Clean up resource and report error |
| Perform change | `VALIDATED` | `CHANGED` | Roll back if possible; else record uncertain state |
| Commit | `CHANGED` | `COMMITTED` | Determine whether commit may have occurred |
| Release | `COMMITTED` or `FAILED` | `RELEASED` | Log cleanup failure and recovery action |

State tables prevent confusing a started operation with a finished one. They also clarify where retries, rollbacks, or reconciliation apply.

## 20. Example: Safe File Writing on Error

An application needs to update a config file. Writing directly over the live file and failing midway leaves readers with truncated contents.

A safer workflow:

~~~text
temp = create_temp_file(next_to_destination)

try:
    write_all(temp, new_configuration)
    validate_written_content(temp)
    flush_and_sync_if_required(temp)
    close_or_prepare_for_replace(temp)
    atomic_replace(temp, destination)
    sync_parent_directory_if_required()
catch error:
    preserve_primary_error(error)
    remove_temp_if_safe(temp)
    report_failure()
~~~

Key considerations:

- Place the temp file on the same filesystem if atomic rename is required.
- `write_all` must handle partial writes.
- Validate the new file before publishing.
- If rename succeeded yet directory sync failed, namespace state and durability diverge; never report simply that "nothing changed".
- Temp-file cleanup should delete only files owned by the task.

## 21. Example: Database Transactions and Mid-Flight Failures

A money transfer task may involve:

~~~text
begin transaction

try:
    validate source account
    validate destination account
    debit source
    credit destination
    insert transfer record
    commit
catch error:
    rollback
    record failure
finally:
    close cursor
    release connection if owned_here
~~~

If crediting the destination fails before commit, rollback cancels the source debit. Yet if the system called an external payment service inside the transaction, database rollback cannot undo that external call.

Define transaction boundaries and side-effect ordering. One design writes an outbox record inside the transaction while a worker dispatches messages post-commit; consumers require idempotency to handle retries.

## 22. Example: Shutting Down a Worker Pool After an Error

A data-processing worker detects a critical error. The component must stop taking new tasks, halt other workers, and release shared buffers.

~~~text
on_fatal_error(error):
    atomically_transition(ACTIVE, STOPPING)
    stop_accepting_new_tasks()
    unsubscribe_from_sources()
    request_worker_cancellation()
    wait_for_workers_with_deadline()
    resolve_pending_tasks()
    release_shared_buffers()
    close_queue_and_resources()
    publish_terminal_state(error)
~~~

If a worker fails to stop before the deadline:

- Do not free buffers the worker might still be accessing.
- Record that the worker did not terminate.
- Transfer cleanup ownership to a supervisor or terminate the process per policy.
- Do not publish `CLOSED` while resources remain in use or state is unverified.

## 23. Testing Cleanup and Recovery

A passing happy path proves nothing about cleanup correctness. Test failures across multiple lifecycle points.

### 23.1. Fault Injection

Deliberately fail each step:

- Memory allocation fails.
- Opening a file fails.
- Spawning a worker fails after earlier workers started.
- Event subscription registration fails.
- Reads/writes complete only partially.
- Transaction commit loses connection.
- Resource release returns an error.
- Worker ignores cancellation.
- Process crashes after side effect but before recording outcome.

### 23.2. Post-Error Invariant Checks

After each test, verify:

- No leaked handles or locks remain.
- No worker accesses freed memory.
- Queues and subscriptions stop dispatching work to closed components.
- Transactions are not left unexpectedly open.
- Primary files remain valid.
- Executed side effects are recorded or compensated.
- Original errors remain preserved in reports.
- Cleanup failures carry distinct status and metrics.

### 23.3. Crash Recovery Testing

For durable state, simulate crashes at critical boundaries:

1. Before recording intent.
2. After recording intent, before side effect.
3. After side effect, before saving outcome.
4. After commit, before acknowledgment.
5. While cleanup or compensation is running.

Upon restart, the system must distinguish operations that completed, never started, can retry, or need reconciliation.

## 24. Diagnosing Cleanup Bugs

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Handle count grows per request | Error branch skips close or ambiguous ownership | Track acquire/release by request and owner |
| Worker pool fails to stop | Blocked worker or missing cancellation checks | Inspect wait states, cancellation points, and deadlines |
| System hangs after exception | Lock or transaction not released | Trace lock owners, transactions, and cleanup paths |
| Cleanup error hides main error | Exception in `finally`/destructor overwrites primary error | Separate primary and secondary errors |
| Double-close or invalid handle | Multiple owners releasing or reused handles | Trace ownership, state transitions, and close counts |
| Primary file empty after crash | In-place write, non-atomic commit, or missing durability | Check temp-file replace, sync, and recovery |
| Database holds partial data | Transaction boundary misses some updates | Inspect commit/rollback and external side effects |
| Side effects duplicate on retry | Missing idempotency or unknown outcomes | Use idempotency keys and reconciliation |
| Resources linger after process crash | External resources or non-expiring leases | Check external ownership, leases, and cleanup supervisors |
| Callback accesses destroyed object | Unsubscribed/awaited callbacks missing before freeing state | Check subscription lifetimes and in-flight work |

### 24.1. Recommended Logs and Metrics

Record:

- Resource ID and owner.
- Timestamps for acquisition, cleanup start, and cleanup end.
- Operation/request/correlation ID.
- State before and after cleanup.
- Primary error and cleanup errors.
- Retry counts and outcomes.
- Still-running workers/callbacks.
- Transaction ID, commit state, or compensation state.
- Cleanup duration and remaining held resources.

Avoid logging sensitive data or full payloads solely for diagnostics. Resource IDs, states, and correlation IDs typically suffice to link lifecycle events.

## 25. Common Misconceptions

**"Having `finally` or a destructor guarantees cleanup runs."** No. Process kills, crashes, power loss, or runtime aborts can bypass cleanup code; cleanup itself can also fail.

**"Cleanup and rollback are the same thing."** No. Cleanup releases resources; rollback undoes uncommitted changes within supported scopes.

**"Database rollback undoes every side effect."** No. Sent emails, messages, payments, or hardware commands require compensation or reconciliation.

**"Putting cleanup at the end of a function is enough."** No. Early returns, exceptions, cancellations, and error branches bypass the function tail without proper scoping.

**"Resources can be released in any order."** No. Interdependent resources must be released appropriately, typically in reverse acquisition order.

**"If the first cleanup fails, stop all remaining cleanup."** Not necessarily. Independent cleanup actions may still need to run; dependent actions must respect prerequisites.

**"Calling close twice is always safe."** No. Handles may have been reused or APIs may fail; manage ownership and state explicitly.

**"Timeouts automatically stop work."** No. Timeouts only signal elapsed time; pair with cancellation, completion waits, and cleanup.

**"Sending a cancel request means I/O has stopped."** No. Await completion/cancellation status per API contract before reusing buffers.

**"Deleting temp files after an error is always safe."** No. A temp file may already have replaced the target via rename or still be in use elsewhere; verify state and ownership.

**"Retrying always recovers an operation."** No. If side effects occurred before a lost response, retrying can duplicate effects.

**"Successful cleanup means business state is recovered."** No. All handles may be freed while data or side effects still require reconciliation.

## 26. Self-Check Questions

**Scenario 1.** A function opens a file, spawns a worker, and registers a subscription. Registration fails. What must the program do?

Stop the created worker, close the file, and release all successfully acquired resources in reverse dependency order. Clean up only resources actually owned by the function.

**Scenario 2.** A primary operation fails and closing also reports an error. Which error should be kept?

Keep the primary operation error as the primary error, and record the close error as a secondary cleanup error. Never let cleanup errors obscure the initial cause.

**Scenario 3.** Why release resources in reverse order of acquisition?

Later resources often depend on earlier ones. Releasing in reverse order terminates dependents before releasing the underlying foundation they rely on.

**Scenario 4.** A worker is still using a buffer when a component starts shutting down. Can the buffer be freed immediately after setting `STOPPING`?

No. Stop producers, cancel or wait for workers to finish, and confirm zero remaining borrowers before freeing the buffer.

**Scenario 5.** A database transaction rolls back successfully, yet an external payment service already charged funds. Is state fully recovered?

No. Side effects outside the transaction are not rolled back automatically. Compensation like refunds, status tracking, and retries/reconciliation are required.

**Scenario 6.** A process crashes after an external service executed a request but before the app saved the result. Why is blind retrying dangerous?

The request may have succeeded. Retrying can trigger the side effect a second time. Use idempotency keys, status queries, or reconciliation.

**Scenario 7.** A cleanup function is invoked twice. What must be guaranteed?

Cleanup must track ownership and state transitions cleanly so repeated calls do not double-release or impact newly allocated resources. If the underlying API is not idempotent, the wrapper must enforce single-execution release.

**Scenario 8.** Why can you not rely on destructors/finalizers to guarantee durable writes?

Finalizer timing can be non-deterministic and may not run on process crash. Durability requires explicit commit/sync operations before reporting success.

## Summary

Cleanup releases resources; rollback undoes uncommitted changes; compensation offsets already executed side effects; recovery restores the system to a valid or continuable state. To make these steps reliable, programs must define ownership, scope, invariants, dependencies, and commit points. Cleanup typically runs in reverse acquisition order and must handle partial initialization, early returns, exceptions, cancellations, and failures inside cleanup itself.

In concurrent systems, stop producers, drain or resolve running work, and verify zero remaining borrowers before freeing shared resources. In durable or distributed systems, RAM-only cleanup is insufficient for crash recovery; journals, transactions, idempotency, compensation, or reconciliation are required. **An error path is completely handled only when the error is preserved, resources are closed under clear ownership, and state is explicitly reported as valid, recovered, or needing further handling.**
