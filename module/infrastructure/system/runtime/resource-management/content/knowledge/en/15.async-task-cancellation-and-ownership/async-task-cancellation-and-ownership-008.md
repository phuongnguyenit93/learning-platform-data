# Cancelling Child Tasks and Waiting for Reclamation When the Parent Task Ends

## 1. Why Do Child Tasks Need Explicit Ownership?

An asynchronous task often spawns additional work: a request handler calling multiple services, a batch job splitting into partitions, a consumer spawning message-processing tasks, or a workflow launching parallel steps. When the parent task ends, child tasks need clear states and lifecycles.

If the parent times out or is cancelled while child tasks keep running, the system may continue consuming CPU, connections, sockets, buffers, and heap for a request whose recipient is gone. Child tasks might also write data after the parent workflow has already reported failure, or hold resources preventing shutdown from completing.

In **RUNTIME_RESOURCE_MANAGEMENT**, cancellation is part of resource lifecycle management. You must define who creates tasks, who holds handles, who requests cancellation, who waits for tasks to finish, and who is responsible for closing the resources tasks use.

A useful principle: **a task that creates child work must have a mechanism to manage the lifecycle of that work group**. If ownership is transferred to another component, the handoff must be explicit and acknowledged.

## 2. Parent-Child Ownership Model

A parent task can own a group of child tasks. This relationship should be modeled as a tree or scope:

~~~mermaid
flowchart TD
    P[Parent task] --> G[Child task group]
    G --> A[Child A]
    G --> B[Child B]
    G --> C[Child C]
    A --> A1[Grandchild A1]
    A --> A2[Grandchild A2]
    P --> R[Parent-owned resources]
    A --> RA[Resources owned by A]
    B --> RB[Resources owned by B]
~~~

Each node has responsibilities:

- Hold handles or management authority over the child group it creates.
- Propagate deadlines and cancellation signals down to child tasks.
- Do not spawn new work after the scope has closed or been cancelled.
- Reclaim resources it allocated itself.
- Report completion or failure status upward to the owner.
- Wait for child tasks to finish before confirming the scope has closed.

Ownership does not necessarily mean the parent personally closes every child's resources. Each child remains responsible for closing resources it opens. The parent manages child lifecycles and waits for children to finish cleanup.

### 2.1. Three Distinct Moments

Distinguish:

1. **Cancellation requested:** the owner has asked the task to stop.
2. **Task execution ended:** the task's code has finished executing.
3. **Resource cleanup completed:** resources owned by the task have been released or cleanup has been recorded.

These three moments can be separated in time. Calling cancel successfully does not mean the task stopped immediately. The task may need time to receive the interrupt, exit I/O, run `finally`, and close resources.

## 3. When Does a Parent Need to Cancel Child Tasks?

Common scenarios:

| Scenario | Action on children | Reason |
|---|---|---|
| Parent request cancelled by client | Cancel children belonging to that request | Result no longer has a recipient |
| Parent overall deadline expires | Cancel still-running children | Stop spending resources on an expired result |
| One child fails, making workflow unable to proceed | Cancel no-longer-needed siblings | Avoid wasted work |
| Batch job stopped by operator | Cancel children and wait for cleanup | Avoid partial writes or held resources |
| Service shutdown | Stop admitting tasks, cancel or drain per policy | Allow process to terminate cleanly |
| Parent completes early per business condition | Cancel remaining children if no longer needed | Prevent orphan tasks |

Not every child must be cancelled when a parent finishes. Some work may have ownership transferred to a queue or background service. In that case, the parent must hand off data, state, and responsibility via an explicit protocol; never leave tasks running silently in the background just because handles were discarded.

## 4. Cancellation in Java Is a Cooperative Request

Java provides no safe mechanism to force-stop an arbitrary thread at an arbitrary instruction. Cancellation is usually a signal for a task to stop itself at a safe point.

For platform threads and virtual threads, the common mechanism is interruption:

- The owner calls **`Future.cancel(true)`** or **`Thread.interrupt()`**.
- The running thread receives interrupt status.
- Certain blocking operations may throw **`InterruptedException`**.
- The task exits its loop or current operation.
- **`finally`** and **`try-with-resources`** blocks execute for cleanup.
- The task finishes and the executor/scope can record termination.

Interrupt is not a kill command. If a task ignores interrupts, runs a CPU loop without checking status, or calls native/library code unresponsive to interrupts, it may keep running.

### 4.1. Checking Interruption in CPU-Bound Tasks

For long computation loops, check interrupts at points where stopping is safe:

~~~java
Result calculate(Input input) throws InterruptedException {
    Result result = new Result();

    for (int i = 0; i < input.size(); i++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task cancelled");
        }

        result.add(process(input.get(i)));
    }

    return result;
}
~~~

Check frequency depends on the cost of each step. Checking too often can add overhead; checking too rarely increases cancellation latency. Choose checkpoints suited to processing time and deadline requirements.

### 4.2. Handling InterruptedException Properly

If a method can propagate interruption to its caller, declare **`throws InterruptedException`** and let the exception propagate after resource cleanup runs.

If forced to catch the exception without being able to propagate it, restore the interrupt status:

~~~java
try {
    blockingOperation();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
} finally {
    releaseOwnedResources();
}
~~~

Do not catch `InterruptedException` and ignore it to keep working as usual. Also do not call **`Thread.interrupted()`** casually just to check because this method reads and clears the current interrupt status. Use **`isInterrupted()`** when only checking without clearing the flag.

## 5. Future.cancel(true) Does Not Mean Cleanup Is Done

**`Future.cancel(true)`** requests cancelling the computation. If the task is running, the implementation may interrupt the executing thread. If the task has not started, it may be prevented from running.

After a successful cancel:

- **`isCancelled()`** may return `true`.
- **`isDone()`** may return `true`.
- **`get()`** throws `CancellationException`.
- Yet the task's code may still be running through exit and cleanup.

Therefore, do not use a `Future` in the cancelled state as proof that sockets, files, connections, or native resources have been closed.

Specifically, **`Future.get()`** after a `Future` is cancelled is not an operation that waits for the task to finish cleanup; it reports the cancellation state. To know whether the executor has finished its tasks, await termination of the owning executor or use a task group/scope with a true join mechanism.

### 5.1. cancel(false) and cancel(true)

| Call | Meaning | Important note |
|---|---|---|
| **`cancel(false)`** | Cancels if task has not started; does not request interrupting a running task | A running task may continue |
| **`cancel(true)`** | Requests interrupting the executing thread if the task is running | Task must cooperate with interrupts |
| **`shutdown()`** | Stops accepting new tasks, lets accepted tasks continue | Does not automatically cancel running tasks |
| **`shutdownNow()`** | Best-effort interrupts running tasks and returns unstarted tasks | Does not guarantee running tasks have stopped |

Choose methods based on ownership and work semantics. Do not call `shutdown` on a shared executor if the current component does not own the entire pool.

## 6. Cancelling Children and Awaiting Cleanup with a Parent-Owned Executor

A simple way to manage children is to create a dedicated executor for a parent scope. When the scope closes, the owner cancels the `Future`s, calls `shutdownNow`, and waits for the executor to actually terminate within a bounded period.

The following example uses a virtual-thread-per-task executor, requiring JDK 21 or later. It fits when a parent creates a group of children with controlled fan-out. If the number of children can grow unboundedly, add admission control or use an executor with a queue/concurrency budget.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

final class OwnedChildTasks implements AutoCloseable {
    private final ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor();

    private final Object gate = new Object();
    private final List<Future<?>> children = new ArrayList<>();
    private boolean closing;

    <T> Future<T> submit(Callable<T> task) {
        synchronized (gate) {
            if (closing) {
                throw new IllegalStateException("Task group is closing");
            }

            Future<T> future = executor.submit(task);
            children.add(future);
            return future;
        }
    }

    @Override
    public void close() {
        synchronized (gate) {
            closing = true;

            for (Future<?> child : children) {
                child.cancel(true);
            }

            executor.shutdownNow();
        }

        long deadline =
            System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
        boolean interrupted = false;

        try {
            while (!executor.isTerminated()) {
                long remaining = deadline - System.nanoTime();
                if (remaining <= 0) {
                    break;
                }

                try {
                    executor.awaitTermination(
                        remaining, TimeUnit.NANOSECONDS);
                } catch (InterruptedException interruption) {
                    interrupted = true;
                }
            }
        } finally {
            if (interrupted) {
                Thread.currentThread().interrupt();
            }
        }

        if (!executor.isTerminated()) {
            throw new IllegalStateException(
                "Child tasks did not terminate within the cleanup deadline");
        }
    }
}
~~~

Key aspects of this example:

- The parent owns the executor and all `Future`s submitted to the group.
- The **`gate`** lock prevents a new child from being submitted once the group begins closing.
- **`cancel(true)`** asks children to stop cooperatively.
- **`shutdownNow()`** stops accepting new tasks, requests interrupting running workers, and removes waiting tasks from the queue.
- **`awaitTermination()`** waits for the executor to actually terminate; this is the step confirming task execution has stopped.
- Waiting has a deadline so the parent is not held indefinitely by an uncooperative child.
- If the deadline expires before the executor terminates, the owner records incomplete cleanup instead of reporting success.
- If the parent thread is interrupted during cleanup, the code completes the best-effort wait and then restores the interrupt status.

A task cancelled before starting will not execute its body and therefore will not run its `finally` block. Consequently, do not allocate resources before submitting and rely on the child's `finally` to free them. Resources created before submit belong to the parent's ownership, and the parent must close them if the task never runs.

### 6.1. Parent Using the Task Group

~~~java
Dashboard loadDashboard(String userId)
        throws InterruptedException, java.util.concurrent.ExecutionException {

    try (OwnedChildTasks children = new OwnedChildTasks()) {
        Future<Profile> profile =
            children.submit(() -> loadProfile(userId));

        Future<List<Order>> orders =
            children.submit(() -> loadOrders(userId));

        return new Dashboard(profile.get(), orders.get());
    }
}
~~~

When both children complete, closing the group terminates the executor. If one child fails, the parent is interrupted, or the method exits early, the close block requests cancelling remaining children and waits for the executor to terminate.

This example illustrates scope-based ownership. In real applications, clearly define behavior on close timeout: record metrics, log still-alive children, report shutdown errors, and handle remaining held resources per service policy.

## 7. Shared Executors: Cancel Only Children Belonging to the Parent

Not every parent owns a dedicated executor. Many services share a pool for requests, schedulers, or background work.

If the executor is a shared resource:

- The parent must not call **`shutdown()`** or **`shutdownNow()`** on the whole pool.
- The parent only cancels the children it submitted and currently owns.
- Each child needs a handle, a cancellation signal, and a cleanup confirmation mechanism.
- The executor's owner is responsible for shutting down the pool when the component containing the pool stops.

There is a race to handle: a child may already be sitting in the queue without having started when the parent cancels. If you only use a `CountDownLatch` in the task's `finally`, the latch will never count down when the task never runs. Conversely, if the owner decrements the latch itself without distinguishing queued/running states, it might report cleanup finished right as the task just started.

A task group using a shared executor needs a proven state machine or abstraction to distinguish at minimum:

| State | Who confirms completion? |
|---|---|
| QUEUED, not started | Owner confirms task was removed from execution plan |
| RUNNING | Task confirms in `finally` after cleanup |
| FINISHED | Completion acknowledgement exists |
| CANCELLED_BEFORE_START | Owner confirms task will not run |

Transitions from `QUEUED` to `RUNNING` and from `QUEUED` to `CANCELLED_BEFORE_START` must be atomic so both sides never claim cleanup ownership simultaneously. Do not hand-roll naive counters without handling races among submit, start, cancel, and dequeue.

## 8. Structured Concurrency and Lexical-Scope Lifecycles

Structured concurrency organizes child tasks into a scope with clear start and end points. The parent creates children inside the scope, joins results, cancels children no longer needed, and only leaves the scope after children finish.

This model fits parent-child relationships better than spawning detached tasks and dropping handles. `StructuredTaskScope` APIs in Java have gone through multiple preview iterations and changed across JDKs; consult the exact vendor/version documentation before using because method names, policies, and scope opening syntax can differ across previews.

Properties a structured task scope should provide:

- Children are registered with the scope before starting.
- The parent can wait for all children or apply a policy when one child succeeds/fails.
- When the scope shuts down, unfinished children receive cancellation requests.
- Closing the scope waits for children to finish per the API contract.
- Children cannot keep spawning new work after the scope has closed.

If structured concurrency APIs fit the JDK and framework in use, prefer them for workflows with clear parent-child relationships. When using executors manually, build task groups with equivalent ownership, cancellation, and join semantics.

## 9. CompletableFuture Does Not Automatically Form a Cancellation Tree

**`CompletableFuture`** is convenient for composing async steps, yet cancellation does not automatically propagate across the entire dependency graph.

Points to remember:

- **`cancel()`** completes the `CompletableFuture` in the cancelled state.
- Dependent stages may complete exceptionally depending on relationships and timing.
- Cancelling a `CompletableFuture` does not guarantee the background computation was interrupted.
- If the computation runs via `ExecutorService` and needs interruption, keep the corresponding executor `Future`/handle.
- If a stage creates a resource, that stage must still clean it up itself in `finally`/`try-with-resources`.

Example:

~~~java
CompletableFuture<Result> result =
    CompletableFuture.supplyAsync(this::blockingOperation, executor);
~~~

Holding only a `CompletableFuture` and calling cancel may represent cancellation in the graph, but you should not assume the thread executing **`blockingOperation`** has stopped. If actual stopping is needed, design the API to retain task handles, pass a cancellation token, or use a structured scope with an explicit lifecycle.

### 9.1. Propagating Cancellation Through Stages

Each stage needs to know when results are no longer needed. You can use a shared cancellation token or a task group managing all handles. When the parent is cancelled:

1. Mark the token cancelled.
2. Cancel task handles belonging to the group.
3. Do not schedule new stages.
4. Wait for running stages to exit and clean up.
5. Record stages that fail to cooperate before the deadline.

Do not spawn a new `CompletableFuture` inside a callback and drop its reference. If a callback creates child tasks, child handles must be added to the ownership group or transferred to another owner.

## 10. Cancellation Tokens for Libraries Without Full Interrupt Support

Some libraries or native operations do not respond to interrupts as expected. A cancellation token lets tasks check state at application-controlled checkpoints.

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    void cancel() {
        cancelled.set(true);
    }

    boolean isCancelled() {
        return cancelled.get();
    }

    void throwIfCancelled() throws InterruptedException {
        if (cancelled.get() || Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Cancellation requested");
        }
    }
}
~~~

Tokens should belong to a task group or request scope. The parent sets the token before cancelling children. Children check the token before starting new steps and after returning from potentially long calls.

A token does not automatically interrupt a blocked native call. For I/O, connect timeouts, read timeouts, query timeouts, deadlines, or channel/socket close APIs are still required to release operations if the contract supports them.

## 11. Resource Cleanup in Child Tasks

Every child must close resources it opens, even when interrupted or throwing an exception.

~~~java
Result processFile(Path path) throws IOException {
    try (var input = Files.newInputStream(path)) {
        return parse(input);
    }
}
~~~

With multiple resources, use `try-with-resources` to ensure closing in reverse order upon leaving scope. If cleanup must not throw errors, record cleanup errors instead of silently ignoring them.

Resources typically requiring cleanup:

- File descriptors, `InputStream`, `OutputStream`, and channels.
- Sockets, HTTP response bodies, and connection leases.
- Database connections, statements, and result sets.
- Direct buffers or native memory with explicit release APIs.
- Temporary files, lock leases, and permits.
- Callbacks, listeners, or event-loop registrations.

Do not hold resources before a child starts if the child can be cancelled in the queue. Opening resources inside the task ties ownership to execution lifetime. If resources are allocated before submit, the parent must retain ownership and have a cleanup branch for when the task never runs.

### 11.1. Do Not Release Resources While Children Still Use Them

The parent should not close a child's connection, buffer, or file handle simply because cancellation was sent, unless the API explicitly defines that operation as a safe cancellation mechanism.

If the parent closes a resource while the child is still using it, data corruption, races, or inconsistent state can occur. The proper order is usually:

1. Request the child to stop.
2. The child exits the operation using the resource.
3. The child cleans up in `finally`.
4. The child confirms completion.
5. The parent proceeds to close parent-owned resources or close the scope.

Some APIs have close mechanisms to abort blocked I/O; use them only when the contract specifies it is safe and owners coordinate properly.

## 12. Deadlines and Cleanup Wait Times

Cancellation must have a time bound. If a parent waits for children indefinitely, one uncooperative task can hang a request or service shutdown.

Distinguish the budgets:

| Budget | Purpose |
|---|---|
| Request deadline | Bounds total business processing time |
| Child operation timeout | Bounds a single I/O or computation call |
| Cancellation grace period | Time for children to observe cancellation and clean up |
| Service shutdown deadline | Total time the service is permitted to terminate |

Do not give each child a fresh full timeout if they share an overall deadline. Compute remaining time from a monotonic deadline using **`System.nanoTime()`** and pass it down to steps.

When the grace period expires:

- Record unfinished children and associated resource owners.
- Do not declare cleanup complete.
- Protect the system from accepting more work into the failed scope.
- Use timeouts on databases, HTTP clients, sockets, and native operations to reduce the chance of stuck children.
- Per service policy, fail shutdown or transition to a state requiring intervention.

Do not use **`Thread.stop()`** to force termination. It can stop a thread mid-critical-section and leave shared state or resources corrupted.

## 13. Cancellation Must Be Idempotent and Handle Races

Cancellation can arrive from multiple sources: client disconnect, timeout, sibling failure, operator shutdown, or parent cancellation. Multiple sources may request cancellation at the same time.

Cancellation design should:

- Be idempotent: repeated calls do not release resources twice.
- Have a single clear terminal state.
- Spawn no new children once the scope transitions to closing/cancelled.
- Record the first cancellation reason or set of reasons per policy.
- Not allow one child's cleanup to lose the original error information of another child.
- Distinguish cancellation from task failure and timeout.

A conceptual state machine:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> CANCELLING: Parent cancel / deadline / sibling failure
    ACTIVE --> CLOSING: Parent finishes
    CLOSING --> CANCELLING: Child still running and no longer needed
    CANCELLING --> WAITING_CLEANUP: Send cancellation to children
    WAITING_CLEANUP --> TERMINATED: All children finished cleanup
    WAITING_CLEANUP --> CLEANUP_TIMEOUT: Grace period expired
    CLEANUP_TIMEOUT --> TERMINATED: Late child terminated and recorded
    TERMINATED --> [*]
~~~

A state machine helps prevent two bugs: admitting more children after closing the scope and reporting terminated before cleanup actually finishes.

## 14. Child Failures and Sibling Cancellation

A workflow may have multiple independent children. If one child fails, the parent's policy must determine whether remaining children continue.

Common policies:

- **Fail-fast:** one child error causes the parent to request cancelling siblings.
- **Collect-all:** wait for all children and gather all results/errors.
- **Best-effort:** some children may fail while the workflow succeeds with partial results.
- **Quorum/threshold:** only enough children need to succeed; cancel the rest once the condition is met.
- **Deadline-based:** all children must finish before the deadline; the rest are cancelled.

Choose policies according to business semantics. For example, a dashboard page can tolerate missing one widget; transferring funds between two accounts cannot arbitrarily treat half an operation succeeding as a complete result.

When multiple children fail, preserve the root error and attach cleanup errors as suppressed/secondary diagnostics. Never let an exception from `close` mask the cause that triggered workflow cancellation.

## 15. Testing Cancellation and Cleanup

Cancellation tests must verify that tasks actually exit and resources close, not merely that a `Future` reports cancelled.

A test can use `CountDownLatch` or barriers to control start and cleanup points:

~~~java
CountDownLatch started = new CountDownLatch(1);
CountDownLatch cleaned = new CountDownLatch(1);

Future<?> child = executor.submit(() -> {
    started.countDown();
    try {
        blockingOrWaitForCancellation();
    } finally {
        closeOwnedResource();
        cleaned.countDown();
    }
});

started.await();
child.cancel(true);

if (!cleaned.await(2, TimeUnit.SECONDS)) {
    throw new AssertionError("Child cleanup did not complete");
}
~~~

This is a test outline; blocking functions and resources must be replaced by controllable fixtures. If a task can be cancelled before starting, test the queued cancellation branch separately because the task's `finally` will not run.

Scenarios to test:

- Parent interrupted while waiting on `Future`.
- Child running and receiving interrupt.
- Child not yet started when cancelled.
- Child ignoring interrupts and exceeding the grace period.
- One child failing and causing siblings to be cancelled.
- Two cancellation sources arriving concurrently.
- Child cleanup throwing an exception.
- Child attempting to submit a grandchild after the scope is closing.
- I/O timeout occurring simultaneously with cancellation.
- Service shutdown while parent is waiting on children.

Avoid fixed sleeps to synchronize tests because outcomes depend on machine timing. Use latches, barriers, fake clocks, or controlled test hooks.

## 16. Observing Cancellation and Ownership in Production

Metrics are needed to know whether tasks received cancellation, terminated, and cleaned up.

| Metric | Meaning |
|---|---|
| `child_tasks_started_total` | Total child tasks started |
| `child_tasks_completed_total` | Total child tasks completed normally |
| `child_cancel_requested_total` | Number of cancellation requests |
| `child_cancel_acknowledged_total` | Number of children confirmed stopped |
| `child_cleanup_duration` | Cleanup duration after cancellation |
| `child_cleanup_timeout_total` | Number of children failing to terminate within grace period |
| `orphan_task_count` | Tasks without a valid owner/scope |
| `parent_scope_duration` | Lifetime duration of parent scope |
| `child_task_age` | Age of unfinished children |
| `resources_released_total` | Resources released by type |

Use bounded labels such as service, component, operation, and cancellation reason. Do not use task ID or request ID as unbounded-cardinality metric labels; use sampled traces/logs to trace individual tasks.

Logs should record parent scope ID, child operation, cancellation reason, request timestamp, child acknowledgement timestamp, and cleanup completion timestamp. Scope IDs may appear in logs/traces, but avoid logging personal data.

### 16.1. Detecting Orphan Tasks

A task can become an orphan when:

- The parent finished yet the child keeps running without a new owner.
- `Future`/handles were discarded before they could be cancelled.
- A callback spawns a new task after the scope has closed.
- A task retries infinitely after the original request timed out.
- A component shuts down yet the task still holds resources or a classloader.

Monitor task age, parent scope state, and completion rate. Some long-running children can be legitimate; compare against deadlines and operation types rather than relying only on a blanket age threshold.

## 17. Common Mistakes

- **Calling cancel and assuming the task stopped:** cancellation is only a request; the task may still be cleaning up.
- **Using `Future.isDone()` as proof resources closed:** `Future` state is not cleanup confirmation.
- **Calling `Future.get()` after cancel to wait for `finally`:** `get` usually throws `CancellationException` immediately.
- **Assuming interrupts always stop I/O:** libraries/native operations may not react as expected.
- **Swallowing `InterruptedException`:** the task keeps running even though the owner asked it to stop.
- **Cancelling a shared executor from one request:** impacts tasks of other components.
- **Dropping child handles:** the parent cannot cancel or observe children.
- **Spawning children after the parent closes its scope:** creates new orphan tasks.
- **Waiting indefinitely on shutdown:** one uncooperative child can keep the process alive forever.
- **Allocating resources before submit and cleaning up only in child `finally`:** unstarted tasks will not enter `finally`.
- **Closing child resources immediately when sending cancellation:** the child may still be using the resource.
- **Testing cancellation only on running tasks:** misses races when tasks are still in the queue.
- **Assuming `CompletableFuture.cancel()` always interrupts computations:** stage cancellation does not guarantee stopping background threads.
- **Using `Thread.stop()`:** can break invariants and shared state.

## 18. Parent-Child Cancellation Design Checklist

- [ ] Every child has a clear owner and handle.
- [ ] Parent propagates deadlines and cancellation signals to children.
- [ ] No new children are created after the scope transitions to closing/cancelled.
- [ ] Tasks check interruption at safe checkpoints.
- [ ] `InterruptedException` is propagated or interrupt status is restored.
- [ ] `Future` cancellation is distinguished from task termination and resource cleanup.
- [ ] Parent shuts down only executors it owns.
- [ ] Shared executors only have children belonging to the current parent cancelled.
- [ ] Children open resources inside the task and clean up in `finally`/`try-with-resources`.
- [ ] Unstarted tasks have a dedicated cancellation handling path.
- [ ] Parent waits for cleanup via join/termination acknowledgement with a deadline.
- [ ] Grace timeouts are recorded; cleanup is not reported complete while children still run.
- [ ] Cancellation is idempotent and handles multiple concurrent request sources.
- [ ] Tests cover running, queued, failed, interrupted, and non-cooperative children.
- [ ] Metrics exist for cancel requested, acknowledged, cleanup duration, and orphan tasks.

## 19. Practical Principles

- A task creating children must manage the child group's lifecycle or transfer ownership explicitly.
- Cancellation is a cooperative request; interrupt is not a kill command.
- **`Future.cancel(true)`** does not prove a task has finished running `finally`.
- To await cleanup, use executor termination, structured task scopes, or completion acknowledgements tied to actual execution state.
- Never shut down a shared executor from a parent request.
- Children close resources they open; the parent waits for children to finish before closing the scope.
- Unstarted tasks do not run `finally`, so the parent must handle resources allocated prior to submit.
- **`CompletableFuture`** does not automatically form a cancellation tree and does not guarantee interrupting background computations.
- Use deadlines, timeouts, and grace periods to avoid waiting indefinitely.
- Monitor task age, cancellation acknowledgements, cleanup duration, and orphan tasks.

An asynchronous workflow ends safely only when children have completed or been confirmed stopped, child-owned resources have been cleaned up, and ownership is never left dangling. Scope-based cancellation prevents orphan tasks, reduces post-timeout resource consumption, and makes runtime application shutdown predictable.
