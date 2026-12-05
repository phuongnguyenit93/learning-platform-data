# ScheduledExecutorService and Delayed Task Execution

## 1. Scheduling Tasks Instead of Manually Creating Threads and Sleeping

Many applications need to perform a piece of work after a period of time: sending a reminder after a few seconds, retrying an operation after a temporary service failure, refreshing data periodically, or checking status on a schedule.

A commonly seen approach is creating a thread and calling `Thread.sleep(...)` before doing the work. This approach can work for small examples, but when there are many tasks, the application must manually manage threads, interruption, execution schedules, state, and stopping individual tasks.

`ScheduledExecutorService` in `java.util.concurrent` provides an executor-based scheduling API:

- Run a task once after a delay.
- Run a task periodically at a fixed rate.
- Run a task periodically with a delay measured from when the previous run finishes.
- Obtain a `ScheduledFuture` to track, retrieve the result, or request cancellation.

This API was introduced in Java 5 and remains the standard foundation in modern Java. It is suitable for background tasks with relative schedules within a single JVM process. It is not a real-time scheduler, does not persist schedules across JVM restarts, and does not replace distributed scheduling systems or business calendar scheduling.

This lesson belongs to the **Task Scheduling** chapter of the `JAVA_VERSION_JAVA5` module. Its content focuses on `schedule`, `scheduleAtFixedRate`, `scheduleWithFixedDelay`, how to use `ScheduledFuture`, error handling, task cancellation, and scheduler lifecycle management.

## 2. What Is ScheduledExecutorService?

`ScheduledExecutorService` extends `ExecutorService` and adds methods for scheduling execution:

```java
public interface ScheduledExecutorService extends ExecutorService {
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

    ScheduledFuture<?> scheduleAtFixedRate(
        Runnable command,
        long initialDelay,
        long period,
        TimeUnit unit
    );

    ScheduledFuture<?> scheduleWithFixedDelay(
        Runnable command,
        long initialDelay,
        long delay,
        TimeUnit unit
    );
}
```

Ways to create a scheduler:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);
```

Or when only a single scheduling worker is needed:

```java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();
```

Roles of the components:

| Component | Role |
| --- | --- |
| `ScheduledExecutorService` | API that accepts delayed or periodic tasks |
| `ScheduledThreadPoolExecutor` | Standard thread-pool-based implementation |
| `TimeUnit` | Time units such as milliseconds, seconds, minutes |
| `ScheduledFuture<V>` | Handle for a scheduled task, extending `Future<V>` and `Delayed` |
| `Runnable` | Task that does not return a result |
| `Callable<V>` | Task that returns a result and can throw an exception |

Typically, applications use `Executors.newScheduledThreadPool(...)` or `Executors.newSingleThreadScheduledExecutor()` to create a scheduler without needing to instantiate `ScheduledThreadPoolExecutor` directly.

## 3. Running Once After a Delay with schedule

`schedule` accepts a task, a delay, and a time unit. The task becomes eligible to run after the delay elapses and when the scheduler has a worker available.

### 3.1. Scheduling a Runnable

```java
ScheduledFuture<?> reminder = scheduler.schedule(
    new Runnable() {
        @Override
        public void run() {
            System.out.println("Đã đến lúc gửi nhắc nhở");
        }
    },
    5,
    TimeUnit.SECONDS
);
```

The `schedule` call returns immediately with a `ScheduledFuture<?>`; the caller does not need to wait five seconds to receive the handle.

`ScheduledFuture` allows you to:

- Check status with `isDone()` and `isCancelled()`.
- Cancel the task with `cancel(...)`.
- Wait for the task to complete with `get()`.
- Wait with a time limit using `get(timeout, unit)`.

With a `Runnable`, `get()` returns `null` if the task completes normally. If the task throws an exception, `get()` throws `ExecutionException` with the root cause in `getCause()`.

### 3.2. Scheduling a Callable to Retrieve a Result

If a result is needed, use the overload that accepts `Callable<V>`:

```java
ScheduledFuture<String> future = scheduler.schedule(
    new Callable<String>() {
        @Override
        public String call() {
            return "REPORT_READY";
        }
    },
    2,
    TimeUnit.SECONDS
);

String status = future.get();
```

`future.get()` waits if the task has not completed yet. If you do not want the caller to wait indefinitely, you can use the overload with a timeout.

### 3.3. A Delay Is Not an Exact Start Time

A delay is the minimum amount of time before a task becomes eligible for execution. It **is not a guarantee that the task will start at that exact moment**.

For example, if a delay of 5 seconds is set:

- The scheduler may start the task after about 5 seconds if a worker is available.
- If all workers are busy, the task may start later.
- Another task may occupy a worker for a long time, increasing the actual delay.
- The operating system and JVM do not provide real-time guarantees for the start time.

Do not use `schedule` for hardware control requirements or hard real-time deadlines. Treat it as a background task scheduler based on relative time.

### 3.4. Zero or Negative Delay

For the one-shot `schedule` methods, a zero or negative delay is treated as a request for immediate execution. However, "immediate" still depends on worker availability to pick up the task and JVM scheduling; it does not mean running synchronously on the calling thread.

For `scheduleAtFixedRate` and `scheduleWithFixedDelay`, `period` or `delay` must be positive. A non-positive value is rejected with `IllegalArgumentException`.

## 4. Running Periodically with scheduleAtFixedRate

`scheduleAtFixedRate` schedules runs at a **fixed cadence** measured from the expected time of the first execution:

```java
ScheduledFuture<?> heartbeat = scheduler.scheduleAtFixedRate(
    new Runnable() {
        @Override
        public void run() {
            sendHeartbeat();
        }
    },
    0,
    10,
    TimeUnit.SECONDS
);
```

Parameters:

1. `command`: the `Runnable` task to run repeatedly.
2. `initialDelay`: the wait time before the first execution.
3. `period`: the interval between scheduled execution times.
4. `unit`: the unit for the two time parameters.

Suppose the initial delay is 2 seconds and the period is 10 seconds; the target times take the form:

```text
T0 + 2s
T0 + 12s
T0 + 22s
T0 + 32s
...
```

The schedule is calculated on a fixed cadence, not "wait 10 seconds after the previous run finishes."

### 4.1. What If One Run Takes Longer Than the Period?

Suppose the period is 5 seconds, but one execution takes 8 seconds:

- The next run does not start concurrently with the previous one.
- Executions of **the same periodic task** do not overlap.
- The next run may start late, immediately after the previous run finishes and a worker can run it.
- The scheduler does not create multiple parallel instances of the same periodic task just to make up for lost time.

The `ScheduledExecutorService` contract specifies that successive executions of a periodic task do not overlap; actions of a previous execution happen-before actions of the subsequent one. This is helpful when the task updates shared state across cycles.

However, if the task frequently takes longer than the period, the schedule will not maintain the desired cadence. You should consider reducing the work per run, increasing the period, or choosing a fixed-delay strategy.

### 4.2. Fixed Rate Is Not a Mechanism for Parallel Execution of the Same Task

The name "fixed rate" easily leads learners to think the scheduler will spawn a new thread at each time mark. That is not the case. A specific periodic task does not overlap with itself, even though other tasks in the scheduler can still run on other workers.

If you need to process multiple independent events in parallel, separate them into distinct tasks and manage concurrency limits; do not rely on a periodic task cloning itself when it slows down.

## 5. Running Periodically with scheduleWithFixedDelay

`scheduleWithFixedDelay` calculates the rest interval from when **the previous run finishes** until the next run starts:

```java
ScheduledFuture<?> cleanup = scheduler.scheduleWithFixedDelay(
    new Runnable() {
        @Override
        public void run() {
            cleanExpiredRecords();
        }
    },
    1,
    15,
    TimeUnit.MINUTES
);
```

If each cleanup takes a different amount of time, the next execution time will shift according to the actual completion time.

For example, with a delay of 10 seconds:

```text
Lần 1: bắt đầu 00s ---- kết thúc 03s
                              |
                              +-- chờ 10s
Lần 2: bắt đầu 13s ---- kết thúc 20s
                              |
                              +-- chờ 10s
Lần 3: bắt đầu 30s ...
```

Differences from fixed rate:

- `scheduleAtFixedRate` tries to maintain a cadence based on periodic marks.
- `scheduleWithFixedDelay` maintains a steady pause after each completion.
- Neither runs executions of the same periodic task overlapping each other.
- Both require a positive period/delay.

### 5.1. Choosing Fixed Rate or Fixed Delay?

| Need | Usually Suitable Method | Reason |
| --- | --- | --- |
| Send heartbeats on a periodic cadence | `scheduleAtFixedRate` | Execution marks are based on a fixed schedule |
| Read metrics periodically, needing a relatively even sampling cadence | `scheduleAtFixedRate` | Does not add task execution duration to the period |
| Clean up data, waiting an interval after cleanup finishes | `scheduleWithFixedDelay` | Each run is separated from the previous by a fixed rest interval |
| Poll an external service without bursting requests after a slow previous run | `scheduleWithFixedDelay` | There is a rest interval after the execution finishes |
| Task with variable runtime needing sufficient rest before the next run | `scheduleWithFixedDelay` | Delay is measured from completion time |

Do not choose based on the name alone. Write down the desired start/end marks and determine whether the interval should be measured from the **schedule mark** or from **when the task completes**.

## 6. ScheduledFuture and Tracking Tasks

`ScheduledFuture<V>` extends `Delayed` and `Future<V>`. It represents a scheduled task, either one-shot or periodic.

Useful methods:

| Method | Meaning |
| --- | --- |
| `get()` | Wait for the result or final state |
| `get(timeout, unit)` | Wait with a time limit |
| `isDone()` | Check whether the task has completed, failed, or been cancelled |
| `isCancelled()` | Check whether the task was cancelled |
| `cancel(mayInterruptIfRunning)` | Request cancellation |
| `getDelay(unit)` | Estimate the remaining delay before execution time, in the specified unit |
| `compareTo(Delayed)` | Compare delay times according to the `Delayed` contract |

For a one-shot task, `get()` returns the result upon normal completion. For a periodic task, `get()` normally does not return while the schedule keeps running; it waits until the task is cancelled or terminates abnormally. Therefore, do not call `get()` on a periodic future in a control thread if the goal is merely to wait for the next run.

`isDone()` on a periodic future usually remains `false` while executions continue normally. It becomes `true` when the task is cancelled or terminates due to an error.

### 6.1. Cancelling a Scheduled Task

```java
ScheduledFuture<?> reminder = scheduler.schedule(
    task,
    1,
    TimeUnit.HOURS
);

// Khi người dùng hủy nhắc nhở:
boolean cancelled = reminder.cancel(false);
```

`cancel(false)` requests cancellation without requesting to interrupt a running task. If the task has already started, it may continue running.

`cancel(true)` requests interrupting the running thread if the implementation can identify that thread. This is still a cooperative request; the task must respond to the interrupt. You must not assume cancellation forcibly terminates code or rolls back side effects.

With a periodic task, cancelling the future prevents subsequent runs. If a run is currently in progress, the interrupt parameter determines whether to request interrupting that run.

### 6.2. Handling Interruption Inside a Task

A background task should clean up resources and respect interrupt requests:

```java
Runnable task = new Runnable() {
    @Override
    public void run() {
        try {
            performWork();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return;
        } finally {
            releaseResources();
        }
    }
};
```

If an API called by the task throws `InterruptedException`, it should not be caught and ignored. If the exception cannot be propagated outward, restore the interrupt flag and exit or transition state according to the task's contract.

## 7. Exceptions in a Periodic Task Can Stop the Repeating Schedule

This is a very important operational point.

If one execution of a task scheduled with `scheduleAtFixedRate` or `scheduleWithFixedDelay` terminates by throwing an exception, subsequent executions of that periodic task will be suppressed (no longer scheduled).

Example:

```java
ScheduledFuture<?> periodic = scheduler.scheduleAtFixedRate(
    new Runnable() {
        @Override
        public void run() {
            refreshCache(); // Nếu ném RuntimeException, lịch có thể dừng.
        }
    },
    0,
    1,
    TimeUnit.MINUTES
);
```

The scheduler does not automatically rerun the periodic task after the previous execution throws an exception. The future enters an abnormal completion state; the caller can observe the error using `get()` and receive an `ExecutionException`.

If you want the schedule to continue after a recoverable business error, you must handle the exception intentionally inside the task:

```java
Runnable resilientTask = new Runnable() {
    @Override
    public void run() {
        try {
            refreshCache();
        } catch (RecoverableException ex) {
            logFailure(ex);
            // Quyết định bỏ qua lần này để chu kỳ sau thử lại.
        }
    }
};
```

You should not catch `Throwable` and ignore all errors. Certain errors such as `OutOfMemoryError` or severe JVM errors should not be masked so execution continues as normal. Only catch error types for which the application has a clear recovery policy, log them thoroughly, and keep state consistent.

### 7.1. Observing Errors of a One-Shot Task

With `schedule(Runnable)`, errors from `run()` are stored in the `ScheduledFuture`. If the caller discards the future and has no other logging mechanism, errors can be hard to observe.

You can wrap the task to record errors:

```java
Runnable monitored = new Runnable() {
    @Override
    public void run() {
        try {
            sendReminder();
        } catch (RuntimeException ex) {
            logFailure(ex);
            throw ex; // Vẫn giữ trạng thái thất bại của Future.
        }
    }
};
```

If the exception is rethrown, the future reflects that the task failed. If it is only logged and not rethrown, the future may complete normally; only do that when the business policy allows treating the error as handled.

## 8. A Scheduler Can Run Multiple Tasks

`ScheduledThreadPoolExecutor` uses a number of workers configured by `corePoolSize`. Different tasks can execute concurrently if workers are idle. With a single-threaded scheduler, one long-running task can delay other tasks.

Example creating a two-worker pool:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);
```

This allows two independent tasks to run concurrently, but it does not mean a specific periodic task overlaps with its own previous run.

### 8.1. MaximumPoolSize Is Not the Way to Scale Capacity for ScheduledThreadPoolExecutor

`ScheduledThreadPoolExecutor` uses an unbounded delayed work queue. Therefore, configuring `maximumPoolSize` larger than `corePoolSize` is not a useful mechanism to expand the scheduler when a queue fills up and workers scale up like in a `ThreadPoolExecutor` using a bounded queue.

You should choose `corePoolSize` based on the number of tasks that may block or run long concurrently, avoiding letting one slow task delay all other schedules. Do not use the scheduler as a place to run unlimited heavy or uncontrolled blocking work.

If a periodic task needs to launch heavy work, you can have the scheduler only emit a signal and hand the work off to a dedicated executor. There must be a limit on outstanding tasks to prevent each tick from creating an ever-growing backlog.

### 8.2. Do Not Let Each Tick Spawn Unlimited Subtasks

For example, a scheduler runs every second, but each time it submits a 30-second task to another executor. Without limits, the number of pending tasks will grow continuously.

A good design needs one of the following rules:

- Skip the new tick if the previous run is still processing.
- Coalesce multiple triggers into a single refresh request.
- Limit the number of active tasks and apply backpressure.
- Choose fixed delay if you want to start the next run only after the work finishes.

Do not treat the scheduler as a self-regulating load-control mechanism.

## 9. Shutdown and Policies When the Scheduler Stops

`ScheduledExecutorService` is an `ExecutorService`, so its lifecycle must be managed:

```java
scheduler.shutdown();

if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
    scheduler.shutdownNow();
}
```

`shutdown()` stops accepting new tasks, but the behavior for already-scheduled tasks also depends on `ScheduledThreadPoolExecutor` policies.

Two important policies:

- `setExecuteExistingDelayedTasksAfterShutdownPolicy(boolean)`: determines whether scheduled delayed one-shot tasks continue to run after shutdown.
- `setContinueExistingPeriodicTasksAfterShutdownPolicy(boolean)`: determines whether scheduled periodic tasks continue after shutdown.

Defaults of `ScheduledThreadPoolExecutor`:

| Policy | Default |
| --- | --- |
| Existing delayed one-shot tasks after shutdown | `true` |
| Existing periodic tasks after shutdown | `false` |
| Remove cancelled tasks from the queue immediately | `false` |

Therefore, after `shutdown()`, already-scheduled one-shot tasks may still wait until their scheduled time and run; existing periodic tasks do not continue by default.

If the application wants to cancel pending delayed tasks on shutdown, it can configure the corresponding policy before shutting down.

### 9.1. Cancelling Tasks and Removing Them from the Delayed Queue

With `ScheduledThreadPoolExecutor`, by default a cancelled task may remain in the delayed queue until its initial delay elapses. If an application frequently creates and cancels many tasks with long delays, the queue may retain cancelled entries longer than necessary.

You can enable:

```java
ScheduledThreadPoolExecutor executor =
        new ScheduledThreadPoolExecutor(2);

executor.setRemoveOnCancelPolicy(true);
```

When this policy is enabled, cancelled tasks are removed from the queue immediately. This is a useful option when many reminder or timeout schedules are created and cancelled frequently.

This only needs to be configured on the `ScheduledThreadPoolExecutor` implementation; the `ScheduledExecutorService` interface does not declare this setter.

## 10. Relative Time, System Clock, and Calendar Schedules

`ScheduledExecutorService` accepts a relative delay/period; it does not directly accept "run at 09:00 tomorrow" or timezone-based calendar rules.

Delays are implemented based on elapsed time and should not be understood as direct comparisons against the system wall clock's displayed time. This is important because the system clock can be adjusted by time synchronization, users, or the runtime environment.

If you need to run after a relative interval such as "in 15 minutes," the scheduler is an appropriate choice. If you need a business calendar schedule, you must convert the desired point in time into an initial delay and consider:

- Timezones and daylight saving time changes in applicable environments.
- System clock adjustments occurring after the delay was computed.
- JVM restarts: in-memory schedules do not recover automatically.
- Requirements for durable execution, multi-node execution, or avoiding duplicate execution.

In modern Java, `java.time` provides clearer date/time and timezone types for computing calendar schedules. Still, `ScheduledExecutorService` remains a relative scheduler within a single JVM; for durable or distributed schedules, use a dedicated scheduler or an appropriate orchestration system.

## 11. Complete Example: Run Once After a Delay and Get the Result

The following example uses Java 5-compatible syntax for the core API. Create the file `DelayedTaskDemo.java`:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class DelayedTaskDemo {

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {

        ScheduledExecutorService scheduler =
                Executors.newScheduledThreadPool(1);

        try {
            ScheduledFuture<String> future = scheduler.schedule(
                new Callable<String>() {
                    @Override
                    public String call() {
                        return "REMINDER_SENT";
                    }
                },
                2,
                TimeUnit.SECONDS
            );

            System.out.println("scheduled=" + !future.isDone());

            try {
                String result = future.get(5, TimeUnit.SECONDS);
                System.out.println("result=" + result);
            } catch (TimeoutException ex) {
                future.cancel(true);
                System.out.println("task did not finish in time");
            }
        } finally {
            scheduler.shutdown();

            if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
            }
        }
    }
}
```

Compile and run:

```bash
javac DelayedTaskDemo.java
java DelayedTaskDemo
```

Expected output:

```text
scheduled=true
result=REMINDER_SENT
```

The line `scheduled=true` is not a general guarantee that the task has never started at the moment of printing; it reflects the state at the exact moment it is read, and the task could run very fast in another environment. The `result` appears after the Future completes successfully.

## 12. Periodic Example: Comparing Fixed Rate and Fixed Delay

To observe the difference, you can record the start and end times of each run. The example below illustrates measuring elapsed time with `System.nanoTime()`:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class PeriodicScheduleDemo {

    private static Runnable createTask(
            final String name,
            final long startNanos,
            final AtomicInteger count,
            final int maxRuns) {

        return new Runnable() {
            @Override
            public void run() {
                int runNumber = count.get() + 1;
                long elapsedMillis =
                        TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - startNanos
                        );

                System.out.println(
                    name + " run=" + runNumber
                    + " elapsedMs=" + elapsedMillis
                );

                try {
                    Thread.sleep(1200);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    return;
                }

                if (runNumber >= maxRuns) {
                    System.out.println(name + " reached demonstration count");
                }
                // Chỉ báo hoàn tất sau khi phần công việc của lần chạy xong.
                count.incrementAndGet();
            }
        };
    }

    public static void main(String[] args) throws InterruptedException {
        ScheduledExecutorService scheduler =
                Executors.newScheduledThreadPool(2);

        long start = System.nanoTime();
        AtomicInteger fixedRateCount = new AtomicInteger();
        AtomicInteger fixedDelayCount = new AtomicInteger();

        ScheduledFuture<?> fixedRate = scheduler.scheduleAtFixedRate(
            createTask("fixedRate", start, fixedRateCount, 3),
            0,
            1,
            TimeUnit.SECONDS
        );

        ScheduledFuture<?> fixedDelay = scheduler.scheduleWithFixedDelay(
            createTask("fixedDelay", start, fixedDelayCount, 3),
            0,
            1,
            TimeUnit.SECONDS
        );

        try {
            while (fixedRateCount.get() < 3 || fixedDelayCount.get() < 3) {
                Thread.sleep(100);
            }
        } finally {
            fixedRate.cancel(true);
            fixedDelay.cancel(true);
            scheduler.shutdown();

            if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
            }
        }
    }
}
```

Compile and run:

```bash
javac PeriodicScheduleDemo.java
java PeriodicScheduleDemo
```

This example uses a runtime per execution of about 1.2 seconds and a period/delay of 1 second. General observations:

- With fixed rate, target marks are based on a 1-second cadence; when a run takes longer than the period, the next run does not overlap and will run late after the previous run finishes.
- With fixed delay, after a run finishes, the scheduler waits an additional 1 second before starting the next run.
- Two independent periodic tasks can run concurrently because the scheduler has two workers; the log order between them is not fixed.

This is a timing demonstration example, not a benchmark or real-time measurement. Do not use the printed millisecond values to infer that the scheduler has fixed precision on all systems.

## 13. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `Thread.sleep` in a dedicated thread for every schedule | Manually managing many threads and lifecycles | Use `ScheduledExecutorService` |
| Assuming a 5-second delay guarantees starting at exactly second 5 | Busy workers or JVM load can make the task run late | Treat delay as the time the task becomes eligible to run |
| Confusing fixed rate with fixed delay | Execution schedule drifts from the goal | Determine whether the reference point is a fixed schedule or completion time |
| Assuming the same periodic task runs overlapping | Incorrect concurrency assumptions | Successive runs of the same periodic task do not overlap |
| Letting an exception escape a periodic task | Subsequent runs are suppressed | Intentionally handle recoverable errors inside the task |
| Calling `get` on a periodic Future in a control thread | May wait indefinitely while the schedule continues | Use the handle to cancel/check status; do not wait for periodic results like a one-shot task |
| Calling `get(timeout)` and thinking the task stopped itself | The worker may still be running | Decide on cancelling and design the task to cooperate with interrupts |
| Using a single-worker scheduler for long-blocking tasks | Other schedules are delayed | Increase workers appropriately or offload heavy work to another executor |
| Creating unlimited subtasks on each tick | Backlog grows continuously | Cap outstanding tasks, skip/coalesce ticks, or use fixed delay |
| Thinking `maximumPoolSize` makes the scheduler auto-expand when the queue fills | The delayed queue is unbounded, so max is not a useful scaling mechanism | Choose `corePoolSize` and design load appropriately |
| Failing to shut down the scheduler | Workers can keep the JVM alive | Manage `shutdown`/`awaitTermination` |
| Cancelling many long-delay schedules while the queue still retains entries | The queue may retain cancelled tasks until the delay expires | Consider the remove-on-cancel policy |
| Using an in-JVM scheduler for schedules that must survive restarts | In-memory schedules are lost when the process stops | Use a durable/distributed scheduling system |

## 14. Self-Check Exercises

Choose the appropriate API and explain:

1. Send a one-time reminder after 30 seconds, needing cancellation if the user leaves the screen.
2. Send a heartbeat at a target cadence of every 10 seconds, without wanting the heartbeat execution duration added to the period.
3. Clean up data where each run must finish and then rest for 5 minutes before starting the next run.
4. A periodic task throws a `RuntimeException` on the second run. Will subsequent runs continue automatically?
5. A task is scheduled for 1 minute later, but the caller calls `get(5, SECONDS)`. What happens after 5 seconds if the task has not run yet?
6. Does `cancel(true)` guarantee that a currently running task stops immediately?
7. A periodic future is still running normally. Does `get()` return after each run?
8. A scheduler has one worker and task A blocks for 20 seconds. Task B is scheduled to run after 1 second. Is B guaranteed to start after exactly 1 second?
9. Why is increasing `maximumPoolSize` not the right way to handle backlog in `ScheduledThreadPoolExecutor`?
10. On shutdown, do existing one-shot delayed tasks and existing periodic tasks have the same default policy?
11. If you need a schedule of "every day at 09:00 in the Asia/Ho_Chi_Minh timezone" that must survive restarts, is `ScheduledExecutorService` alone sufficient?
12. If the scheduler submits a subtask to another executor on every tick, but the subtask runs longer than the period, what risk arises?

**Suggested Answers:**

1. Use `schedule(Runnable, 30, SECONDS)`, keep the `ScheduledFuture`, and call `cancel` when no longer needed.
2. Use `scheduleAtFixedRate`.
3. Use `scheduleWithFixedDelay` with a 5-minute delay.
4. No. An exception causing one periodic execution to terminate abnormally suppresses subsequent runs.
5. `get(timeout)` throws `TimeoutException`; the task is not automatically cancelled.
6. No. It requests an interrupt; the task must cooperate with interruption.
7. No. A periodic Future normally only reaches a terminal state when cancelled or failed; `get()` waits for a terminal state.
8. No. The worker is busy, so B may run late.
9. The scheduler uses an unbounded delayed queue; `maximumPoolSize` does not operate like the bounded work queue of a regular `ThreadPoolExecutor`.
10. No. By default, scheduled delayed one-shot tasks can continue after shutdown; existing periodic tasks do not continue.
11. No. You need calendar/timezone scheduling calculation and a durable schedule storage mechanism or dedicated scheduler.
12. The number of outstanding tasks and backlog grows without bound if there is no admission control or tick skip/coalesce policy.

## 15. References

- [Java SE API — ScheduledExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html): contract for one-shot scheduling and the two types of periodic scheduling.
- [Java SE API — ScheduledThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledThreadPoolExecutor.html): implementation, worker pool, shutdown policies, and remove-on-cancel.
- [Java SE API — ScheduledFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledFuture.html): handle for a scheduled task.
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): results, timeouts, cancellation, and memory consistency.
- [Java SE API — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html): time units and duration conversions.

**Key Takeaways:** `schedule` runs once after a delay; `scheduleAtFixedRate` maintains a cadence based on schedule marks; `scheduleWithFixedDelay` waits for an interval after the previous run finishes. `ScheduledFuture` enables tracking and cancellation, but timeouts do not automatically stop tasks, interrupts require cooperation, and exceptions in a periodic task prevent subsequent runs. Choose the scheduler for relative time, manage worker counts and backlog, and configure shutdown clearly; for calendar schedules or persistence across restarts, use a scheduling mechanism with a suitable lifecycle.
