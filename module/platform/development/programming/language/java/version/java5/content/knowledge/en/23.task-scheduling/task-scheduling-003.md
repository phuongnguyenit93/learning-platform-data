# scheduleAtFixedRate and Fixed-Rate Period Calculation

`ScheduledExecutorService.scheduleAtFixedRate(...)` is used to run a periodic task according to **scheduled start marks**. After the first run, subsequent runs are scheduled at a fixed cadence: the next scheduled mark equals the previous scheduled mark plus `period`. Therefore, the period is not recalculated from the time the task just finished.

This characteristic fits work that needs a steady time cadence, such as periodic sampling, sending heartbeats, updating metrics periodically, or checking status on a schedule. However, fixed-rate is not a real-time system: if a run takes longer than the period, the next run is delayed and may start immediately after the previous one finishes; the same periodic task does not overlap with itself.

This lesson belongs to the **Task Scheduling** chapter of the `JAVA_VERSION_JAVA5` module. Its content focuses on the API contract still used in modern Java, how time marks are calculated, comparisons with fixed-delay, error handling, and safely cancelling periodic tasks.

## 1. How Does `scheduleAtFixedRate` Work?

API signature:

```java
ScheduledFuture<?> scheduleAtFixedRate(
    Runnable command,
    long initialDelay,
    long period,
    TimeUnit unit
);
```

Parameters:

- `command`: the task to be executed repeatedly.
- `initialDelay`: the wait time before the first execution.
- `period`: the time interval between consecutive **scheduled start marks**.
- `unit`: the unit of `initialDelay` and `period`.

`period` must be **greater than 0**. If a value less than or equal to 0 is passed, the API throws `IllegalArgumentException`.

Example:

```java
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(2);

ScheduledFuture<?> heartbeat = scheduler.scheduleAtFixedRate(
    () -> System.out.println("heartbeat"),
    2,
    5,
    TimeUnit.SECONDS
);
```

The task starts after about 2 seconds. Subsequent scheduled start marks are spaced 5 seconds apart, calculated according to the established fixed-rate schedule. `scheduleAtFixedRate` returns a `ScheduledFuture<?>` for the caller to track or cancel the cycle.

## 2. The Period Is Calculated from the Scheduled Mark, Not from Task Completion

Suppose:

- `initialDelay = 2` seconds.
- `period = 5` seconds.
- Each execution takes about 2 seconds.

Expected timeline:

```text
Thời gian (giây):  0    2    4    7    9    12
                   |    |    |    |    |     |
                   tạo  run1 kết thúc
                        run1      run2 kết thúc
                                  run2       run3

Mốc bắt đầu dự kiến: 2, 7, 12, 17, ...
```

The first run starts at scheduled mark 2. The next is scheduled at mark 7, then 12, 17... If the task finishes before the next mark, the worker waits until that mark.

This can be described by the formula:

\[
T_n = T_0 + n \times P
\]

Where:

- `T_0` is the scheduled start mark of the first run.
- `P` is the `period`.
- `T_n` is the scheduled start mark of the `n`-th run (with the first run corresponding to `n = 0`).

These marks are relative target schedules managed by the scheduler. Actual execution times also depend on task duration, worker availability, and system load.

## 3. Timeline When a Task Takes Longer Than the Period

This is the most important point when choosing fixed-rate. Suppose `period = 5` seconds, but each task run takes 7 seconds:

```text
Mốc dự kiến:  0       5       10      15      20
              |-------|-------|-------|-------|

Thực tế:
Run 1:        [----------- 7s -----------]
Run 2:                                  [----------- 7s -----------]
Run 3:                                                                  ...

             bắt đầu 0                 bắt đầu khoảng 7
```

The mark for the second run (5 seconds) arrived while the first run was still executing. The scheduler **does not run the second execution overlapping the first**. When the first finishes, the next one can start immediately because its scheduled mark is already overdue.

If the task consistently takes longer than `period`, runs may execute back-to-back with almost no rest interval. This is commonly referred to as catch-up behavior in fixed-rate scheduling. The API does not automatically discard all overdue marks to run only a single latest one.

Consequences:

- One periodic task can occupy a worker almost continuously.
- Other tasks sharing the scheduler may be delayed if no idle workers remain.
- Increasing the worker count can give other independent tasks a chance to run, but **does not make the same periodic task run in parallel with itself**.
- If the work does not need to stick to fixed start marks and requires a sufficient rest after each run, fixed-delay is usually more suitable.

## 4. No Overlap Between Two Runs of the Same Periodic Task

By the `ScheduledExecutorService` contract, successive executions of the same periodic task do not overlap. In addition, the effects of a prior execution happen-before the effects of the subsequent execution, even when the scheduler uses different worker threads for the two runs.

Example:

```java
AtomicInteger running = new AtomicInteger();
AtomicInteger maxRunning = new AtomicInteger();

Runnable task = () -> {
    int current = running.incrementAndGet();
    maxRunning.accumulateAndGet(current, Math::max);
    try {
        doWork();
    } finally {
        running.decrementAndGet();
    }
};
```

For a `Runnable` registered periodically exactly once, `maxRunning` will not exceed 1 solely due to runs of that registration itself. However, if the same logic is registered as **two separate periodic tasks**, the two registrations can run concurrently on different workers.

Do not confuse this guarantee with all data accessed by the task being automatically thread-safe. A periodic task can still share state with request threads, other tasks, or other components; those accesses require separate synchronization mechanisms.

## 5. Example of Periodic Execution and Cancellation with `ScheduledFuture`

Complete example:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class FixedRateDemo {
    public static void main(String[] args) throws InterruptedException {
        ScheduledExecutorService scheduler =
            Executors.newScheduledThreadPool(1);

        AtomicInteger sequence = new AtomicInteger();

        ScheduledFuture<?> periodic = scheduler.scheduleAtFixedRate(
            () -> {
                int number = sequence.incrementAndGet();
                System.out.println(
                    "Run " + number + " at " + System.nanoTime()
                );
            },
            1,
            3,
            TimeUnit.SECONDS
        );

        try {
            // Phần ứng dụng khác tiếp tục hoạt động.
            Thread.sleep(10_000);
        } finally {
            periodic.cancel(false);
            scheduler.shutdown();
            if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                scheduler.shutdownNow();
            }
        }
    }
}
```

The example uses `nanoTime()` to observe elapsed time within a single execution. The returned value is not a calendar date/time and should not be displayed as an absolute timestamp.

`periodic.cancel(false)` prevents future runs. If a run is currently executing, `false` means do not request interrupting that run; it can complete normally. Afterward, the scheduler is shut down and awaited with a time limit.

If you need to request interrupting the currently running execution, you can use `cancel(true)`. The task must still cooperate with interrupts and release resources properly.

## 6. Comparing Fixed-Rate and Fixed-Delay

Java provides two commonly used repeating scheduling approaches:

- `scheduleAtFixedRate`: the period is calculated from scheduled start marks.
- `scheduleWithFixedDelay`: the delay is calculated from when one execution finishes until the next one starts.

| Criterion | `scheduleAtFixedRate` | `scheduleWithFixedDelay` |
| --- | --- | --- |
| Reference point for period | Scheduled start marks on a fixed cadence | Completion time of the previous run |
| When task takes less time than period | Waits until the next start mark | Waits the full delay after the task finishes |
| When task takes longer than interval | Marks can be overdue; the next run may start immediately after the previous finishes | Always waits the full delay after the previous run finishes |
| Actual execution cadence | Aims to stick to a fixed cadence | Actual cycle = task duration + delay |
| Use when | Sampling/heartbeat cadence needs to follow a schedule | Polling or work that needs rest after each run |

Example with the same task taking 2 seconds:

```text
Fixed-rate, period = 5s:
Start: 0, 5, 10, 15, 20, ...

Fixed-delay, delay = 5s:
Start: 0, 7, 14, 21, 28, ...
       |--2s--|--5s delay--|
```

If task duration varies, fixed-delay keeps a rest interval after each completion. Fixed-rate maintains the target cadence; the actual rest time varies depending on task duration and delays.

Do not choose fixed-rate just because you want "run every 5 seconds." Determine whether the requirement is **every 5 seconds from schedule marks** or **rest 5 seconds after processing finishes**.

## 7. Unhandled Exceptions Will Stop Subsequent Runs

If one execution of a periodic task terminates with an exception, subsequent runs of that registration are suppressed (they stop running). This is a common cause of periodic jobs running once and then falling silent.

Example:

```java
ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
    () -> {
        refreshCache(); // Nếu ném RuntimeException, chu kỳ bị dừng.
    },
    0,
    1,
    TimeUnit.MINUTES
);
```

If `refreshCache()` throws an unhandled exception, the periodic future completes abnormally. This can be observed via:

```java
if (future.isDone()) {
    try {
        future.get();
    } catch (ExecutionException e) {
        logger.error("Periodic task đã dừng do lỗi", e.getCause());
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    } catch (CancellationException e) {
        logger.info("Periodic task đã bị hủy");
    }
}
```

`isDone()` will be `true` when the periodic computation is cancelled or terminates abnormally. While the cycle continues operating normally, `Future.get()` does not return a normal result because the periodic task has not completed.

If you want the scheduler to continue on the next cycle after encountering a recoverable error, handle the error **inside the task**:

```java
Runnable safeRefresh = () -> {
    try {
        refreshCache();
    } catch (RecoverableRefreshException e) {
        logger.warn("Lần refresh này thất bại, sẽ thử ở chu kỳ tiếp theo", e);
    }
};
```

Only catch errors that the application actually knows how to handle. Do not catch every `Throwable` and ignore it, as that can hide critical failures or an unsafe process state.

## 8. `ScheduledFuture` and the State of a Periodic Task

`scheduleAtFixedRate` returns `ScheduledFuture<?>`. It extends `Future` and provides additional delay information:

| Method | Meaning |
| --- | --- |
| `cancel(false)` | Cancels and prevents future runs; does not request interrupting a running execution |
| `cancel(true)` | Cancels and requests interrupting if an execution is currently running |
| `isCancelled()` | Checks whether the future has been cancelled |
| `isDone()` | Checks whether the computation has ended; a periodic future is usually only done when cancelled or failed |
| `get()` | Waits for the future to end; for an active periodic task, the call usually waits until cancelled or failed |
| `getDelay(unit)` | Estimates the remaining time until the next execution |

Do not call `get()` on an active periodic future from a worker that needs to keep processing other runs; this operation waits until the future ends and can block the calling thread indefinitely.

To monitor a job, `isDone()`, `isCancelled()`, `getDelay(...)`, and scheduler metrics are commonly used. Only call `get()` when there is a reason to wait for termination or retrieve an error after the future has finished.

## 9. Relative Time and the System Clock

The methods of `ScheduledExecutorService` accept a **relative delay**, not an absolute calendar date-time timestamp. Scheduling is based on elapsed time, not a guarantee to run at an exact hour on a calendar clock.

Example:

```java
scheduler.scheduleAtFixedRate(
    task,
    0,
    24,
    TimeUnit.HOURS
);
```

The snippet above schedules at 24-hour intervals between scheduled marks. It is **not equivalent** to "run at 09:00 every day in the local timezone." A calendar day can be longer or shorter than 24 hours when timezone rules or daylight saving time change.

If the requirement is to run at a specific local hour each day:

1. Use `ZonedDateTime`/`ZoneId` to calculate the next calendar point in time.
2. Compute the relative delay to that point in time.
3. Use `schedule(...)` for the next run.
4. After processing, recalculate the next calendar mark instead of hard-adding 24 hours.

Do not use `System.currentTimeMillis()` as a monotonic timer for periods. The system clock can be adjusted; when measuring elapsed duration within a process, `System.nanoTime()` is more appropriate. `ScheduledExecutorService` manages relative delays according to the API contract.

## 10. Periodic Tasks and Shared Resources

Runs of the same periodic task do not overlap, but the task can still share data with other threads:

```java
private final AtomicLong lastSuccessfulRun = new AtomicLong();

Runnable refresh = () -> {
    refreshExternalData();
    lastSuccessfulRun.set(System.nanoTime());
};
```

Here `AtomicLong` helps publish the latest timestamp between threads. If the task updates multiple fields that must be mutually consistent, one atomic per field is insufficient; an immutable snapshot or a shared lock guard is needed.

Another note: a periodic task should not hold a lock for a long time while request threads also need that lock. A long-running task can stall other threads even though the scheduler does not overlap the task with itself.

If you need to prevent multiple application instances from performing a periodic job at the same time, the non-overlap guarantee of a single registration inside one JVM is not enough. System-level coordination mechanisms such as a distributed lock, lease, or centralized scheduler with persisted state are needed.

## 11. Choosing the Worker Count for `ScheduledThreadPoolExecutor`

`Executors.newScheduledThreadPool(n)` creates a scheduler with a fixed core worker count. A worker running a long periodic task cannot process other tasks during that time. If there are multiple independent periodic jobs, choose the worker count based on the number of tasks that can run concurrently and their processing durations.

A few notes:

- One periodic registration does not overlap with itself.
- Different periodic registrations can run concurrently if the scheduler has enough workers.
- With one worker, a long task can delay other due tasks.
- Increasing the worker count does not fix an individual task that always runs longer than its period; it only adds capacity for other tasks.
- `ScheduledThreadPoolExecutor` operates with core workers and its own delayed task queue; do not mechanically apply assumptions about `maximumPoolSize` from a standard `ThreadPoolExecutor`.

The API documentation recommends avoiding setting `corePoolSize` to 0 or enabling `allowCoreThreadTimeOut` for `ScheduledThreadPoolExecutor`, because that can leave no workers available to process tasks when they become due.

## 12. Cancelling and Closing the Scheduler

Cancelling a periodic future prevents future runs, whereas shutting down the executor ends the scheduler's lifecycle. These two operations have different scopes:

```java
ScheduledFuture<?> job =
    scheduler.scheduleAtFixedRate(task, 0, 10, TimeUnit.SECONDS);

// Chỉ dừng một job:
job.cancel(false);

// Khi component sở hữu scheduler kết thúc:
scheduler.shutdown();
if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
    scheduler.shutdownNow();
}
```

If a scheduler is shared among multiple components, a component that only owns a job should cancel its own future, not shut down the shared scheduler. The component that owns the scheduler is responsible for closing the entire executor.

When a task is running, `cancel(true)` can send an interrupt. The task must check for interrupts or use interruptible blocking operations, then release resources. `cancel(false)` does not interrupt the current run, yet still prevents subsequent runs per the future contract.

## 13. Common Mistakes and How to Fix Them

| Mistake | Cause | Fix |
| --- | --- | --- |
| Thinking period is measured from task completion | Confusing fixed-rate with fixed-delay | Use `scheduleWithFixedDelay` if rest after each run is needed |
| Task runs longer than period and expecting the next run to be skipped | Fixed-rate keeps scheduled marks; the next run may start right when a worker is free | Evaluate task duration, increase period, or switch to fixed-delay |
| Assuming the same periodic task will run in parallel to catch up | Scheduler does not overlap successive runs of the same registration | Split work into independent tasks if parallelism is truly needed |
| Periodic job runs only once | An execution threw an exception and subsequent runs were suppressed | Handle recoverable errors inside the task and observe the future |
| Calling `Future.get()` and expecting it to return after one cycle | Periodic future is not done while still active | Track status or cancel the future before waiting for termination |
| Using `24 HOURS` for a daily 9 AM schedule | A 24-hour interval differs from a calendar day in a timezone | Compute the next run with `ZonedDateTime` and reschedule |
| Using `cancel(false)` while expecting a running task to stop immediately | `false` does not request interrupting the current run | Use `cancel(true)` when appropriate and ensure the task cooperates |
| One job slows down other jobs | Scheduler has too few workers or the job holds resources too long | Evaluate pool size, duration, and isolate workloads |
| Every JVM runs the same job in a multi-instance environment | Non-overlap guarantee applies only within a single registration | Use distributed coordination or a centralized scheduler |

## 14. Practice Exercises

### Exercise 1: Computing Scheduled Marks

A periodic task has `initialDelay = 4` seconds and `period = 6` seconds.

**Question:** What are the first scheduled start marks?

**Answer:** 4, 10, 16, 22, 28 seconds from registration, assuming no execution delay.

### Exercise 2: Task Running Longer Than Period

A task takes 9 seconds to run but is scheduled at a fixed-rate every 5 seconds.

**Question:** Does the scheduler run the second execution in parallel with the first at the 5-second mark?

**Answer:** No. The same periodic registration does not overlap. When the first finishes around second 9, the next one is already overdue and can start immediately afterward.

### Exercise 3: Choosing Fixed-Rate or Fixed-Delay

A job calls an external service and needs to rest at least 10 seconds after each call completes to avoid creating continuous load.

**Answer:** `scheduleWithFixedDelay` is more appropriate because the rest interval is measured from when the previous run finishes.

### Exercise 4: Job Stops After the First Run

A periodic task calls a method that can throw `RuntimeException`. It runs once and then stops running.

**Answer:** An exception escaping a run causes subsequent executions to be suppressed. Handle recoverable errors inside the task, while logging and monitoring failures.

### Exercise 5: Local-Time Schedule

A system needs to run at 08:30 every day in `Asia/Ho_Chi_Minh`.

**Hint:** Calculate the next point in time using `ZonedDateTime` with `ZoneId.of("Asia/Ho_Chi_Minh")`, convert it into a relative delay, and schedule one-shot; after each run, recalculate the next calendar day. Do not assume every day is always exactly 24 hours.

## 15. Rules for Applying in Modern Java

1. Use `scheduleAtFixedRate` when you need to stick to **scheduled start marks on a fixed cadence**; use `scheduleWithFixedDelay` when you need a sufficient rest interval after each completion.
2. `period` must be greater than 0; `initialDelay` is the relative time before the first run.
3. If a task takes longer than the period, later marks become overdue; the next run may start immediately when the current run finishes, but the same registration does not overlap.
4. An exception escaping a periodic task suppresses subsequent runs; handle recoverable errors inside the task and observe `ScheduledFuture`.
5. Use `cancel` to stop one registration; only shut down the scheduler when the component owning the executor terminates.
6. Do not wait on `get()` on an active periodic future; use status, delay, or observe errors after the future completes.
7. Treat `period` as relative time, not a local calendar date-time schedule; use `ZonedDateTime` and reschedule if you need to run by calendar hour.
8. Choose the worker count based on independent jobs and processing durations; one long job can delay other jobs on a small scheduler.
9. If the same job runs across multiple application instances, add distributed coordination mechanisms; the scheduler's non-overlap applies only within a single registration.

`scheduleAtFixedRate` is useful when work requires a steady target cadence. Understanding scheduled marks, behavior when tasks run long, the non-overlap rule, and how exceptions stop the cycle will help design schedulers that are predictable, monitorable, and safe to operate.
