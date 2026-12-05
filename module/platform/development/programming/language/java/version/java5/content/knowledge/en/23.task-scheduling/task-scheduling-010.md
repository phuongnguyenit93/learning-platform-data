# ScheduledThreadPoolExecutor Lifecycle During Application Shutdown

## 1. Why Does Scheduler Shutdown Need Dedicated Policies?

`ScheduledThreadPoolExecutor` executes one-shot tasks after a delay or repeats them periodically. Because a task may sit in the queue and only become due after seconds, minutes, or longer, stopping a scheduler requires answering questions that an ordinary thread pool does not face:

- When calling `shutdown()`, will a task that was scheduled but is not yet due still run?
- Will a running periodic task continue in the next cycle?
- Can `awaitTermination()` end up waiting for a task delayed by many hours to finish?
- When calling `shutdownNow()`, how are running tasks and waiting tasks handled?
- If a task is cancelled, does its entry still occupy space in the queue?
- When the application stops, what should the closing order be for the scheduler, downstream executors, and I/O resources?

Without defining clear policies, an application may wait too long during shutdown because delayed tasks are retained, or conversely lose work that needed to finish. Periodic tasks can also keep running unexpectedly if shutdown policies are misconfigured.

`ScheduledThreadPoolExecutor` is a standard API in `java.util.concurrent`, introduced in Java 5 and still applicable in modern Java. This lesson focuses on lifecycle, shutdown policies, and coordinating the scheduler with the application's lifecycle.

After this lesson, you can:

1. Distinguish one-shot, fixed-rate, and fixed-delay tasks.
2. Understand the default policies of `ScheduledThreadPoolExecutor` during shutdown.
3. Choose how to handle existing delayed tasks and periodic tasks.
4. Use `shutdown()`, `awaitTermination()`, and `shutdownNow()` for their intended purposes.
5. Cancel `ScheduledFuture` and avoid retaining cancelled tasks in the queue too long.
6. Build a bounded graceful shutdown procedure.
7. Coordinate the scheduler with other executors, downstream resources, and application shutdown.

## 2. What Does ScheduledThreadPoolExecutor Manage?

`ScheduledThreadPoolExecutor` extends `ThreadPoolExecutor` and executes tasks that have an eligibility time to run. It can accept:

- One-shot tasks after a delay via `schedule(Runnable, delay, unit)` or `schedule(Callable, delay, unit)`.
- Repeating tasks at fixed time marks via `scheduleAtFixedRate(...)`.
- Repeating tasks with a rest interval measured from when the previous run finishes via `scheduleWithFixedDelay(...)`.

The scheduler uses an internal delay queue to hold tasks not yet due. This queue does not have a configurable capacity limit the way `ArrayBlockingQueue` does. Therefore, the number of scheduled tasks must be controlled at the application layer if load can grow continuously.

### 2.1. Three Task Types Have Different Lifecycles

| API | Semantics | Tracking Result |
| --- | --- | --- |
| `schedule(task, delay, unit)` | Runs once after a delay | Future completes after running, cancellation, or error |
| `scheduleAtFixedRate(task, initialDelay, period, unit)` | Schedules start times at a cadence of `period` | Future represents the periodic execution sequence |
| `scheduleWithFixedDelay(task, initialDelay, delay, unit)` | Waits for `delay` after the previous run finishes before running again | Future represents the periodic execution sequence |

For a periodic task, successive executions of that task itself **do not overlap**. If one run takes longer than the fixed-rate period, the next run may start late, yet does not run concurrently with the previous one. With fixed-delay, the rest interval is measured from when the previous execution finishes.

An unhandled exception escaping one periodic execution prevents subsequent runs. The periodic task's Future then completes abnormally; errors must be observed rather than assuming the scheduler retries automatically.

### 2.2. Not a Real-Time Scheduler

The delay of `schedule` is a relative duration before the task becomes eligible to run. It does not guarantee the task starts at an exact wall-clock time. Workers may be busy, the JVM may be under load, or the operating system may delay running the thread.

`scheduleAtFixedRate` likewise does not guarantee every start is spaced accurately by the real clock. Use the scheduler for background tasks with appropriate latency tolerances, not as a hard real-time mechanism.

## 3. Three Important Shutdown Policies

`ScheduledThreadPoolExecutor` provides properties controlling already-scheduled tasks when the executor receives `shutdown()`.

| Policy | API | Default | Meaning on Shutdown |
| --- | --- | --- | --- |
| Execute existing delayed tasks | `setExecuteExistingDelayedTasksAfterShutdownPolicy(boolean)` | `true` | If true, already-accepted delayed one-shot tasks can still run after shutdown when due; if false, cancel them |
| Continue existing periodic tasks | `setContinueExistingPeriodicTasksAfterShutdownPolicy(boolean)` | `false` | If true, existing periodic tasks continue running after shutdown; if false, cancel them |
| Remove cancelled tasks from queue immediately | `setRemoveOnCancelPolicy(boolean)` | `false` | If true, cancelled tasks are removed from the queue immediately; if false, they may remain in the queue until delay expires or purged |

These are three distinct policies:

- Delayed one-shot tasks answer **whether to run scheduled work that is not yet due**.
- Periodic tasks answer **whether to continue periodic execution sequences after shutdown**.
- Remove-on-cancel answers **whether cancelled entries are freed from the queue immediately**.

### 3.1. Default Behavior Must Be Clearly Understood

When using default policies and calling `shutdown()`:

- One-shot tasks already scheduled with remaining delay are still retained and can run when due.
- Existing periodic tasks will not continue running after shutdown; periodic executions are cancelled per default policy.
- The executor reaches terminated state only after permitted tasks have finished and other lifecycle conditions are met.

Consequently, a one-shot task with a 30-minute delay can cause `awaitTermination()` to wait a long time if the application calls `shutdown()` while keeping the default delayed-task policy.

If the application needs to stop quickly and no longer wants to run delayed tasks, set `setExecuteExistingDelayedTasksAfterShutdownPolicy(false)` before shutting down.

### 3.2. Periodic Tasks Stop by Default on Shutdown

`setContinueExistingPeriodicTasksAfterShutdownPolicy(false)` is the default. This suits most applications: once stopping begins, the scheduler stops triggering new cycles.

If set to `true`, periodic tasks continue to be scheduled after `shutdown()`. In that case, the scheduler may not terminate until each periodic task is cancelled or a stronger stop policy is applied. Only choose `true` when the system genuinely wants the scheduler to keep running after it stops accepting new tasks.

## 4. Configuring Policies Before Starting Shutdown

Policies should be decided when initializing the scheduler, based on application requirements.

Common configuration example for a service that needs a clean stop:

```java
import java.util.concurrent.ScheduledThreadPoolExecutor;

ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
scheduler.setRemoveOnCancelPolicy(true);
```

Meaning:

- One-shot tasks with remaining delay are cancelled when the scheduler shuts down.
- Periodic tasks do not continue running after shutdown.
- Cancelled tasks are removed from the queue immediately to reduce reference retention.
- Currently executing tasks still need to finish or respond to interrupts according to their lifecycle.

If business logic requires completing already-accepted one-shot tasks, you can keep the default delayed policy of `true` and set an appropriate shutdown timeout. There is no single configuration for every system; policies must match the business meaning of each task.

### 4.1. Set Policies Before Calling shutdown

Do not wait until the application has already started shutting down to change policies arbitrarily. Configure them during initialization so behavior is consistent and easy to test.

In particular, if the periodic policy is set to `true` and you forget to cancel periodic futures, the scheduler may keep operating and fail to terminate. Shutdown policies must be reviewed alongside the list of active periodic tasks.

## 5. shutdown(): Stop Accepting New Tasks and Finish Permitted Tasks

`shutdown()` is how to start an **orderly shutdown**:

- The scheduler stops accepting new tasks.
- Previously accepted tasks are handled according to shutdown policies.
- Currently running tasks are allowed to continue; `shutdown()` does not send interrupts to forcibly stop them.
- The method returns immediately without waiting for all tasks to finish.

Example:

```java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

ScheduledFuture<?> delayed = scheduler.schedule(
        () -> sendDailySummary(),
        5,
        TimeUnit.MINUTES);

scheduler.shutdown();
```

With the default delayed-task policy of `true`, `delayed` can still run after 5 minutes even though the scheduler has shut down. If the policy is set to `false`, this delayed task is cancelled on shutdown.

New tasks submitted after shutdown are rejected, typically with `RejectedExecutionException` per the default rejection handler.

### 5.1. shutdown() Does Not Mean All Tasks Have Stopped

After calling `shutdown()`, workers may still be:

- Executing a one-shot task.
- Finishing a currently running periodic task execution.
- Waiting for a permitted delayed task to become due.
- Performing cleanup or error handling before exiting.

To wait for termination, call `awaitTermination(timeout, unit)`.

## 6. awaitTermination(): Waiting for the Scheduler to Actually Terminate

`awaitTermination` blocks the calling thread until:

- The executor has terminated.
- The wait timeout expires.
- The waiting thread is interrupted.

The method returns `true` if the executor terminated, or `false` if a timeout occurred before termination. It can throw `InterruptedException`.

Example:

```java
scheduler.shutdown();

try {
    boolean stopped = scheduler.awaitTermination(
            10, TimeUnit.SECONDS);

    if (!stopped) {
        System.out.println("Scheduler is still terminating");
    }
} catch (InterruptedException interrupted) {
    scheduler.shutdownNow();
    Thread.currentThread().interrupt();
}
```

If the delayed-task policy is still `true` and there is a task with a delay longer than the timeout, `awaitTermination` may return `false`. This is not necessarily a deadlock; the scheduler is retaining a task permitted to run after shutdown.

### 6.1. Do Not Use awaitTermination Before shutdown

`awaitTermination` is not a command that initiates stopping. If the executor is still running normally and has no termination condition, waiting can last until the timeout without causing any lifecycle transition.

The standard sequence is:

```text
1. Ngừng nguồn gửi task mới.
2. Cấu hình/hủy các task theo chính sách.
3. Gọi shutdown().
4. Gọi awaitTermination(timeout, unit).
5. Nếu hết hạn, cân nhắc shutdownNow().
```

## 7. shutdownNow(): A Stronger Stop Attempt

`shutdownNow()` is a stronger stop request:

- Transitions the executor so it stops accepting/running new tasks.
- Attempts to interrupt currently executing workers.
- Removes unstarted tasks from the queue and returns a list of waiting tasks.
- Does not guarantee running tasks will terminate; tasks must cooperate with interrupts.

For a currently executing task, if its code does not check interrupts, is inside an API that does not support interrupts, or ignores `InterruptedException`, it may continue running.

The list returned by `shutdownNow()` contains unstarted task objects per the executor contract. Do not assume they have been durably persisted, automatically retried, or completed. If recovery after shutdown is needed, the application must store business identifiers and payloads separately.

### 7.1. shutdownNow() Does Not Replace Cancellation and Cleanup

A task sending a request, writing to a database, or holding resources can receive an interrupt mid-way. Interrupts do not automatically roll back side effects. Tasks need safe stopping points, timeouts, and cleanup; owners must track final state.

For a specific `ScheduledFuture`, you can call `cancel(true)` if you want to request interrupting the active run. Yet `cancel(true)` is also a cooperative request, not a forced thread termination.

## 8. Cancelling a Specific ScheduledFuture

It is not always necessary to stop the entire scheduler. One task can be cancelled:

```java
ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        this::refreshCache,
        0,
        1,
        TimeUnit.MINUTES);

// Khi không còn cần lịch refresh:
boolean cancelled = future.cancel(false);
```

Meaning:

- `cancel(false)` prevents subsequent executions; if the task is running, it does not request interrupting it.
- `cancel(true)` also allows attempting to interrupt the thread running the task.
- `isCancelled()` indicates whether the Future was cancelled per API state.
- `isDone()` indicates whether the Future has completed, been cancelled, or terminated abnormally.

With a periodic future, `get()` does not return a normal result after each run; it represents the entire periodic sequence and typically terminates only when cancelled or when a run throws an exception. If cancelled, `get()` throws `CancellationException`; if a run terminated abnormally, `get()` throws `ExecutionException`.

### 8.1. cancel(false) Does Not Wait for the Current Run to Finish

If a periodic task is running, `cancel(false)` does not interrupt it. The current run may finish; subsequent runs will not execute.

If you need confirmation that the task finished cleanup, you need a separate completion signal or to wait for executor termination. Future cancelled state alone does not prove all side effects and cleanup have ended.

## 9. remove-on-cancel: Avoiding Retaining Cancelled Tasks in the Queue

By default, a cancelled task may remain in the delayed work queue until the delay expires or the queue is purged. With tasks having very long delays and applications frequently cancelling schedules, the queue can retain references to many unneeded tasks.

Enable:

```java
scheduler.setRemoveOnCancelPolicy(true);
```

When enabled, cancelled tasks are removed from the queue immediately. This is a useful choice for schedulers with many timeout schedules, reminder schedules, or frequently replaced tasks.

If the policy is not enabled, `purge()` can be used to remove cancelled Futures from the queue at appropriate moments:

```java
future.cancel(false);
scheduler.purge();
```

`purge()` may have to traverse the queue, so it should not be called too frequently on hot paths. For applications with frequent cancellations, `setRemoveOnCancelPolicy(true)` is usually simpler.

**Note:** remove-on-cancel only manages cancelled entries in the queue. It does not bound the total number of newly accepted tasks and does not replace admission control.

## 10. Periodic Tasks and Shutdown

The two periodic APIs have different timing semantics yet share the same periodic shutdown policy.

### 10.1. Fixed-Rate

```java
ScheduledFuture<?> fixedRate = scheduler.scheduleAtFixedRate(
        this::refreshMetrics,
        0,
        10,
        TimeUnit.SECONDS);
```

Starts are scheduled at a 10-second cadence. If one run extends beyond 10 seconds, the next run may start late after the previous one finishes; they do not overlap.

On shutdown:

- By default, `continueExistingPeriodicTasksAfterShutdownPolicy` is `false`, so the periodic sequence stops.
- If set to `true`, runs continue after shutdown until cancelled or the executor stops by other means.
- If a run throws an unhandled exception, subsequent runs are suppressed even if the shutdown policy permits continuing.

### 10.2. Fixed-Delay

```java
ScheduledFuture<?> fixedDelay = scheduler.scheduleWithFixedDelay(
        this::pollRemoteStatus,
        0,
        10,
        TimeUnit.SECONDS);
```

The 10-second interval is measured from when the previous run finishes until the next starts.

On shutdown, the periodic policy still applies: by default subsequent runs do not continue. If the current run is executing when `shutdown()` is called, it can complete normally; `shutdownNow()` attempts to interrupt the worker.

### 10.3. Do Not Let Exceptions Make Schedules Disappear Silently

A periodic task throwing an unchecked exception can prevent subsequent runs from executing. You can wrap business logic to log errors and decide whether to continue:

```java
Runnable guardedRefresh = () -> {
    try {
        refreshCache();
    } catch (RuntimeException failure) {
        logger.error("Scheduled refresh failed", failure);
        // Chính sách ứng dụng: tiếp tục chu kỳ sau nếu lỗi có thể phục hồi.
    }
};
```

Do not catch every `Throwable` and ignore it. Critical JVM errors should not be masked. If a task needs retries, define retry/backoff explicitly instead of accidentally creating an unbounded error loop.

## 11. Graceful Shutdown for a Real Application

A service shutdown procedure typically has these steps:

1. **Stop ingress:** stop accepting new requests or events that could generate more work.
2. **Stop schedule producers:** decide to stop periodic tasks and triggers creating new jobs.
3. **Choose delayed policy:** finish pending one-shot tasks or cancel tasks not yet due.
4. **Call shutdown:** ask the executor to stop in an orderly manner.
5. **Wait with a timeout:** use `awaitTermination`.
6. **Escalate:** if timed out, call `shutdownNow()` and handle unstarted tasks.
7. **Final wait/observation:** verify workers exited and log unfinished tasks.
8. **Close dependent resources:** database clients, HTTP clients, connection pools, and services used by tasks.

The exact order depends on architecture. If the scheduler only triggers tasks on another executor, stop the scheduler first so it emits no more tasks, and only then shut down the processing executor. If scheduled tasks use downstream resources, close resources only after running tasks have finished or been handled according to timeout policies.

### 11.1. Graceful Shutdown Helper Example

```java
import java.util.List;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

static void stopScheduler(ScheduledThreadPoolExecutor scheduler) {
    // Ví dụ service này bỏ qua các delayed one-shot chưa đến hạn.
    scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);

    // Không tiếp tục periodic task sau khi service bắt đầu dừng.
    scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);

    // Giải phóng entry của task bị hủy khỏi queue ngay.
    scheduler.setRemoveOnCancelPolicy(true);

    scheduler.shutdown();

    try {
        if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
            List<Runnable> notStarted = scheduler.shutdownNow();

            // Ứng dụng thật cần ghi nhận/recover các task nghiệp vụ này.
            System.err.println("Tasks not started: " + notStarted.size());

            if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("Scheduler did not terminate in time");
            }
        }
    } catch (InterruptedException interrupted) {
        List<Runnable> notStarted = scheduler.shutdownNow();
        System.err.println("Shutdown interrupted; pending: " + notStarted.size());
        Thread.currentThread().interrupt();
    }
}
```

The helper illustrates a service-stopping policy: drop un-due delayed tasks and stop periodic cycles. If business logic requires completing accepted delayed tasks, do not set the delayed policy to `false`; instead, design timeouts appropriate for remaining delays and the application shutdown SLA.

When the thread calling the helper is interrupted, the helper calls `shutdownNow()` and then restores interrupt status. If the application needs to keep waiting after being interrupted, there must be a dedicated policy; never silently clear the signal.

## 12. Scheduled Tasks Calling Another Executor: Two Separate Lifecycles

A scheduler often acts only as a trigger while heavy work is dispatched to another executor:

```java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(1);

ExecutorService workerPool = Executors.newFixedThreadPool(4);

scheduler.scheduleWithFixedDelay(
        () -> workerPool.execute(this::performBatch),
        0,
        1,
        TimeUnit.MINUTES);
```

In this pattern, the scheduled task finishes right after calling `workerPool.execute`. Therefore:

- Scheduler termination only proves scheduler triggers have finished.
- It does not prove every batch submitted to `workerPool` has completed.
- Shut down the scheduler first to stop emitting new batches.
- Then shut down the worker pool and wait for workers to finish.
- If the worker pool is shut down before the scheduler stops, a trigger may attempt to submit a task and get rejected.

Procedure:

```text
1. Ngừng nguồn tạo yêu cầu mới.
2. Shutdown scheduler để dừng trigger.
3. Await scheduler termination.
4. Shutdown worker pool để hoàn tất batch đã nhận.
5. Nếu quá hạn, shutdownNow và xử lý batch chưa bắt đầu.
6. Đóng tài nguyên mà batch sử dụng.
```

If the scheduled task needs to know a batch finished before scheduling the next run, use an appropriate coordination mechanism; do not assume successful submission means the batch has completed.

## 13. Configuring Core Threads and Queue in the Scheduler

`ScheduledThreadPoolExecutor` has `corePoolSize` as its number of core workers. Its internal delay queue is unbounded in configurable capacity.

Points to remember:

- `maximumPoolSize` usually has no useful effect because the scheduler uses an unbounded delayed queue.
- Increasing `maximumPoolSize` is not the usual way to increase scheduler capacity; consider core pool size and task duration.
- Setting core size to 0 or enabling `allowCoreThreadTimeOut(true)` is generally discouraged, as it can leave no threads available to process tasks when they become due.
- A long-running periodic task can occupy a worker; other tasks need remaining workers or must wait.
- Adding workers does not fix dependency deadlocks, exhausted downstream resources, or infinitely running tasks.

If scheduled tasks only act as quick triggers handing work off to another executor, the scheduler should usually have a small, appropriate worker count. If tasks directly perform long blocking work, size based on concurrent tasks, latency, and held resources.

### 13.1. A Large Queue Is Not Backpressure

The delayed queue does not provide bounded capacity to reject new schedules by count. If an API continuously schedules millions of timeouts or future one-shot tasks, the queue can hold many objects and put pressure on the heap.

Applications should:

- Limit the number of active schedules per tenant or task type.
- Cancel old schedules when replaced.
- Enable remove-on-cancel if cancellations are frequent.
- Monitor pending task counts and task age.
- Persist long-term schedules in a durable system if counts or horizons exceed the scope of an in-memory scheduler.

## 14. Tracking Errors and Task Status

`ScheduledFuture` lets you observe a specific task:

```java
if (future.isCancelled()) {
    // Task đã bị hủy.
} else if (future.isDone()) {
    // Task hoàn tất hoặc kết thúc bất thường.
}
```

For a one-shot task, call `get()` after completion to get the result or receive `ExecutionException`. For a periodic task, `get()` normally waits until the sequence is cancelled or terminates abnormally.

One easily overlooked detail: `ScheduledThreadPoolExecutor` wraps tasks in a Future. Task exceptions are usually stored in the Future rather than escaping directly from the worker's `run()`. Therefore, `afterExecute(Runnable, Throwable)` may receive `Throwable == null` even when a scheduled task failed. For observability, keep the `ScheduledFuture`, check its status, and read the cause via `get()` once finished.

Metrics to monitor:

- Number of pending scheduled tasks and active periodic tasks.
- Cancelled task count and cancellation rate.
- Delay from when a task becomes eligible to when execution starts.
- Execution duration of each task and failure counts.
- Graceful shutdown duration and number of unstarted tasks after `shutdownNow`.
- Number of rejections when triggers dispatch tasks to a downstream executor.

Do not use a single queue-size number as proof that tasks completed; distinguish waiting, running, cancelled, and completed tasks.

## 15. Common Mistakes When Stopping a Scheduler

| Misconception/Practice | Consequence | Fix |
| --- | --- | --- |
| Calling `shutdown()` means every task stops immediately | Delayed tasks may still run by default; running tasks continue | Choose shutdown policies and await termination |
| Forgetting delayed-task policy defaults to `true` | Long-delayed tasks can prolong shutdown duration | Set `false` if business logic allows dropping un-due tasks |
| Setting periodic policy to `true` without cancelling futures | Scheduler may fail to terminate | Keep `false` or explicitly manage cancelling periodic tasks |
| Calling `awaitTermination()` before `shutdown` | Only waits; never initiates stopping | Call `shutdown` first |
| Thinking `shutdownNow()` forcibly terminates tasks | Tasks ignoring interrupts keep running | Cooperative cancellation and timeouts |
| Thinking a cancelled Future means cleanup finished | Task may still be unwinding/cleaning up | Use a separate completion signal if needed |
| Cancelling tasks without enabling remove-on-cancel | Long-delayed tasks may stay retained in the queue | Enable `setRemoveOnCancelPolicy(true)` or `purge` |
| Shutting down the worker pool before the scheduler | Still-running triggers may submit to a stopped executor | Stop the producer first, then stop the processing executor |
| Scheduler terminated means downstream batches are finished | Triggers only submit tasks and return | Await the downstream executor's lifecycle separately |
| Periodic task throws an exception without monitoring | Subsequent runs are suppressed | Keep the Future, log, and define retries |
| Using `maximumPoolSize` to scale the scheduler | Unbounded delay queue makes max generally unhelpful | Adjust core size and isolate workloads |
| Treating the scheduler as a durable scheduling system | In-memory tasks are lost when the process stops/crashes | Persist business schedules in an appropriate system |

## 16. Self-Evaluation Exercises

### Exercise 1. Default Delayed One-Shot

A task is scheduled with a 20-minute delay. The application calls `shutdown()` immediately afterward while keeping default policies. Can the task run? Can `awaitTermination(5, MINUTES)` return `false`?

**Answer:** Yes, the already-accepted task can run when due because delayed-task policy defaults to `true`. With 15 minutes remaining before the task is due, awaiting 5 minutes may time out and return `false`.

### Exercise 2. Default Periodic Task

A `scheduleAtFixedRate` task is running. The application calls `shutdown()`. Will subsequent runs continue?

**Answer:** Not under default policy, because continue-existing-periodic policy defaults to `false`. The current execution may finish; the periodic sequence stops.

### Exercise 3. Enabling Periodic Continuation

If `setContinueExistingPeriodicTasksAfterShutdownPolicy(true)` is set and then `shutdown()` is called, what can happen to termination?

**Answer:** Existing periodic tasks continue running after shutdown. If they are not cancelled, the scheduler may fail to terminate and `awaitTermination` may wait until timeout.

### Exercise 4. cancel(false)

A periodic task is running and receives `cancel(false)`. Is it interrupted immediately?

**Answer:** No. The current run may continue to completion; subsequent runs are prevented. Use `cancel(true)` if you want to try interrupting the active run, though the task must still cooperate.

### Exercise 5. remove-on-cancel

An application creates tens of thousands of one-hour timeouts; many are cancelled after a few seconds. Why consider enabling remove-on-cancel?

**Answer:** If not enabled, cancelled tasks may remain in the queue until their delay expires or a purge runs, continuing to hold references. Enable the policy to remove them immediately and reduce heap retention.

### Exercise 6. Two Executors

Every minute, a scheduler submits a batch to a worker pool and finishes the trigger. After the scheduler terminates, can you conclude all batches have completed?

**Answer:** No. The scheduler manages only triggers. You must shut down and await the worker pool separately to know batches have finished.

### Exercise 7. shutdownNow

After `shutdownNow()`, a running task ignores interrupts. Can you confirm the worker has terminated?

**Answer:** No. `shutdownNow` only attempts to interrupt. The task must respond to interrupts or exit naturally; you must await termination and have a policy for non-stopping tasks.

## 17. Pre-Release Lifecycle Checklist

1. Have one-shot, fixed-rate, and fixed-delay tasks been classified?
2. Which delayed tasks need to run after the application stops accepting work?
3. Do periodic tasks stop by default or have special continuation requirements?
4. Have delayed/periodic shutdown policies been explicitly set?
5. Do cancelled tasks need remove-on-cancel to free the queue?
6. Are `ScheduledFuture`s retained to cancel and observe tasks?
7. Are exceptions that would cause periodic tasks to be suppressed handled?
8. Does graceful shutdown call `shutdown` followed by `awaitTermination` with a timeout?
9. On timeout, are `shutdownNow` and interrupts handled properly?
10. Are unstarted business tasks persisted/recovered if durability is required?
11. If the scheduler submits to another executor, is the scheduler stopped before the worker pool?
12. Are downstream tasks awaited and resources closed in the proper order?
13. Are queue, delay, execution time, rejections, and shutdown duration monitored?
14. Has shutdown been tested with long delayed tasks, running periodic tasks, cancelled tasks, and tasks unresponsive to interrupts?

## 18. References

- [Java SE 25 API — `ScheduledThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledThreadPoolExecutor.html): scheduling semantics, shutdown policies, remove-on-cancel, and lifecycle.
- [Java SE 25 API — `ScheduledExecutorService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html): `schedule`, `scheduleAtFixedRate`, and `scheduleWithFixedDelay`.
- [Java SE 25 API — `ScheduledFuture`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledFuture.html): Future for a scheduled task.
- [Java SE 25 API — `ExecutorService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): `shutdown`, `shutdownNow`, and `awaitTermination`.
- [Java SE 25 API — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): worker lifecycle, queue, shutdown, and rejection.

**Key Takeaways:** Scheduler lifecycle depends on task types and three policies: whether delayed tasks run after shutdown, whether periodic tasks continue, and whether cancelled tasks are removed from the queue immediately. Stop work producers, choose policies per business requirements, call `shutdown()`, and wait with a timeout; use `shutdownNow()` only as an interrupt attempt. If the scheduler triggers another executor, manage and await both lifecycles separately.
