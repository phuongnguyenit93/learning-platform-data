# Impact of Uncaught Exceptions on Subsequent Scheduled Runs

## 1. Context and Objectives

Java 5 introduced `ScheduledExecutorService` into the `java.util.concurrent` package to schedule one-shot or periodic task execution. This API is still used in modern Java for refreshing caches, checking service health, cleaning up expired data, collecting metrics, and performing periodic background work.

An important rule that is easily overlooked: **if one run of a periodic task terminates with an exception, subsequent runs of that task itself are prevented**. The executor does not automatically ignore the error and continue the schedule as if nothing happened.

This rule applies to both:

- `scheduleAtFixedRate(...)`: schedules at a fixed period.
- `scheduleWithFixedDelay(...)`: schedules with a rest interval measured from when the previous run finishes.

After this lesson, you can:

- Distinguish the impact of exceptions on one-shot tasks vs. periodic tasks.
- Understand `ScheduledFuture` state when a periodic task fails.
- Recognize why `Future.get()` throws `ExecutionException`.
- Intentionally decide whether to continue, stop, or retry when a run fails.
- Design bounded retries, logging, and proper scheduler lifecycle management.

## 2. Scheduler Running One-Shot and Periodic Tasks

`ScheduledExecutorService` extends `ExecutorService` and provides four primary scheduling methods:

| Method | Behavior |
| --- | --- |
| `schedule(Runnable, delay, unit)` | Runs once after a specified delay. |
| `schedule(Callable<V>, delay, unit)` | Runs once after a delay and returns a result of type `V`. |
| `scheduleAtFixedRate(Runnable, initialDelay, period, unit)` | Runs periodically at scheduled start times spaced by `period`. |
| `scheduleWithFixedDelay(Runnable, initialDelay, delay, unit)` | Runs periodically; measures `delay` from when the previous run finishes to when the next starts. |

Example creating a scheduler:

~~~java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);
~~~

The pool has two workers so it can run two independent tasks at the same time. However, **runs of the same periodic task do not overlap**. If one run has not finished, the next run of that task itself does not start yet. Another periodic task can still run on the remaining worker.

## 3. Exceptions Stop Subsequent Periodic Runs

By the `ScheduledExecutorService` contract, if one execution of a task submitted with `scheduleAtFixedRate` or `scheduleWithFixedDelay` terminates due to an exception, subsequent executions of that task are suppressed (not scheduled to run again).

Example:

~~~java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        new Runnable() {
            public void run() {
                System.out.println("Bắt đầu kiểm tra");
                throw new IllegalStateException("Không đọc được trạng thái");
            }
        },
        0,
        1,
        TimeUnit.SECONDS);
~~~

The first run throws `IllegalStateException`. The scheduler records that the periodic task completed abnormally; the second run one second later will not take place. The pool still exists and can accept other tasks, yet this periodic schedule has ended.

### Example Observing with `Future`

`scheduleAtFixedRate` and `scheduleWithFixedDelay` return `ScheduledFuture<?>`. You can call `get()` to observe the error after the task has terminated abnormally:

~~~java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class PeriodicFailureDemo {
    public static void main(String[] args) {
        ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor();
        final AtomicInteger runs = new AtomicInteger();

        ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
                new Runnable() {
                    public void run() {
                        int current = runs.incrementAndGet();
                        System.out.println("Lần chạy " + current);
                        if (current == 2) {
                            throw new IllegalStateException("Lỗi ở lần chạy 2");
                        }
                    }
                },
                0,
                100,
                TimeUnit.MILLISECONDS);

        try {
            future.get();
        } catch (ExecutionException e) {
            System.out.println("Tác vụ định kỳ đã dừng: " + e.getCause());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            System.out.println("isDone = " + future.isDone());       // true
            System.out.println("isCancelled = " + future.isCancelled()); // false
            scheduler.shutdownNow();
        }
    }
}
~~~

In the example, the first run succeeds, and the second throws an exception. `future.get()` waits until the periodic task terminates abnormally and then throws `ExecutionException`; the root cause is in `getCause()`.

States to distinguish:

- `isDone()` is `true` because the periodic task has ended, even though it ended due to an exception.
- `isCancelled()` is `false` because the task was not cancelled via a cancel operation; it failed.
- `get()` throws `ExecutionException` because the periodic run terminated abnormally.

Do not call `get()` right after registering a normal periodic task expecting to receive the result of a single run. While the task continues running periodically, `get()` normally waits until the task is cancelled or terminates abnormally.

## 4. Distinguishing One-Shot Tasks and Periodic Tasks

An exception from a one-shot task is also stored in `ScheduledFuture`, yet it has no "next run" to be suppressed.

~~~java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<?> oneShot = scheduler.schedule(
        new Runnable() {
            public void run() {
                throw new IllegalArgumentException("Dữ liệu không hợp lệ");
            }
        },
        0,
        TimeUnit.MILLISECONDS);

try {
    oneShot.get();
} catch (ExecutionException e) {
    System.out.println("Tác vụ một lần thất bại: " + e.getCause());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
}

// Scheduler vẫn có thể thực thi một tác vụ khác.
scheduler.schedule(
        new Runnable() {
            public void run() {
                System.out.println("Tác vụ tiếp theo vẫn chạy");
            }
        },
        0,
        TimeUnit.MILLISECONDS);
~~~

A failing one-shot task does not automatically shut down the scheduler. Other scheduled tasks can still run. With a periodic task, an exception prevents **subsequent runs of that schedule itself**, which does not mean the entire executor stops operating.

| Situation | State After Exception |
| --- | --- |
| `schedule(Runnable, ...)` | One-shot task completes abnormally; there are no subsequent runs. |
| `schedule(Callable, ...)` | `ScheduledFuture` completes abnormally; `get()` throws `ExecutionException`. |
| `scheduleAtFixedRate(...)` | Periodic schedule is terminated; subsequent runs are suppressed. |
| `scheduleWithFixedDelay(...)` | Periodic schedule is terminated; subsequent runs are suppressed. |
| Another task in the same scheduler | Can still run if the executor is not shut down and has workers. |

## 5. Why Are Exceptions Not Ignored Automatically?

The scheduler cannot decide on its own which exceptions can be ignored and which indicate that system state is no longer reliable.

For example:

- A temporary connection error might be handled with a retry.
- Invalid input data might need to be logged and that record skipped.
- A configuration error might require stopping the task for an operator to fix.
- A data invariant failure might require stopping and alerting immediately.

If the scheduler automatically ignored all exceptions, the application could silently run incorrectly for a long time. Therefore, the contract chooses the safe option: when a periodic run terminates abnormally, it does not automatically run again.

`Runnable.run()` does not declare checked exceptions. If the work calls APIs that can throw checked exceptions such as `IOException`, the code must catch them or convert them into unchecked exceptions. If the error is not handled inside the body of `run()`, the escaping exception will stop the periodic schedule.

## 6. To Keep the Schedule Continuing: Handle Exceptions Inside `run()`

If business requirements allow continuing after a temporary error, catch the exception **inside the periodic task** and let `run()` finish normally:

~~~java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<?> refreshTask = scheduler.scheduleWithFixedDelay(
        new Runnable() {
            public void run() {
                try {
                    refreshCache();
                    System.out.println("Làm mới cache thành công");
                } catch (IOException e) {
                    System.err.println("Không làm mới được cache: " + e);
                    // Đã xử lý lỗi; run() kết thúc bình thường.
                    // Scheduler sẽ lên lịch lần tiếp theo.
                }
            }
        },
        0,
        30,
        TimeUnit.SECONDS);
~~~

In the example, `refreshCache()` is a business method that can throw `IOException`. When the error is caught and not rethrown, the scheduler treats that run as having completed normally and continues scheduling the next run 30 seconds after the current run finishes.

This must be an **intentional business decision**:

- Log or record metrics so errors are not hidden.
- Distinguish recoverable errors from unrecoverable errors.
- Do not continue if post-error state is no longer safe.
- Have a limit on consecutive errors or an alerting mechanism if the task fails repeatedly.

Do not write `catch (Exception e) {}` and ignore it. That keeps the schedule running while errors disappear from observability and can silently leave the system in an invalid state.

### Catching an Exception and Rethrowing Still Stops the Schedule

~~~java
public void run() {
    try {
        refreshCache();
    } catch (IOException e) {
        logFailure(e);
        throw new RuntimeException(e);
    }
}
~~~

The snippet above logs and then throws an unchecked exception. Because the exception still escapes `run()`, the periodic schedule will terminate. If you want to continue, the error handler must return normally; if you want to stop, you can log the error and then explicitly cancel the task or let the exception escape.

## 7. `scheduleAtFixedRate` and `scheduleWithFixedDelay` When a Task Fails

The two methods have different timing calculations, yet the same exception rule: an execution that terminates abnormally prevents subsequent runs.

| Characteristic | `scheduleAtFixedRate` | `scheduleWithFixedDelay` |
| --- | --- | --- |
| Timing reference | Scheduled start times on a fixed period. | Rest interval measured from when the previous run finishes. |
| When task runs longer than period/delay | Next run does not overlap; may start late as soon as a worker is ready. | Waits full delay after previous completion. |
| Do runs of the same task overlap? | No. | No. |
| When a run throws an exception | Schedule stops; subsequent runs are suppressed. | Schedule stops; subsequent runs are suppressed. |
| When exception is caught inside `run()` | Schedule continues if `run()` finishes normally. | Schedule continues if `run()` finishes normally. |

Diagram:

~~~text
scheduleAtFixedRate:
Start 1 -------- Start 2 -------- Start 3 -------- Start 4
  |                 |                |
  +-- run OK        +-- exception    +-- không chạy

scheduleWithFixedDelay:
Start 1 -- run OK -- delay -- Start 2 -- exception
                                      |
                                      +-- không có Start 3
~~~

If execution times must be spaced by an interval from when the task completes, `scheduleWithFixedDelay` is usually chosen. If a fixed-schedule cadence is needed, consider `scheduleAtFixedRate`. Choosing which type does not alter the exception policy.

## 8. Designing Controlled Retry and Backoff

Catching errors to let a schedule continue does not mean you should always retry at the old cadence. If a dependent service is down, retrying too frequently can increase load and make recovery harder for that service.

A good retry policy should specify:

1. Which error types are eligible for retry.
2. Maximum retry attempts or overall retry deadline.
3. Increasing wait intervals (backoff), possibly with jitter to avoid many clients retrying simultaneously.
4. How consecutive failures are recorded and alerts are emitted.
5. When the task returns to normal operating state.

For a simple periodic task, you can catch the exception and continue the next run on schedule. When backoff needs to change after each error, you can use a one-shot `schedule(...)` task to schedule the next attempt with a delay computed from current state. In that case, you must manually manage rescheduling, retry limits, and cancelling the schedule on application shutdown.

Do not create an unbounded retry loop right inside `run()`: it occupies a worker and can prevent other tasks from using the scheduler. Nor should you submit unlimited retry tasks to the same scheduler without controlling backlog.

### Example Deciding Whether to Continue or Stop

~~~java
public void run() {
    try {
        checkService();
        consecutiveFailures.set(0);
    } catch (TransientServiceException e) {
        int failures = consecutiveFailures.incrementAndGet();
        logRetryableFailure(e, failures);

        if (failures >= MAX_FAILURES) {
            alertOperator(e);
            // Chủ động kết thúc lịch hoặc chuyển trạng thái hệ thống.
            throw new IllegalStateException("Vượt ngưỡng lỗi", e);
        }
    } catch (PermanentConfigurationException e) {
        alertOperator(e);
        throw new IllegalStateException("Cấu hình không hợp lệ", e);
    }
}
~~~

This example illustrates a policy: transient errors are recorded and allowed to retry on the next cycle; when exceeding the threshold or encountering an unrecoverable configuration error, an exception escapes to terminate the schedule. `consecutiveFailures`, `MAX_FAILURES`, `alertOperator`, and the exception types are business components to be defined in the application.

## 9. Observing Errors via `ScheduledFuture`

For periodic tasks, `ScheduledFuture` is where completion status is observed:

| Method | Meaning |
| --- | --- |
| `isDone()` | `true` if the task ended, was cancelled, or completed abnormally. |
| `isCancelled()` | `true` if the task was cancelled via the cancellation mechanism. An exception alone does not make this flag `true`. |
| `get()` | Waits until the task terminates; throws `ExecutionException` if terminated by exception, `CancellationException` if cancelled. |
| `cancel(true)` | Requests cancellation and may interrupt the running thread. |

For a periodic future running normally, `get()` does not yet have a final result, so the caller can block indefinitely. Do not use `get()` as a way to "read the result of each cycle." If you need the result of each run, publish metrics/status via an appropriate synchronization construct or design each run as a one-shot task.

### Exceptions in `afterExecute` of `ScheduledThreadPoolExecutor`

If you subclass `ScheduledThreadPoolExecutor` to override `afterExecute(Runnable, Throwable)`, do not assume the `Throwable` parameter always contains the periodic task's error. Tasks managed by the scheduler are wrapped in a `Future`-style wrapper, and the wrapper stores the exception in the future's state; therefore, the `Throwable` parameter may be `null`.

To observe errors, check `r instanceof Future<?>`, verify `isDone()`, and then call `get()` to read `ExecutionException` or `CancellationException`. Do not call `get()` on a periodic future that is still running because it will wait for the task to end.

## 10. Cancelling Tasks and Closing the Scheduler

If a periodic schedule is no longer needed, cancel via `ScheduledFuture.cancel(...)`:

~~~java
ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        task,
        0,
        10,
        TimeUnit.SECONDS);

// Khi thành phần không còn cần lịch:
future.cancel(false);
~~~

`cancel(false)` does not request interrupting an active run; it prevents subsequent runs if cancellation succeeds. `cancel(true)` also requests interrupting the worker if the task is running. The task must cooperate with interrupts; there is no guarantee an I/O call or code ignoring interrupts will stop immediately.

When the application closes:

~~~java
scheduler.shutdown();
try {
    if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
        scheduler.shutdownNow();
    }
} catch (InterruptedException e) {
    scheduler.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

`shutdown()` stops accepting new tasks and begins terminating accepted tasks according to the scheduler's shutdown policies. `shutdownNow()` attempts to interrupt running tasks and returns tasks that have not started; it does not guarantee every task stops immediately.

Do not leave an application-created executor running indefinitely without a clear lifecycle owner. If a component uses a shared scheduler, that component should not arbitrarily shut down a scheduler managed by another component.

## 11. Common Mistakes

| False Assumption | Reality |
| --- | --- |
| An exception in a periodic task only breaks one run, and the schedule continues automatically. | Subsequent periodic runs are suppressed if an exception escapes `run()`. |
| The scheduler shuts down automatically when one periodic task fails. | Only that schedule terminates abnormally; the executor can still run other tasks. |
| `isCancelled()` is `true` when a task throws an exception. | An exception causes the future to complete abnormally; `isDone()` is `true`, while `isCancelled()` is normally `false`. |
| `scheduleAtFixedRate` and `scheduleWithFixedDelay` have different error policies. | Both suppress subsequent runs when an execution terminates due to an exception. |
| Catching an exception and rethrowing it still lets the schedule continue. | An exception escaping `run()` still terminates the schedule. |
| `Future.get()` returns a result after each periodic run. | A periodic future is not done while the schedule remains active; `get()` keeps waiting. |
| `afterExecute` always receives the exception in its `Throwable` parameter. | The exception may be stored inside the `Future` wrapper; the future must be checked. |
| `cancel(true)` definitely stops running code. | It is an interrupt request; the task must cooperate. |

## 12. Self-Check Exercises

**Question 1.** A task submitted with `scheduleAtFixedRate` throws `IllegalStateException` on the third run. Will the fourth run execute?

**Answer:** No. An exception escaping the third run causes subsequent runs of that task to be suppressed.

**Question 2.** A periodic task catches `IOException` inside `run()` and exits normally. Will the scheduler continue scheduling it?

**Answer:** Yes. Because the exception was handled inside `run()` and did not escape, the run is considered completed normally.

**Question 3.** A periodic future ends due to an exception. What are the values of `isDone()` and `isCancelled()`?

**Answer:** `isDone()` is `true`; `isCancelled()` is `false` if there was no cancellation operation.

**Question 4.** While a periodic future is running normally, does calling `get()` return the result of the most recent run?

**Answer:** No. `get()` waits for the periodic task to end or be cancelled; it is not an API for querying per-cycle results.

**Question 5.** Does `scheduleWithFixedDelay` automatically continue after an exception unlike `scheduleAtFixedRate`?

**Answer:** No. Both suppress subsequent runs when a run terminates abnormally.

**Question 6.** Does a failing periodic task stop other tasks in the same scheduler?

**Answer:** No. The failing task's schedule ends, yet the executor can still run other tasks if not shut down.

**Question 7.** Why should you not swallow all exceptions in a periodic task?

**Answer:** Errors can be masked, causing the system to continue with invalid state and emit no alerts. You must classify errors, record them, and decide whether to continue or stop.

## Key Takeaways

With `ScheduledExecutorService`, a periodic run terminating due to an exception **prevents all subsequent runs of that task itself**. This rule applies to both `scheduleAtFixedRate` and `scheduleWithFixedDelay`; the executor can still continue running other tasks. To keep a schedule running after recoverable errors, catch and handle errors inside `run()` and exit normally, while recording logs/metrics and bounding retries. Use `ScheduledFuture` to observe errors via `get()`/`ExecutionException`, distinguish `isDone()` from `isCancelled()`, and manage bounded cancellation/shutdown.

### References

- [Java SE API — `ScheduledExecutorService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html): contracts of `schedule`, `scheduleAtFixedRate`, and `scheduleWithFixedDelay`; rule suppressing subsequent runs on exception.
- [Java SE API — `ScheduledFuture`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledFuture.html): future for a scheduled task.
- [Java SE API — `ScheduledThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledThreadPoolExecutor.html): periodic task execution, worker management, and post-execution hooks.
- [Java SE API — `Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): completion state, cancellation, and retrieving exceptions.
