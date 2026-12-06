# ScheduledFuture and Canceling Scheduled Tasks

## 1. What Problem Does ScheduledFuture Solve?

Java applications often need to perform work after a time interval or repeat on a schedule: refreshing caches, checking service health, sending reports, cleaning up expired data, or retrying a temporarily failed operation.

Java provides `ScheduledExecutorService` to schedule tasks. Each time a schedule is submitted, the API returns a `ScheduledFuture<V>`, allowing the caller to track status, wait for a result (for one-shot tasks), read remaining time, and **cancel the schedule when it is no longer needed**.

Example:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);

ScheduledFuture<?> scheduled = scheduler.schedule(
        () -> refreshCache(),
        5,
        TimeUnit.SECONDS
);

// Khi không cần lịch nữa:
scheduled.cancel(false);
```

`ScheduledFuture` is an important interface because it combines two capabilities:

- `Future<V>`: track completion, retrieve results, check state, and cancel.
- `Delayed`: represent work eligible for execution only after a delay time; remaining time can be queried via `getDelay`.

This lesson focuses on `ScheduledFuture`, the two types of repeating schedules, how to cancel tasks, and lifecycle policies of `ScheduledThreadPoolExecutor`. This API has existed since Java 5 and is still used in modern Java; the content also distinguishes waiting timeouts, cancellation, and actual task termination.

## 2. Basic Scheduling APIs

`ScheduledExecutorService` has three main groups of methods:

| Method | Purpose | Result |
|---|---|---|
| `schedule(Runnable, delay, unit)` | Run once after a delay | `ScheduledFuture<?>` |
| `schedule(Callable<V>, delay, unit)` | Run once after a delay and return a result | `ScheduledFuture<V>` |
| `scheduleAtFixedRate(...)` | Run repeatedly on a fixed-time cadence | `ScheduledFuture<?>` |
| `scheduleWithFixedDelay(...)` | Run repeatedly, waiting an interval after the previous run finishes | `ScheduledFuture<?>` |

One-shot schedule example:

```java
ScheduledFuture<String> future = scheduler.schedule(
        () -> "cache refreshed",
        3,
        TimeUnit.SECONDS
);

String result = future.get();
```

`Callable` returns a value, so `get()` receives the result. With `Runnable`, `get()` returns `null` if the task completes normally.

Repeating schedule example:

```java
ScheduledFuture<?> periodic = scheduler.scheduleAtFixedRate(
        () -> collectMetrics(),
        0,
        10,
        TimeUnit.SECONDS
);
```

A repeating schedule does not return a new result after each run. `ScheduledFuture<?>` represents **the entire periodic schedule**, allowing you to check state and cancel subsequent runs.

### 2.1. Rules on Delay, Period, and Delay Between Runs

- For one-shot schedules and the initial delay of periodic schedules, a delay of 0 or negative is treated as a request to execute as soon as possible.
- The period of fixed-rate and the delay between runs of fixed-delay must be greater than 0.
- A non-positive periodic period or delay causes `IllegalArgumentException`.
- Reaching the end of a delay only means the task is eligible to run; it may still have to wait for a worker.

Therefore, do not pass a period of 0 to request continuous execution. If you need to run again right after completion, design a bounded loop or rescheduling mechanism with clear cancellation.

## 3. ScheduledFuture Extends Future and Delayed

The `ScheduledFuture<V>` interface extends:

```java
public interface ScheduledFuture<V>
        extends Delayed, Future<V> {
}
```

This is an abbreviated signature to illustrate the inheritance relationship.

From `Future<V>`, we have:

- `get()`: wait for the result.
- `get(timeout, unit)`: wait for at most the specified duration.
- `cancel(mayInterruptIfRunning)`: request cancellation.
- `isCancelled()`: check whether it has been cancelled.
- `isDone()`: check whether it has finished per the Future contract.

From `Delayed`, we have:

- `getDelay(unit)`: remaining time until the task becomes eligible to run.
- `compareTo(Delayed)`: compare delay times to support delayed queue structures.

Example:

```java
long remainingMs = scheduled.getDelay(TimeUnit.MILLISECONDS);
System.out.println("Còn khoảng " + remainingMs + " ms");
```

`getDelay` is the remaining time observed at the moment of the call, not a guarantee that the task will start exactly when the countdown reaches 0. The scheduler still depends on available workers, OS scheduling, runtime of other tasks, and machine load.

## 4. Distinguishing One-Shot Schedules and Periodic Schedules

One-shot schedule:

```java
ScheduledFuture<?> once = scheduler.schedule(
        () -> sendReminder(),
        30,
        TimeUnit.SECONDS
);
```

The task is scheduled once after a delay. Upon completion, the Future finishes; if it fails, the Future completes abnormally.

Periodic schedule:

```java
ScheduledFuture<?> repeated = scheduler.scheduleWithFixedDelay(
        () -> refreshSnapshot(),
        0,
        1,
        TimeUnit.MINUTES
);
```

The task executes multiple times until cancelled, the executor stops continuing schedules per shutdown policy, or one run terminates abnormally. For a periodic task, an unhandled exception prevents subsequent runs.

Do not interpret state in the same way for both types:

- A one-shot task's Future can complete normally and return a result.
- A periodic task's Future normally remains incomplete while the schedule keeps operating; it ends when cancelled or when an execution fails.

## 5. scheduleAtFixedRate: Keeping Cadence by Scheduled Time

`scheduleAtFixedRate(command, initialDelay, period, unit)` schedules runs on a fixed cadence. Scheduled marks take the form:

```text
t0 = thời điểm bắt đầu + initialDelay
t1 = t0 + period
t2 = t1 + period
t3 = t2 + period
...
```

Example:

```java
ScheduledFuture<?> metrics = scheduler.scheduleAtFixedRate(
        () -> collectMetrics(),
        0,
        10,
        TimeUnit.SECONDS
);
```

The goal is to maintain a 10-second cadence between **scheduled start times**, not to wait 10 seconds after the previous run finishes.

If a run takes 3 seconds and the period is 10 seconds, the next run can start near the next scheduled time. If a run takes 13 seconds, the next run is late; the scheduler does not overlap two runs of the same periodic task. After the current run finishes, the next run may start early to catch up with the schedule, rather than always waiting a full additional 10 seconds.

Illustrative diagram:

```text
Period = 10 giây, task mất 3 giây:

Thời điểm: 0        10       20       30
          |---------|--------|--------|
Chạy:     [###]     [###]    [###]    [###]

Task mất 13 giây:

Thời điểm dự kiến: 0        10       20       30
                   |---------|--------|--------|
Chạy thực tế:      [#############][#############]
                                   ^
                         Không chạy chồng; lần kế
                         tiếp bắt đầu khi lần trước xong
```

`scheduleAtFixedRate` fits work requiring a periodic sampling or checking cadence. However, if a task frequently runs longer than its period, it may run almost continuously without meaningful rest intervals.

## 6. scheduleWithFixedDelay: Waiting After the Previous Run Finishes

`scheduleWithFixedDelay(command, initialDelay, delay, unit)` calculates the waiting period **from when the previous run finishes** to the next start time.

If the execution duration is `E` and the delay is `D`, the spacing between two starts is approximately:

```text
Start-to-start interval = E + D
```

Example:

```java
ScheduledFuture<?> cleanup = scheduler.scheduleWithFixedDelay(
        () -> cleanExpiredRecords(),
        0,
        5,
        TimeUnit.MINUTES
);
```

If data cleanup takes 40 seconds and the delay is 5 minutes, the next run starts about 5 minutes after the previous cleanup finishes. If runtime increases to 2 minutes, the spacing between two starts increases accordingly.

Comparison:

| Criterion | Fixed rate | Fixed delay |
|---|---|---|
| Reference point | Scheduled start time | Previous completion time |
| Cadence | Tries to keep schedule cadence | Keeps a rest interval after each run |
| When task runs long | May start the next run right after the current finishes if overdue | Still waits the full delay after finishing |
| Suitable for | Sampling, periodic cadence, cadence-based sync | Cleanup, polling needing rest, work avoiding bursts |

Neither allows executions of **the same periodic task** to overlap in `ScheduledThreadPoolExecutor`. Choose the style based on business requirements, not merely by method name.

## 7. Two Periodic Runs Do Not Overlap and Have a Memory Relationship

By the `ScheduledExecutorService` contract, successive runs of the same periodic task do not overlap. Effects of the previous run happen-before effects of the next run, even when runs are executed by different threads.

This is useful when a task maintains internal state updated by only one run at a time:

```java
final class MetricsCollector implements Runnable {
    private long samples;

    @Override
    public void run() {
        samples++;
        publish(samples);
    }

    private void publish(long count) {
        System.out.println("samples = " + count);
    }
}
```

If the same `MetricsCollector` instance is registered as one periodic task, two calls to `run()` for that schedule will not run concurrently. The memory relationship between executions also ensures the next run sees updates from the previous run.

However, if this object is also read or written concurrently by other threads, separate synchronization is still needed. The non-overlap rule applies only to executions of **one periodic task**, not automatically locking every access to the object across the entire application.

## 8. Cancelling a Schedule with ScheduledFuture.cancel()

`cancel(boolean mayInterruptIfRunning)` requests cancellation of the Future:

```java
boolean cancelled = scheduled.cancel(false);

if (cancelled) {
    System.out.println("Đã chấp nhận yêu cầu hủy");
}
```

Meaning:

- If the task has not started, successful cancellation prevents the task from running.
- If the task is running and the parameter is `false`, no interrupt is sent; the current run may continue.
- If the parameter is `true`, the implementation may send an interrupt to the thread executing the task.
- With a periodic task, cancellation prevents subsequent runs; if currently running, the impact on the current run depends on the interrupt parameter.
- If the Future has already finished or been cancelled, `cancel` may return `false`.

`cancel` is not a command that forcibly terminates a thread. It changes the Future's state and, when requested, sends an interrupt signal. The task must cooperate with interrupts if the currently running execution needs to stop.

## 9. cancel(false) and cancel(true)

| Invocation | If task has not run yet | If task is currently running |
|---|---|---|
| `cancel(false)` | Prevents starting if cancellation succeeds | Does not request interrupt; task may continue |
| `cancel(true)` | Prevents starting if cancellation succeeds | May send an interrupt to the worker |

Example of a task that can respond to interrupts:

```java
Runnable polling = () -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            pollRemoteStatus();
            Thread.sleep(1_000);
        }
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    } finally {
        releasePollingResources();
    }
};

ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        polling, 0, 5, TimeUnit.SECONDS);

// Khi không cần polling nữa:
future.cancel(true);
```

When `cancel(true)` interrupts a thread inside `Thread.sleep`, `sleep` throws `InterruptedException`. The task restores the interrupt status and exits; the `finally` block releases resources.

If `pollRemoteStatus()` is not interruptible and takes a long time, the task may continue until it returns and checks the stop signal. Therefore, cancellation must be designed into task logic, not just called from outside with `cancel(true)`.

## 10. A Cancelled Future Does Not Prove the Worker Has Physically Stopped

Two states must be distinguished:

1. **Future state:** the caller cancelled successfully; `isCancelled()` and `isDone()` may return `true`.
2. **Execution state:** the running thread may still not have exited if the task ignores interrupts or is inside an uninterruptible operation.

Example:

```java
Runnable ignoresInterrupt = () -> {
    while (true) {
        doCpuWork();
        // Cố tình không kiểm tra interrupt.
    }
};

ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        ignoresInterrupt, 0, 1, TimeUnit.SECONDS);

future.cancel(true);
System.out.println(future.isCancelled()); // true nếu hủy thành công
```

The Future can be marked cancelled, yet the uncooperative CPU loop keeps running. This example deliberately demonstrates behavior you should not implement; a real task must have cancellation points and a clear exit path.

**Do not use `isDone()` or `isCancelled()` as the sole proof that resources have been released.** If you need confirmation that cleanup finished, design a separate completion signal or wait for the worker/task to finish using an appropriate protocol.

## 11. Waiting Timeout Differs from Schedule Cancellation

`get(timeout, unit)` limits how long the caller waits for a result. If the time expires, it throws `TimeoutException` without automatically calling `cancel`.

```java
try {
    String result = oneShot.get(500, TimeUnit.MILLISECONDS);
    System.out.println(result);
} catch (TimeoutException ex) {
    // Caller ngừng chờ; task có thể vẫn đang chạy.
}
```

If you want to cancel after a timeout:

```java
try {
    String result = oneShot.get(500, TimeUnit.MILLISECONDS);
    use(result);
} catch (TimeoutException ex) {
    oneShot.cancel(true); // Hành động hủy riêng biệt.
}
```

Do not confuse three concepts:

- **Delay:** time before the task becomes eligible to run.
- **Timeout:** maximum time a caller waits for an operation.
- **Cancellation:** request to terminate the Future and prevent future runs.

A schedule with a 10-minute delay is not a 10-minute timeout; it is the earliest time the task is triggered. If a caller waits on the Future with a 1-second timeout, the task may still remain waiting in the schedule after the caller receives `TimeoutException`.

## 12. States of ScheduledFuture

Status methods:

```java
boolean done = future.isDone();
boolean cancelled = future.isCancelled();
```

How to interpret:

| State | `isDone()` | `isCancelled()` |
|---|---:|---:|
| One-shot waiting for delay or running | false | false |
| One-shot completed normally | true | false |
| One-shot ended with an exception | true | false |
| One-shot cancelled | true | true |
| Periodic task continuing its schedule | false | false |
| Periodic task cancelled | true | true |
| Periodic task hit an exception and stopped repeating | true | false |

With an active periodic task, calling `get()` usually waits indefinitely because the schedule has no normal completion result. It only ends via cancellation or an exception. If using `get(timeout)`, the caller may receive `TimeoutException` while the schedule continues.

If you need to observe a periodic task, use `isDone()`, `isCancelled()`, scheduler metrics, and business state; do not call unbounded `get()` on a schedule that is still running.

## 13. Exceptions in a Periodic Task Prevent Subsequent Runs

For a periodic schedule, if one execution throws an unhandled exception, subsequent runs will be suppressed (will not continue). The Future terminates abnormally; `get()` will throw `ExecutionException` if the caller retrieves the result later.

Risky example:

```java
ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        () -> refreshCache(),
        0,
        30,
        TimeUnit.SECONDS
);
```

If `refreshCache()` throws an unchecked exception, the periodic schedule can stop after the first failure. Do not assume the scheduler automatically skips the exception and runs again on the next cycle.

If business requirements demand continuing after recoverable errors, catch the exact exception type inside the task, record metrics, and apply a clear retry/backoff policy:

```java
Runnable safeRefresh = () -> {
    try {
        refreshCache();
    } catch (RecoverableRefreshException ex) {
        recordFailure(ex);
        // Chính sách tiếp tục được quyết định rõ tại đây.
    }
};
```

Do not catch `Throwable` and swallow all errors. Critical errors such as `OutOfMemoryError` or VM errors should not be hidden by an "always continue" wrapper.

## 14. Retrieving Error Status of ScheduledFuture

For a one-shot task, you can call `get()` to receive the result or exception:

```java
try {
    Result result = oneShot.get();
    process(result);
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    reportTaskFailure(cause);
} catch (CancellationException ex) {
    recordCancellation();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
}
```

For a periodic task, `get()` does not return after each run. If the task is still active, it keeps waiting; if a run fails and the Future terminates abnormally, `get()` throws `ExecutionException`. If the schedule was cancelled, `get()` throws `CancellationException`.

Therefore, to monitor periodic task errors:

- Save `ScheduledFuture<?>` when registering the schedule.
- Check `isDone()` to detect when a schedule ended unexpectedly.
- When `isDone()` is true and it is not an intentional cancellation, call `get()` to retrieve the exception.
- Record schedule status in metrics or a health check system.
- Create a new schedule in a controlled manner if business rules allow restarting.

Do not call `get()` directly from the scheduler thread executing that task itself; it can self-block the worker and delay other schedules.

## 15. ScheduledThreadPoolExecutor and remove-on-cancel

`Executors.newScheduledThreadPool(n)` creates a scheduler with a configured number of core workers. The standard implementation is `ScheduledThreadPoolExecutor`.

```java
ScheduledThreadPoolExecutor scheduler =
        (ScheduledThreadPoolExecutor)
                Executors.newScheduledThreadPool(4);
```

An important policy:

```java
scheduler.setRemoveOnCancelPolicy(true);
```

By default, a cancelled delayed task may remain in the delayed work queue until its delay expires. In applications that create and cancel very many long-delay schedules, cancelled tasks can retain references to objects and cause unnecessary memory retention.

When `setRemoveOnCancelPolicy(true)` is enabled, cancelled tasks are removed from the queue immediately. If this policy is not enabled, `purge()` can be called periodically to remove cancelled tasks from the queue.

Example:

```java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

scheduler.setRemoveOnCancelPolicy(true);

ScheduledFuture<?> future = scheduler.schedule(
        () -> expireSession(),
        1,
        TimeUnit.HOURS
);

future.cancel(false);
```

This policy is especially helpful when an application frequently creates timeout schedules for sessions/requests and then cancels them when requests finish early.

## 16. Shutdown Policies of ScheduledThreadPoolExecutor

When the executor shuts down, you must decide whether already-accepted schedules continue.

Two important policies:

```java
scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
```

| Policy | Default Value | Meaning |
|---|---:|---|
| `executeExistingDelayedTasksAfterShutdownPolicy` | true | Scheduled delayed one-shot tasks may continue running after `shutdown()` |
| `continueExistingPeriodicTasksAfterShutdownPolicy` | false | Periodic tasks do not continue running after `shutdown()` |

If the execute-delayed default of `true` is kept, a one-shot task with a long delay scheduled before shutdown can keep the executor from terminating until the task runs or the policy is changed.

If you want to drop delayed one-shot tasks that are not yet due upon shutdown, set the policy to `false`. If continue-periodic is enabled as `true`, repeating schedules can continue after shutdown and prevent the executor from terminating until they are cancelled or the policy is changed.

`shutdownNow()` attempts to interrupt running workers and returns tasks that have not started. It does not guarantee running tasks stop immediately; tasks must cooperate with interrupts.

### 16.1. Explicit Lifecycle Example

```java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

scheduler.setRemoveOnCancelPolicy(true);
scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);

ScheduledFuture<?> periodic = scheduler.scheduleAtFixedRate(
        () -> collectMetrics(),
        0,
        10,
        TimeUnit.SECONDS
);

// Khi ứng dụng đóng:
periodic.cancel(false);
scheduler.shutdown();

try {
    if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
        scheduler.shutdownNow();
    }
} catch (InterruptedException ex) {
    scheduler.shutdownNow();
    Thread.currentThread().interrupt();
}
```

In a real application, place the shutdown block in the application's lifecycle hook and handle `InterruptedException` by restoring the interrupt status. Do not create a new scheduler per request and forget it; the scheduler should be managed according to the component/service lifecycle.

## 17. Core Pool Size of ScheduledThreadPoolExecutor

`ScheduledThreadPoolExecutor` is built around core workers and an unbounded delayed queue. Because this queue does not reject tasks based on a fixed capacity, `maximumPoolSize` is not a useful tool for expanding the scheduler like a `ThreadPoolExecutor` with a bounded queue.

Points to remember:

- `corePoolSize` determines the number of workers the scheduler normally uses.
- `maximumPoolSize` has no significant practical effect with an unbounded delayed queue.
- Use `setCorePoolSize` if you need to adjust the worker count.
- Do not arbitrarily set core pool size to 0 or enable `allowCoreThreadTimeOut(true)`; the scheduler may end up with no workers to run tasks when they become due.
- A long-running task can occupy a worker and make other due tasks wait.

```java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(3);

// Điều chỉnh số worker scheduler.
scheduler.setCorePoolSize(5);
```

If a periodic schedule has heavy processing, it can slow down other schedules in a small scheduler. You can offload heavy processing to a dedicated executor, yet understand that if the periodic Runnable only submits work and finishes immediately, the submitted jobs can overlap on the second executor. The scheduler's non-overlap rule covers only the scheduled Runnable body itself, not tasks delegated elsewhere.

## 18. Ordering of Tasks with the Same Due Time

`ScheduledThreadPoolExecutor` uses a delayed queue to pick due tasks. Tasks with identical trigger times are enabled in FIFO order based on submission order. This helps understand behavior when multiple tasks are scheduled with the same delay.

However:

- There is no real-time guarantee that tasks start at the exact nanosecond requested.
- A worker may be busy with another task.
- Tasks with the same due time may have to wait for a worker.
- The runtime of a prior task affects when a subsequent task actually starts.
- The scheduler does not guarantee strict fairness across all groups of tasks beyond the ordering rules published by the API.

If business order matters, express that order explicitly in data or the processing pipeline; do not rely on high-resolution system timing to differentiate two tasks.

## 19. Delays Are Not a Real-Time System

`ScheduledExecutorService` guarantees a task is not executed before its delay has elapsed according to contract, yet does not guarantee the task starts at the exact scheduled time.

Actual latency is influenced by:

- Busy workers.
- Other long-running tasks.
- CPU and OS thread scheduling.
- GC pauses.
- JVM and downstream load.
- Execution time of the task itself.

Therefore, using the scheduler for polling, refreshing, cleanup, and background maintenance is appropriate; do not use it as a hard real-time controller for systems with strict microsecond/millisecond deadlines.

If a task must call an external service, configure timeouts for HTTP/database separately. Cancelling `ScheduledFuture` does not necessarily cancel an I/O request already sent down to the underlying library.

## 20. Common Mistakes When Controlling Schedules

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking `get(timeout)` automatically cancels the schedule | The task may still continue | Call `cancel` if policy requires cancellation |
| Calling `cancel(true)` and assuming the worker definitely stops | The task may ignore interrupts | Design cooperative cancellation |
| Calling `get()` on a running periodic Future | Caller waits indefinitely | Use `isDone`/metrics or timed get |
| Periodic task throws an exception | Subsequent runs are suppressed | Handle recoverable errors inside the task |
| Cancelling many long-delay schedules without remove-on-cancel | Cancelled tasks can remain in the queue | Enable remove-on-cancel or purge |
| Using fixed rate for a task longer than the period | Task may run almost continuously | Use fixed delay if a rest interval is needed |
| Using fixed delay when a schedule cadence is required | Cycle drifts based on runtime | Use fixed rate if a fixed cadence is required |
| Calling `shutdown` and assuming all schedules are dropped | Delayed one-shot tasks may still run by default | Set explicit shutdown policies |
| Enabling periodic-after-shutdown and forgetting to cancel | Executor may never terminate | Manage schedules and lifecycle explicitly |
| Using a small scheduler for heavy tasks | Other schedules are delayed | Separate the scheduler and heavy-processing executor |
| Thinking cancelling a Future cancels underlying I/O | Request/connection may continue | Propagate cancellation to the specific I/O API |

## 21. Practice Exercises

**Scenario:** A service needs to refresh a cache periodically and create expiration schedules for each session. A session can be renewed before expiration, so the old schedule must be cancelled.

### Exercise A — One-Shot Schedule and Early Cancellation

1. Create a `ScheduledThreadPoolExecutor`.
2. Schedule session deletion after 30 seconds.
3. Renew the session after 10 seconds and call `cancel(false)` on the old schedule.
4. Create a new schedule with the new expiration time.
5. Enable `setRemoveOnCancelPolicy(true)` and observe the queue after cancellation.

### Exercise B — Fixed Rate and Fixed Delay

1. Create a task taking 3 seconds.
2. Run it using `scheduleAtFixedRate` with a 2-second period.
3. Run it again using `scheduleWithFixedDelay` with a 2-second delay.
4. Record the start and end time of each run.
5. Explain why fixed rate may start the next run right after the previous one when overdue, while fixed delay always waits the rest interval after completion.

### Exercise C — Cancellation and Interrupts

1. Create a periodic task with a loop checking for interrupts.
2. Call `cancel(true)` from another thread.
3. Log when the task receives the interrupt and inside `finally`.
4. Replace the task with a CPU loop that ignores interrupts to observe the difference.
5. Explain why `isCancelled()` does not prove the thread has stopped.

### Exercise D — Exceptions in a Periodic Task

1. Create a task that throws an exception on the second run.
2. Check whether subsequent runs execute.
3. Call `get()` after `isDone()` is true and inspect `ExecutionException`.
4. Wrap recoverable errors intentionally and compare with letting an exception escape `Runnable`.

### Exercise E — Shutdown Policies

1. Create a delayed one-shot task with a long delay and a periodic task.
2. Call `shutdown()` with the default configuration.
3. Try `setExecuteExistingDelayedTasksAfterShutdownPolicy(false)`.
4. Try `setContinueExistingPeriodicTasksAfterShutdownPolicy(true)` and then cancel the periodic task.
5. Explain the impact on `awaitTermination` and the application lifecycle.

**Completion criteria:** accurately distinguish fixed rate vs. fixed delay, know that a periodic Future does not return a normal result while active, understand `cancel` and interrupts, handle periodic task exceptions, and configure shutdown/remove-on-cancel per lifecycle.

## 22. Key Takeaways

- `ScheduledFuture<V>` combines `Future<V>` and `Delayed`: track results/state, cancel schedules, and read remaining time.
- `schedule` runs once; `scheduleAtFixedRate` maintains cadence by scheduled times; `scheduleWithFixedDelay` waits an interval after the previous run finishes.
- Successive runs of the same periodic task do not overlap; effects of the previous run happen-before the next.
- `cancel(false)` does not interrupt an active run; `cancel(true)` can send an interrupt, though the task must cooperate.
- `get(timeout)` only limits how long the caller waits; `TimeoutException` does not automatically cancel the schedule.
- A periodic task throwing an unhandled exception suppresses subsequent runs; the Future completes abnormally.
- `get()` on an active periodic Future normally waits indefinitely; use status and metrics for monitoring.
- `setRemoveOnCancelPolicy(true)` removes cancelled tasks from the delayed queue immediately, avoiding unnecessary reference retention.
- Understand both shutdown policies for delayed one-shot and periodic tasks; by default delayed tasks may continue, while periodic tasks do not continue after shutdown.
- `ScheduledThreadPoolExecutor` uses an unbounded delayed queue; core size determines workers, and `maximumPoolSize` is not a useful scaling tool.
- The scheduler is not a real-time system; tasks may start late due to workers, the JVM, and the operating system.
- Manage the scheduler according to the application lifecycle; do not create a scheduler per request and forget it.

### Standard References

- [Java SE API — ScheduledFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledFuture.html)
- [Java SE API — ScheduledExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html)
- [Java SE API — ScheduledThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledThreadPoolExecutor.html)
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html)
- [Java SE API — Delayed](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Delayed.html)
- [Java SE API — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java Language Specification — Section 17.4.5, Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5)
