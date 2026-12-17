# Handling Concurrency Between Completion, Timeout, and Cancellation Requests

## 1. Three Events That Can Occur Almost Simultaneously

An asynchronous task typically has three actors governing its lifecycle:

- **Completion:** the worker finishes the work or encounters an error.
- **Timeout:** the request or operation deadline expires.
- **Cancellation:** the caller, user, or system shutdown requests stopping the task.

In concurrent systems, these three events can race against one another. A worker might finish writing data just as a timer fires a timeout. A caller might send cancel right as a task enters commit. A task might complete normally immediately after `Future.get(timeout)` throws `TimeoutException`.

Without clear arbitration rules, an application can return "timeout" while the side effect has already committed, report "cancelled" while the task still holds a connection, or run a fallback while the original task keeps updating data.

The design challenge is **who wins the race at each stage**, **which result is published to the caller**, and **who is responsible for cleaning up resources if the task has not started or has not stopped**. A `Future` only describes the state of an asynchronous result; execution state and business state must be managed more explicitly when an operation has side effects or long-lived resources.

## 2. Distinguishing Deadline, Timeout, Cancellation, and Completion

| Concept | Meaning | What it does not guarantee |
|---|---|---|
| Deadline | Latest time at which a result is still considered useful | Does not automatically stop the task when reached |
| Timeout | A wait or operation exceeds its permitted duration | Does not prove the operation failed or did not commit |
| Cancellation request | Request for the task to stop or avoid further side effects | Does not forcibly terminate code |
| Future cancelled | The Future transitions to cancelled state | Does not prove the worker stopped and cleanup finished |
| Task stopped | Executing code has finished | Does not itself determine whether side effects committed |
| Completion | Operation has a final result per contract | Does not necessarily mean the caller received the result |

A request may exceed its deadline while the task is still running. The caller can stop waiting, but the task must receive a cancellation signal, abort pending I/O, close resources, and report its actual state. If the task already committed before the timeout was processed, the business outcome may be success even though the caller only saw a timeout.

## 3. Common Races

### 3.1. Completion Wins Over Timeout

The worker finishes and publishes the result before the timeout handler runs. When the timeout handler runs, it must recognize the operation has already completed and must not overwrite the result with a timeout.

For example, a database returns results just before the deadline, but the processing callback is delayed by the scheduler. If the timer merely checks the clock and records a timeout state without atomic arbitration against completion, the system can falsely report a timeout.

### 3.2. Timeout Wins Over Completion

The deadline expires before the operation reaches completion. The timeout handler wins the right to decide the outcome, requests the task to stop, and the caller receives a timeout. The worker may need extra time to exit I/O or run cleanup.

In this case, the `Future`/result may already report timeout while the thread is still running. Connections or buffers must not be returned to pools until the operation has truly released them.

### 3.3. Cancellation Wins Before the Task Starts

The task was submitted and is still sitting in the executor queue. The caller cancels before a worker starts it. The callable may never run, so `finally` inside the task body will not execute. If the caller opened a file, borrowed a connection, or allocated a buffer before submitting, the caller still must reclaim those resources.

### 3.4. Cancellation Competes with Commit

The task finished computing and is about to write to the database. At the same moment, the caller sends cancel. If cancellation wins before the commit point, the task can stop and skip the write. If commit has begun or succeeded, you cannot assume cancel will undo the side effect.

### 3.5. Completion and Cancellation Publish Results Simultaneously

The worker and timeout handler call `complete()`, `completeExceptionally()`, or update business state concurrently. An atomic arbitration point is needed so only one final result is published. Callbacks arriving later must observe the finalized state and avoid repeating side effects.

## 4. Use One Overall Deadline Instead of Summing Separate Timeouts

A deadline should be created once at the request-receiving boundary and passed down to sub-steps. Each step computes remaining time instead of being granted the full initial timeout again.

```java
final class Deadline {
    private final long endNanos;

    private Deadline(long endNanos) {
        this.endNanos = endNanos;
    }

    static Deadline after(long timeout, TimeUnit unit) {
        long budget = unit.toNanos(timeout);
        return new Deadline(System.nanoTime() + budget);
    }

    long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }

    boolean isExpired() {
        return remainingNanos() == 0L;
    }
}
```

This is an illustrative helper for realistically sized timeout budgets below addition overflow limits. In shared libraries, handle overflow and invalid timeouts explicitly. `System.nanoTime()` is suited for measuring durations because it is not adjusted by system wall-clock changes.

Example request with an 800 ms budget, including lock wait, acquiring a connection, and querying:

| Step | Time elapsed | Remaining time |
|---|---:|---:|
| Request start | 0 ms | 800 ms |
| Lock wait | 70 ms | 730 ms |
| Acquire connection | 90 ms | 640 ms |
| Query and process | 410 ms | 230 ms |

If each step sets its own 800 ms timeout, total time can exceed the deadline multiple times over. An overall deadline lets dependencies and child tasks share a single budget.

## 5. `Future.get(timeout)` and Cancellation Are Two Separate Operations

`Future.get(timeout, unit)` only limits how long the caller waits for a result. When time expires, the method throws `TimeoutException`; the task may keep running.

```java
Future<Result> future = executor.submit(this::performWork);

try {
    return future.get(300, TimeUnit.MILLISECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true);
    throw timeout;
}
```

This snippet sends a cancel request after timeout. It does not prove `performWork()` stopped, resources were closed, or side effects did not occur. The task must respond to interrupts or cancellation tokens; I/O APIs must have their own timeouts/cancellations.

`cancel(true)` may interrupt the running thread in implementations like `FutureTask`, but does not kill the thread. `cancel(false)` does not request an interrupt; if the task has already started, it may continue running. A `true` return value from `cancel()` means the cancellation request was accepted under the `Future` state, not that cleanup finished.

## 6. Arbitrating with Atomic State

When completion and timeout can both publish outcomes, an arbitration point is needed where only one side wins. `AtomicReference.compareAndSet()` or equivalent synchronization primitives can perform atomic state transitions.

A simple business state machine:

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: worker takes task
    QUEUED --> CANCELLED_BEFORE_START: cancel wins
    QUEUED --> TIMED_OUT_BEFORE_START: deadline wins
    RUNNING --> COMMITTING: worker wins commit right
    RUNNING --> CANCEL_REQUESTED: cancel wins
    RUNNING --> TIMED_OUT: timeout wins
    RUNNING --> FAILED: error before commit
    CANCEL_REQUESTED --> CANCELLED: cleanup completes
    TIMED_OUT --> TIMED_OUT_STOPPED: task stops and cleanup finishes
    COMMITTING --> SUCCEEDED: commit succeeds
    COMMITTING --> FAILED: commit fails
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    CANCELLED_BEFORE_START --> [*]
    TIMED_OUT_BEFORE_START --> [*]
    TIMED_OUT_STOPPED --> [*]
```

State names are an example for an operation with a single commit point. Real systems may need to separate **business outcome** from **execution/cleanup state**. For example, the caller may have received a timeout while the worker is still stopping, in which case the outcome is timeout while execution remains in the stopping state.

### 6.1. State Transition Rules

- The worker starts only if it can transition `QUEUED -> RUNNING`.
- A timeout before the worker starts can transition `QUEUED -> TIMED_OUT_BEFORE_START`; if the worker sees a state other than `QUEUED`, it skips the callable.
- A cancellation before the worker starts can transition `QUEUED -> CANCELLED_BEFORE_START`.
- While running, timeout/cancel race to transition `RUNNING` to a stop-requested state. Only one transition succeeds.
- The worker may begin an irreversible side effect only if it can transition `RUNNING -> COMMITTING`.
- If cancellation/timeout already won and the state is no longer `RUNNING`, the worker must not begin committing.
- When commit succeeds or fails, the worker publishes the result from `COMMITTING`.
- After stopping and cleaning up, the worker emits a separate execution-stopped signal.

CAS determines who wins the race at a specific point. It does not automatically abort I/O, roll back databases, or close resources; execution must still obey the state machine.

## 7. The Commit Point Is a Critical Boundary

For purely in-memory computation tasks, cancellation can stop at any safe checkpoint. For tasks with side effects like writing to a database, sending messages, or debiting funds, identify the point where the operation transitions from "cancellable without having taken effect" to "committing or already effective."

A common rule:

1. The task runs validation and prepares data.
2. The task checks deadline/cancellation.
3. The task executes CAS from `RUNNING` to `COMMITTING`.
4. Only the CAS winner may begin committing.
5. If commit completes, publish `SUCCEEDED`; if commit fails, publish `FAILED` and roll back per transaction semantics.

If the timeout handler wins CAS before step 3, the task must skip commit. If the worker wins step 3 before timeout, the timeout must not claim the operation was definitely cancelled. The caller may stop waiting due to the deadline, but the operation state must continue being tracked until commit succeeds or fails.

With databases, transactions and commits are the right boundary to define side effects. With message brokers, examine when the broker acknowledges publish/ack. With HTTP calls to other services, the caller cannot always tell whether a remote side effect happened when a connection times out; idempotency keys or status-lookup APIs are needed.

## 8. CAS Example for the Race Between Timeout and Commit

The following example illustrates deciding who is permitted to start committing:

```java
enum Phase {
    QUEUED,
    RUNNING,
    COMMITTING,
    SUCCEEDED,
    FAILED,
    CANCEL_REQUESTED,
    CANCELLED,
    CANCELLED_BEFORE_START,
    TIMED_OUT,
    TIMED_OUT_BEFORE_START,
    TIMED_OUT_STOPPED
}

final class Operation {
    private final AtomicReference<Phase> phase =
            new AtomicReference<>(Phase.QUEUED);

    boolean start() {
        return phase.compareAndSet(Phase.QUEUED, Phase.RUNNING);
    }

    boolean requestTimeout() {
        for (;;) {
            Phase current = phase.get();
            Phase next;
            if (current == Phase.QUEUED) {
                next = Phase.TIMED_OUT_BEFORE_START;
            } else if (current == Phase.RUNNING) {
                next = Phase.TIMED_OUT;
            } else {
                return false;
            }
            if (phase.compareAndSet(current, next)) {
                return true;
            }
        }
    }

    boolean requestCancel() {
        for (;;) {
            Phase current = phase.get();
            Phase next;
            if (current == Phase.QUEUED) {
                next = Phase.CANCELLED_BEFORE_START;
            } else if (current == Phase.RUNNING) {
                next = Phase.CANCEL_REQUESTED;
            } else {
                return false;
            }
            if (phase.compareAndSet(current, next)) {
                return true;
            }
        }
    }

    boolean beginCommit() {
        return phase.compareAndSet(Phase.RUNNING, Phase.COMMITTING);
    }

    Phase phase() {
        return phase.get();
    }
}
```

This is an illustrative core, not a complete implementation. Production code must also handle timeout/cancel while `QUEUED`, `COMMITTING` outcomes, worker failures, cancellation tokens, cleanup completion, and caller signals. Add valid transitions for each terminal state instead of overwriting states arbitrarily.

The worker can follow these rules (state transition and cleanup helpers omitted to focus on ordering):

```java
void runOperation() throws Exception {
    if (!operation.start()) {
        return; // Timeout/cancel already won before the task started.
    }

    try {
        PreparedChange change = prepare();
        if (Thread.currentThread().isInterrupted()) {
            operation.requestCancel();
            return;
        }

        if (!operation.beginCommit()) {
            return; // Timeout/cancel already won before the commit point.
        }

        commit(change);
        operation.markSucceeded();
    } catch (Exception | Error failure) {
        operation.markFailedIfStillRunningOrCommitting(failure);
        throw failure;
    } finally {
        releaseOwnedResources();
        operation.markStoppedAfterCleanup();
        signalExecutionStopped();
    }
}
```

`markSucceeded`, `markFailedIfStillRunningOrCommitting`, `markStoppedAfterCleanup`, `releaseOwnedResources`, and `signalExecutionStopped` represent application state-transition and notification logic. They must use atomic transitions and never overwrite an already-won timeout/cancel state; execution-stopped is a separate signal emitted after cleanup. Do not copy this snippet verbatim without clearly defining transitions when commit fails, cleanup throws, or timeout arrives during commit. Specifically, never turn `TIMED_OUT` into `SUCCEEDED` just because a late callback arrives; record the actual side-effect outcome in a separate field if reconciliation is required.

## 9. Using CompletableFuture: Only One Result Is Published

`CompletableFuture` supports `complete`, `completeExceptionally`, `cancel`, `orTimeout`, and `completeOnTimeout`. Completion operations race against each other; only the first result wins. The boolean return value of `complete()`/`completeExceptionally()` tells you whether the call won the race to publish the result.

```java
CompletableFuture<Result> result = new CompletableFuture<>();

boolean completed = result.complete(value);
if (!completed) {
    // Another completion/cancel/timeout already won earlier.
}
```

With `orTimeout()`, `CompletableFuture` can complete exceptionally with `TimeoutException`. With `completeOnTimeout()`, it can complete with a fallback value. Both govern the result of the `CompletableFuture`; neither guarantees the underlying supplier or I/O stopped.

With `CompletableFuture.cancel(true)`, the `mayInterruptIfRunning` parameter is not used to interrupt the thread executing the supplier. If the underlying operation must be cancelled, keep its handle—for example, a `Future` from the executor, the `HttpRequest`/`CompletableFuture` returned by an HTTP client, a JDBC statement, or a task-owned channel.

### 9.1. Do Not Let Fallback Run Concurrently with the Original Task

A common mistake on timeout is returning a fallback immediately without sending cancellation to the original task. The original task may still write data after the caller received the fallback. If the fallback also performs side effects, both paths can overwrite each other or process duplicates.

Fallbacks are safe only when:

- The original task has stopped or has a fencing mechanism preventing it from committing.
- The fallback only serves potentially stale read data and creates no conflicting side effects.
- Or both paths are protected by idempotency/version checks so only one outcome is accepted.

## 10. Timeout Timers and Task Completion

A `ScheduledExecutorService` can emit a signal when the deadline expires:

```java
ScheduledFuture<?> timeoutTask = scheduler.schedule(
        () -> operation.requestTimeout(),
        deadline.remainingNanos(),
        TimeUnit.NANOSECONDS);

try {
    return taskFuture.get(deadline.remainingNanos(), TimeUnit.NANOSECONDS);
} finally {
    timeoutTask.cancel(false);
}
```

This is illustrative pseudocode. The timer must check the transition result before sending signals to the task:

```java
if (operation.requestTimeout()) {
    cancellationToken.cancel();
    taskFuture.cancel(true); // Future may report cancelled before cleanup completes.
} else if (operation.phase() == Phase.COMMITTING) {
    recordCallerDeadlineExceeded(); // Commit already won; continue tracking the operation.
}
```

If timeout wins while the task is running or queued, the coordinator requests the task to stop and the `Future` may transition to cancelled. If `COMMITTING` already won, do not send interrupts as if side effects definitely had not happened; the caller may stop waiting, yet the operation must still be tracked to its commit outcome. Calling `timeoutTask.cancel(false)` upon completion cuts down unnecessary timers, though if the timer already started running it can still race with completion. CAS/state machines must decide the winner.

Do not make each timeout callback block waiting for the task to stop. The timer thread should issue the cancellation signal quickly and return; cleanup runs in the task or a separate coordinator. If timeout callbacks wait on I/O or `Future.get()`, a batch of slow tasks can congest the timeout scheduler itself.

Timer queues also hold references to operations. Cancel timers after completion and configure policies to remove cancelled tasks from the queue if the scheduler supports it, avoiding retaining request contexts longer than needed.

## 11. Propagating Cancellation to Child Operations

A request may span multiple branches: calling a profile service, querying a database, downloading a file, and computing. Cancelling the top-level `Future` does not automatically stop all branches if child handles are unmanaged.

A coordinator should:

1. Retain handles to each child operation.
2. Share a deadline or pass remaining time.
3. Request cancelling each child when the caller cancels or the deadline expires.
4. Close child-private resources per ownership.
5. Wait for children to stop/clean up within a grace period if confirmation is needed.
6. Record which children completed, were cancelled, timed out, or have uncertain side effects.

If a mandatory branch fails, sibling tasks can be cancelled to save resources. However, if a sibling already committed side effects, cancellation does not roll them back automatically. Pipelines require distributed transactions, sagas/compensation, or idempotency depending on business requirements.

## 12. Ownership and Cleanup in Race Windows

| When cancellation occurs | Who typically owns the resource? | Action required |
|---|---|---|
| Before submit | Caller | Caller closes/returns prepared resources |
| Task in queue, not started | Caller or coordinator | Remove task if needed; clean up resources not yet transferred |
| Task started | Task | Task stops safely and cleans up in `finally` |
| Task waiting on I/O | Task/I/O adapter | Send cancel, close handle if allowed, wait for operation to release resource |
| Task committing | Transaction/operation | Track commit result; do not assume cancel undoes it |
| Task completed | Owner per lifecycle | Do not clean up twice; return resource once |
| Task using shared resource | Service/pool is owner; task is borrower | Task returns borrowed unit, never closes shared pool |

A helpful rule is transferring ownership explicitly and atomically. If submit is rejected, the caller still cleans up. Once the task receives ownership, the task is responsible for returning the resource even when cancellation arrives. Never have both parties assume the other will close the resource.

## 13. Idempotency and Handling Uncertain Outcomes

A client timeout does not prove the server did not execute the side effect. For example, a client sends a payment request; the server commits the transaction, but the response is lost on the network. A client timeout and retry can create a second transaction without idempotency.

Common techniques:

- **Idempotency key:** the same operation ID is applied at most once server-side.
- **Optimistic version check:** update only if the version still matches the expected value.
- **Transaction:** group changes within a clear commit/rollback boundary.
- **Outbox/inbox:** coordinate data updates and retryable message publishing.
- **Operation status endpoint:** caller queries final state after a timeout.
- **Compensation:** run a compensating action if the side effect already occurred and business rules allow.

Never retry side effects merely because the caller timed out. First verify whether the operation committed or use an idempotency key to retry safely.

## 14. Shutdown Racing with Completion and Timeout

Shutdown is another source of cancellation. When a service stops:

1. Stop accepting new requests/messages.
2. Stop producers and timers from creating more tasks.
3. Grant running tasks a grace period to finish.
4. For overdue tasks, send cancellation/interrupts per contract.
5. Handle tasks still in queues and resources whose ownership was not transferred.
6. Wait for task cleanup within a time bound.
7. Close database pools, HTTP clients, schedulers, and shared resources after borrowers stop or per forced-shutdown policy.

If shutdown and timeout arrive together, the state machine must still yield a deterministic result. You can store the first reason (`CLIENT_CANCEL`, `DEADLINE`, `SHUTDOWN`) and never overwrite it later, or record multiple signals while transitioning to stopping only once. This behavior must be well-defined so metrics and logs do not contradict each other.

## 15. Observability and Metrics for Race Conditions

Counting only timeouts or cancelled `Future`s is insufficient to know whether the system stops tasks and frees resources.

| Metric | Meaning |
|---|---|
| `operation_started_total` | Count of operations that actually started |
| `operation_succeeded_total` | Count of operations completing successfully |
| `operation_failed_total` | Count of failed operations |
| `timeout_fired_total` | Count of timers firing timeout |
| `cancel_requested_total` | Count of cancellation requests sent |
| `cancel_accepted_total` | Count of Futures/state machines accepting cancellation |
| `cancel_raced_with_completion_total` | Count of cancels arriving while completion already won or was committing |
| `task_stopped_total` | Count of tasks confirmed to have stopped executing |
| `cleanup_completed_total` | Count of tasks finishing cleanup |
| `cancel_to_stop_duration` | Time from cancel request to task stopping |
| `active_after_timeout` | Tasks still running after caller timed out |
| `resource_held_after_cancel` | Resources still held after cancellation was accepted |
| `late_completion_total` | Results arriving after deadline/caller timeout |

Correlate metrics with queue depth, active workers, connection pools, sockets, direct memory, heap, and request latency. A high `active_after_timeout` rate can indicate I/O unresponsive to cancel or tasks ignoring interrupts.

Log/trace by operation ID to stitch together submit, start, timeout, cancel, commit, stop, and cleanup events. Avoid using operation IDs as high-cardinality metric labels.

## 16. Deterministic Testing for Races

Do not test races by calling `Thread.sleep()` and hoping two events overlap. Use `CountDownLatch`, `CyclicBarrier`, or test hooks to precisely control pause points.

Critical scenarios:

1. **Completion before timeout:** hold the timer from running, complete the task, then trigger the timer; the success result must be preserved.
2. **Timeout before completion:** trigger timeout while the task is running; the task receives cancellation, cleans up, and must not commit if timeout won before the commit point.
3. **Cancel before start:** keep workers busy, cancel a queued task, and verify the callable does not run; caller resources are returned.
4. **Cancel during prepare:** task stops before commit and produces no side effect.
5. **Cancel during commit:** verify the policy that commit wins or transaction rolls back cleanly; the caller does not falsely report the side effect definitely did not happen.
6. **Concurrent completion and cancel:** repeat many times and verify only one terminal outcome is published.
7. **Timeout callback runs late:** timer fires after the operation succeeded; the callback must not overwrite the result.
8. **CompletableFuture timeout:** `orTimeout`/`cancel` is not treated as proof the supplier stopped.
9. **Child operations:** cancel the parent request and verify each child receives cancellation/timeout.
10. **Shutdown race:** shutdown races with submit, completion, and timers; queues/tasks/resources all have clear owners.
11. **Exactly-once cleanup:** verify connections, permits, buffers, and file descriptors are returned/closed once.
12. **Retry after timeout:** simulate a lost response after commit and verify idempotency prevents duplicate side effects.

Tests need an overall timeout to avoid hanging CI. Beyond asserting `Future` state, verify the `taskStopped` signal, cleanup latches, and borrowed resource counts before and after tests.

## 17. Common Mistakes

- **Treating `TimeoutException` as task stopped:** it only states the caller did not receive a result within the wait time. Send cancellation and verify cleanup.
- **Treating `cancel(true)` as killing the thread:** interrupts are cooperative signals. Tasks must react and close resources.
- **Letting timeout overwrite completion:** CAS or an arbitration primitive is needed so only one outcome wins.
- **Letting fallback run alongside the original task:** can produce two side effects. Fence commits with state/version or use idempotency.
- **Not defining a commit point:** cancellation may arrive after side effects happened. Define business boundaries.
- **Summing separate timeouts per dependency:** total time exceeds the deadline. Pass an overall deadline and compute remaining budget.
- **Cleanup only inside the task body:** tasks cancelled before running never enter `finally`. Caller/coordinator cleans up resources whose ownership never transferred.
- **Closing a shared resource when one child is cancelled:** affects other children. Distinguish owner and borrower.
- **Believing `CompletableFuture.cancel(true)` interrupts the supplier:** `CompletableFuture` does not use that flag to stop computations. Retain the underlying operation handle.
- **Retrying immediately after timeout:** the old operation may have committed. Use idempotency or status lookup.
- **Timeout callbacks blocking on tasks:** congests the timeout scheduler. Signal quickly; clean up in workers/coordinators.
- **Measuring only Future cancelled:** misses still-running tasks and still-held resources. Measure task stopped and cleanup completed separately.

## 18. Design Checklist

- Is there an overall deadline based on a monotonic clock?
- Do sub-timeouts use the remaining time?
- Do completion, timeout, and cancellation have an atomic arbitration rule?
- Does the state machine separate business outcome from execution/cleanup state?
- Does the task check cancellation before the commit point?
- Is the commit point clearly defined along with behavior if timeout arrives during commit?
- Are caller-prepared resources cleaned up for unstarted tasks?
- Do I/O, JDBC, native calls, and child tasks have dedicated cancel/timeout mechanisms?
- Do fallbacks prevent duplicate side effects with the original task?
- Do retries have idempotency keys or status-check mechanisms?
- Are timers cancelled after completion and are callbacks non-blocking?
- Does shutdown stop producers before closing shared resources?
- Do metrics distinguish timeout, cancel accepted, task stopped, and cleanup completed?
- Do tests cover concurrent completion/timeout/cancel and verify resource release?

## 19. Conclusion

Completion, timeout, and cancellation can race against one another; they cannot be resolved merely by calling `Future.cancel(true)` after `Future.get(timeout)`. You need an overall deadline, a state machine or CAS to determine the winner, a commit point to protect side effects, and a mechanism confirming the task stopped and cleaned up.

A cancelled `Future` does not mean the worker stopped; a timeout does not prove the operation failed to commit; cancellation during commit does not automatically roll back data. Propagate cancellation down to I/O and child tasks, manage ownership before and after submit, use idempotency for retries, and measure timeout, cancel, stop, commit, and cleanup milestones separately. When these boundaries are explicit, the system can honor deadlines consistently while safely reclaiming threads, connections, sockets, buffers, and memory.
