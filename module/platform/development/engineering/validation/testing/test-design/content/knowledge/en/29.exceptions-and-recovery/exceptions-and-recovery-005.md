# Resource Cleanup on Exception or Cancellation

An operation typically uses multiple resources throughout its lifecycle: database connections, transactions, files, sockets, locks, semaphores, temporary files, child processes, or background tasks. When the operation finishes normally, the program can release resources along the expected execution path. However, when an exception, timeout, or cancellation occurs, control flow is interrupted at an arbitrary point. If resources are not released properly, the system may leak connections, hold locks indefinitely, leave temporary files behind, keep transactions open, or continue executing work after the caller has cancelled.

**Cleanup** consists of actions that end resource ownership and return resources to a safe state once the operation is no longer using them. Cleanup must be designed for both success and failure paths. **Cancellation** is a signal requesting a running operation to stop; it may be observed at a wait point or a cooperative point during execution. Because cancellation can occur between acquiring and using resources, cleanup must account for partial acquisition states and pending operations.

Test design for this topic must answer: which resources were acquired, who owns them, when ownership ends, what cleanup must run, in what order, how errors during cleanup are handled, and what evidence proves the resources were actually released. Tests do not merely verify an exception was thrown or a request was cancelled; they must check resource state and side effects after the process ends.

## 1. What is cleanup and why test it?

Cleanup is the work of returning resources or temporary state to a safe condition when an operation completes, fails, or is cancelled.

Examples:

- Closing files after reading or writing.
- Returning connections to the pool after use.
- Committing or rolling back transactions based on business outcome.
- Releasing mutexes, semaphores, or distributed locks.
- Deleting temporary files and working directories.
- Closing sockets and streams.
- Stopping child processes and reclaiming pipes.
- Cancelling child tasks when a parent task is cancelled.
- Unsubscribing subscriptions or listeners.
- Deleting temporary reservations or releasing leases per contract.

If cleanup is not performed, consequences may surface long after the failing request:

- Connection pools gradually drain.
- Other workers fail to acquire locks.
- Temporary files accumulate and fill disk.
- Transactions hold locks, causing waits or deadlocks.
- Background tasks continue writing data after the user cancelled.
- Sockets or child processes persist unexpectedly.
- Unreleased reservations reduce available capacity.

### 1.1. Cleanup does not mean deleting everything

The goal of cleanup is properly ending ownership and preserving invariants. Not every resource should be deleted.

Examples:

- If a transaction committed successfully, cleanup only closes the connection; it does not roll back committed data.
- A successfully published output file may need to be kept.
- A reservation confirmed into an official booking must not be released like a temporary reservation.
- A processed and committed message may need to be ACKed rather than returned to the queue.

Thus, cleanup must be based on state and contract. Incorrect cleanup can destroy valid results or undo accepted data.

### 1.2. Cleanup vs. recovery

| Concept | Goal | Example |
|---|---|---|
| Cleanup | Release resources or temporary ownership | Closing files, releasing locks, closing connections |
| Rollback | Undo uncommitted changes in a transaction | Cancelling updates in a failed transaction |
| Recovery | Bring a workflow or data back to a resumable or reconcilable state | Resuming jobs after crash, reconciling payment |
| Compensation | Create a compensating business action for committed effects | Refunding after a subsequent step fails |
| Finalization | Complete final state per contract | Committing, publishing results, or writing audit |

A workflow may require both cleanup and recovery. For example, when provider payment succeeds but the server errors before saving the internal result, closing the connection is cleanup; querying the provider transaction and updating payment status is recovery.

## 2. Resource lifecycle

A resource typically has a lifecycle:

1. Unacquired.
2. Being requested or initialized.
3. Acquired and owned by a scope.
4. In use.
5. Being released.
6. Released or ownership transferred.

Tests should define valid state transitions and behavior when errors occur at each point.

### 2.1. Simple lifecycle model

~~~text
UNACQUIRED
    |
    | acquire succeeds
    v
ACQUIRED
    |
    | use
    v
IN_USE
    |
    | close / release
    v
RELEASED
~~~

Failure paths can appear during acquire, use, or release. If acquire fails, the unacquired resource may not need cleanup; however, any previously acquired resources must still be released.

### 2.2. Defining owner and scope

Every resource needs a clear owner:

- Currently executing function or method.
- Request scope.
- Transaction scope.
- Task or coroutine.
- Worker or process.
- Session or connection.

The owner determines who is responsible for calling cleanup and when ownership ends. If ownership is unclear, multiple components may try to close the same resource or none may release it.

For example, a function receiving a connection passed by a caller does not necessarily own that connection. The function may only borrow the connection to run a query. If the function closes the caller's connection, it violates the ownership contract.

### 2.3. Distinguishing owning and borrowing resources

| Scenario | Who owns it? | Ending behavior |
|---|---|---|
| Function opens a file itself | The function or file-opening scope | Function closes file |
| Function receives file handle from caller | Caller, unless contract transfers ownership | Function does not close it if only borrowed |
| Function gets connection from pool | Scope acquiring connection | Return connection to pool |
| Transaction created in service | Service or transaction scope | Commit or roll back, then close scope |
| Parent task creates child tasks | Task group or parent task | Cancel and await child tasks per contract |
| Worker receives lease | Worker during lease duration | Renew, release, or let lease expire per policy |

Ownership tests should check both sides: resources owned by the function are released, while borrowed resources remain usable after the function finishes.

## 3. Exception, cancellation, timeout, and process termination

Abnormal termination forms are not identical.

| Situation | Meaning | Cleanup opportunity |
|---|---|---|
| Exception | An operation fails and control shifts to error handling | Can usually run finally, disposers, or context managers |
| Cancellation | Caller or system asks operation to stop | Cleanup runs as cancellation is handled and stack unwinds |
| Timeout | A time limit is exceeded | May trigger cancellation or a timeout error |
| Controlled shutdown | Application receives stop signal | Time available to stop tasks, flush, and release |
| Process crash / forced kill | Process terminates abruptly | Cannot rely on in-process cleanup |
| Machine or power loss | System halts outside control flow | External recovery needed such as leases, transaction recovery, or reconciliation |

### 3.1. Exceptions are usually handled in-process

When an exception unwinds the stack, scoped cleanup mechanisms can be invoked. However, cleanup itself can throw exceptions, fail due to dependencies, or fail to complete because the resource is already broken.

Tests must verify:

- Is cleanup invoked when the primary operation throws an exception?
- Are partially acquired resources released?
- Is the original exception preserved so the caller knows the cause?
- Are cleanup failures recorded without unintentionally masking the primary error?

### 3.2. Cancellation is usually cooperative

Cancellation is commonly represented by a signal that the operation must observe or handle at cooperative points. A task does not necessarily stop the instant the caller requests cancellation.

For example, an asynchronous task might be:

- Waiting on network.
- Reading a file.
- Waiting on a semaphore.
- Waiting on a queue.
- Running synchronous computation with no cancellation checkpoints.

Tests need to know at which points cancellation takes effect and how much stopping latency the contract allows.

### 3.3. Killed processes do not guarantee cleanup execution

If a process is forcibly terminated, do not assume finally blocks, destructors, or shutdown callbacks will run. Resources outside the process require self-healing mechanisms:

- Database automatically rolls back uncommitted transactions on connection loss.
- Leases expire so another worker can pick up work.
- Temporary files have age-based or job-metadata cleanup rules.
- Providers support idempotency and lookup state.
- Supervisors detect dead processes and restart workers.

In-process cleanup tests and crash recovery tests are two distinct types of tests.

## 4. Using scopes to guarantee cleanup

Reliable cleanup is typically bound to a scope owning the resource. When the scope exits, cleanup is invoked whether exiting normally or via exception.

Language mechanisms:

- try/finally.
- Context manager or async context manager.
- try-with-resources.
- using or await using.
- RAII and deterministic scope-based destructors.
- defer or scope guards.
- Task groups managing child task lifecycles.

Exact names and semantics vary by language. What must be tested is the lifecycle contract, not merely the presence of a syntax construct.

### 4.1. try/finally pattern

~~~python
resource = acquire_resource()
try:
    use_resource(resource)
finally:
    release_resource(resource)
~~~

The `finally` block releases the resource when the scope ends, even if `use_resource` raises an exception. However, if `acquire_resource` fails before returning `resource`, the variable does not yet hold a valid resource to release.

### 4.2. Context manager pattern

~~~python
with open(path, "w", encoding="utf-8") as stream:
    stream.write(content)
~~~

When the scope ends, the context manager closes the stream. Tests should verify the handle is closed after both success paths and exceptions inside the body.

### 4.3. try-with-resources pattern

~~~java
try (InputStream input = openInput();
     OutputStream output = openOutput()) {
    copy(input, output);
}
~~~

Resources close upon leaving scope according to language semantics. With multiple resources, closing order matters and must be well understood.

### 4.4. Async context manager pattern

~~~python
async with open_async_resource() as resource:
    await resource.process()
~~~

Async cleanup may need `await` to flush, close sockets, or wait for tasks to finish. Because cleanup also has suspension points, it can be affected by subsequent cancellation or shutdown timeouts. Tests must verify async cleanup completes within defined bounds and policies.

## 5. Handling partial acquisition

An operation may acquire multiple resources sequentially. If the third step fails, the first two already acquired resources must still be released.

Example:

1. Open input file.
2. Create temporary output file.
3. Open connection.
4. Start transaction.
5. Process data.

If opening the connection fails at step 3, the input file and temporary output file still require cleanup.

### 5.1. Multi-resource acquisition model

~~~text
Acquire input file       -> success
Acquire temp output      -> success
Acquire database         -> failure

Cleanup temp output      -> required
Cleanup input file       -> required
Database cleanup        -> no resource acquired, unless acquire was partial
~~~

### 5.2. Testing each failed acquisition point

For N resources acquired sequentially, inject failures at each step:

- Failure before acquiring the first resource.
- Failure while acquiring the first resource.
- Failure after acquiring the first resource.
- Failure while acquiring the second resource.
- Failure after acquiring some resources but before starting main work.

After each test, verify all acquired resources were released and no spurious cleanup ran for uncreated resources.

### 5.3. Acquisition can fail after creating side effects

An allocation API may create an external resource and then time out before returning the handle. For example, a server created a cloud object or opened a session, but the client never received the response. The caller might not know the ID to clean up.

The design needs operation IDs, state lookups, TTLs, or reconciliation. Tests must simulate unknown outcomes and verify orphaned resources are detected, reclaimed, or moved to pending-handling state per contract.

## 6. Cleanup ordering

When resources depend on one another, release order is critical. The usual rule is releasing in reverse order of acquisition.

Example:

1. Open connection.
2. Start transaction.
3. Create cursor.
4. Read data.

Typical termination order:

1. Close cursor.
2. Commit or roll back transaction.
3. Return connection to pool.

Do not return a connection to the pool while a cursor or transaction is still using it.

### 6.1. Resource dependency table

| Acquired earlier | Dependent resource | Cleanup order |
|---|---|---|
| Connection | Transaction | End transaction before returning connection |
| Transaction | Cursor | Close cursor before ending transaction |
| Socket | Stream wrapper | Close stream wrapper first or per wrapper contract |
| Process | Pipe handle | Close pipes, stop or wait for process per policy |
| Task group | Child tasks | Cancel and await child tasks before closing shared dependencies |
| Lock | Critical section | Exit critical section before releasing lock |
| Temp directory | Temp files | Close file handles before deleting files and directory |

### 6.2. Reverse-order cleanup

If A is acquired before B and B depends on A, B usually needs to be released before A. This reduces the risk of the dependent resource continuing to use an already closed underlying resource.

Tests should record release order via spies or event logs and verify dependencies close in the right sequence. Do not check only that all handles eventually report closed if an incorrect order could cause errors or data loss.

## 7. Cleanup when cleanup itself throws exceptions

Cleanup does not always succeed. Closing a file can fail, flushing can fail, rolling back can lose connection, and releasing a distributed lock can time out.

An error in cleanup can mask the original exception if handled carelessly.

Example:

1. File processing raises a parse error.
2. `finally` calls flush.
3. `flush` also raises an I/O error.
4. Caller sees only the flush error and loses the original parse cause.

### 7.1. Primary exception vs. cleanup exception

Contracts must determine:

- Which exception is considered the primary error.
- Whether cleanup failures are logged, attached, or thrown in place of the primary error.
- Whether cleanup of remaining resources continues when one cleanup fails.
- Whether cleanup is retried or routed to a recovery queue.
- When a cleanup failure escalates to a critical operational error.

### 7.2. Continuing to release remaining resources

Suppose three resources C, B, and A must be closed in order C, B, A. If closing C fails, the system should still attempt to close B and A if safe.

Tests should induce individual errors at each cleanup step and verify:

- Subsequent cleanups are still attempted per policy.
- Which resources were released is recorded.
- Remaining resources are queued for retry or recovery.
- The original exception is not accidentally lost.
- Logs contain enough context for investigation.

### 7.3. Do not silently ignore cleanup exceptions

Swallowing every cleanup exception can make the system report success while connections or locks remain held. Conversely, arbitrarily throwing cleanup errors can mask primary errors or cause callers to retry an already-committed business action.

Tests must follow policy: a cleanup failure may fail the operation, emit an alert, record degraded status, or shift to background handling. Expected results must specify this clearly.

## 8. Cancellation and cleanup in asynchronous tasks

Cancellation typically happens when the caller no longer needs the result, the request closes, a deadline expires, or the application is shutting down.

A task may be cancelled while:

- Waiting on network or database.
- Holding a semaphore or lock.
- Processing a file.
- Waiting on a child task.
- Holding a transaction.
- Streaming data.

### 8.1. Cancellation at suspension points

In many async runtimes, cancellation is observed at `await` points or cooperative checkpoints. If a task runs a long synchronous computation without checking cancellation, it may not stop in time.

Tests should determine:

- Which points can observe cancellation.
- Whether cancellation propagates to dependencies.
- Whether the task exits within the time bound.
- Whether cleanup runs after cancellation is handled.
- Whether the caller receives the proper cancelled status rather than false success.

### 8.2. Do not swallow cancellation

A handler may catch a broad exception and return a default value, inadvertently turning cancellation into success.

Inappropriate example:

~~~python
try:
    await perform_operation()
except BaseException:
    return "completed"
~~~

This pattern catches control signals like cancellation in some runtimes without re-propagating them. This can fool callers into thinking the task finished.

Proper design runs cleanup and preserves cancellation semantics per runtime and contract. If cancellation is caught to log or release state, the signal must be re-propagated or the task terminated in a cancelled state.

### 8.3. Async cleanup may take time

Closing streams, flushing buffers, sending shutdown signals to processes, or awaiting child tasks may require `await`. If another cancellation arrives during cleanup, the system needs a policy:

- Complete minimal cleanup within a bounded timeframe.
- Use mechanisms shielding cleanup from repeated cancellation if the runtime supports it.
- Record incomplete cleanup portions.
- Hand off remaining work to a supervisor or recovery.

Do not shield all cleanup indefinitely. Unbounded cleanup can hang shutdown. Time limits and timeout behavior must be specified.

### 8.4. Cancellation does not automatically roll back committed side effects

If payment was already committed at the provider or a transaction already committed in the database, subsequent cancellation cannot make the effect unhappen. The system must return or look up the appropriate status, and may need compensation if business rules require.

Tests should place cancellation before and after commit to distinguish:

- Uncommitted: roll back or cancel per contract.
- Committed: preserve committed result and report accurate status.
- Unknown outcome: reconcile before retrying or compensating.

## 9. Cleanup for transactions and connections

Database resources typically include connections, transactions, cursors, statements, and locks held by transactions.

A transaction needs a clear final outcome:

- Commit when all changes are valid.
- Roll back when an operation fails before commit.
- Never leave a transaction open after the scope exits.
- Return the connection to the pool even if commit or rollback fails, per policy.

### 9.1. Transaction pattern

~~~python
connection = pool.acquire()
try:
    transaction = connection.begin()
    try:
        update_records(connection)
        transaction.commit()
    except Exception:
        transaction.rollback()
        raise
finally:
    pool.release(connection)
~~~

This is simplified pseudocode. Real drivers may require rollback when commit fails, checking transaction state, or discarding connections that are no longer safe.

### 9.2. Testing transaction exit paths

| Scenario | Expected |
|---|---|
| Work succeeds | Commits exactly once; connection returned |
| Exception before commit | Rolls back; no partial changes |
| Cancellation before commit | Rolls back per contract; connection returned |
| Commit succeeds then cancellation | Committed data persists; no spurious rollback |
| Rollback throws error | Error recorded; broken connection not reused if driver requires discarding |
| Connection lost mid-transaction | Database recovers uncommitted transaction; pool does not hand out broken connection |
| Timeout acquiring connection | No connection held unintentionally |

### 9.3. Do not return broken connections to the pool

A connection experiencing protocol errors, timeouts, or desynchronization may no longer be safe to reuse. Tests must verify the pool marks and discards such connections per contract, rather than merely counting release calls.

Oracles can be connection state, pool metrics, available connection count, and ability to create new connections.

## 10. Cleanup for locks, semaphores, and leases

Locks and semaphores restrict concurrent access. If an exception or cancellation occurs inside a critical section without releasing the lock, subsequent operations may wait forever.

### 10.1. Local locks

Locks should be bound to a scope:

~~~python
async with lock:
    await update_shared_state()
~~~

When the scope exits due to exception or cancellation, the lock must be released per primitive semantics. Tests should verify another task can acquire the lock after the first task ends.

### 10.2. Semaphores

Semaphores manage a count of concurrent slots. If an acquire succeeds but release is missed, capacity shrinks and the system may stop accepting work.

Test:

- Acquire succeeds, then exception inside body.
- Cancellation immediately after acquire.
- Cancellation while waiting to acquire.
- Exception during cleanup.
- Acquire fails or times out.
- Multiple cleanups do not increment the counter past capacity.

### 10.3. Distributed locks and leases

Distributed locks may have a TTL to expire automatically when an owner dies. However, lease expiration does not guarantee the old worker has stopped; the stale worker may still attempt writes.

Tests must verify:

- Valid owner can renew lease.
- Owner that lost authority cannot keep writing if contract requires fencing.
- Cancellation releases lock or lets TTL expire per policy.
- Lease is not released by a different owner.
- Cleanup does not delete a new lock already claimed by another worker.

If using fencing tokens, each grant must issue a new token and storage must reject older tokens.

## 11. Cleanup for files, streams, and temporary resources

Files and streams can leave open handles, unflushed buffers, or undeleted temporary files.

Items to verify:

- File handles close after success and exceptions.
- Buffers are flushed when contract requires.
- Temporary files are deleted when processing fails.
- Output files are published only after complete writing if using atomic rename.
- If rename fails, temporary files are handled per policy.
- Two requests do not delete each other's temporary files.

### 11.1. Write-temp-then-publish pattern

A safe pattern:

1. Create temporary file on the same filesystem or appropriate storage area.
2. Write data.
3. Flush and sync if durability is required.
4. Close handle.
5. Rename or publish temporary file to destination file.
6. Clean up temporary file if earlier steps fail.

Tests should inject failures at each step. Once the destination file has been published, cleanup must not accidentally delete the valid output file.

### 11.2. Temporary directories

A job may create a temporary directory containing multiple files. If the job is cancelled, cleanup must close handles first before deleting contents. On some operating systems, open files cannot be deleted or deletion fails.

Tests must verify:

- No open handles remain.
- Temporary directory is deleted or marked for deferred cleanup.
- Published output files still exist.
- One job does not accidentally delete another job's directory.

## 12. Cleanup for sockets, processes, and child tasks

A network operation may open sockets, streams, pipes, and child processes. Cleanup must release resources in the right order and avoid leaving orphaned child processes running.

### 12.1. Sockets and streams

When cancellation occurs during read or write:

- Stop I/O operations per contract.
- Close stream or socket if owned by scope.
- Unregister callbacks.
- Prevent other tasks from using a closed socket.
- Determine whether buffered data needs flushing.

Tests can use a fake server to stall responses at different points, then verify the client terminates and the server has no remaining open sessions.

### 12.2. Child processes

When a parent task is cancelled, child processes may need to:

1. Receive a graceful stop signal.
2. Wait for a bounded duration.
3. Be terminated if they do not stop.
4. Be reaped to reclaim the process handle.
5. Have stdin, stdout, and stderr pipes closed.

Expected results must state the shutdown policy. Do not check only that the parent exited; verify no unexpected child processes or handles remain.

### 12.3. Child tasks and structured concurrency

If a parent task spawns multiple child tasks, a task group can manage their lifecycles. When one child fails or the parent is cancelled, remaining tasks are cancelled and awaited per contract.

Tests must verify:

- Child tasks do not continue after the parent scope exits.
- Child task exceptions propagate to the right scope.
- Cleanup for each child task runs.
- One child's cleanup failure does not leave other tasks abandoned if policy requires continuing.
- No unmanaged background tasks remain after the test.

## 13. Cleanup must be idempotent and safe on repeated calls

In practice, cleanup may be invoked from multiple branches: `finally`, shutdown callbacks, timeout handlers, or recovery workers. If cleanup is not safe under repeated calls, a resource could be released twice or state could be corrupted.

Examples:

- Closing a file twice may be permitted or throw an error depending on the API.
- Releasing a semaphore twice can push the counter over capacity.
- Releasing a distributed lock by shared key could delete the new owner's lock.
- Deleting a temp file twice can return "not found".

### 13.1. Defining repeated-call semantics

Contracts must define:

- Can cleanup be called multiple times?
- Is the second call a no-op, returns the old result, or reports an error?
- Is an owner token required to authorize release?
- If release succeeds but the response is lost, is retrying cleanup safe?

### 13.2. Double cleanup tests

| Scenario | Expected |
|---|---|
| First release | Resource is released |
| Second release | No-op or defined error, state uncorrupted |
| Two handlers run cleanup | Only one release takes effect |
| Stale owner runs cleanup after resource was reassigned | Does not release the new owner's resource |
| Cleanup times out after release succeeded | Retry creates no side effects |

Do not force cleanup to stay silent on double calls if the API specifies an explicit error. What matters is that the result does not corrupt ownership or invariants.

## 14. Time-bounded cleanup

Unbounded cleanup can hang request shutdown, worker termination, or application shutdown.

Examples:

- Buffer flush waiting indefinitely on network.
- Waiting on child tasks without a deadline.
- Waiting for distributed lock release over the network.
- Child process refusing to stop after soft signal.
- Connection close hanging when peer is unresponsive.

### 14.1. Cleanup deadline

A policy may specify:

- Maximum time for graceful cleanup.
- Action when deadline is exceeded.
- Which resources may be forcibly terminated.
- What state must be recorded for recovery.
- What information requires logs or metrics.

### 14.2. Testing timeouts during cleanup

Tests must control unresponsive dependencies and verify:

- Cleanup finishes or transitions to timeout state within bounds.
- Caller receives the right outcome.
- Resources are not reported as released if they still exist.
- Recovery or supervisor can continue handling them.
- Other independent resources are still cleaned up if policy requires.

A timeout does not prove an external resource was closed. If a close request times out, the state may be unknown and require lookup or lease expiry.

## 15. Designing a test matrix for exceptions and cancellation

A good matrix combines failure occurrence points with resource states.

| Failure point | Scenario | Primary oracle |
|---|---|---|
| Before acquire | Exception or cancellation right at start | No resources held |
| During acquire | Provider creates resource but returns error/timeout | Detect partial or unknown allocation |
| After first acquire | Second acquire fails | First resource is released |
| During use | Exception while reading/writing | All owned resources cleaned up |
| During await | Cancellation at wait point | Task ends in proper state, cleanup complete |
| Before commit | Exception or cancellation | Rollback per contract |
| After commit | Cancellation before response | Committed data preserved; no spurious rollback |
| During cleanup | Close/rollback/release throws error | Remaining cleanup continues per policy |
| Cleanup timeout | Unresponsive dependency | Timeout recorded and recovery can proceed |
| Repeated cleanup | Second handler runs cleanup | No accidental double release or counter corruption |
| Shutdown | Parent task stops with child tasks | Child tasks stopped or managed per policy |
| Process crash | No finally executed | External recovery handles leftover resources |

## 16. Sample test case: exception after opening a file

| Field | Content |
|---|---|
| Test ID | TC-CLEANUP-FILE-001 |
| Requirement | REQ-RESOURCE-FILE-01 |
| Objective | File handle closes when processing throws an exception |
| Preconditions | Input file exists; read permissions valid |
| Input | Content causing parser to throw an error |
| Action | Open file, read, and trigger exception in parser |
| Expected result | Exception propagates per contract |
| Expected cleanup | File handle is closed |
| Oracle | Handle state, open-handle counter, or wrapper spy |
| Traceability | Requirement, resource leak risk, and test run |

Variants to check:

- Error on very first read.
- Error mid-file.
- Error after parser created temporary output.
- Cleanup close also throws an error.
- File passed from caller and only borrowed by function, so must not be closed if contract states caller owns it.

## 17. Sample test case: cancellation while holding a semaphore

| Field | Content |
|---|---|
| Test ID | TC-CLEANUP-CANCEL-002 |
| Requirement | REQ-ASYNC-RESOURCE-02 |
| Objective | Semaphore is released when task is cancelled inside critical section |
| Preconditions | Semaphore capacity = 1; task A acquired it |
| Input | Task A starts processing; task B waits to acquire |
| Action | Cancel task A at an await point inside the critical section |
| Expected result | A ends in cancelled state |
| Expected cleanup | Semaphore is released; B can acquire within bounds |
| Oracle | Semaphore permit count, task state, and completion signal |
| Traceability | Requirement, liveness risk, and test run |

Tests must verify A does not continue executing side effects after cancellation has been handled. If B still waits forever, cleanup or cancellation propagation is broken.

## 18. Sample test case: error during cleanup

| Field | Content |
|---|---|
| Test ID | TC-CLEANUP-ERROR-003 |
| Requirement | REQ-RESOURCE-CLEANUP-03 |
| Objective | A cleanup failure does not skip cleanup of remaining independent resources |
| Preconditions | Resources A, B, and C acquired; release order is C, B, A |
| Input | C.release throws exception; B and A release normally |
| Action | Trigger primary error in use section then exit scope |
| Expected result | Primary error and cleanup error recorded per policy |
| Expected cleanup | B and A still released; C marked unreleased or routed to recovery |
| Oracle | Release call log, resource registry, and error report |
| Traceability | Requirement, cleanup failure risk, and test run |

Do not mark all resources as released merely because the cleanup routine ran. Inspect the actual state of each resource.

## 19. Sample test case: cancellation before and after commit

| Field | TC-CLEANUP-TX-004A | TC-CLEANUP-TX-004B |
|---|---|---|
| Cancellation point | Before commit | After commit, before response |
| Initial state | Record in old state | Record committed in new state |
| Expected data | No uncommitted changes | Committed changes persist |
| Transaction | Rolls back per contract | No spurious rollback |
| Response | Cancelled or error per contract | Committed result status or queryable |
| Oracle | Database state and transaction log | Database state, operation ID, and response |

These two cases are critical because cancellation cannot undo an already-completed commit.

## 20. Sample test case: acquiring multiple resources then failing

| Field | Content |
|---|---|
| Test ID | TC-CLEANUP-PARTIAL-005 |
| Requirement | REQ-RESOURCE-OWNERSHIP-04 |
| Objective | Resources acquired before error are released in proper order |
| Preconditions | Input file opens; temp output creates; database acquire configured to fail |
| Input | Job requires input, temp output, and connection |
| Action | Let file and temp output acquire succeed; make connection acquire fail |
| Expected result | Job fails with database acquire cause |
| Expected cleanup | Close temp output, close input in reverse order; do not report connection acquired if absent |
| Oracle | Handle registry, temp directory, pool metrics, and error |
| Traceability | Requirement, partial acquisition risk, and test run |

An advanced variant is when the provider created an external resource but the client timed out before receiving the handle. Then tests must verify reconciliation or TTL cleanup of orphaned resources.

## 21. Testing task group cancellation

Suppose a parent task runs three child tasks: reading data, processing images, and writing metadata. The image processing task raises an exception. Per structured concurrency contracts, the task group may cancel the remaining tasks and wait for them to finish.

Tests must:

- Create a barrier to confirm all three tasks started.
- Make the image processing task throw an exception.
- Verify the other two tasks receive cancellation.
- Verify files, streams, or connections owned by each task are cleaned up.
- Verify no child task continues writing after the parent scope ends.
- Verify exceptions are aggregated or propagated per runtime semantics.

If a child task called an external service and side effects committed, tests must verify that state is preserved or reconciled; cancellation does not undo side effects automatically.

## 22. Testing shutdown and process crash

Controlled shutdown and process crashes require separate test suites.

### 22.1. Graceful shutdown

An application may:

1. Stop accepting new work.
2. Ask running tasks to finish or cancel.
3. Wait for tasks within a deadline.
4. Flush data and close resources.
5. Persist final state.
6. Exit.

Tests must verify new tasks are not accepted past the cutoff, running tasks are handled per policy, and resources are cleaned up within the deadline.

### 22.2. Forced termination

When a process is killed, in-process cleanup may not execute. Tests must verify external mechanisms:

- Uncommitted transactions are rolled back.
- Leases expire or are revoked.
- In-flight jobs can be re-claimed.
- Temporary resources are detected and cleaned up.
- Operation IDs allow looking up committed side effects.
- Retries do not create duplicate business effects.

Do not use forced termination tests to claim `finally` ran. The goal is testing recovery capability when cleanup never gets a chance to execute.

## 23. Cleanup oracles and evidence

A reliable cleanup test observes actual state rather than only confirming a cleanup method was called.

Types of evidence:

| Resource | Appropriate evidence |
|---|---|
| File | Handle closed, temp file deleted or kept per policy |
| Connection | Connection returned to pool or discarded; pool capacity restored |
| Transaction | Commit/rollback state; no open transactions remaining |
| Lock | Owner released; another worker can acquire lock |
| Semaphore | Permit count returns to expected value |
| Lease | Owner, expiry, and fencing token accurate |
| Socket | Connection closed or peer state verified |
| Process | Child process stopped and handle reclaimed |
| Task | Task finished; no out-of-scope background tasks left |
| Temp resource | Registry and filesystem contain no orphaned resources outside policy |
| Message | ACK, retry, or dead-letter state accurate |

### 23.1. Resource counting before and after

One check records a baseline before the test and compares after cleanup:

~~~text
Baseline open connections: 12
After starting test:       13
After exception & cleanup: 12
Expected delta:             0
~~~

Metrics must come from an authoritative source and account for connection pools or background resources that may legitimately fluctuate.

### 23.2. Do not check cleanup too early

Some cleanup is asynchronous. Immediately after a task is cancelled, a file or socket might not be finished closing yet. Tests must wait for completion conditions via signal or bounded polling rather than fixed sleeps.

If cleanup exceeds the deadline, the test must report the timeout status and evidence of lingering resources rather than waiting forever.

## 24. Testing stability and zero leaks across iterations

A single run may miss leaks. Leaks typically accumulate over multiple exceptions or cancellations.

You can run a loop:

1. Record baseline resource count.
2. Start operation.
3. Trigger exception or cancellation at a chosen point.
4. Wait for cleanup to complete.
5. Measure resource count.
6. Repeat with the same or new fixtures.
7. Compare trend against baseline.

Metrics:

- Open connection count.
- Open file descriptor or handle count.
- Number of running tasks.
- Number of child processes.
- Semaphore permit count.
- Number of active locks or leases.
- Number of temporary files.
- Retained memory and buffers if relevant.

Repeated tests need resource limits and clear fixture cleanup so the test harness itself does not leak.

## 25. Traceability for cleanup and recovery

Each test should link:

~~~text
Requirement
  -> Resource ownership rule
  -> Failure / cancellation point
  -> Expected cleanup action
  -> Expected final resource state
  -> Test case
  -> Evidence
  -> Regression finding
~~~

Example:

~~~text
REQ-DB-RESOURCE-01
  -> Service owns connection acquired from pool
  -> Query throws exception
  -> Transaction rolls back, connection returns to pool
  -> No open transactions remain; pool capacity restored
  -> TC-CLEANUP-DB-001
  -> Pool metrics + transaction state + test trace
~~~

Traceability helps identify which tests need updating when ownership, cancellation policies, or cleanup deadlines change.

## 26. Common mistakes

- **Cleaning up only on the success path:** exceptions leave resources held.
- **Testing only that the release method was called:** does not prove the resource was actually released.
- **Not handling partial acquisition:** resources acquired before the failure are forgotten.
- **Closing caller-owned resources:** violates the ownership contract.
- **Cleanup in wrong order:** dependent resource still uses closed underlying resource.
- **One cleanup error skips remaining cleanups:** creates additional resource leaks.
- **Swallowing cleanup exceptions:** hides unreleased resource state.
- **Cleanup failure masking primary exception:** loses the original cause.
- **Swallowing cancellation:** caller thinks task succeeded or task continues running unexpectedly.
- **Unbounded async cleanup:** shutdown can hang indefinitely.
- **Assuming killed processes still run finally:** ignores external recovery.
- **Rolling back after commit:** trying to undo an already-confirmed change.
- **Releasing locks without checking owner:** can release another worker's lock.
- **Releasing semaphore twice:** counter exceeds capacity.
- **Testing only once:** misses cumulative leaks.
- **Using sleep to wait for cleanup:** tests become unstable and may miss timeouts.
- **Not checking off-database side effects:** events, payments, or child processes continue after cancellation.

## 27. Test design review checklist

| Category | Question |
|---|---|
| Ownership | Who owns the resource and who is responsible for cleanup? |
| Borrowing | Could borrowed resources be closed by mistake? |
| Lifecycle | Are acquire, use, and release states described? |
| Partial acquire | Are failures at each allocation step tested? |
| Exception | Do exceptions in the use block trigger cleanup? |
| Cancellation | Is cancellation at each wait point handled properly? |
| Propagation | Can cancellation be swallowed or turned into false success? |
| Ordering | Does cleanup follow proper dependency ordering? |
| Cleanup failure | Does one cleanup failure skip remaining cleanups? |
| Primary error | Is the original exception preserved and traceable? |
| Idempotency | Is repeated cleanup call safe per contract? |
| Deadline | Does cleanup have a time bound and timeout policy? |
| Transaction | Are commit, rollback, and connection release accurate? |
| External effects | Are committed side effects preserved or reconciled properly? |
| Process crash | Does recovery handle resources when finally does not run? |
| Oracle | Is actual resource state measured? |
| Repetition | Are cumulative leaks checked across multiple runs? |
| Traceability | Do tests link requirements, risks, failure points, and evidence? |

## 28. Practical workflow

When designing tests for resource cleanup on exception or cancellation:

1. List the resources an operation uses and identify the owner of each.
2. Describe acquire, use, release lifecycles and inter-resource dependencies.
3. Identify points where exceptions, timeouts, cancellations, or process termination can occur.
4. Determine resource states if failures occur at each point.
5. Specify expected cleanup actions and release order.
6. Define handling when cleanup itself fails or exceeds its deadline.
7. Distinguish pre-commit rollback from committed state.
8. Create tests for success, exception, cancellation, and partial acquisition.
9. Inject controlled faults at each acquire, use, commit, and release point.
10. Verify resource state with independent oracles, not just counting cleanup calls.
11. Check child tasks, processes, messages, and off-database side effects.
12. Repeat tests to catch cumulative leaks.
13. Simulate process crashes separately to verify external recovery.
14. Link tests with requirements, ownership rules, risks, and evidence.

Proper cleanup allows operations to finish without leaving unintended resources or ownership behind. Exceptions and cancellations expose gaps that happy paths often hide: partial acquisitions, ordered cleanups, errors inside cleanup itself, whether a transaction committed, and whether child tasks are still running. A valuable test suite injects faults at those points, inspects actual resource state, and distinguishes cleanup from recovery. When ownership, expected final states, and evidence are clearly specified, teams can detect resource leaks, held locks, dangling transactions, and post-cancellation side effects reproducibly and traceably.
