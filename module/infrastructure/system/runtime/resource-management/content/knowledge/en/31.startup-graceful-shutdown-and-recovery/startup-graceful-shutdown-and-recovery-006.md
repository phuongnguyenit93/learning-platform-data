# Executor Shutdown, awaitTermination, and Expiration Handling

## 1. Why Does Executor Shutdown Require a Procedure?

An executor manages worker threads and task queues. During application shutdown, if you only stop incoming requests without closing executors properly, workers may keep running—retaining threads, connections, files, sockets, buffers, or transactions. Conversely, stopping an executor too early can cut off in-flight tasks mid-way and leave business state inconsistent.

Graceful shutdown should follow this order:

1. Stop admitting new work and stop producers submitting tasks.
2. Tell the executor to stop accepting new tasks while letting already-accepted tasks finish.
3. Wait for a bounded duration.
4. When time expires, escalate with interruption and handle unstarted tasks.
5. Wait an additional finite grace period for workers to clean up.
6. Report unfinished tasks/resources and proceed with shutdown per service policy.

`ExecutorService.shutdown()`, `shutdownNow()`, and `awaitTermination()` are three operations with distinct semantics. Understanding each prevents confusing caller wait expiration with workers actually stopping.

## 2. Lifecycle of an ExecutorService

An `ExecutorService` typically transitions through these states:

```mermaid
stateDiagram-v2
    [*] --> Running
    Running --> Shutdown: shutdown()
    Running --> Stop: shutdownNow()
    Shutdown --> Terminated: all accepted tasks complete
    Shutdown --> Stop: shutdownNow() after grace timeout
    Stop --> Terminated: workers actually exit
```

- **Running:** accepts new tasks and executes tasks within capacity.
- **Shutdown:** rejects new tasks; already-accepted tasks continue executing.
- **Stop:** the executor attempts to stop running tasks and stops executing queued tasks.
- **Terminated:** all tasks have finished and all executor worker threads have stopped.

State-checking methods:

| Method | Meaning |
|---|---|
| `isShutdown()` | Whether the executor has received a shutdown request |
| `isTerminated()` | Whether the executor has completely finished |
| `awaitTermination(timeout, unit)` | Wait up to a maximum duration for the executor to terminate |

`isShutdown()` does not mean all tasks are done. Only `isTerminated()` indicates the executor has finished. To wait for workers to stop, call `awaitTermination()` after calling shutdown.

## 3. `shutdown()`: Stop Accepting New Tasks and Drain Accepted Tasks

`shutdown()` initiates an orderly shutdown:

- The executor rejects tasks submitted after the shutdown call.
- Tasks already accepted by the executor continue running.
- Workers terminate once accepted tasks finish.
- The method does not wait for all tasks to finish; the caller must invoke `awaitTermination()` if waiting is required.

Example:

```java
ExecutorService executor = Executors.newFixedThreadPool(8);

// Submit tasks while the service is active.
executor.submit(this::processBatch);

// When the component stops accepting new tasks:
executor.shutdown();

boolean terminated = executor.awaitTermination(30, TimeUnit.SECONDS);
if (!terminated) {
    // Apply policy when graceful period expires.
}
```

Do not call `shutdown()` before stopping producers if producers still need to submit child tasks. After shutdown, new submissions can raise `RejectedExecutionException`. In a multi-stage pipeline, stop ingress/producers first, then drain consumers/executors in dependency order.

## 4. `shutdownNow()`: Requesting a Forceful Stop

`shutdownNow()` performs a best-effort stop:

- Prevents new tasks from being accepted.
- Attempts to interrupt running workers.
- Stops pulling waiting tasks from the queue for execution.
- Returns a list of `Runnable`s that never started executing, if any.

Example:

```java
List<Runnable> neverStarted = executor.shutdownNow();
System.out.println("Tasks not started: " + neverStarted.size());
```

`shutdownNow()` does not forcibly kill Java threads. Typically it uses `Thread.interrupt()` to request cooperative stopping from workers. Tasks that ignore interrupts, block inside non-cancellable native calls, or wait on untimed I/O may continue running; the executor is not yet terminated in that case.

The returned list includes only unstarted tasks. Running tasks are not in that list. Callers must manage separate handles/`Future`s or cancellation tokens to track and coordinate stopping active tasks.

## 5. `awaitTermination()`: Waiting Without Initiating Shutdown

`awaitTermination(timeout, unit)` waits for the executor to terminate after shutdown has been initiated. Outcomes:

- `true`: the executor has terminated.
- `false`: the wait time elapsed before the executor terminated.
- `InterruptedException`: the waiting thread was interrupted; the interrupt status is cleared when the exception is thrown.

This method does not invoke `shutdown()` or `shutdownNow()` itself. Nor does it return individual task outcomes; to collect outcomes, retain `Future`s, use `CompletionService`, or use a dedicated result mechanism.

Example:

```java
executor.shutdown();
if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
    List<Runnable> pending = executor.shutdownNow();
    // Clean up unstarted tasks per ownership contract.
}
```

If `awaitTermination()` returns `false`, it only indicates the wait window expired. It does not prove tasks are deadlocked or that the executor cannot terminate; inspect thread dumps, task durations, queues, and resources held by workers.

## 6. Distinguishing Three Time Intervals

A shutdown policy typically needs three intervals:

| Interval | Goal |
|---|---|
| Intake stop/drain start | Stop accepting requests/messages and stop producers |
| Graceful wait | Allow running and queued tasks to complete normally |
| Forced-stop grace | After interruption, wait for workers to react and clean up resources |

For example, a service allocates 20 seconds to drain and another 5 seconds after `shutdownNow()`. Total executor shutdown budget is up to roughly 25 seconds, excluding time to stop producers and close dependencies.

Do not use an unboundedly long timeout. Container orchestrators enforce termination grace periods; application shutdown must finish before the runtime sends `SIGKILL`. Reserve time for flushing logs, metrics, and closing remaining resources.

## 7. Two-Phase Shutdown Pattern

A common pattern tries orderly shutdown first, followed by best-effort forced shutdown if the grace period expires:

```java
static boolean shutdownAndAwaitTermination(
        ExecutorService executor,
        Duration gracefulWait,
        Duration forcedWait) {

    long gracefulNanos = checkedNanos(gracefulWait);
    long forcedNanos = checkedNanos(forcedWait);

    executor.shutdown();
    try {
        if (executor.awaitTermination(gracefulNanos, TimeUnit.NANOSECONDS)) {
            return true;
        }

        List<Runnable> neverStarted = executor.shutdownNow();
        cleanupNeverStarted(neverStarted);

        if (executor.awaitTermination(forcedNanos, TimeUnit.NANOSECONDS)) {
            return true;
        }

        reportNonTerminated(executor);
        return false;
    } catch (InterruptedException interrupted) {
        List<Runnable> neverStarted = executor.shutdownNow();
        cleanupNeverStarted(neverStarted);
        Thread.currentThread().interrupt();
        boolean terminated = executor.isTerminated();
        if (!terminated) {
            reportNonTerminated(executor);
        }
        return terminated;
    }
}

static long checkedNanos(Duration duration) {
    if (duration == null || duration.isNegative()) {
        throw new IllegalArgumentException("duration must be non-negative");
    }
    try {
        return duration.toNanos();
    } catch (ArithmeticException tooLarge) {
        throw new IllegalArgumentException("duration is too large", tooLarge);
    }
}
```

The helpers `cleanupNeverStarted()` and `reportNonTerminated()` are application logic. The pattern above uses two separate grace periods; total wait time can approach the sum of both. In environments with an overall shutdown deadline, pass the remaining budget to each phase instead of re-granting full timeouts at every layer.

If the shutdown coordinator thread is interrupted during `awaitTermination()`, the code invokes `shutdownNow()` and restores the interrupt status before returning. Never swallow `InterruptedException` and keep waiting indefinitely.

## 8. Use a Monotonic Deadline for Overall Shutdown

Multiple components shutting down can accidentally stack timeouts. For example, the executor waits 30 seconds, the HTTP client waits another 30 seconds, and the database pool waits 30 seconds while the orchestrator only grants 45 seconds. Total shutdown exceeds the termination grace period.

Create a single monotonic deadline for the entire shutdown and pass remaining time down to each component:

```java
final class ShutdownDeadline {
    private final long endNanos;

    private ShutdownDeadline(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        long nanos;
        try {
            nanos = budget.toNanos();
        } catch (ArithmeticException tooLarge) {
            throw new IllegalArgumentException("budget is too large", tooLarge);
        }
        if (nanos <= 0 || nanos > Long.MAX_VALUE / 2) {
            throw new IllegalArgumentException("budget is too large");
        }
        endNanos = System.nanoTime() + nanos;
    }

    static ShutdownDeadline after(Duration budget) {
        return new ShutdownDeadline(budget);
    }

    long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }
}
```

`Duration.toNanos()` can throw `ArithmeticException` on very large durations; production code should validate/catch. Monotonic subtraction works for budgets smaller than half the `long` range as bounded in the example. Do not pass `endNanos` across the network or to another process, as `System.nanoTime()` is meaningful only in the current clock domain.

Example allocating remaining budget:

```java
long remaining = deadline.remainingNanos();
if (remaining > 0) {
    executor.awaitTermination(remaining, TimeUnit.NANOSECONDS);
}
```

After each phase, recompute remaining time. Never reuse the initial timeout value for the next component.

## 9. When `awaitTermination` Expires

When the graceful wait expires, clearly determine the next steps:

1. Record that the executor has not terminated and log remaining tasks/queue counts.
2. Call `shutdownNow()` to request worker interruption and collect unstarted tasks.
3. Clean up reservations/leases on unstarted tasks via their owners.
4. Give running workers a finite forced-stop grace period.
5. If still not terminated, capture thread dumps/stacks and report still-held resources.
6. Let the process lifecycle/orchestrator execute the final step per defined policy.

Do not call `shutdownNow()` repeatedly in a loop as a way to force threads to die. If workers fail to react to interrupts, identify whether they are in a CPU loop, blocking I/O, native call, monitor wait, or code swallowing interrupts.

`awaitTermination()` returning `false` is a signal requiring investigation. Do not log "shutdown succeeded" merely because `shutdownNow()` returned; check `isTerminated()` or the final await result.

## 10. Workers Must Support Interruption

`shutdownNow()` typically interrupts worker threads. Tasks should check interruption at safe points:

```java
void processChunks(Iterator<Chunk> chunks) {
    while (chunks.hasNext()) {
        if (Thread.currentThread().isInterrupted()) {
            throw new CancellationException("Worker interrupted");
        }
        process(chunks.next());
    }
}
```

With blocking APIs that throw `InterruptedException`, if the method can declare `throws InterruptedException`, propagate the exception so the owner can clean up. If it cannot propagate, restore the interrupt status:

```java
try {
    blockingQueue.take();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
}
```

Never catch `InterruptedException` and ignore it. Doing so causes the shutdown coordinator to issue interrupts while workers keep holding threads and resources.

`Thread.interrupted()` checks and clears the interrupt status; `Thread.currentThread().isInterrupted()` checks without clearing. Use the right API so stop signals are not accidentally swallowed.

## 11. Blocking I/O Needs Dedicated Timeouts or Cancellation

Interruption does not guarantee unblocking every form of I/O or native call. Workers may get stuck in:

- Untimed socket reads/writes.
- JDBC driver calls unresponsive to interrupts.
- Native library calls lacking cancellation APIs.
- Locks or monitors held indefinitely by another thread.
- `Future.get()`/queue waits mishandling interrupts.

For shutdown to finish, design operations with connect/read/query timeouts, cancellation handles, and owner-controlled close paths. If closing a socket/channel unblocks I/O per the API contract, the coordinator can ask the owner to close the resource; never close a shared resource while another task is still using it.

For JDBC, use query timeouts/cancellation and transaction cleanup per driver semantics. Do not assume `Statement.cancel()` always stops the database immediately. For HTTP response bodies, cancel the exchange and close the body stream once the owner has taken ownership.

## 12. Running Tasks and Unstarted Tasks Require Different Cleanup

Running tasks can clean up in `finally` when exiting:

```java
void runTask() {
    try (Resource resource = acquireResource()) {
        doWork(resource);
    } finally {
        releaseTaskLease();
    }
}
```

For unstarted tasks, the `run()` body is never entered, so `finally` inside the task never executes. If the caller reserved a semaphore permit, byte budget, file handle, or buffer prior to submission, a separate cleanup path must exist when the task is rejected or returned by `shutdownNow()`.

Never release the same lease from both the caller and the worker. Ownership must transfer exactly once: before the task takes ownership, the caller/coordinator is responsible; once the task starts and takes ownership, the worker is responsible for releasing in `finally`.

## 13. Task Envelope Example with Exactly-Once Cleanup

A wrapper can arbitrate the race between task start and pre-start cancellation:

```java
final class OwnedTask implements Runnable {
    private final AtomicBoolean claimed = new AtomicBoolean();
    private final AtomicBoolean released = new AtomicBoolean();
    private final Runnable work;
    private final AutoCloseable lease;

    OwnedTask(Runnable work, AutoCloseable lease) {
        this.work = work;
        this.lease = lease;
    }

    @Override
    public void run() {
        if (!claimed.compareAndSet(false, true)) {
            return; // Already cancelled before starting.
        }
        try {
            work.run();
        } finally {
            releaseOnce();
        }
    }

    void cancelBeforeStart() {
        if (claimed.compareAndSet(false, true)) {
            releaseOnce();
        }
    }

    private void releaseOnce() {
        if (released.compareAndSet(false, true)) {
            try {
                lease.close();
            } catch (Exception cleanupFailure) {
                reportCleanupFailure(cleanupFailure);
            }
        }
    }
}
```

When submitting the wrapper via `execute(ownedTask)`, if the wrapper appears in the list returned by `shutdownNow()`, the coordinator can call `cancelBeforeStart()`. The atomic `claimed` flag decides who wins the race: if the worker claimed it, the worker cleans up in `finally`; if the coordinator claimed it first, the task does not run and the coordinator releases the lease.

This is an illustrative pattern. When using `submit()`, executors typically wrap tasks in `FutureTask`; the `shutdownNow()` list may contain wrappers rather than the original objects. Maintain a separate cleanup registry/handle or compatible wrapper so the coordinator can still locate the ownership record. Never cast returned tasks to a specific type without controlling the executor implementation.

## 14. Handling the Task List Returned from `shutdownNow`

The returned list consists of unstarted `Runnable`s. You can cancel `Future`s if tasks in the list are `Future`s, and invoke cleanup hooks on application-owned wrappers:

```java
static void cleanupNeverStarted(List<Runnable> tasks) {
    for (Runnable task : tasks) {
        if (task instanceof Future<?>) {
            ((Future<?>) task).cancel(false);
        }
        if (task instanceof OwnedTask) {
            ((OwnedTask) task).cancelBeforeStart();
        }
    }
}
```

This snippet applies only when the coordinator knows queued tasks are `Future` or `OwnedTask`. `Future.cancel(false)` marks an unstarted `Future` as cancelled but does not automatically know how to return byte leases, files, or buffers reserved externally by the application. A cleanup hook is still necessary.

If `shutdownNow()` returns other task wrappers or custom `Runnable`s, use a task ID/ownership record registry to complete cleanup. Every cleanup hook must be idempotent because cancellation, rejection, and shutdown can race.

## 15. Do Not Shut Down Shared Executors

Only the component owning an executor's lifecycle may shut it down. For example:

- A service creates its own `ThreadPoolExecutor`: that service is responsible for shutting it down.
- A library receives an `Executor` injected by the application: the library must not shut down that executor.
- Multiple components share an executor: the application-level owner shuts it down after all consumers stop.
- `ForkJoinPool.commonPool()` or global framework-managed executors: never shut them down from a business component.

If component A calls `shutdown()` on an executor shared with component B, component B may encounter `RejectedExecutionException` even though B has not stopped. Document ownership clearly in constructors/configuration and place lifecycles at the composition root/application context level.

## 16. Stop Producers Before Shutting Down Consumer Executors

An executor may receive tasks from HTTP handlers, message consumers, schedulers, callbacks, or running tasks spawning child tasks. Shutting down the executor while producers remain active causes rejected submissions and risks losing work or failing requests.

Typical order:

1. Mark the service unready and stop accepting new requests.
2. Stop message polling/consuming and stop scheduled producers.
3. Wait for or finish handlers authorized to submit tasks.
4. Prevent running tasks from spawning new child tasks or drain children before closing the executor.
5. Call `shutdown()` so the executor drains accepted tasks.
6. Call `awaitTermination()` within the remaining deadline.
7. On expiration, call `shutdownNow()`, cancel queued tasks, and clean up reservations.

If a running task must submit child tasks to finish business work, design a drain protocol for the task graph. Closing the executor prematurely causes child submissions to fail and can prevent parents from completing.

## 17. Shutting Down `ScheduledThreadPoolExecutor`

`ScheduledThreadPoolExecutor` has both one-shot delayed tasks and periodic tasks. During shutdown, explicitly decide which delayed/periodic tasks may continue:

- `setExecuteExistingDelayedTasksAfterShutdownPolicy(false)`: do not execute waiting delayed tasks after shutdown.
- `setContinueExistingPeriodicTasksAfterShutdownPolicy(false)`: do not continue periodic tasks after shutdown.
- `setRemoveOnCancelPolicy(true)`: remove cancelled tasks from the queue to avoid retaining references long-term.

Example:

```java
ScheduledThreadPoolExecutor scheduler = new ScheduledThreadPoolExecutor(2);
scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
scheduler.setRemoveOnCancelPolicy(true);
```

Choose policies according to business semantics. Cleanup/lease renewal tasks may need to finish or be replaced by another protocol; never disable periodic tasks without checking which resources depend on them. Once configured, still call `shutdown` and `awaitTermination` like any other executor.

## 18. Closing Dependencies in the Right Order

Tasks may be using HTTP clients, JDBC pools, file channels, buffer allocators, or schedulers. Closing dependencies before workers stop causes running tasks to fail mid-flight and makes cleanup harder.

A common order:

```mermaid
flowchart TD
    A[Stop intake/readiness] --> B[Stop producers: listener, consumer, scheduler]
    B --> C[Drain active handlers and task submitters]
    C --> D[Executor shutdown]
    D --> E{Terminated in grace period?}
    E -->|Yes| F[Close shared clients, pools and allocators]
    E -->|No| G[shutdownNow and cleanup queued tasks]
    G --> H[Await forced-stop grace]
    H --> I[Report tasks still running / resources held]
    I --> F
    F --> J[Flush telemetry and finish process shutdown]
```

If workers are still running after forced-stop grace, deciding whether to close shared dependencies depends on ownership and policy: closing may help unblock I/O, yet can also cause errors in other workers. Never assume a single order fits every service; document the dependency graph and resource owners.

## 19. Shutdown Hooks and Container Termination

JVM shutdown hooks may run when the JVM receives a normal shutdown request, such as `SIGTERM` depending on how the runtime forwards signals. Hooks should:

- Be brief and deadline-bounded.
- Stop producers before shutting down executors.
- Avoid spawning new tasks on shutting-down executors.
- Never wait indefinitely or wait on the executor hosting the hook logic.
- Never rely on hooks to handle `SIGKILL`, OOM kills, or power loss.

In Kubernetes, containers usually receive `SIGTERM` before the termination grace period expires and may then receive `SIGKILL`. Total time to stop listeners, drain requests, shut down executors, close pools, and flush logs must fit inside the platform grace period. Leave headroom instead of spending the entire window on `awaitTermination()`.

Do not run multiple interdependent shutdown hooks without a coordinator. Hook execution order must never be assumed; coordinate lifecycles inside the application context or a single explicitly ordered shutdown coordinator.

## 20. Never Call `awaitTermination` from a Worker of the Same Executor

A worker calling `executor.shutdown()` and `awaitTermination()` on its own executor may end up waiting for its own thread to exit. The thread cannot exit because it is blocked awaiting executor termination, creating a self-deadlock until timeout.

The shutdown coordinator must run outside the executor being shut down, such as an application lifecycle thread or dedicated control thread. Workers should only finish tasks, return resources, and exit—never wait for their own pool to terminate.

Similarly, avoid having the shutdown coordinator wait on a task `Future` when that task requires the coordinator to run cleanup or release a lock. Inspect dependencies between the coordinator and workers before waiting.

## 21. `Future`s, Task Results, and Exceptions During Shutdown

`awaitTermination()` only reports whether the executor stopped; it does not aggregate task outcomes. If you need to know which tasks succeeded or failed:

- Keep `Future`s upon submission and collect results before the deadline.
- Use `CompletionService` to retrieve finished tasks in completion order.
- For fire-and-forget tasks, log/record metrics on exceptions inside a task wrapper.
- On shutdown, cancel unstarted `Future`s and request stopping running `Future`s per policy.

A task can terminate with an exception while the executor still terminates normally. Thus, `awaitTermination() == true` does not prove all business work succeeded. Distinguish executor lifecycle from task outcomes.

## 22. Virtual Thread Executors and Framework-Managed Executors

Since JDK 21, `Executors.newVirtualThreadPerTaskExecutor()` returns an `ExecutorService`; its lifecycle still must be managed and tasks still must close sockets, streams, connections, or buffers via their proper owners. Virtual threads lower the cost of waiting threads, yet do not make database connections, file descriptors, native memory, or downstream capacity infinite.

For framework/container-managed executors, use framework lifecycle callbacks or shutdown APIs. Do not register competing hooks or shut down a shared executor still used by the framework. Clearly identify which component is the owner and who is responsible for awaiting termination.

Since JDK 19, `ExecutorService` implements `AutoCloseable` and can be used with try-with-resources. `close()` performs an orderly shutdown and waits for tasks to finish; it does not provide two separate configurable graceful/forced intervals like the example above. Check your target JDK's Javadoc and consider application deadlines before relying on `close()` in production lifecycles. When explicit distinction between graceful wait, forced stop, and timeout reporting is needed, an explicit `shutdown()`/`awaitTermination()`/`shutdownNow()` flow is easier to control.

## 23. Observing Shutdown Progress

Collect metrics and logs for each phase:

| Metric | Meaning |
|---|---|
| `executor_shutdown_started_total` | Number of shutdowns initiated |
| `executor_is_shutdown` | Executor stopped accepting new tasks |
| `executor_is_terminated` | Executor has completely finished |
| `executor_active_at_shutdown` | Active workers when shutdown started |
| `executor_queue_at_shutdown` | Queued tasks waiting |
| `executor_tasks_never_started` | Tasks returned from `shutdownNow()` |
| `executor_graceful_wait_duration` | Drain phase duration |
| `executor_forced_wait_duration` | Wait duration after interruption |
| `executor_termination_timeout_total` | Times grace period expired before termination |
| `executor_rejected_during_shutdown_total` | Tasks rejected while lifecycle was stopping |
| `executor_cleanup_failure_total` | Task/resource cleanup failures |
| `executor_tasks_still_running` | Tasks/workers still active after forced wait |

Logs should include executor name, service/component, shutdown phase, remaining deadline, active count, queue size, and task category. Avoid logging payloads/credentials. For long tasks, include operation ID and start time to trace owners.

Correlate executor metrics with thread dumps, connection pool active/pending counts, open FDs, socket states, and resource leases. If an executor fails to terminate because workers are waiting on connections, the root cause may lie in the pool or downstream rather than the shutdown API.

## 24. Testing Shutdown

A test suite should verify both lifecycle and cleanup:

1. `shutdown()` rejects new submissions while letting accepted tasks finish.
2. `awaitTermination()` returns `true` when all tasks finish before the deadline.
3. `awaitTermination()` returns `false` when tasks keep running past the timeout.
4. `shutdownNow()` interrupts running workers and returns unstarted tasks.
5. Cooperative tasks stop and clean up in `finally` after interruption.
6. Tasks ignoring interrupts keep the executor non-terminated; metrics/alerts are recorded.
7. Tasks rejected before start clean up reservations on the caller side.
8. Tasks returned from `shutdownNow()` clean up leases exactly once.
9. Races between task start and cancel-before-start neither double-release nor leak.
10. Interrupting the shutdown coordinator triggers forced stop and restores interrupt status.
11. Producers/schedulers stop before executors; no unintended new submissions occur.
12. Scheduled delayed/periodic policies match business semantics.
13. HTTP/JDBC/file resources stay open during graceful draining and close after workers finish.
14. Workers doing blocking I/O have timeout/cancel paths and do not hold threads indefinitely.
15. Shutdown hooks finish within simulated termination grace periods.
16. Shared executors are never shut down by a single consumer.
17. Soak tests across repeated start/stop cycles show no growth in threads, FDs, connections, or buffers.

Use `CountDownLatch`, `Phaser`, or controllable tasks to deterministically control when tasks start, acquire resources, observe interrupts, and clean up. Avoid relying solely on `Thread.sleep()` since timing tests become flaky. Test timeouts using short controlled durations and verify `isTerminated()` along with resource counts afterward.

## 25. Common Mistakes

- **Calling `shutdown` and thinking the executor stopped:** `shutdown` only stops new tasks and starts draining. Use `awaitTermination`.
- **Ignoring tasks returned from `shutdownNow()`:** unstarted tasks may hold external reservations. Clean up via ownership hooks.
- **Thinking `shutdownNow` kills threads:** it is only best-effort interruption. Tasks must cooperate or use I/O cancellation.
- **Swallowing `InterruptedException`:** workers fail to react to shutdown. Propagate the exception or restore the interrupt status.
- **Releasing permits when caller times out:** the worker may still be running. The owner releases only after the task genuinely terminates.
- **Waiting indefinitely:** containers may `SIGKILL` the process. Use finite graceful/forced grace periods and an overall deadline.
- **Shutting down executors before producers:** producer submissions get rejected. Stop intake/producers first.
- **Closing pools before workers:** tasks using connections fail. Drain/cancel workers then close shared dependencies per ownership.
- **Calling `awaitTermination` from a pool worker:** causes self-deadlock. Use an external coordinator.
- **Treating `terminated` as all tasks succeeded:** tasks may have ended with exceptions. Collect outcomes separately.
- **Shutting down shared executors:** other components lose submission capability. Only the lifecycle owner shuts it down.
- **Neglecting `ScheduledThreadPoolExecutor` policies:** delayed/periodic tasks may continue or retain queues depending on defaults. Configure explicitly.
- **Giving each component independent timeouts:** total shutdown exceeds the platform deadline. Pass remaining deadline.
- **Relying on shutdown hooks for `SIGKILL`:** hooks do not run on `SIGKILL`/OOM kills. Capture telemetry before shutdown.

## 26. Executor Shutdown Checklist

- Are the executor owner and task producers clearly identified?
- Have intake, listeners, message consumers, and schedulers stopped before shutdown?
- Are running tasks allowed to finish within the graceful period?
- Is `shutdown()` called before `awaitTermination()`?
- Are graceful wait and forced-stop wait bounded clearly?
- Does total duration fit inside the service/container shutdown deadline?
- On expiration, is `shutdownNow()` called and is the returned unstarted task list processed?
- Do workers have cooperative interruption, timeouts, and `finally` cleanup?
- Do tasks cancelled/rejected before start clean up reservations?
- Are permits/connections/buffers released by the proper owner exactly once?
- Is the shutdown coordinator's interrupt status restored?
- Are shared dependencies closed only after consumers/workers stop or per an explicit policy?
- Does the coordinator run outside the executor awaiting termination?
- Are metrics collected for queues, active workers, wait durations, rejections, and non-termination?
- Have timeouts, interrupts, task races, shutdown hooks, and container grace periods been tested?

## 27. Conclusion

`shutdown()` stops accepting new tasks and lets already-accepted tasks keep running; `awaitTermination()` waits for the executor to finish up to a maximum duration; `shutdownNow()` requests worker interruption and returns unstarted tasks without forcibly killing threads. These three operations must be combined under a clear deadline-bounded graceful-then-forced policy.

For safe shutdown, stop producers before consumers, drain accepted tasks, handle unstarted tasks with dedicated ownership cleanup, and require workers to react to interrupts or I/O timeouts. If the forced grace period expires and the executor still has not terminated, collect evidence on remaining workers/resources and report an incomplete status; never treat simply calling `shutdownNow()` as success. Close connection pools, clients, allocators, and shared resources only after tasks stop using them or per a defined cancellation policy. The total duration of all phases must fit within the runtime/orchestrator termination grace period.
