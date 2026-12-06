# scheduleWithFixedDelay and Post-Completion Delay

## 1. Scheduling with a Rest Interval After Each Run

Some background work needs to repeat periodically: synchronizing state, checking data, refreshing caches, aggregating metrics, or cleaning up temporary resources. For these jobs, the desired time interval is sometimes measured **after the previous run finishes**, rather than from the start time of the previous run.

Java provides `ScheduledExecutorService.scheduleWithFixedDelay(...)` for this case. This API has existed since Java 5 and is still used in modern Java. It schedules the first run after `initialDelay`; each subsequent run starts only after the previous run has finished and the full `delay` has elapsed.

For example, if a task takes 3 seconds and the configured rest interval is 5 seconds, the next run starts 5 seconds after the previous run completes. The interval between two start times is therefore approximately 8 seconds, excluding scheduling latency.

After this lesson, you can:

- Explain accurately the reference point that `scheduleWithFixedDelay` uses to calculate the rest interval.
- Distinguish fixed delay from fixed rate.
- Understand the non-overlapping property of executions of the same periodic task.
- Handle exceptions so a task does not unintentionally stop repeating.
- Cancel schedules, await scheduler termination, and manage the executor lifecycle.
- Choose the right scheduling style for background jobs in modern systems.

## 2. The scheduleWithFixedDelay API

The method is in `ScheduledExecutorService`:

```java
ScheduledFuture<?> scheduleWithFixedDelay(
        Runnable command,
        long initialDelay,
        long delay,
        TimeUnit unit);
```

Parameter meanings:

| Parameter | Meaning |
| --- | --- |
| `command` | The work to be performed periodically |
| `initialDelay` | Wait time before the first execution |
| `delay` | Rest interval between when one execution finishes and the next begins |
| `unit` | Time unit for the two time parameters |

`delay` must be greater than 0; otherwise, the call throws `IllegalArgumentException`. `initialDelay` is typically set to 0 or a positive value depending on when you want the work to start.

The return value is `ScheduledFuture<?>`. The caller uses it to cancel the execution sequence, check status, and query the remaining time until the next run when supported by the implementation.

### 2.1. Fixed Delay Timeline

Suppose:

- `initialDelay = 2 seconds`.
- `delay = 5 seconds`.
- The first run takes 3 seconds.
- The second run takes 1 second.

```text
Thời gian (giây)   0       2       5       10      11      16
                   |-------|-------|-------|-------|-------|
Lần 1                      [--- chạy ---]
                                  <--- nghỉ 5 giây --->
Lần 2                                              [- chạy -]
                                                          <--- nghỉ 5 giây --->
Lần 3                                                              ...

Lần 1 bắt đầu: t = 2
Lần 1 kết thúc: t = 5
Lần 2 bắt đầu: t = 10
Lần 2 kết thúc: t = 11
Lần 3 bắt đầu: t = 16
```

The rest interval is calculated from **the completion time**, not from the start time. If execution duration changes, the interval between start times also changes accordingly.

This can be approximated by the formula:

`T_start(n+1) = T_finish(n) + delay`

In practice, the next run may start slightly later due to the scheduler, worker threads, CPU load, or other tasks. `delay` is the minimum scheduled rest interval, not a guarantee of an exact millisecond start time.

## 3. Basic Example with ScheduledExecutorService

The following example runs a periodic check task. Each time the check finishes, the scheduler waits 5 seconds before starting the next run:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public class FixedDelayDemo {
    public static void main(String[] args) throws InterruptedException {
        ScheduledExecutorService scheduler =
                Executors.newScheduledThreadPool(1);

        ScheduledFuture<?> handle = scheduler.scheduleWithFixedDelay(
                new Runnable() {
                    @Override
                    public void run() {
                        long startedAt = System.currentTimeMillis();
                        System.out.println("Check started: " + startedAt);

                        performCheck();

                        System.out.println("Check finished: "
                                + System.currentTimeMillis());
                    }
                },
                0,
                5,
                TimeUnit.SECONDS);

        try {
            // Ứng dụng tiếp tục công việc khác trong thời gian scheduler chạy.
            Thread.sleep(20_000);
        } finally {
            handle.cancel(false);
            scheduler.shutdown();
            if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
            }
        }
    }

    private static void performCheck() {
        // Đọc trạng thái hoặc thực hiện một lần kiểm tra ngắn.
    }
}
```

This is a standalone example. In server applications, the scheduler is usually created at the lifecycle management layer and closed when the service stops; you should not create a new scheduler per request.

`Executors.newScheduledThreadPool(1)` creates a scheduler with one worker. A periodic task does not run concurrently with its own previous run; if the task takes a long time, the next run still waits the full `delay` after the current run finishes.

## 4. Differences Between Fixed Delay and Fixed Rate

Java provides two periodic methods that are often compared:

- `scheduleWithFixedDelay`: calculates the rest interval from when the previous run finishes.
- `scheduleAtFixedRate`: schedules at time marks spaced by a fixed period calculated from the initial start schedule.

| Criterion | `scheduleWithFixedDelay` | `scheduleAtFixedRate` |
| --- | --- | --- |
| Reference point for next run | Completion of previous run | Scheduled cadence mark |
| Rest interval after completion | Preserves full `delay` | Does not necessarily preserve a full rest interval |
| When task runs longer than period | Next run starts after current finishes plus delay | Next run may start late immediately after previous to get closer to schedule, without overlapping |
| Interval between two starts | Actual runtime + delay + scheduling latency | Aims toward a fixed period, may be delayed when task runs long |
| Best suited for | Polling, health checks, work needing a rest after each run | Cadence-based sync, sampling, or tasks needing even schedule marks |

Example of the same work taking 4 seconds with a configured period/delay of 5 seconds:

```text
Fixed delay:
Lần 1: [---- 4s ----] <--- nghỉ 5s ---> [---- lần 2 bắt đầu
Khoảng cách start gần 9s

Fixed rate:
Lịch mục tiêu: t=0, t=5, t=10, t=15, ...
Lần 1: [---- 4s ----]
Lần 2:      [---- 4s ----]
Lần 3:           [---- 4s ----]
```

The fixed-rate diagram only illustrates when the task runs shorter than the period. If the task takes 7 seconds while the period is 5 seconds, the next run does not execute in parallel with the current one; it may start late immediately after the previous run finishes because the scheduled mark has already passed.

**Rule of thumb:** if the business requirement says "wait N seconds after processing finishes before checking again," use fixed delay. If the requirement says "try to run at marks spaced N seconds apart," consider fixed rate.

## 5. Runs of the Same Task Do Not Overlap

By the `ScheduledExecutorService` contract, successive executions of the same periodic task do not overlap. If the previous run has not finished, the next run does not start concurrently.

This still holds when the scheduler has multiple workers. A specific periodic task does not run in parallel with itself, though different periodic tasks can run concurrently on different workers.

Example:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(4);

scheduler.scheduleWithFixedDelay(
        new Runnable() {
            @Override
            public void run() {
                refreshOneCache();
            }
        },
        0, 10, TimeUnit.SECONDS);

scheduler.scheduleWithFixedDelay(
        new Runnable() {
            @Override
            public void run() {
                collectMetrics();
            }
        },
        0, 10, TimeUnit.SECONDS);
```

The two tasks `refreshOneCache` and `collectMetrics` can run concurrently. However, two runs of `refreshOneCache` itself do not overlap; the same applies to `collectMetrics`.

### 5.1. Happens-Before Relationship Between Runs

The `ScheduledExecutorService` contract also specifies that the effects of one execution of a periodic task happen-before the effects of the subsequent execution. Therefore, state updated in a previous run can be observed by the next run under this memory contract.

Do not infer that every other thread in the application is automatically synchronized as well. If a thread outside the scheduler reads or modifies the same state, an appropriate synchronization mechanism is needed for that interaction.

### 5.2. The Worker Thread May Change Between Runs

Do not rely on the assumption that a periodic task always runs on the same worker thread. The scheduler may pick a different worker for the next run, especially when the pool has multiple workers or a prior worker terminated abnormally. The non-overlapping and happens-before contracts—not thread identity—are the basis for reasoning.

## 6. Exceptions Can Stop the Entire Periodic Sequence

This is an easily overlooked point when using `scheduleWithFixedDelay`: **if one execution throws an exception, subsequent executions are suppressed**. The Future representing the task sequence terminates abnormally; it does not keep repeating as if the failing run never happened.

Risky example:

```java
ScheduledFuture<?> future = scheduler.scheduleWithFixedDelay(
        new Runnable() {
            @Override
            public void run() {
                refreshCache(); // RuntimeException thoát ra sẽ dừng các lần sau
            }
        },
        0, 30, TimeUnit.SECONDS);
```

If `refreshCache()` can throw a transient exception, the task will not automatically run again in the next cycle once an exception escapes `run()`.

### 6.1. Intentional Error Handling Inside Runnable

If business logic allows retrying on the next run, catch and handle expected exceptions directly inside the task:

```java
ScheduledFuture<?> future = scheduler.scheduleWithFixedDelay(
        new Runnable() {
            @Override
            public void run() {
                try {
                    refreshCache();
                } catch (TransientServiceException ex) {
                    logger.warn("Cache refresh failed; will retry next cycle", ex);
                }
            }
        },
        0, 30, TimeUnit.SECONDS);
```

`TransientServiceException` and `logger` are illustrative application types/calls. Only catch error types for which the application has a clear recovery policy. Do not catch `Throwable` and ignore all errors, as that can hide critical errors like `OutOfMemoryError` or program invariant failures.

If an error is unrecoverable, you can let the exception escape to terminate the periodic sequence while monitoring the Future's state and alerting the monitoring system.

### 6.2. Observing Errors via ScheduledFuture

For a periodic task, `ScheduledFuture.get()` usually does not return after a successful run; it waits until the periodic sequence is cancelled or terminates abnormally. If a run throws an exception, calling `get()` afterward throws `ExecutionException` containing the cause.

Example checking after the Future has finished:

```java
if (future.isDone() && !future.isCancelled()) {
    try {
        future.get();
    } catch (ExecutionException ex) {
        logger.error("Periodic task stopped", ex.getCause());
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
}
```

This illustrates observing a Future that has finished. Do not call `get()` on an active periodic task from a coordinating thread if that thread needs to continue; the call can block indefinitely because the sequence has not ended.

## 7. Cancelling a Periodic Schedule

`scheduleWithFixedDelay` returns a `ScheduledFuture<?>`. Use `cancel(...)` when the task is no longer needed:

- `cancel(false)` prevents future runs; if a run is currently executing, it is allowed to finish.
- `cancel(true)` requests an interrupt if the current run is executing on a worker that the implementation can interrupt.
- `isCancelled()` indicates whether the Future has been cancelled.
- `isDone()` returns `true` when the Future has finished, including due to cancellation or an exception.

Example:

```java
ScheduledFuture<?> refreshHandle =
        scheduler.scheduleWithFixedDelay(
                new Runnable() {
                    @Override
                    public void run() {
                        refreshCache();
                    }
                },
                0, 1, TimeUnit.MINUTES);

// Khi service dừng:
boolean cancelled = refreshHandle.cancel(false);
System.out.println("Cancellation accepted: " + cancelled);
```

If a task may run long and needs to respond to `cancel(true)`, the code inside must cooperate with interrupts. Do not use interruption as a rollback mechanism for already-performed operations.

### 7.1. Cancellation Does Not Mean the Task Has Completely Stopped

`cancel(false)` may mark the Future as cancelled while the current run still continues. `cancel(true)` sends an interrupt request, yet the task may not respond. If you must ensure resources have been released, the application must wait for the task/executor to finish following lifecycle procedures and design tasks capable of cooperative stopping.

## 8. Stopping ScheduledExecutorService Properly

A scheduler is an `ExecutorService`, so its lifecycle must be managed like other executors:

1. Cancel individual periodic schedules if the application manages handles separately.
2. Call `shutdown()` to stop accepting new schedules and initiate an orderly shutdown.
3. Wait with `awaitTermination()` within a timeout.
4. If the timeout expires, call `shutdownNow()` to request early stopping.
5. Handle interrupts properly on the coordinating thread.

Example:

```java
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

public final class SchedulerLifecycle {
    private SchedulerLifecycle() {
    }

    public static void stop(ScheduledExecutorService scheduler) {
        scheduler.shutdown();
        try {
            if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
                if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("Scheduler did not terminate");
                }
            }
        } catch (InterruptedException ex) {
            scheduler.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

With `ScheduledThreadPoolExecutor`, by default existing periodic tasks do not continue running after `shutdown()`, whereas one-shot delayed tasks have a different default policy. Policies such as `setContinueExistingPeriodicTasksAfterShutdownPolicy(...)` and `setExecuteExistingDelayedTasksAfterShutdownPolicy(...)` can be configured if the application genuinely needs to change behavior. Configure policies before starting shutdown and carefully review their impact on executor termination time.

Do not call `shutdown()` on a shared or externally injected scheduler if the current component does not own its lifecycle.

## 9. Choosing a Delay Suitable for the Work

Fixed delay is appropriate when work needs a rest interval after each completion:

- Polling an external system without wanting to call again right after the previous request just ended.
- Checking service health at a cadence of "finish processing, rest, then check again."
- Refreshing a cache after completing a refresh pass.
- Cleaning up temporary data where processing time depends on the amount of data each time.

Fixed delay does not guarantee exact execution times. If the requirement is to run at 00:00, 00:05, 00:10 on the real clock, use a real-time calendar scheduling mechanism or a dedicated scheduler aware of timezones, holiday calendars, and clock changes. Do not turn fixed delay into cron by assuming start times will align with the clock.

### 9.1. Choosing Delay Based on Load and Service Limits

Too short a delay can cause the external system to be called continuously; too long a delay can make state updates slow. When choosing a delay, consider:

- Average and worst-case processing time.
- Rate limits and quotas of dependent services.
- Number of application instances running the schedule concurrently.
- Backoff on transient errors.
- Idempotency of the work if an instance restarts.

If multiple instances run the same schedule, each instance has its own scheduler and may perform the work simultaneously. `scheduleWithFixedDelay` only manages the schedule inside that executor; it is not a distributed lock or leader election mechanism. Work that must run exactly once cluster-wide must use distributed coordination or a scheduling system with corresponding guarantees.

## 10. Comprehensive Example: Periodic Refresh with Error Handling and Cancellation

The following example creates a scheduler, refreshes a cache with fixed delay, logs expected errors so the next run continues, and closes the scheduler when the application ends:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public class CacheRefreshService {
    private final ScheduledExecutorService scheduler =
            Executors.newScheduledThreadPool(1);

    private ScheduledFuture<?> refreshHandle;

    public void start() {
        refreshHandle = scheduler.scheduleWithFixedDelay(
                new Runnable() {
                    @Override
                    public void run() {
                        try {
                            refresh();
                        } catch (TemporaryRefreshException ex) {
                            logFailure(ex);
                            // Lỗi tạm thời đã được xử lý; lịch tiếp tục.
                        }
                    }
                },
                0,
                30,
                TimeUnit.SECONDS);
    }

    public void stop() {
        if (refreshHandle != null) {
            refreshHandle.cancel(false);
        }

        scheduler.shutdown();
        try {
            if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
                if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("Scheduler did not terminate");
                }
            }
        } catch (InterruptedException ex) {
            scheduler.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    private void refresh() throws TemporaryRefreshException {
        // Đọc nguồn dữ liệu và tạo snapshot cache mới.
    }

    private void logFailure(Exception ex) {
        System.err.println("Refresh failed: " + ex.getMessage());
    }

    private static final class TemporaryRefreshException extends Exception {
        private static final long serialVersionUID = 1L;
    }
}
```

This is an illustrative structure; `start()` in a real application should be guarded so it does not accidentally schedule the same work multiple times. If a service can be started and stopped repeatedly, define lifecycle states clearly and specify how to recreate the scheduler after the executor has been shut down.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing fixed delay with the time between two starts | Actual cycle is longer than expected because runtime is included | Calculate from when the previous run finished |
| Using fixed delay for fixed-hour schedules | Run times drift based on processing duration | Choose fixed rate or an appropriate calendar-based scheduler |
| Assuming multiple workers cause the same periodic task to overlap | Misunderstanding the periodic contract | The same task does not overlap; different tasks can still run in parallel |
| Letting a `RuntimeException` escape `run()` | Subsequent runs are suppressed | Handle expected errors inside the task, monitor unrecoverable errors |
| Calling `Future.get()` on a running periodic task | Calling thread may block until the sequence ends | Call `get` only when waiting for sequence termination or observing errors after done |
| Cancelling a Future and assuming the worker has stopped | The current run may still continue | Use cooperative interrupts and wait for lifecycle termination when needed |
| Thinking `shutdown()` always continues periodic schedules | Default `ScheduledThreadPoolExecutor` policy does not continue periodic tasks after shutdown | Check/configure shutdown policy explicitly |
| Each application instance runs a schedule while assuming single cluster-wide execution | Work may execute redundantly across instances | Use distributed coordination if single execution is needed |

## 12. Self-Check Exercises

1. A task takes 4 seconds and uses `scheduleWithFixedDelay` with `delay = 6 seconds`. Estimate the interval between two start times assuming no scheduling latency.
2. Switch the same example to `scheduleAtFixedRate`. If a run takes 8 seconds while the period is 6 seconds, explain how subsequent runs are handled without overlapping.
3. Write a `Runnable` that can throw an exception. Observe what happens to subsequent periodic runs when the exception escapes `run()`.
4. Add handling for expected exceptions so the schedule continues, without catching `Throwable` broadly.
5. Hold `ScheduledFuture<?>`, call `cancel(false)` while the task is running. Distinguish preventing the next run from letting the current run finish.
6. Use a scheduler with two workers and register two periodic tasks. Explain which tasks can run in parallel and which do not overlap with themselves.
7. An application runs three replicas. Why can each replica using `scheduleWithFixedDelay` still execute the same work three times?
8. Design a start/stop lifecycle for a service with a scheduler, ensuring no duplicate schedule registrations and not shutting down an executor owned by another component.

## 13. Principles for Modern Java

- Choose `scheduleWithFixedDelay` when the rest interval must begin **after the work completes**.
- Use `scheduleAtFixedRate` when you need to stick to a fixed time cadence and accept handling schedule delays.
- Do not assume runs of the same task overlap; still synchronize state if external threads access it concurrently.
- Handle expected exceptions inside `Runnable`, because an escaping exception prevents subsequent runs.
- Keep `ScheduledFuture` to cancel schedules and observe status.
- Stop the scheduler according to ownership, wait with a timeout, and have a fallback policy.
- If a unique schedule across multiple instances or at specific calendar hours/days is needed, use an appropriate coordination mechanism rather than relying solely on fixed delay.

## References

- [Java SE 25 API – ScheduledExecutorService.scheduleWithFixedDelay](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html#scheduleWithFixedDelay(java.lang.Runnable,long,long,java.util.concurrent.TimeUnit)) — defines the delay from completion of one run to start of the next.
- [Java SE 25 API – ScheduledExecutorService.scheduleAtFixedRate](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html#scheduleAtFixedRate(java.lang.Runnable,long,long,java.util.concurrent.TimeUnit)) — fixed-period scheduling.
- [Java SE 25 API – ScheduledFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledFuture.html) — Future for a scheduled task.
- [Java SE 25 API – ScheduledThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledThreadPoolExecutor.html) — periodic task execution, exception handling, and shutdown policies.
- [Java SE 25 API – ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html) — lifecycle management and awaiting executor termination.
