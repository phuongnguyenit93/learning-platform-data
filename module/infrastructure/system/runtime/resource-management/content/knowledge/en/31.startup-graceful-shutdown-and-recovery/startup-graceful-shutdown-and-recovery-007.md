# Cancelling Background Tasks and Waiting for Cleanup Completion

## 1. Why Must Task Cancellation Include Cleanup?

A background task can hold threads, connections, sockets, file descriptors, direct buffers, transactions, semaphore permits, or temporary files. When the caller no longer needs the result, merely marking a `Future` as cancelled does not guarantee that running work stops, and certainly does not guarantee resources are returned.

Examples:
- A user cancels an export job, yet the worker keeps reading the database and holding a connection.
- An HTTP request times out, yet the background task keeps waiting for the response body, holding a socket and buffer.
- A scheduled task is cancelled, yet the delayed entry remains inside the scheduler queue.
- A consumer shuts down mid-message; the process acks the message before the transaction completes, losing work.
- A task is interrupted, catches `InterruptedException`, and keeps running, preventing shutdown from completing.

Safe task cancellation must solve three distinct problems:
1. Stop accepting additional work or spawning new child tasks.
2. Ask running tasks to stop at a safe stopping point.
3. Wait for tasks to finish processing and clean up the resources they own.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, cancellation is part of resource lifecycle management. This lesson focuses on cooperative cancellation, interruption, `Future` semantics, ownership, cleanup completion, and deadline-bounded graceful shutdown.

## 2. A Cancellation Request Does Not Mean the Task Stopped

Distinguish these milestones:

- Cancel requested: a component requests the task to stop.
- Cancellation observed: the task detects the request and begins exiting.
- Work stopped: the task is no longer performing business logic or I/O.
- Cleanup completed: resources owned by the task have been closed/returned.
- Cancellation acknowledged: the coordinator receives confirmation that the task stopped and cleanup finished.

An API may report a `Future` as cancelled before the worker actually exits its method. If the coordinator closes the connection pool immediately after calling `cancel`, the worker may still be using a connection or running cleanup.

Define an explicit contract: when may the caller treat the task as stopped? For resource-holding tasks, the critical milestone is usually cleanup completed, not merely cancel requested.

### 2.1. Business Outcome and Execution State Are Different

An operation may have already committed side effects before cancellation arrives. Stopping waiting on the response cannot undo a commit. If the outcome is unknown, look up the operation ID or run reconciliation; never mark `FAILED` and re-execute a non-idempotent operation under a new identity.

## 3. Task Lifecycle and State Machine

An illustrative state machine:

    CREATED
       |
       | accepted
       v
    QUEUED
       |
       | worker starts
       v
    RUNNING
       |
       +---- normal result ------> COMPLETED
       |
       +---- exception ----------> FAILED
       |
       +---- cancel requested ---> CANCEL_REQUESTED
                                      |
                                      v
                                  CANCELLING
                                      |
                                      v
                                   CLEANING
                                      |
                                      v
                                   CANCELLED

Other transitions:
- `QUEUED -> CANCELLED`: cancelled before the worker starts; the task must be removed from the queue or skipped by the worker.
- `RUNNING -> TIMED_OUT`: deadline expires; the task still requires cooperative stopping and cleanup.
- `CANCELLING -> COMPLETED`: work finished before observing cancellation; policy must determine which outcome wins.
- `CLEANING -> FAILED`: cleanup failed; both the primary error and cleanup error must be recorded.

Do not use a single `cancelled` boolean to represent the entire lifecycle. Separating cancellation requested, work completion, and cleanup completion avoids races and inaccurate state reporting.

## 4. Cooperative Cancellation

A common safe pattern is cooperative cancellation: tasks periodically check a stop signal or deadline at points where stopping preserves invariants.

Example:

    void runJob(CancellationToken token) throws Exception {
        try (InputStream input = openInput();
             OutputStream output = openOutput()) {
            while (hasMoreWork()) {
                token.throwIfCancellationRequested();
                processNextChunk(input, output);
            }
            output.flush();
        }
    }

The task checks the token between chunks. `try-with-resources` closes the streams on normal exit, exception, or detected cancellation.

Checkpoints must be frequent enough to respond within required latency, without checking at every instruction. For long I/O steps, use dedicated timeout/cancel APIs since the task cannot poll the token while blocked inside that call.

### 4.1. Choosing Cancellation Checkpoints

Suitable checkpoints typically lie:
- Between batches or chunks.
- Before starting a new child task.
- Before acquiring a new resource.
- Before committing an avoidable side effect.
- After a dependency call returns.
- Before retrying or scheduling the next attempt.

Do not stop in the middle of a critical section if doing so leaves inconsistent state. Complete the smallest atomic unit or roll back before exiting.

## 5. Java Thread Interruption

Java uses the interrupt flag as a cooperative signal. Calling:

    workerThread.interrupt();

sets the thread's interrupt status. Interruptible blocking methods such as `Thread.sleep()`, `Object.wait()`, or `BlockingQueue.take()` can throw `InterruptedException`. When thrown, the interrupt status is usually cleared; code must decide whether to stop, propagate the exception, or restore the flag.

Interruption does not forcibly halt arbitrary code. A CPU loop that never checks interruption keeps running. Native calls or libraries lacking cancellation support may not respond on time.

### 5.1. Checking Interruption in CPU Loops

    while (hasMoreItems()) {
        if (Thread.currentThread().isInterrupted()) {
            break;
        }
        processNextItem();
    }

If cancellation status must propagate to the caller, throw an appropriate business exception after cleanup. Never return a fake success result when the task was actually cancelled mid-way.

### 5.2. Interruption Is Not a Universal Mechanism to Close Resources

Interruption can wake certain blocking operations, yet does not replace closing streams, connections, channels, or transactions per contract. Some I/O APIs have specific cancellation semantics; read the driver/client documentation and test on the actual version used.

## 6. Handling `InterruptedException` Properly

A common pattern:

    try {
        blockingOperation();
    } catch (InterruptedException interrupted) {
        cleanupOwnedResources();
        Thread.currentThread().interrupt();
        return;
    }

If the method can declare `throws InterruptedException`, clean up and rethrow for the caller to handle. If it cannot rethrow, restore the interrupt flag after cleanup.

Never do this:

    try {
        queue.take();
    } catch (InterruptedException ignored) {
        // continue forever
    }

Swallowing interruption and continuing the loop renders shutdown/cancellation ineffective.

If cleanup itself can be interrupted, apply an explicit policy: short mandatory cleanup may execute in dedicated handling, yet still needs a deadline; never clear the interrupt flag indefinitely just to wait for everything.

## 7. `Future.cancel` Semantics

With `Future`:

    boolean cancelled = future.cancel(true);

Passing `true` requests interrupting the thread executing the task if the implementation supports doing so. Passing `false` requests cancellation without interruption. The return value indicates whether the cancel request was accepted per `Future` state; it is not confirmation that the worker stopped.

Cases:
- Unstarted task: the executor may skip running it; queue removal depends on implementation.
- Running task: interruption is delivered best-effort; the task must cooperate.
- Completed task: cancellation usually does not alter the outcome.
- Cleaning-up task: `Future` may report cancelled before cleanup genuinely ends.

Never treat `future.isDone()` or a `CancellationException` from `future.get()` as proof that resources were released.

### 7.1. Waiting on Task Termination Separately from `Future` State

If the coordinator must confirm cleanup finished, the task wrapper should expose a dedicated completion signal completed in `finally` after cleanup:

    Throwable outcome = null;
    try {
        doWork();
    } catch (Throwable failure) {
        outcome = failure;
    }

    try {
        closeOwnedResources();
    } catch (Throwable cleanupFailure) {
        if (outcome == null) outcome = cleanupFailure;
        else outcome.addSuppressed(cleanupFailure);
    }

    if (outcome == null) {
        cleanupCompleted.complete(null);
    } else {
        cleanupCompleted.completeExceptionally(outcome);
        if (outcome instanceof InterruptedException) {
            Thread.currentThread().interrupt();
        }
        if (outcome instanceof Error) throw (Error) outcome;
        throw new CompletionException(outcome);
    }

This pseudo-code illustrates the completion contract; real implementations must preserve the task's error-propagation rules without swallowing `Error` or business exceptions. The coordinator can request cancellation via `Future` and then await `cleanupCompleted` with a deadline. The signal succeeds only after `closeOwnedResources` completes; cleanup failures must propagate via `completeExceptionally` or an aggregated result.

## 8. `CompletableFuture` Does Not Automatically Interrupt Computation

`CompletableFuture` represents an asynchronous result and stage chain. Calling `cancel(true)` completes the `CompletableFuture` in a cancelled state, yet provides no general guarantee that a computation running on an executor is interrupted or stopped.

Example:

    CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(this::blockingCall, executor);

    result.cancel(true);

Do not infer that `blockingCall` stopped. If physical cancellation is needed, retain a separate handle to the task/worker or pass a `CancellationToken` into the computation; the result `Future` is only part of the control contract.

### 8.1. Cancellation Must Propagate Through Stage Chains

A pipeline can spawn child futures, retries, or callbacks. Cancelling the outermost future does not necessarily cancel every submitted child task. Designs must maintain parent-child relationships and propagate cancellation down to operations holding actual resources.

When a stage no longer needs a result, prevent subsequent stages from being submitted. If child tasks are already running, send stop signals and await cleanup separately.

## 9. Cancellation Tokens and Deadlines

A `CancellationToken` is an abstraction for passing stop requests across layers without coupling directly to `Thread` objects.

A token can provide:
- `isCancellationRequested()`.
- `throwIfCancellationRequested()`.
- Cancellation reason.
- Deadline or remaining time.
- Short callback registration to wake operations.
- Linking parent tokens to child tokens.

Conceptual example:

    interface CancellationToken {
        boolean isCancellationRequested();
        long remainingNanos();
        void throwIfCancellationRequested();
    }

Do not let cancellation callbacks run heavy cleanup directly on the thread calling cancel. Callbacks should set flags, invoke supported close/wakeup primitives, or dispatch cleanup to the owner thread.

Deadlines and cancellation are related yet distinct:
- A deadline is the timestamp after which results are no longer useful per contract.
- Cancellation is a request to stop execution.
- A cleanup deadline is a separate bound for safely returning resources.

## 10. Propagating Cancellation Across Task Trees

A request can spawn multiple child tasks:

    Request
      |
      +-- load profile
      |
      +-- load permissions
      |
      +-- load recommendations
             |
             +-- query cache

When the parent is cancelled, unneeded children can receive cancellation. However, never cancel a shared task if other callers still rely on it.

For every child, determine:
- Who creates and owns the child?
- Is the child shared with other requests?
- Who has authority to cancel?
- Which resources does the child hold?
- Must the parent wait for child cleanup or merely stop awaiting its result?

The cancellation tree must reflect real ownership, not merely `Future` structure.

## 11. Cancelling Queued Tasks

Unstarted tasks are usually easier to cancel than running tasks, though queue semantics must be checked.

With `ThreadPoolExecutor`, `FutureTask.cancel(false)` may mark the task cancelled while leaving it in the queue depending on submission/wrappers. Use `remove(task)` or `purge()` to evict cancelled tasks if supported by the implementation and early retained-memory reclamation is required.

With `ScheduledThreadPoolExecutor`, cancelled delayed tasks can linger in the delay queue until their delay expires unless remove-on-cancel is enabled. Configure:

    scheduler.setRemoveOnCancelPolicy(true);

or invoke `purge()` per policy. Verify behavior against your JDK version and task wrappers.

Do not merely count cancelled tasks; monitor retained queue count/bytes after cancellation to detect cancelled tasks holding payloads or classloaders.

## 12. Resource Ownership Dictates Who Cleans Up

Every resource needs a clear owner:
- Task opens a file: task closes the file.
- Task borrows a connection: task returns the connection after the transaction finishes.
- Task borrows a buffer: task returns the lease once all consumers finish.
- Component creates an executor: component shuts down the executor.
- Application creates a shared HTTP client: application lifecycle closes the client after all users stop.

A cancelling caller does not automatically have authority to close resources owned by another task or component. If a connection pool is a shared dependency, cancelling one request must never close the entire pool.

When passing a resource to a child task, transfer ownership or issue an explicit lease. Never let two owners close the same resource without an idempotent contract.

## 13. Cleanup Must Be Idempotent and Safe Under Concurrent Calls

Cancellation can arrive concurrently from client disconnects, timeouts, shutdown hooks, and operators. Cleanup may be invoked multiple times.

Use atomic state or an owner guard so only one cleanup path executes the primary release:

    if (closed.compareAndSet(false, true)) {
        closeUnderlyingResource();
    }

This example only illustrates the guard; if `closeUnderlyingResource()` fails, policy must determine whether to retry closing, mark `BROKEN`, or continue releasing other parts.

Cleanup should:
- Close resources in dependency order.
- Release permits exactly once.
- Cancel timers/child tasks.
- Flush or roll back per contract.
- Avoid generating unnecessary new side effects.
- Record cleanup failures.
- Never mask the original exception.

### 13.1. Cleanup Errors and Original Exceptions

If a task fails with error A and cleanup fails with error B, preserve A as the primary error and attach B as a suppressed/secondary error. Never replace the original error with a close error and mislead diagnostics.

`try-with-resources` in Java automatically manages suppressed exceptions for `AutoCloseable`. For manual cleanup across multiple resources, enforce an equivalent rule.

## 14. Shared Resources, Leases, and Reference Counting

A buffer or client may be shared among multiple consumers. Cancelling one consumer only ends that consumer's lease; the resource is freed only when no borrowers remain.

For reference-counted buffers:
- Every retain must have a corresponding release.
- Cancellation must release the reference owned by that task.
- Never release another consumer's reference.
- Only when ref count reaches zero may the allocator reuse the memory region.

A connection pool or shared client typically belongs to the application/container lifecycle. Requests own only connection leases or request handles, not the underlying pool.

Track active leases, ages, owners, and double-release/underflow. Incorrect reference counting causes use-after-free or memory leaks.

## 15. Cleaning Up I/O and Database Operations

For files/sockets:
- Close streams/channels when the owner finishes.
- Cancel selector registrations or listeners if required.
- Close response bodies so connections can be reused.
- Delete temporary files per policy.
- Ensure cancellation wakes blocking reads if supported by the API.

For JDBC:
- Cancel `Statement` if supported by the driver.
- Use query/transaction timeouts.
- Roll back uncommitted transactions.
- Close `ResultSet`/`Statement`.
- Return connections to the pool after operations truly stop.
- Never return a connection while the driver still uses it.

`Statement.cancel()` also depends on driver/database support; it may only send a cancel request while the query still takes time to stop. Measure time from cancel request to query termination and connection return.

## 16. Cleaning Up Scheduled and Recurring Tasks

Cancelling a scheduled task must prevent future occurrences from running. For periodic tasks:
- Cancel the `ScheduledFuture`.
- Remove cancelled tasks from the delay queue if policy requires.
- Stop producers from scheduling new occurrences.
- Wait for the current execution to finish and clean up.
- Do not schedule retries/next ticks once state transitions to `STOPPING`.

A running task can cancel its periodic future yet still requires cooperative stopping. Cancelling the future only prevents future runs or requests interruption per semantics; it does not replace waiting for the current run to clean up.

## 17. Completion Signals Must Fire After Cleanup

Coordinators need a signal with clear semantics: once the signal completes, the task has stopped using resources and cleanup has finished.

Options include:
- `CompletableFuture cleanupCompletion`.
- `CountDownLatch cleanupDone`.
- `Phaser`/structured task scope.
- A `CompletionStage` completed in `finally`.
- A task registry with a `CLEANED` state.

Never complete the signal immediately upon receiving a cancel request. Never complete it merely upon marking a `Future` cancelled.

If cleanup fails, completion should carry an error outcome; the coordinator may proceed closing other resources without falsely reporting cleanup success.

## 18. Awaiting Cleanup Without Blocking Coordination Threads

A coordinator may need to await task cleanup, yet must not block event loops or OS signal-receiving threads.

Approaches:
- Signal handlers/native signal paths only record the request.
- Dedicated control threads or lifecycle coordinators manage state.
- Use `CompletionStage`/`allOf` or callbacks for asynchronous coordination.
- When blocking wait is required, run it on a deadline-bounded shutdown coordinator thread.
- Keep control paths isolated from saturated executors.

Example:

    CompletableFuture<Void> allCleaned =
        CompletableFuture.allOf(
            taskA.cleanupCompletion(),
            taskB.cleanupCompletion(),
            taskC.cleanupCompletion()
        );

    allCleaned.orTimeout(cleanupBudget, TimeUnit.MILLISECONDS);

`orTimeout` completes the future exceptionally when time expires; it does not automatically stop child tasks. The coordinator still must send cancellation and decide fallback actions if cleanup does not complete.

## 19. Graceful Shutdown: Stop Intake First, Then Drain

Reference shutdown sequence:

1. Transition application state from `RUNNING` to `QUIESCING` via atomic transition.
2. Mark readiness false and stop admitting new requests/jobs.
3. Stop schedulers/producers creating new tasks.
4. Cancel queued tasks that are unneeded or past their deadline.
5. Send cancellation to running tasks per policy.
6. Wait for tasks to finish or clean up within the grace period.
7. Close dependencies after dependency consumers stop.
8. Flush telemetry/logs within remaining budget.
9. Mark `TERMINATED`.

Do not close connection pools before running tasks return connections. Do not close shared HTTP clients while child tasks still consume response bodies. Use the dependency graph to determine cleanup order.

### 19.1. Shutdown State Machine

    RUNNING
       |
       v
    QUIESCING
       |
       v
    CANCELLING / DRAINING
       |
       v
    CLEANING
       |
       v
    TERMINATED

Every transition must be idempotent. If multiple sources trigger shutdown, one coordinator acts as cleanup owner; other sources merely observe or escalate urgency per policy.

## 20. `ExecutorService` Shutdown and `awaitTermination`

With `ExecutorService`:

    executor.shutdown();

`shutdown()` stops accepting new tasks while letting submitted tasks keep running, including queued tasks.

Wait with:

    boolean terminated =
        executor.awaitTermination(10, TimeUnit.SECONDS);

`awaitTermination` waits for the executor to terminate up to the specified maximum duration. It must run on a lifecycle/shutdown thread, never on an event loop or a worker belonging to the executor being awaited.

When time expires:

    List<Runnable> neverStarted = executor.shutdownNow();

`shutdownNow()` attempts to interrupt running tasks and returns unstarted tasks per implementation. This is best-effort; it does not guarantee running tasks stop or cleanup finishes.

After `shutdownNow`, you may continue calling `awaitTermination` within remaining budget. Returned unstarted tasks must be processed: marked cancelled, retained payloads/leases released, or moved to durable storage if required by contract.

### 20.1. Do Not Await an Executor from Its Own Workers

If a worker calls `shutdown` then `awaitTermination` on its own executor, it can wait for termination including the blocked thread itself. This is a self-deadlock. Run lifecycle coordination from a thread outside the pool.

### 20.2. Do Not Rely on Daemon Threads for Cleanup

Daemon threads do not keep the JVM alive once non-daemon threads exit. Using daemon workers for background work can cause the process to exit mid-cleanup. Graceful shutdown requires a non-daemon coordinator or lifecycle hook awaited within a deadline.

## 21. Deadlines for Cancellation and Cleanup

A shutdown grace period must partition its budget:
- Stop admission and producers.
- Cancel queued/in-flight work.
- Wait for tasks to respond.
- Clean up resources.
- Close shared dependencies.
- Flush telemetry and terminate.

Example with a 30-second orchestrator window:
- 3 seconds to stop admission and producers.
- 15 seconds for task cancellation/drain.
- 8 seconds for dependency cleanup.
- 2 seconds reserve.

This is only an example; never grant the full 30 seconds to each step. Each step uses remaining time from one overall deadline anchored to a monotonic clock.

When the cleanup deadline expires:
- Record uncleaned tasks/resources.
- Cancel operations that can still be safely cancelled.
- Close resources under a forced policy if the owner confirms safety.
- Let process/container termination handle the remainder per grace period.
- Ensure durable operations can recover/reconcile on restart.

Never call `Thread.stop()` to force tasks to stop; doing so can corrupt invariants and shared resource state.

## 22. Cancellation in Reactive and Async Pipelines

In Reactive Streams, cancelling a subscription asks the publisher to stop emitting further signals to the subscriber. It does not automatically guarantee external I/O has stopped or resources were immediately released.

For reactive pipelines:
- Use `doFinally`/`doOnCancel` or appropriate resource operators for cleanup.
- Retain `Disposable`/`Cancellable` subscription handles.
- Propagate cancellation to HTTP/JDBC clients where supported.
- Never block event loops during cleanup.
- Return pooled buffers with exact reference counts.
- Never swallow cancellation as an ordinary business error.

With callback APIs, cancellation handles must be saved and invoked by the proper owner. If callbacks can arrive after cancellation, check state before touching resources and clean up late-arriving payloads.

## 23. External Side Effects and Uncertain Cancellation

A task sending payments, emails, or cloud API calls may have already produced side effects before cancellation arrives. Cancellation cannot be treated as rollback.

Needed:
- Stable idempotency keys across retries.
- Operation IDs to query status.
- Reconciliation when outcomes are unknown.
- Transaction/outbox/inbox patterns at appropriate boundaries.
- Compensation if supported by the workflow and allowed by business rules.

Cancellation can stop awaiting responses while remote operations still complete. Never spawn a new operation with a fresh key merely because the caller cancelled or timed out.

## 24. Observability for Cancellation and Cleanup

Monitor:
- Cancel requests by reason: user, timeout, shutdown, parent cancellation.
- Cancellation requested -> observed latency.
- Cancellation observed -> cleanup completed latency.
- Tasks in `CANCELLING`/`CLEANING` and their age.
- Cancelled-before-start count.
- Interrupt requested and interrupt observed counts.
- Tasks failing to respond to cancellation within budget.
- Cleanup success/failure and suppressed errors.
- Resource leases still active after cancellation.
- Connections/files/sockets/buffers returned after cleanup.
- Queue retained task count/bytes after purge.
- Shutdown phase duration and remaining task count at deadline expiration.

Logs/traces should correlate operation ID, task ID, executor name, resource owner, and cancellation reason. Never use task IDs or user IDs as unbounded-cardinality metric labels.

### 24.1. Distinguishing Cancel Latency from Cleanup Latency

Cancel latency measures from request until the task observes the signal. Cleanup latency measures from when cleanup begins until resources are released. A task may respond to interrupts quickly yet clean up slowly due to closing sockets or rolling back transactions.

Set distinct SLOs if cleanup affects shutdown duration or pool capacity.

## 25. Testing Cancellation and Cleanup

Tests should cover:
- Cancelling a task before worker start; verify task does not run and retained queue entry is removed.
- Cancelling during a CPU loop; verify cooperative checkpoints stop within budget.
- Interrupting during sleep/take/await; verify `InterruptedException` is handled properly.
- Tasks swallowing `InterruptedException`; tests must detect shutdown timeouts.
- `Future.cancel(true)` when task cleanup takes time; verify `Future` cancelled is not confused with cleanup complete.
- `CompletableFuture.cancel(true)` while an underlying blocking call runs; verify the real cancellation handle stops or limits are documented.
- Cancelling while a task acquires a connection; verify zero leaked permits/connections.
- Cancelling after DB commit yet before response; verify operation status/idempotency holds.
- Cancelling recurring tasks; no new ticks occur and current run finishes cleanup.
- Concurrent cancellation from multiple sources; cleanup releases resources once.
- Cleanup throwing exceptions; both primary and cleanup errors are recorded.
- Executor shutdown with queued and running tasks; verify queued tasks are handled and running tasks respect deadlines.
- Shutdown while connection pools are in use; pools close only after consumers.
- Grace period expiration; coordinator logs remaining tasks/resources and the process does not hang forever.

Use latches, controllable executors, fake clocks, and observable test resources for close/release tracking. Avoid long sleeps to guess races between cancellation, task start, and cleanup.

Fault injection should stall I/O until timeout, issue concurrent cancellations from client and shutdown coordinator, force cleanup `close` to throw, and let a worker finish right as cancellation arrives. Verify only one resource-release path executes, cleanup completion does not falsely report success, and deadline expiration logs remaining tasks/resources.

## 26. Operational Runbook When Tasks Refuse to Stop

When cancellation or shutdown hangs:

1. Identify task ID, owner, executor, and cancellation reason.
2. Check whether the task is `QUEUED`, `RUNNING`, `CANCELLING`, or `CLEANING`.
3. Verify the cancellation request actually reached the task.
4. Capture thread dumps to locate blocking calls, locks, or loops missing checkpoints.
5. Identify held resources: connections, sockets, files, buffers, permits, or transactions.
6. Verify whether driver/client timeout/cancel APIs take real effect.
7. Check whether the task is awaiting child tasks or the very pool holding its resources.
8. Evaluate remaining cleanup deadline.
9. If safe, cancel child operations or close resources through the proper owner.
10. If side-effect outcomes are uncertain, mark for reconciliation instead of retrying a new operation.
11. Record uncleaned resources and causes.
12. Post-incident, add cancellation checkpoints, timeouts, ownership guards, or matching tests.

Never force-close a shared pool solely to drive active connections to zero while workers still use it. Doing so turns one slow task into cascading failures.

## 27. Common Mistakes

1. Treating `Future.cancel(true)` as confirmation the worker stopped.
2. Assuming `CompletableFuture.cancel(true)` always interrupts underlying computations.
3. Swallowing `InterruptedException` and continuing execution.
4. Clearing the interrupt flag without a policy.
5. Cancelling only the parent future while leaving child tasks orphaned.
6. Completing cleanup signals immediately on cancel requests.
7. Closing connection pools before borrowers clean up.
8. Releasing buffers while views/consumers still read them.
9. Releasing semaphore permits twice or forgetting to release.
10. Using `Thread.stop()` to force termination.
11. Blocking event loops or signal handlers to await cleanup.
12. Calling `awaitTermination` from a worker in the same executor.
13. Using daemon threads for work requiring mandatory cleanup.
14. Cancelling scheduled futures while leaving delayed entries holding payloads too long.
15. Retrying external side effects with new operation IDs after cancellation.
16. Omitting cleanup deadlines.
17. Failing to record cleanup errors.
18. Confusing task cancellation with operation rollback.

## 28. Design Checklist

Before enabling cancellation for background tasks, confirm:
- Tasks have explicit lifecycles/state machines.
- Cancel requested, work stopped, and cleanup completed are separate states.
- Tasks have cooperative checkpoints at safe boundaries.
- Blocking I/O has dedicated timeout/cancellation APIs.
- `InterruptedException` is handled properly and never swallowed.
- `Future`/`CompletableFuture` semantics are not misunderstood.
- Parent cancellation propagates to children according to ownership.
- Shared tasks cannot be cancelled by non-owning callers.
- Resource owners handle closing/releasing.
- Cleanup is idempotent and releases exactly once.
- Completion signals fire only after cleanup.
- Cancelled queued/delayed tasks are removed or purged per policy.
- Shutdown stops admission before draining/cancelling.
- Executors are shut down and awaited from lifecycle threads.
- Overall deadlines budget for cancellation, cleanup, and dependency closure.
- Deadline expiration has explicit forced policies and reconciliation.
- Metrics separate cancel latency from cleanup latency.
- Tests cover cancellation races, interruption, pool exhaustion, and shutdown timeouts.

Background task cancellation is a protocol among caller, task owner, and resource owner. A cancel request only initiates the protocol; the task must observe the signal, stop at a safe point, clean up resources, and emit a completion signal afterward. Combining explicit ownership, cooperative cancellation, I/O timeouts, an overall deadline, and awaiting termination on lifecycle threads prevents shutdown from leaving threads, connections, sockets, files, or buffers stranded.
