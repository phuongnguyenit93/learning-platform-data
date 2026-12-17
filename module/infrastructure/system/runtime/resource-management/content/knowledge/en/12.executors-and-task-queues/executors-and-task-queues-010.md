# Removing Cancelled Tasks from Queues According to Executor Policy

In Java, cancelling a `Future` and removing a task from an executor's queue are two distinct operations. Calling `cancel()` can mark the result as cancelled and request an interrupt if the task is running, yet in many executors the task object can still sit in the queue until a worker pulls it or a cleanup operation removes it. Meanwhile, the task continues holding references to payloads, request contexts, buffers, and other objects.

With bounded queues, cancelled tasks still sitting in the queue consume capacity slots and can cause new tasks to be rejected. With `ScheduledThreadPoolExecutor`, a cancelled task can remain in the delay queue until its scheduled time arrives unless the remove-on-cancel policy is enabled. Therefore, choose a queue cleanup mechanism matching the executor type, queue type, and task semantics.

Within **RUNTIME_RESOURCE_MANAGEMENT**, the goal is to release references held by cancelled tasks promptly, prevent queues from retaining unnecessary memory, sustain throughput under high cancellation rates, and preserve correctness when tasks have already started running.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish a cancelled `Future` state from removing the `Runnable` from the queue.
- Explain why cancelled tasks can continue retaining memory.
- Use `ThreadPoolExecutor.remove()` when holding a reference to the exact task stored in the queue.
- Use `ThreadPoolExecutor.purge()` to clear cancelled `Future`s.
- Enable `ScheduledThreadPoolExecutor.setRemoveOnCancelPolicy(true)` when appropriate.
- Understand cancellation limits once a worker has dequeued or started the task.
- Choose cleanup timing to avoid scanning large queues too frequently.
- Handle wrappers/decorators, periodic tasks, and shutdown policies.
- Test queue retention, cancellation races, and memory/latency impact.

## 1. Cancelling a Task vs. Removing a Task from the Queue

An executor typically manages two sets of work:

- Tasks currently executing on workers.
- Tasks waiting in the work queue.

When a caller receives a `Future` from `submit()`, the caller can call `cancel()`. The `Future` represents the work's status and result; the queue holds the `Runnable` object that a worker will dequeue and run. These two objects are usually connected, yet the `Future` contract does not require every executor to remove a task from its queue immediately upon `cancel()`.

### 1.1. What Does `Future.cancel()` Do?

`Future.cancel(mayInterruptIfRunning)` attempts to cancel execution:

- If the work has not completed and cancellation succeeds, the `Future` transitions to the cancelled state.
- If `mayInterruptIfRunning` is `true` and the task is running, the implementation may interrupt the executing thread.
- If the task already completed or was already cancelled, `cancel()` typically returns `false`.
- Once cancelled, `isCancelled()` returns `true` and `isDone()` also returns `true`.

Cancellation is not a command forcing the JVM to halt arbitrary code instantaneously. Interruption is a cooperative signal. Running tasks must check interrupts, use interruptible APIs, or exit actively. Code that ignores interrupts may keep running even after `Future` reports cancelled.

### 1.2. Why Do Cancelled Futures Stay in the Queue?

With `ThreadPoolExecutor`, `submit()` typically wraps the `Runnable` or `Callable` in a `RunnableFuture`—commonly `FutureTask`—and enqueues that wrapper. When the `FutureTask` is cancelled before a worker pulls it, the `Future` state updates, but the queue does not necessarily remove the entry immediately.

Later, a worker pulls the cancelled `FutureTask` and calls `run()`; `FutureTask` sees its state is no longer `NEW` and skips calling the `Callable`. Business logic does not execute, yet the object occupied a queue slot and retained its references until dequeued or explicitly removed.

High-level lifecycle diagram:

~~~mermaid
flowchart TD
    A["Submit task"] --> B["Task sits in queue"]
    B --> C{"Has worker dequeued task?"}
    C -->|No| D["Future.cancel()"]
    D --> E["Future in cancelled state"]
    E --> F{"Does executor clean up queue?"}
    F -->|Yes| G["Task removed from queue"]
    F -->|No| H["Task still holds slot and references"]
    H --> I["Worker dequeues task or purge/remove runs later"]
    C -->|Yes| J["Task is running"]
    J --> K["cancel(true) may send interrupt"]
    K --> L["Task must cooperate to stop"]
~~~

The diagram illustrates two separate paths: cancelling the `Future` state and cleaning the queue element. Once a worker has dequeued the task, `remove()` can no longer remove it from the queue because it is no longer there.

### 1.3. Impact on Memory and Processing Capacity

A queued task can retain:

- Payloads or record lists.
- Request contexts, security contexts, or tracing contexts.
- Buffers, byte arrays, and parsed objects.
- References to services, callbacks, or large object graphs.
- Futures, promises, and result completion data.

If cancellations spike while queues are long, cancelled tasks can hold memory past their business lifetime. With bounded queues, they also occupy slots that cause valid new tasks to be rejected even when workers could process new work.

## 2. ThreadPoolExecutor: `remove()` and `purge()`

`ThreadPoolExecutor` provides two primary mechanisms to remove tasks from the work queue:

- `remove(Runnable)`: attempts to remove a specific task if still present in the queue.
- `purge()`: attempts to remove all cancelled `Future` instances from the queue.

Both methods belong to `ThreadPoolExecutor`, not to the general `Executor` or `ExecutorService` interfaces. If code only holds an `ExecutorService` reference, you must know the concrete implementation and design queue management ownership at the proper layer.

### 2.1. `remove(Runnable)`

`remove(task)` searches for the exact `Runnable` instance passed in and removes it if present in the queue. It returns `true` if removed successfully, or `false` if the task was not found in the queue.

A typical workflow:

1. Keep a reference to the exact `RunnableFuture` enqueued by the executor.
2. Call `cancel()` to update the `Future` state.
3. Call `remove()` with that exact `RunnableFuture` instance.
4. If `remove()` returns `false`, recognize the task may already have been dequeued by a worker, already completed, or the passed object is not the actual wrapper inside the queue.

Example:

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256));

FutureTask<Void> queuedTask = new FutureTask<>(() -> {
    processBatch();
    return null;
});

executor.execute(queuedTask);

boolean cancelled = queuedTask.cancel(true);
boolean removed = cancelled && executor.remove(queuedTask);
~~~

This example retains the exact `FutureTask` submitted to the executor, so `remove()` receives the exact object held in the queue. `cancel(true)` requests an interrupt if the task already started; it does not guarantee business code stops immediately. If the task is still waiting in the queue, `remove()` frees the queue slot right away.

### 2.2. Why You Must Remove the Exact Object

`ThreadPoolExecutor.submit(runnable)` usually does not enqueue the original `runnable` directly. It creates a `RunnableFuture` wrapper and enqueues that wrapper. Therefore, calling `executor.remove(runnable)` with the original object can return `false` even while the task sits in the queue.

With `submit()`, the returned `Future` is typically the actual enqueued `RunnableFuture` in standard implementations, though its declared type `Future` is not `Runnable`. When you need to remove a specific task, explicitly construct a `FutureTask` and pass it to `execute(task)` as shown above, or build an abstraction storing both the `Future` and the actual `Runnable` queue handle.

If custom executors or decorators wrap tasks in another layer, you must remove the exact enqueued wrapper. Never assume the original task and the queued task are the same object reference.

### 2.3. `purge()`

`purge()` attempts to remove queue elements that are cancelled `Future` instances. It is useful when:

- A large wave of cancellations occurred.
- Callers do not keep individual `RunnableFuture` handles to remove one by one.
- You want to clear leftover cancelled `Future`s from a `ThreadPoolExecutor` queue.

Example:

~~~java
Future<?> first = executor.submit(this::processFirst);
Future<?> second = executor.submit(this::processSecond);
Future<?> third = executor.submit(this::processThird);

first.cancel(false);
second.cancel(false);

executor.purge();
~~~

`purge()` does not cancel running tasks and is not a thread-stopping mechanism. It only finds cancelled `Future`s still sitting in the queue. It also cannot recognize a custom `Runnable` with its own cancelled flag if that object does not implement `Future`.

### 2.4. Cost of `purge()`

`purge()` scans the queue and removes cancelled `Future`s. On large queues, scanning can burn CPU and contend with workers or producers while synchronizing removals on the queue.

Avoid calling `purge()` after every single cancellation if cancellations happen frequently and queues are large. Approaches to consider:

- Use `remove()` when you have a handle to the specific task and need immediate slot reclamation.
- Batch multiple cancellations and call `purge()` once afterward.
- Run periodic cleanup at a moderate cadence if cancelled tasks accumulate significantly.
- Use `ScheduledThreadPoolExecutor`'s remove-on-cancel policy for scheduled tasks.
- Monitor queue size, cancelled task counts, and purge duration to guide tuning.

The queue can change concurrently while `purge()` runs. Do not treat a `purge()` call as an atomic transaction freezing all producers; tasks cancelled or added concurrently may be handled on the next cleanup pass.

## 3. ScheduledThreadPoolExecutor and Remove-on-Cancel

`ScheduledThreadPoolExecutor` uses a delayed work queue to manage tasks running after a delay or periodically. Unexpired tasks can sit in the queue for a long time.

By default, when a scheduled task is cancelled before running, it can stay in the queue until its delay expires. It will not execute once cancelled, yet it still retains references to the `Runnable`, payloads, and contexts.

### 3.1. `setRemoveOnCancelPolicy(true)`

`ScheduledThreadPoolExecutor` provides a remove-on-cancel policy:

~~~java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

scheduler.setRemoveOnCancelPolicy(true);

ScheduledFuture<?> future = scheduler.schedule(
        this::refreshCache,
        1,
        TimeUnit.HOURS);

future.cancel(false);
~~~

When enabled, a task cancelled before execution is removed from the work queue immediately. This is especially valuable for long-delay tasks, frequently cancelled periodic tasks, or schedulers managing many per-user schedules.

The default remove-on-cancel policy is `false`. Configure it when initializing the scheduler before submitting many scheduled tasks.

### 3.2. Tasks That Have Already Started

If a scheduled task has already been pulled by a worker and is executing:

- It is no longer a waiting queue element to remove.
- `cancel(false)` prevents future runs but does not interrupt the current run.
- `cancel(true)` requests an interrupt on the executing thread if running.
- Task code must cooperate with interrupts or timeouts to terminate.

Remove-on-cancel solves only retention of tasks still sitting in the queue. It does not stop native calls, non-interruptible I/O, or code ignoring cancellation signals.

### 3.3. Periodic Tasks

The `ScheduledFuture` from `scheduleAtFixedRate()` or `scheduleWithFixedDelay()` is re-enqueued after each run unless cancelled or disallowed by scheduler policy. When `cancel` succeeds, future runs are no longer scheduled. If a run is currently executing, stopping the current run still depends on interrupts and task cooperation.

Example:

~~~java
ScheduledFuture<?> heartbeat = scheduler.scheduleAtFixedRate(
        this::sendHeartbeat,
        0,
        10,
        TimeUnit.SECONDS);

heartbeat.cancel(true);
~~~

If the scheduler has remove-on-cancel enabled, a scheduled future cancelled while queued is removed right away. If the current run has already started, `cancel(true)` sends an interrupt; `sendHeartbeat()` must use timeouts or handle interruption properly.

### 3.4. Scheduler Shutdown Policies

`ScheduledThreadPoolExecutor` provides dedicated policies for `shutdown()`:

- `setExecuteExistingDelayedTasksAfterShutdownPolicy(false)` prevents already-scheduled delayed tasks from running after shutdown. Default is `true`.
- `setContinueExistingPeriodicTasksAfterShutdownPolicy(false)` prevents periodic tasks from continuing after shutdown. Default is `false`.
- Remove-on-cancel controls removing tasks upon cancellation; it is distinct from shutdown policies.

Example configuration:

~~~java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

scheduler.setRemoveOnCancelPolicy(true);
scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
~~~

Shutdown policies govern which tasks proceed after the executor stops admitting new work. They do not replace cancelling business tasks that should be aborted, nor do they replace awaiting termination and handling running tasks.

## 4. Choosing a Cleanup Mechanism by Executor and Queue Type

| Executor / Queue | Cancellation & Cleanup Behavior | Appropriate Mechanism |
|---|---|---|
| `ThreadPoolExecutor` + `ArrayBlockingQueue` | Cancelled `Future` can still occupy a slot | `remove(task)` or `purge()` |
| `ThreadPoolExecutor` + `LinkedBlockingQueue` | Cancelled `Future` can hold references until pulled by a worker | `purge()` after batches or `remove()` by handle |
| `ThreadPoolExecutor` + `SynchronousQueue` | Does not store waiting tasks like a buffered queue | Focus on interrupts, timeouts, and cooperative cancellation |
| `ScheduledThreadPoolExecutor` | Cancelled delayed task can sit until delay expires | `setRemoveOnCancelPolicy(true)`, or `purge()` when needed |
| Custom executor / queue | Semantics depend on implementation | Read the contract and use supported cleanup APIs |

### 4.1. Bounded Queues

With `ArrayBlockingQueue` or other bounded queues, cancelled tasks sitting in the queue still consume capacity. This can trigger `RejectedExecutionException` even though many queued entries no longer represent useful work.

If your system sees high cancellation rates, measure:

- Current queue size and capacity.
- Cancelled tasks not yet removed.
- Rejections of new tasks.
- Time from cancel until task dequeue or removal.
- `purge()` duration and frequency.

Do not inflate queue capacity to hide cancelled tasks consuming slots. Doing so increases memory usage and queuing latency.

### 4.2. Unbounded Queues

`LinkedBlockingQueue` defaults to a huge capacity if unspecified. Cancelled tasks retain references until cleaned, so queue size can shrink slowly when workers are busy or tasks are delayed.

Unbounded queues also let backlogs grow whenever arrival rate exceeds throughput. Cleaning up cancelled tasks does not substitute for admission limits, backpressure, or queue capacity bounds.

### 4.3. Scheduled Delay Queues

`ScheduledThreadPoolExecutor` uses a delay queue ordered by readiness timestamp. A task scheduled hours in the future that gets cancelled can occupy queue space for hours if remove-on-cancel is off.

If an application creates temporary schedules per request or per user, frequent cancellations can leave many useless delayed tasks around. Enable remove-on-cancel to prevent that buildup.

## 5. Races Between Cancel, Dequeue, and Execution

Cancellation and worker dequeue can happen nearly simultaneously. Interpret the return value of `remove()` alongside task state.

### 5.1. Cancel Before Worker Dequeues

If a `FutureTask` is cancelled while still in the queue:

- The `Future` transitions to cancelled.
- If a worker pulls it later, it skips calling `Callable`.
- `remove(task)` can remove it immediately.
- `purge()` can clear it on the next scan.

This is the clearest case where queue cleanup reclaims both slots and references.

### 5.2. Worker Dequeues Before Cancel

If a worker already dequeued the task:

- `remove(task)` normally returns `false` because the task is no longer in the queue.
- `cancel(false)` marks the `Future` cancelled without requesting an interrupt.
- `cancel(true)` may interrupt the worker.
- Actual work may keep running if it ignores interrupts or is in a non-interruptible call.

Do not interpret `remove()` returning `false` as proof of a leak. The task may already be running or finished. Inspect `Future` state, thread state, and task logs.

### 5.3. Successful Cancel Does Not Prove Work Has Stopped

A `Future` may report `isDone()` and `isCancelled()` while business code is still executing after `cancel(false)`, or still running cleanup after an interrupt. When you must guarantee a task has stopped before freeing shared resources, use an explicit stop-and-completion protocol.

For instance, if a task writes to a file, the caller should not delete the file or close a shared buffer the instant the `Future` transitions to cancelled if the task can still touch those resources. Wait for the task to finish executing or guard lifecycle with ownership/leases.

## 6. Cancellation with Wrappers and CompletableFuture

### 6.1. Task Decorators

Frameworks often wrap tasks in decorators to propagate tracing, logging, security context, or metrics. The queue holds the wrapper, not necessarily the original `Runnable`. Calling `remove(originalTask)` fails to find it.

Design a management handle containing:

- The `Future` so callers can request cancellation.
- The actual `RunnableFuture` or queue handle if direct removal is needed.
- Observability metadata without retaining oversized payloads.

Do not reach into or cast to internal framework classes unless guaranteed by public APIs.

### 6.2. CompletableFuture

`CompletableFuture` is an asynchronous completion abstraction. Calling `cancel()` on a `CompletableFuture` completes it exceptionally with `CancellationException`; it does not inherently control the underlying computation or remove a `Runnable` from an executor queue.

If a task was submitted to an executor and genuinely needs cancellation, keep the underlying task's `Future` handle or use a cancellation coordinator to signal the computation. Never assume `CompletableFuture.cancel()` frees a queue slot.

### 6.3. Tasks with Custom Cancellation Flags

A plain `Runnable` carrying a custom cancelled boolean is not automatically recognized by `ThreadPoolExecutor.purge()`. `purge()` inspects elements that are cancelled `Future` instances. When using custom tasks, provide an explicit removal API, implement `Future` properly, or manage queues through an abstraction with explicit cleanup policies.

## 7. `shutdown()`, `shutdownNow()`, and Waiting Tasks

### 7.1. `shutdown()`

`shutdown()` stops admitting new tasks while letting already-submitted tasks continue according to executor policy. With `ThreadPoolExecutor`, queued tasks may still execute. Hence `shutdown()` does not empty the queue immediately.

### 7.2. `shutdownNow()`

`shutdownNow()` attempts to stop running tasks via interrupt, stops processing waiting tasks, and returns a list of unstarted `Runnable`s. This is best-effort; it does not wait for running tasks to finish and cannot force code ignoring interrupts to stop.

Returned tasks may be `FutureTask` instances or wrappers. If callers need their `Future`s completed, inspect and cancel `Future`s in the returned list per application contract. Never assume every returned `Runnable` automatically transitioned to cancelled.

### 7.3. `awaitTermination()`

After `shutdown` or `shutdownNow`, call `awaitTermination(timeout, unit)` to wait for the executor to terminate within a deadline. If the timeout expires while tasks remain active, record the remaining threads/tasks and handle per service shutdown policy.

Never call `purge()` as a substitute for `shutdown`; `purge()` only removes cancelled `Future`s—it does not close the executor or wait for workers to terminate.

## 8. Observing Queues and Cancellations

To verify whether cleanup policies work, monitor both task counts and retained memory.

### 8.1. Recommended Metrics

- Current queue size and capacity.
- Active worker count, pool size, and completed task count.
- Submitted, cancelled, removed, and purged task counts.
- Count of `remove()` returning `false`.
- Time from cancel to queue removal or dequeue.
- Rejected task count.
- `purge()` duration and queue size before/after purge.
- Heap/RSS or retained heap associated with queue payloads.
- Scheduled task count and cancelled delayed task count.

`ThreadPoolExecutor.getQueue()` is useful for observation/debugging, yet API documentation advises against manipulating the queue directly to submit or control tasks outside supported methods such as `remove()` and `purge()`. Direct mutation risks breaking executor invariants.

### 8.2. Distinguishing Backlog from Cancelled Retention

High queue size can stem from:

- Arrival rate exceeding throughput.
- Worker count or dependency capacity being too low.
- Long-blocking tasks.
- Cancelled tasks lingering in the queue.
- Delayed tasks with long wait times.

Count cancelled `Future`s in the queue separately if possible, or correlate cancellations with queue size before/after `purge()`. Never assume every queue backlog is a cancellation leak.

## 9. Implementation Examples of Cleanup Policies

### 9.1. ThreadPoolExecutor: Cancel and Remove by Handle

~~~java
public final class ManagedTask {
    private final ThreadPoolExecutor executor;
    private final FutureTask<Void> queuedTask;

    public ManagedTask(ThreadPoolExecutor executor, Runnable work) {
        this.executor = executor;
        this.queuedTask = new FutureTask<>(work, null);
    }

    public void start() {
        executor.execute(queuedTask);
    }

    public boolean cancel(boolean mayInterruptIfRunning) {
        boolean cancelled = queuedTask.cancel(mayInterruptIfRunning);
        if (cancelled) {
            executor.remove(queuedTask);
        }
        return cancelled;
    }

    public boolean isDone() {
        return queuedTask.isDone();
    }
}
~~~

This class keeps the exact `FutureTask` that is enqueued. If the task is still waiting, `remove()` removes it immediately. If a worker already pulled it, `remove()` returns `false` and cancellation relies on interruption and cooperation. Production code may add exception handling, ownership checks, and lifecycle guards to prevent calling `start()` multiple times.

### 9.2. ThreadPoolExecutor: Batched Cleanup

~~~java
void cancelBatch(
        List<? extends Future<?>> futures,
        ThreadPoolExecutor executor) {

    for (Future<?> future : futures) {
        future.cancel(false);
    }

    executor.purge();
}
~~~

This snippet suits cases where a batch of `Future`s is managed together and queue cleanup can happen once after the cancellation loop. It assumes those `Future`s were submitted to that exact executor and the queue holds the corresponding `FutureTask` entries. `purge()` cleans only cancelled `Future`s still present in the queue.

### 9.3. ScheduledThreadPoolExecutor: Configure at Creation

~~~java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

scheduler.setRemoveOnCancelPolicy(true);
scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
~~~

This setup suits services that want cancelled tasks removed immediately from the delay queue and do not want delayed/periodic work continuing after shutdown. Choose shutdown policies according to business needs: some tasks must finish after shutdown, such as flushing or completing committed work.

## 10. Testing Queue Removal Policies for Cancelled Tasks

Tests must assert both `Future` state and queue state. Checking `isCancelled()` alone is insufficient.

### 10.1. Testing ThreadPoolExecutor

Using a worker blocked deterministically and a second task sitting in the queue:

1. Submit the first task to occupy the worker.
2. Submit the second task and assert the queue holds an entry.
3. Cancel the second task.
4. Call `remove(task)` or `purge()`.
5. Assert the queue slot is freed.
6. Assert the second task's business logic never runs.
7. Release the first task and shut down the executor.

Separately test the race where a worker pulls the second task before cancellation; `remove()` may return `false` and the task must respond to interruption as designed.

### 10.2. Testing `purge`

- Enqueue multiple `FutureTask`s.
- Cancel a subset.
- Call `purge()`.
- Assert cancelled `Future`s are no longer in the queue.
- Assert uncancelled `Future`s remain.
- Run concurrent submits and cancels to verify application code does not rely on atomic queue snapshots.

### 10.3. Testing ScheduledThreadPoolExecutor

- Schedule a task with a long delay.
- Verify it resides in the delay queue.
- Cancel it while remove-on-cancel is disabled and observe JDK queue retention behavior.
- Enable remove-on-cancel, schedule a new task, and cancel before execution.
- Verify the cancelled task is removed from the queue.
- Test periodic tasks both while queued and while executing.
- Test shutdown policies and `awaitTermination`.

### 10.4. Testing Memory Retention

Create a task holding an identifiable large payload. Cancel it while queued, then `remove`/`purge`. Inspect a heap histogram or heap dump to confirm the queue no longer retains that task/payload via that reference path. Do not rely on OS RSS dropping immediately; the GC and allocator may retain freed regions internally.

## 11. Common Mistakes

- **Assuming `cancel()` automatically removes tasks from every queue:** `Future` state and queue membership are distinct.
- **Calling `remove()` with the original `Runnable` after `submit()`:** the queue likely holds a `FutureTask` wrapper.
- **Calling `remove()` before `cancel()`:** the task may leave the queue without transitioning the `Future` state, leaving callers waiting forever.
- **Assuming `remove()` returning `false` means a leak:** a worker may have dequeued it or the passed object may not match the wrapper.
- **Calling `purge()` after every single cancellation:** causes needless overhead and contention.
- **Waiting for long delays to expire before cleaning scheduled tasks:** cancelled tasks can retain payloads for hours.
- **Forgetting to enable remove-on-cancel:** `ScheduledThreadPoolExecutor` does not remove cancelled tasks immediately by default.
- **Assuming `cancel(true)` forces code to stop:** interruption requires task cooperation.
- **Using `getQueue()` to mutate the queue directly:** can break executor invariants.
- **Ignoring wrappers/decorators:** `remove` fails to match the actual queued task.
- **Confusing `CompletableFuture.cancel()` with executor task removal:** background computations may keep running.
- **Not monitoring queue capacity and memory:** cancellation retention can trigger rejections or heap growth without obvious cause.

## 12. Procedure for Choosing a Cleanup Policy

**1. Identify the executor.** Record the concrete implementation: `ThreadPoolExecutor`, `ScheduledThreadPoolExecutor`, or custom executor.

**2. Identify the queue.** Record queue type, bounded vs. unbounded, capacity, and how long tasks may sit waiting.

**3. Identify the task handle.** Know which object is actually enqueued: original `Runnable`, `FutureTask`, or wrapper/decorator.

**4. Define cancellation semantics.** Tasks may be waiting, running, periodic, or completed; determine whether interrupts are supported.

**5. Choose cleanup.** Use `remove()` for specific tasks, `purge()` for batches of cancelled `Future`s in `ThreadPoolExecutor`, and remove-on-cancel for scheduled tasks.

**6. Choose frequency.** Clean up immediately when slots must be reclaimed; batch `purge()` during waves of cancellations; avoid overly frequent queue scans.

**7. Verify lifecycle.** After cancellation, guarantee shared resources are not freed before tasks actually stop.

**8. Measure and test.** Track queue size, cancellations, removals, rejections, memory retention, and latency.

## 13. Operational Checklist

- [ ] `Future` cancellation distinguished from queue removal.
- [ ] Exact `Runnable`/`FutureTask` wrapper sitting in the queue identified.
- [ ] Distinction handled between tasks still queued and tasks already dequeued by workers.
- [ ] `remove()` used for specific tasks when holding the exact handle.
- [ ] `purge()` used to clear remaining cancelled `Future`s when appropriate.
- [ ] Cost of `purge()` evaluated on large queues.
- [ ] Remove-on-cancel enabled for `ScheduledThreadPoolExecutor` if required by workload.
- [ ] Shutdown policies configured appropriately for delayed and periodic tasks.
- [ ] Cooperative interrupt and timeout handling verified in tasks.
- [ ] Queue is never mutated directly outside supported APIs.
- [ ] Queue size, cancellations, rejections, and memory retention monitored.
- [ ] Races between cancel, dequeue, and execution tested.
- [ ] Executor shutdown and termination tested.

Cancelling a `Future` updates work status and can request an interrupt; `remove`/`purge` frees elements still sitting in the queue. `ScheduledThreadPoolExecutor` provides remove-on-cancel to clear delayed tasks immediately when cancelled. Selecting the right mechanism for your executor, queue, and task lifecycle prevents retaining unwanted payloads, reclaims queue capacity, and ensures cancellation does not corrupt resources still used by running tasks.
