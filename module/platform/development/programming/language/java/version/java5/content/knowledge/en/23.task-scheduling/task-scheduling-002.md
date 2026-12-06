# One-Shot Scheduling with Runnable or Callable

## 1. What Is One-Shot Scheduling?

In a Java application, there is work that does not need to run immediately when requested but must start after a waiting period: sending a notification after a user completes an action, refreshing a cache after a configuration update, or running a processing step after a delay.

**One-shot scheduling** means registering a task so that it executes once after a specified delay. Java provides the `ScheduledExecutorService` interface in `java.util.concurrent` for this purpose.

Two forms of tasks can be scheduled:

- `Runnable`: performs work and does not return a result.
- `Callable<V>`: performs work, returns a result of type `V`, and can also throw checked exceptions.

The `schedule` method returns a `ScheduledFuture`, allowing you to track, wait for the result, or request cancellation of the task.

Overview example:

```java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<?> future = scheduler.schedule(
        new Runnable() {
            @Override
            public void run() {
                System.out.println("Run after delay");
            }
        },
        2,
        TimeUnit.SECONDS
);

scheduler.shutdown();
```

This API has existed since Java 5 and remains appropriate in modern Java. This lesson focuses on **single execution after a delay**, distinguishing it from repeating scheduling APIs.

## 2. ScheduledExecutorService and the Two schedule Overloads

`ScheduledExecutorService` extends `ExecutorService` and adds scheduling methods:

```java
ScheduledFuture<?> schedule(
        Runnable command,
        long delay,
        TimeUnit unit
);

<V> ScheduledFuture<V> schedule(
        Callable<V> callable,
        long delay,
        TimeUnit unit
);
```

Meaning:

| Component | Role |
| --- | --- |
| `Runnable` or `Callable<V>` | Describes the work to be performed |
| `delay` | Wait period before the task becomes eligible to start |
| `TimeUnit` | Unit of the delay |
| `ScheduledFuture` | Handle for tracking the task's result and state |

Examples of time units:

- `TimeUnit.MILLISECONDS`: milliseconds.
- `TimeUnit.SECONDS`: seconds.
- `TimeUnit.MINUTES`: minutes.
- `TimeUnit.HOURS`: hours.
- `TimeUnit.DAYS`: days.

A delay of 0 or a negative number is treated as a request to execute as soon as possible. With a positive delay, the task only becomes eligible to run after that duration.

`schedule` does not accept an absolute calendar point such as "08:00 AM tomorrow." It accepts a **relative duration measured from when the method is called**. If the business requirement needs a date-and-time schedule, you must calculate the delay from the target point in time or use a dedicated scheduling system that supports calendars and timezones.

## 3. Scheduling Runnable: Work That Needs No Result

The overload accepting `Runnable` is suitable when the task only needs to perform a side effect, such as logging, sending a notification, or refreshing a cache.

```java
// File: ScheduleRunnableDemo.java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public class ScheduleRunnableDemo {
    public static void main(String[] args) {
        ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor();

        try {
            Runnable notification = new Runnable() {
                @Override
                public void run() {
                    System.out.println("Send reminder");
                }
            };

            ScheduledFuture<?> future = scheduler.schedule(
                    notification,
                    3,
                    TimeUnit.SECONDS
            );

            System.out.println("Reminder đã được lên lịch");
            System.out.println("Đã hoàn tất? " + future.isDone());
        } finally {
            scheduler.shutdown();
        }
    }
}
```

`schedule` returns after the task is registered; the caller does not have to wait three seconds for the scheduling method to return. The task will be executed once after the requested delay when the scheduler has a worker available.

In the example, `shutdown()` is called after the task has been submitted. With the default `ScheduledThreadPoolExecutor` used by this factory, already-accepted delayed tasks still execute after shutdown according to the default policy. If an application changes the shutdown policy, the behavior may differ; the lifecycle section will explain further.

If you want to wait for the task to finish before the program continues, you can call `future.get()`. If you only want to register the task and continue doing other work, there is no need to call `get()` immediately.

## 4. Scheduling Callable: Receiving a Result After a Delay

When a task needs to return data, use the overload accepting `Callable<V>`. The generic type of `ScheduledFuture<V>` preserves the exact result type:

```java
// File: ScheduleCallableDemo.java
import java.util.concurrent.*;

public class ScheduleCallableDemo {
    public static void main(String[] args) {
        ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor();

        try {
            Callable<String> loadStatus = new Callable<String>() {
                @Override
                public String call() {
                    return "READY";
                }
            };

            ScheduledFuture<String> future = scheduler.schedule(
                    loadStatus,
                    500,
                    TimeUnit.MILLISECONDS
            );

            try {
                String status = future.get();
                System.out.println(status); // READY
            } catch (ExecutionException ex) {
                System.err.println("Task lỗi: " + ex.getCause());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                System.err.println("Luồng chờ bị interrupt");
            }
        } finally {
            scheduler.shutdown();
        }
    }
}
```

Here:

- The task is scheduled with a 500-millisecond delay.
- `call()` returns a `String`.
- `ScheduledFuture<String>` allows retrieving the result with the right type.
- `get()` waits until the task finishes running and returns the result or reports an error.

If the task returns `null`, that can still be a normal completion. Do not use a `null` result to infer that the task has not run; check the Future's state and result contract.

## 5. What Is ScheduledFuture?

`ScheduledFuture<V>` combines two contracts:

- `Future<V>`: track results, wait, check completion, and request cancellation.
- `Delayed`: represent an object with a delay expiration time; provides `getDelay(TimeUnit)`.

Therefore, a `ScheduledFuture` not only indicates what result a task has, but also allows observing the remaining delay in relative terms.

Commonly used operations:

| Method | Meaning |
| --- | --- |
| `get()` | Wait for the task to complete and retrieve the result |
| `get(timeout, unit)` | Wait for at most the specified duration |
| `isDone()` | Check whether the task has completed, failed, or been cancelled |
| `isCancelled()` | Check whether the task has been cancelled |
| `cancel(mayInterruptIfRunning)` | Request cancellation of the task |
| `getDelay(unit)` | Estimate the remaining delay before the task becomes due |

Example checking the delay:

```java
ScheduledFuture<?> future = scheduler.schedule(
        new Runnable() {
            @Override
            public void run() {
                System.out.println("Execute");
            }
        },
        10,
        TimeUnit.SECONDS
);

long remainingMillis = future.getDelay(TimeUnit.MILLISECONDS);
System.out.println("Còn khoảng " + remainingMillis + " ms");
```

The `getDelay` value is a measurement at the moment of the call and can change immediately afterward. It is not a guarantee of the exact time the task will start.

## 6. Delay Is Not an Exact Start Time

When calling `schedule(task, 5, SECONDS)`, the task is allowed to start after about five seconds. However, that **does not guarantee the task actually starts at the 5,000 ms mark**.

A task may start later because:

- Workers are busy running another task.
- Multiple tasks become due at the same time.
- The operating system or JVM is under load.
- Garbage collection, CPU contention, or other resources slow down the worker.
- A previous task blocks for a long time on the same scheduler thread.

With `newSingleThreadScheduledExecutor()`, there is only one worker; a long-running task will make other one-shot tasks wait, even when their delays have expired.

Example:

```java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

scheduler.schedule(
        new Runnable() {
            @Override
            public void run() {
                // Giả sử công việc này mất 5 giây.
                performSlowOperation();
            }
        },
        0,
        TimeUnit.SECONDS
);

scheduler.schedule(
        new Runnable() {
            @Override
            public void run() {
                System.out.println("Task thứ hai");
            }
        },
        1,
        TimeUnit.SECONDS
);
```

The second task becomes eligible after one second, yet it may have to wait for the first task to finish. If multiple tasks can run long or are independent, consider a scheduler with multiple workers and appropriate resource control.

**Do not use the scheduler as a hard real-time deadline system.** Standard scheduling APIs provide delayed execution capability, not absolute deadline guarantees.

## 7. Relative Delay and Calendar Points in Time

`schedule` takes `delay` and `TimeUnit`, so it suits requirements such as:

- Run 10 seconds after receiving a request.
- Retry after 2 minutes.
- Send a reminder 30 minutes after an event.
- Perform cleanup after an idle period.

It does not directly represent:

- Run at 09:00 in the Vietnam timezone.
- Run on the first day of every month.
- Run on the next business day.
- Run on a schedule with holiday rules or daylight saving time.

If you need to run at a calendar point in time, the application can compute the delay from the target time and call `schedule`, but you must consider that the system clock can change between calculation and execution. For long-term schedules, multiple timezones, daily recurring schedules, or schedules that must survive restarts, use a scheduler component that manages calendars and persists state.

For timeouts or elapsed durations, prefer a monotonic clock such as `System.nanoTime()` to measure elapsed time; do not use `System.currentTimeMillis()` as an accurate duration clock because the calendar clock can be adjusted.

## 8. Handling Task Results and Exceptions

A one-shot task can finish in three main ways:

1. **Success:** the Runnable finishes or the Callable returns a result.
2. **Failure:** the task throws an exception.
3. **Cancelled:** the Future is cancelled before completion or while running.

For a task submitted via `schedule`, an exception does not necessarily appear directly on the thread that called `schedule`. With `ScheduledThreadPoolExecutor`, the task is managed through a Future; errors can be observed when calling `get()` via `ExecutionException`.

```java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<String> future = scheduler.schedule(
        new Callable<String>() {
            @Override
            public String call() throws Exception {
                throw new IllegalStateException("Invalid report state");
            }
        },
        1,
        TimeUnit.SECONDS
);

try {
    System.out.println(future.get());
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    System.err.println("Lỗi từ task: " + cause);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
} finally {
    scheduler.shutdown();
}
```

If the task is a `Runnable` and does not need a result, you should still keep the `ScheduledFuture<?>` if you need to track errors or completion status. If you discard the Future, the application needs another error-handling channel such as logging, metrics, or callbacks.

Do not let important exceptions go unnoticed simply because the task runs in the background.

## 9. Timeout When Waiting on ScheduledFuture

`ScheduledFuture.get(timeout, unit)` limits how long the caller waits for a result. It does not change the scheduled execution time and does not automatically cancel the task on timeout.

```java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

try {
    ScheduledFuture<String> future = scheduler.schedule(
            new Callable<String>() {
                @Override
                public String call() throws Exception {
                    Thread.sleep(500);
                    return "done";
                }
            },
            300,
            TimeUnit.MILLISECONDS
    );

    try {
        System.out.println(future.get(100, TimeUnit.MILLISECONDS));
    } catch (TimeoutException ex) {
        System.out.println("Chưa có kết quả trong thời gian chờ");
        // Task có thể vẫn đang chờ đến hạn hoặc đang chạy.
    } catch (ExecutionException ex) {
        System.err.println(ex.getCause());
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
} finally {
    scheduler.shutdown();
}
```

There are two separate durations:

- **Delay before the task becomes eligible to run:** configured via `schedule`.
- **Caller's timeout when waiting for the result:** configured via `future.get(timeout, unit)`.

For example, with a 300 ms delay and a 100 ms wait timeout, the caller can time out before the task even becomes due. The task is still held by the scheduler to run later if not cancelled.

If the task is already due but the worker is busy, the caller can also time out while the task is still waiting for a worker.

## 10. Cancelling a Scheduled Task

`ScheduledFuture` extends `Future`, so you can call `cancel`:

```java
ScheduledFuture<?> future = scheduler.schedule(
        new Runnable() {
            @Override
            public void run() {
                sendReminder();
            }
        },
        1,
        TimeUnit.HOURS
);

// Người dùng hủy yêu cầu trước khi task đến hạn.
boolean cancelled = future.cancel(false);
System.out.println("Đã yêu cầu hủy: " + cancelled);
```

Parameter meanings:

- `cancel(false)`: requests cancellation without interrupting the task if it has already started. If the task has not run yet and cancellation succeeds, it will not be executed.
- `cancel(true)`: if the task is running, allows sending an interrupt to the worker. The task must respond to the interrupt to stop cooperatively.

Notes:

- `cancel` returns a boolean indicating whether the cancellation request succeeded.
- If the task has already completed, cancellation typically does not succeed.
- If the task is running, cancellation does not mean the thread is forcibly stopped immediately.
- After a Future is cancelled, calling `get()` throws `CancellationException`.
- There is a race between when the task starts and when the caller calls `cancel`; design tasks to tolerate the case where the task has already started.

### 10.1. Removing Cancelled Tasks from the Queue

With `ScheduledThreadPoolExecutor`, a task cancelled before becoming due may still remain in the delayed queue until the original delay time passes. If an application creates very many tasks with long delays and cancels them frequently, the queue can hold onto cancelled items for a period of time.

Since Java 7, `ScheduledThreadPoolExecutor` has `setRemoveOnCancelPolicy(true)` to request removing cancelled tasks from the queue immediately upon cancellation:

```java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

scheduler.setRemoveOnCancelPolicy(true);
```

This API is especially useful for systems with many one-shot schedules that get cancelled. If using the factory `Executors.newScheduledThreadPool`, the return type is `ScheduledExecutorService`; to configure specific policies, you need to own a `ScheduledThreadPoolExecutor` directly or manage the instance appropriately.

## 11. Managing the Scheduler Lifecycle

`ScheduledExecutorService` is an `ExecutorService`, so its lifecycle needs explicit management:

- `shutdown()`: stops accepting new tasks, allowing already-accepted tasks to proceed according to the shutdown policy.
- `shutdownNow()`: requests stopping, typically interrupting running tasks and returning waiting tasks that have not started.
- `awaitTermination(timeout, unit)`: waits for the executor to terminate within a deadline.

With `ScheduledThreadPoolExecutor`, two shutdown policies related to delayed and periodic tasks can be configured:

- `setExecuteExistingDelayedTasksAfterShutdownPolicy(boolean)`: determines whether already-scheduled delayed tasks continue to run after `shutdown()`.
- `setContinueExistingPeriodicTasksAfterShutdownPolicy(boolean)`: determines whether periodic tasks continue after shutdown.

This lesson focuses on one-shot tasks; the periodic policy is mentioned to distinguish lifecycles. The default of `ScheduledThreadPoolExecutor` is to continue executing already-accepted delayed tasks after `shutdown()`, while periodic tasks do not continue. Policies can be changed depending on application requirements.

Pattern for closing a scheduler with waiting:

```java
static void stopScheduler(
        ScheduledExecutorService scheduler
) {
    scheduler.shutdown();

    try {
        if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
            scheduler.shutdownNow();

            if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
                System.err.println("Scheduler chưa dừng hoàn toàn");
            }
        }
    } catch (InterruptedException ex) {
        scheduler.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

The component that creates the scheduler usually owns its lifecycle and is responsible for closing it. A service that only receives a shared scheduler should not arbitrarily shut down the application-wide executor.

## 12. Choosing the Worker Count and Avoiding Blocking the Scheduler

`Executors.newSingleThreadScheduledExecutor()` creates a single-worker scheduler. It is simple and suitable when tasks are short, few, or need sequential execution.

`Executors.newScheduledThreadPool(n)` creates a scheduler with `n` core workers, allowing multiple due tasks to run concurrently if workers are available.

| Situation | Recommendation |
| --- | --- |
| A few short tasks, no parallelism needed | Single-thread scheduled executor |
| Multiple independent tasks that can run concurrently | Scheduled thread pool with an appropriate worker count |
| Tasks that may block on I/O for a long time | Offload heavy processing to another executor once the task becomes due |
| Tasks with limited downstream resources | Use a semaphore or connection pool to limit load |
| Tasks needing strict deadlines | Do not rely on a standard scheduler as a hard real-time scheduler |

A useful pattern is using the scheduler only to trigger work, then sending the heavy processing to another executor:

```java
scheduler.schedule(new Runnable() {
    @Override
    public void run() {
        workerExecutor.execute(new Runnable() {
            @Override
            public void run() {
                performHeavyWork();
            }
        });
    }
}, 5, TimeUnit.SECONDS);
```

This approach lets the scheduler worker quickly return to pick up other due tasks. However, you must manage both executors and handle rejection from `workerExecutor`; if the target executor is overloaded, the work may be rejected after the delay has elapsed.

Do not create a new scheduler for each task if a centrally managed scheduler can be used. Creating many small pools increases thread count, makes lifecycle management difficult, and makes system-wide load harder to observe.

## 13. One-Shot Scheduling for a Business Task

The example below simulates a service that sends a reminder after a user creates a request:

```java
// File: ReminderServiceDemo.java
import java.util.concurrent.*;

final class ReminderService {
    private final ScheduledExecutorService scheduler;

    ReminderService(ScheduledExecutorService scheduler) {
        this.scheduler = scheduler;
    }

    public ScheduledFuture<?> remindAfter(
            final String userId,
            long delay,
            TimeUnit unit
    ) {
        return scheduler.schedule(new Runnable() {
            @Override
            public void run() {
                sendReminder(userId);
            }
        }, delay, unit);
    }

    private void sendReminder(String userId) {
        System.out.println("Reminder for " + userId);
    }
}

public class ReminderServiceDemo {
    public static void main(String[] args) {
        ScheduledExecutorService scheduler =
                Executors.newScheduledThreadPool(2);

        try {
            ReminderService service = new ReminderService(scheduler);

            ScheduledFuture<?> reminder = service.remindAfter(
                    "user-100",
                    30,
                    TimeUnit.SECONDS
            );

            // Nếu người dùng hủy yêu cầu trước thời điểm nhắc:
            // reminder.cancel(false);
        } finally {
            // Trong ứng dụng thật, scheduler thường do application
            // lifecycle quản lý; không đóng ngay nếu reminder còn cần chạy.
            scheduler.shutdown();
        }
    }
}
```

The example illustrates returning `ScheduledFuture<?>` so the caller can cancel the reminder. In a real application, you should not close the scheduler right when the registration method finishes if the task still needs to run; the scheduler's lifecycle must outlive the lifecycle of the tasks it manages.

If the task needs to return a result, you can switch to `Callable<V>` and return `ScheduledFuture<V>`. If the task must be persisted across application restarts, an in-memory scheduler is insufficient; the schedule must be stored in a database or durable job system.

## 14. Memory Consistency When Scheduling Tasks

Executor APIs have memory consistency rules. Actions in a thread prior to submitting a task to an executor happen-before actions taken by that task; with `ExecutorService`, actions in the task happen-before the successful retrieval of the result via `Future.get()`.

This matters when preparing data before scheduling:

```java
final class Reminder {
    final String userId;
    final String message;

    Reminder(String userId, String message) {
        this.userId = userId;
        this.message = message;
    }
}

Reminder reminder = new Reminder("user-100", "Renew subscription");

ScheduledFuture<?> future = scheduler.schedule(
        new Runnable() {
            @Override
            public void run() {
                System.out.println(
                        reminder.userId + ": " + reminder.message
                );
            }
        },
        5,
        TimeUnit.SECONDS
);
```

The `reminder` object is created before submitting the task; the executor provides data publication to the task.

However, if the caller modifies mutable state of an object after scheduling while the task reads it, scheduling does not automatically synchronize those modifications. Prefer immutable objects, snapshots, or explicit synchronization mechanisms.

If using `ScheduledFuture` and retrieving a result successfully via `get()`, actions in the computation before completion are published to the thread receiving the result according to the Future contract.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `schedule` runs the task immediately on the caller | The task is executed by the scheduler according to the implementation's policy | Clearly separate task registration from task execution |
| Thinking delay is an exact start time | Busy workers or high system load can cause the task to run late | Treat delay as the earliest time eligible to run |
| Calling `get()` right after schedule on a latency-sensitive thread | The caller is blocked until both the delay and task complete | Wait only when needed; use a timeout or another completion mechanism |
| Thinking timed get cancels the task on timeout | The task may still be waiting or running | Call `cancel` separately according to policy |
| Catching exceptions inside the task without observing the Future | Errors may go unnoticed | Keep the Future or have clear logging/monitoring |
| Using a single-thread scheduler for long-blocking tasks | Other due tasks are delayed | Increase workers or move heavy processing to another executor |
| Using schedule for long-term calendar points without persisting state | Tasks are lost when the process restarts | Use a durable scheduler or persist schedules durably |
| Closing the scheduler immediately after registering a task | Delayed tasks may be affected by shutdown policy | Manage the scheduler according to the application lifecycle |
| Using `cancel(true)` as a forced stop command | The task may not respond to interrupts | Write cooperatively stopping tasks and handle interrupts |
| Creating a new scheduler for every task | Many thread pools, hard to manage resources | Reuse an application-owned scheduler |

## 16. Practice Exercises

**Exercise 1 — One-shot Runnable.** Create a `ScheduledExecutorService`, schedule a Runnable after 2 seconds, and print the actual execution start time. Note that the actual time can be greater than the requested delay.

**Exercise 2 — One-shot Callable.** Schedule a `Callable<Integer>` that returns a value after 500 ms. Obtain `ScheduledFuture<Integer>`, call `get()`, and handle `ExecutionException` and `InterruptedException`.

**Exercise 3 — Timeout without cancelling.** Schedule a task after 1 second, call `get(100, MILLISECONDS)`. Catch `TimeoutException`, then wait on the same Future again. Explain why the task can still run and return a result.

**Exercise 4 — Cancelling before deadline.** Schedule a task after 30 seconds and then call `cancel(false)` after 1 second. Check `isCancelled()` and explain why the task will no longer execute if cancelled successfully before starting.

**Exercise 5 — Single-worker vs. multi-worker scheduler.** Create two tasks: the first runs long, and the second has a shorter delay. Try a single-thread scheduler and a two-worker pool. Compare the actual start times.

**Exercise 6 — Lifecycle management.** Create a delayed task, call `shutdown()`, and observe the behavior under the default policy of `ScheduledThreadPoolExecutor`. Then try `setExecuteExistingDelayedTasksAfterShutdownPolicy(false)`. Explain the difference and choose a suitable policy for an application.

## 17. Key Takeaways

- **`ScheduledExecutorService.schedule(Runnable, delay, unit)`** schedules work that does not return a result; the **Callable overload** returns `ScheduledFuture<V>` to receive a result.
- `schedule` uses a **relative delay**, not an absolute calendar time; delay is when the task becomes eligible to run, without guaranteeing an exact start time.
- `ScheduledFuture` combines `Future` and `Delayed`, enabling `get`, timed get, status checks, cancellation, and inspecting remaining delay.
- `TimeoutException` from timed get only ends the caller's wait; the task may still be waiting or running. To cancel, `cancel` must be called separately.
- Exceptions in a task are observed via the Future, typically through `ExecutionException.getCause()`; keep the Future or design an appropriate logging/monitoring channel.
- Choose the worker count based on processing time and level of parallelism; long-blocking tasks on a single-thread scheduler can delay all other due tasks.
- Manage the scheduler according to the application lifecycle, understand shutdown policies, and use durable scheduling if schedules must survive restarts.
