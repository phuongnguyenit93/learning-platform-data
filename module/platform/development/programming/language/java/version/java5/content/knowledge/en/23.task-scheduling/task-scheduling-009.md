# Scheduling Precision Limits and OS Timer Behavior

## 1. An On-Time Schedule Does Not Mean a Thread Starts to the Millisecond

An application may request running a task after 100 milliseconds, repeating every second, or starting at a specific time. Java's scheduling APIs allow declaring those requests, yet **the exact time a task actually starts is not guaranteed with absolute precision**.

`ScheduledExecutorService` manages when a task becomes eligible for execution. When the due time arrives, the task still needs a worker thread, CPU, and an opportunity to be scheduled by the operating system. If the machine is under high load, workers are busy, the JVM is performing garbage collection, or a thread is blocked on I/O/monitors, the task may start later than the scheduled time.

Therefore, distinguish:

- **Scheduled time:** the expected time when the task becomes eligible to run.
- **Start time:** the time when a worker actually begins executing the task.
- **Completion time:** the time when the task finishes.
- **Lateness:** the delay between actual start time and scheduled time.
- **Execution duration:** the time the task occupies a worker to complete.

Java's standard executor running on a general-purpose operating system provides *best-effort* scheduling, not a hard real-time system with guaranteed worst-case latency bounds. This lesson belongs to the `Task Scheduling` chapter of the `JAVA_VERSION_JAVA5` module. The `ScheduledExecutorService`, `ScheduledThreadPoolExecutor`, `System.nanoTime()`, and `java.time` APIs remain practical in modern Java.

After this lesson, you can:

- Explain why delays and periods are timing requests, not guarantees of an exact start time.
- Distinguish `scheduleAtFixedRate` from `scheduleWithFixedDelay`.
- Understand the effects of the operating system, CPU, GC, JIT, blocking, and container quotas.
- Use a monotonic clock to measure elapsed time and lateness.
- Distinguish relative schedules from wall-clock date/time schedules.
- Design short tasks that do not block scheduler threads and have a lateness-handling policy.
- Understand how exceptions, cancellation, and shutdown affect periodic schedules.
- Measure latency with metrics instead of assuming tasks always run on time.

## 2. What Does ScheduledExecutorService Promise?

`ScheduledExecutorService` extends `ExecutorService` and provides scheduling operations:

~~~java
public interface ScheduledExecutorService {
    ScheduledFuture<?> schedule(
            Runnable command, long delay, TimeUnit unit);

    <V> ScheduledFuture<V> schedule(
            Callable<V> callable, long delay, TimeUnit unit);

    ScheduledFuture<?> scheduleAtFixedRate(
            Runnable command, long initialDelay,
            long period, TimeUnit unit);

    ScheduledFuture<?> scheduleWithFixedDelay(
            Runnable command, long initialDelay,
            long delay, TimeUnit unit);
}
~~~

Meaning of the methods:

| API | Meaning |
| --- | --- |
| `schedule(Runnable, delay, unit)` | Runs once after a relative delay |
| `schedule(Callable, delay, unit)` | Runs once after a delay and returns a result via Future |
| `scheduleAtFixedRate(...)` | Schedules periodically at evenly spaced nominal time marks |
| `scheduleWithFixedDelay(...)` | Schedules the next run after a delay measured from when the previous run finishes |

These APIs ensure a task runs **no earlier than its scheduled eligibility time** under normal implementation conditions, yet impose no upper bound on start delay. For example, scheduling for 10:00:00 does not mean a worker is guaranteed to start at exactly 10:00:00.000.

Reaching the deadline only makes the task eligible to execute. The executor still has to pick a worker, and the worker must be granted CPU by the operating system. If all workers are busy, the task may wait longer. If the machine pauses or the JVM is temporarily halted, the execution schedule is also affected.

Do not use the word "exact" to describe start times if the system has not measured and clearly defined acceptable deviation bounds. For most enterprise applications, what is needed is a **latency SLO** (e.g., p99 lateness below a threshold under defined load conditions), not an absolute timing promise.

## 3. Fixed-Rate and Fixed-Delay Have Different Goals

The two periodic APIs are easily confused because both accept a time interval. The difference lies in the reference point for computing the next run.

### 3.1. scheduleAtFixedRate: Tracking Nominal Marks

With `scheduleAtFixedRate(task, initialDelay, period, unit)`, executions are scheduled at nominal marks:

~~~text
Mốc danh nghĩa:
T0 -------- T0 + P -------- T0 + 2P -------- T0 + 3P
 |              |               |               |
 task 1         task 2          task 3          task 4
~~~

For example, if the period is 5 seconds, scheduled marks are T0, T0+5s, T0+10s... If the first run takes 7 seconds, the next run is already due while the previous one is still running. However, **executions of the same periodic task do not overlap**; the next run starts only after the previous finishes. It may start late relative to the nominal mark to catch up with the schedule.

A single periodic task does not run concurrently with itself across multiple workers merely because the period is shorter than processing time. Earlier runs happen-before later runs of the same periodic task under the `ScheduledExecutorService` contract.

### 3.2. scheduleWithFixedDelay: Keeping a Rest Interval After Each Run

With `scheduleWithFixedDelay(task, initialDelay, delay, unit)`, the delay is measured from **when the previous run finishes** to when the next starts:

~~~text
Bắt đầu       Kết thúc        Chờ delay        Bắt đầu lần sau
   |-------------|----------------|----------------|
       task 1          delay             task 2
~~~

If the task takes 7 seconds and the delay is 5 seconds, the next run starts roughly 12 seconds after the first task started (7 seconds of execution + 5 seconds of rest), excluding system scheduling latency.

### 3.3. Comparison Table

| Criterion | Fixed-rate | Fixed-delay |
| --- | --- | --- |
| Reference point for next run | Initial nominal mark + multiple of period | Previous completion time + delay |
| Task runs longer than period/delay | Fixed-rate schedule may fall behind, without overlapping | Rest interval begins after the task finishes |
| Actual cadence | Tries to track nominal cadence | Cadence equals runtime + delay + scheduler lateness |
| Suitable for | Periodic sampling, cadence heartbeats, tasks needing nominal cadence | Polling needing rest after each run, tasks avoiding bursts |
| Exact start guaranteed? | No | No |

Examples of choosing an API:

- Measuring metrics periodically every minute at a nominal cadence: consider fixed-rate if running late is acceptable and subsequent runs should stick to the old marks.
- Polling a remote service where each poll can take time: fixed-delay usually makes it easier to control the rest interval and avoid bursty calls.
- If execution must occur at an exact civil calendar time such as 09:00 in a timezone, compute the schedule from the wall clock; a 24-hour period does not automatically capture full daily calendar semantics.

## 4. Example Running Periodically and Observing Actual Timing

The following example records start times and execution durations. It does not claim the output will be spaced exactly one second apart; the purpose is to observe latency and processing duration.

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class SchedulingObservationDemo {
    public static void main(String[] args) throws Exception {
        ScheduledExecutorService scheduler =
                Executors.newScheduledThreadPool(1);

        AtomicInteger runNumber = new AtomicInteger();

        Runnable task = () -> {
            int number = runNumber.incrementAndGet();
            long startedAt = System.nanoTime();

            try {
                System.out.printf(
                        "run=%d start=%d thread=%s%n",
                        number,
                        startedAt,
                        Thread.currentThread().getName());

                // Đại diện cho công việc có thời lượng thay đổi.
                TimeUnit.MILLISECONDS.sleep(350);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return;
            } finally {
                long duration = System.nanoTime() - startedAt;
                System.out.printf("run=%d duration=%d ms%n",
                        number, TimeUnit.NANOSECONDS.toMillis(duration));
            }
        };

        ScheduledFuture<?> periodic = scheduler.scheduleAtFixedRate(
                task, 0, 1, TimeUnit.SECONDS);

        try {
            TimeUnit.SECONDS.sleep(5);
        } finally {
            periodic.cancel(false);
            scheduler.shutdown();
            scheduler.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
~~~

The task sleeps for 350 ms only to produce an easily observable duration. In real applications, work can take varying times depending on I/O, lock contention, GC, and CPU load. Do not use sleep as a precision timing technique in production.

If processing time exceeds the period, fixed-rate does not overlap runs of the same periodic task. Subsequent runs may start closer together after the previous task finishes to handle accumulated delay; if the application does not want such catch-up behavior, consider fixed-delay or skipping missed ticks according to a dedicated business policy.

## 5. The Operating System Decides When a Worker Actually Gets CPU

A scheduled executor runs tasks using JVM threads. Once a task is due, the executing thread still needs to be scheduled by the operating system. Start time is influenced by many factors:

- **CPU contention:** many threads/processes needing CPU simultaneously make workers wait their turn.
- **OS scheduler:** general-purpose operating systems optimize overall throughput and responsiveness, without committing hard deadlines for a single Java thread.
- **Thread priority:** thread priority is a hint to the scheduler and is platform-dependent; it is not a deadline mechanism or a guarantee that a task runs first.
- **CPU quota/container throttling:** containers can have CPU time limits; when quota is exhausted within a period, the process can be throttled even when the host has idle CPU.
- **Virtualization and host load:** VMs can be descheduled by the hypervisor or compete for resources with other workloads.
- **Power management:** CPU frequency scaling, power-saving states, and device state transitions can affect latency.

Therefore, the same program with the same period can experience different latencies across a development machine, VM, container, and production. Raising thread priority does not turn a general-purpose OS into a real-time scheduler.

If lower and steadier latency is needed, you must measure in a realistic deployment environment, control CPU quotas and load levels, limit concurrency, reduce blocking, and define achievable SLOs. You cannot solve everything by shrinking the period very small.

## 6. The JVM Can Also Delay Task Startup

Even when the OS has idle CPU, the JVM has activities that affect when a worker resumes running:

| JVM Factor | Possible Impact |
| --- | --- |
| Garbage collection | Certain GC phases can pause the application or increase CPU contention |
| Safepoint | Threads may need to reach a safepoint so the JVM can perform management operations |
| JIT compilation | Compiling hot code consumes CPU; warm-up phase performance differs from steady-state |
| Class loading/initialization | The first run may incur class loading and initialization costs |
| Lock contention | A runnable worker must wait on a monitor or lock held by another task |
| Blocking I/O | The task or worker may wait on network, file, database, or blocking operations |
| CPU/heap pressure | Allocation, paging, memory pressure, and GC can make processing times fluctuate |

Not every GC cycle stops the entire application; modern collectors have many concurrent phases. Still, pauses and indirect latency effects can occur. Measure GC pauses, allocation rate, safepoints, and CPU alongside scheduler lateness if timing requirements matter.

JIT also causes the first run and subsequent runs to differ. Benchmarking a scheduler right after JVM startup may measure class loading and warm-up rather than steady-state latency. If there is a timing SLO, clearly specify whether the startup phase is included in the SLO.

## 7. Relative Delay Is Not a Civil Wall-Clock Schedule

`ScheduledExecutorService` methods accept relative delays/periods. Example:

~~~java
scheduler.schedule(task, 30, TimeUnit.SECONDS);
~~~

This means requesting to run after about 30 seconds from when the schedule was accepted, not "run at 14:30 local time." Delay APIs do not directly provide schedule expressions like "every day at 09:00 in a given timezone."

Two kinds of time must be distinguished:

| Time Type | API/Concept | Used For |
| --- | --- | --- |
| Elapsed/monotonic time | `System.nanoTime()` | Measuring duration, internal timeouts, relative delays |
| Wall-clock time | `Instant.now()`, `Clock`, `ZonedDateTime` | Actual points in time, civil calendars, timestamps |
| Local calendar time | `LocalDateTime` combined with `ZoneId` | Local-hour schedules requiring timezone rules |

The wall clock can be adjusted by NTP synchronization, administrators, or time-setting changes. Therefore, subtracting `System.currentTimeMillis()` should not be used to measure exact durations. `System.nanoTime()` is designed for measuring elapsed time; its value is not a timestamp and has no direct conversion to date/time.

The Javadoc of `ScheduledExecutorService` also notes that expiration of a relative delay does not necessarily coincide with a specific `Date` instant due to clock drift, clock synchronization, and other factors.

## 8. Using nanoTime to Measure Lateness and Duration

To measure how late a task started, compare the actual start time against a computed monotonic deadline. Do not use `currentTimeMillis()` for elapsed measurements because the wall clock can jump.

Example illustrating a fixed-period tick schedule:

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

public final class SchedulerLatenessDemo {
    public static void main(String[] args) {
        long periodNanos = TimeUnit.SECONDS.toNanos(1);
        long firstDeadline = System.nanoTime() + periodNanos;
        AtomicLong expectedStart = new AtomicLong(firstDeadline);

        ScheduledExecutorService scheduler =
                Executors.newSingleThreadScheduledExecutor();

        ScheduledFuture<?> observation = scheduler.scheduleAtFixedRate(() -> {
            long expected = expectedStart.getAndAdd(periodNanos);
            long actual = System.nanoTime();
            long latenessNanos = actual - expected;

            System.out.printf(
                    "lateness=%.3f ms%n",
                    latenessNanos / 1_000_000.0);
        }, 1, 1, TimeUnit.SECONDS);

        try {
            TimeUnit.SECONDS.sleep(5);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            observation.cancel(false);
            scheduler.shutdown();
        }
    }
}
~~~

This example only illustrates how to measure; in production you need to manage shutdown and account for initial offset between calculating `firstDeadline` and the executor accepting the schedule. For intervals smaller than half the `long` range, subtracting `nanoTime` values is designed for safe elapsed-time comparisons across wrap-around.

At a minimum, collect:

- **Scheduled deadline:** expected mark.
- **Actual start:** time the worker starts.
- **Lateness:** actual start minus deadline.
- **Execution duration:** completion time minus actual start.
- **Missed/overdue ticks:** number of scheduled marks elapsed before the task ran, if business logic needs to know.
- **Queue delay/active workers:** pool state at the time the task was delayed.

Measure p50, p95, p99, and maximum over a sufficiently long observation window. A low average does not rule out severe tail latencies. Do not log every high-frequency tick if logging itself adds load; prefer metrics or sampling.

## 9. Date/Time Schedules Need java.time and Explicit Timezones

If business logic requires "every day at 09:00 local time," do not simply set a 24-hour period and assume it always equals one calendar day. A civil day can be longer or shorter than 24 hours when timezone rules change for DST; some localities have nonexistent or repeated hours during DST transitions.

Describe the schedule using `ZonedDateTime`, `ZoneId`, and rules for handling repeated/missing hours. Once the next instant is determined, convert the distance to that instant into a relative delay and schedule it. After each run, recalculate the next occurrence to adapt to wall-clock changes and calendar rules.

Example calculating the delay until 09:00 the next day:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public final class NextDailyRun {
    static Duration delayUntilNextRun(Instant now, ZoneId zone) {
        ZonedDateTime current = now.atZone(zone);
        ZonedDateTime next = current.toLocalDate()
                .plusDays(1)
                .atTime(LocalTime.of(9, 0))
                .atZone(zone);

        return Duration.between(now, next.toInstant());
    }
}
~~~

This code illustrates the rule for choosing the 09:00 run on the next calendar day. When designing multi-timezone systems, explicitly decide how to handle cases where 09:00 falls inside an anomalous DST interval (if the zone has that rule), repeated hours, holidays, and configuration change times. `ZonedDateTime` applies `ZoneRules`; business logic still needs to define the desired choice when local time is missing or ambiguous.

Do not store only "09:00" without storing `ZoneId` if the task must run consistently in a region. Also decide whether the schedule tracks the current wall clock or a fixed instant. If the system clock is adjusted after the delay has been calculated, a pending scheduled delay does not automatically turn into a self-recomputing calendar schedule.

For complex business schedules, consider a dedicated scheduler with schedule persistence and restart recovery. `ScheduledExecutorService` is an in-process scheduling utility; it is not a durable scheduler, cron service, or distributed system guaranteeing exactly-once execution.

## 10. Long or Blocking Tasks Reduce Scheduler Accuracy

`ScheduledThreadPoolExecutor` uses a group of workers to execute due tasks. If all workers are occupied by long or blocking tasks, other tasks must wait even when already due.

Example, a scheduler with only one worker:

~~~java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(1);

scheduler.scheduleAtFixedRate(
        () -> callSlowRemoteService(),
        0, 1, TimeUnit.SECONDS);

scheduler.schedule(
        () -> refreshLocalStatus(),
        2, TimeUnit.SECONDS);
~~~

If `callSlowRemoteService()` takes 10 seconds, the refresh task at second two cannot start on the single worker. The deadline has arrived, yet the worker is not available.

A usually better design is having the scheduler perform **short trigger work**, then delegating heavy processing to another executor:

~~~java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(1);

ExecutorService workers =
        Executors.newFixedThreadPool(4);

scheduler.scheduleAtFixedRate(
        () -> workers.execute(this::performSlowWork),
        0, 1, TimeUnit.SECONDS);
~~~

However, this example can build an unbounded backlog in `workers` if the work is slower than the emission cadence. Separating the scheduler and workers does not automatically create backpressure. You need to limit running/waiting work with a bounded queue, semaphore, anti-overlap flag, or tick-skipping policy.

If business logic prohibits two runs from overlapping, you can use fixed-delay directly or guard with a flag/permit. If you want to skip a tick when the previous one has not finished, express that policy explicitly rather than silently enqueueing every tick.

## 11. Worker Count and Queue of ScheduledThreadPoolExecutor

`Executors.newScheduledThreadPool(n)` creates a scheduler with a configurable number of core workers. In `ScheduledThreadPoolExecutor`:

- `corePoolSize` is the number of core workers executing tasks.
- The work queue is an internal delayed queue holding tasks until they are due.
- `maximumPoolSize` is not a useful concurrency knob for this implementation; the pool behaves like a fixed-core-size pool.
- The delayed queue does not have a finite capacity provided by standard constructors; scheduling too many tasks can retain many objects and consume memory.
- Tasks with identical trigger times are processed according to the implementation's queue rules; do not rely on the completion order of independent tasks.

Because the delay queue is not a typical bounded work queue, control the number of registered schedules and cancel schedules when no longer needed. If an application creates a new schedule per request and forgets to cancel it, delayed tasks can retain references to objects and contexts longer than expected.

Do not increase `maximumPoolSize` expecting `ScheduledThreadPoolExecutor` to auto-scale like `ThreadPoolExecutor` with an `ArrayBlockingQueue`. To increase parallelism, configure an appropriate core pool size or isolate task categories onto separate executors, while measuring contention and CPU cost.

## 12. Exceptions Can Terminate a Periodic Schedule

A periodic task scheduled with fixed-rate or fixed-delay will not continue subsequent runs if one execution terminates with an exception. Its `ScheduledFuture` enters an abnormally completed state; future periodic runs are suppressed.

~~~java
ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(() -> {
    updateMetrics(); // Nếu ném exception thoát ra, chu kỳ sau bị dừng.
}, 0, 10, TimeUnit.SECONDS);
~~~

If an error is recoverable and business logic requires continuing the schedule, handle the exception inside the task with logging/metrics and a bounded retry policy:

~~~java
Runnable guardedTask = () -> {
    try {
        updateMetrics();
    } catch (RecoverableException e) {
        recordFailure(e);
        // Có thể để lần lịch tiếp theo thử lại theo chính sách.
    }
};
~~~

Do not catch `Throwable` and ignore it. Critical errors such as `OutOfMemoryError` should not be masked to keep the scheduler running. Classify recoverable errors, configuration errors, and fatal errors; if retrying, avoid aggressive retries or repeated side effects.

You can check `future.isDone()` and call `get()` after a periodic task stops to inspect the exception. With a periodic Future, `get()` does not return normally after each run; it waits until the schedule is cancelled or terminates abnormally.

## 13. Cancellation, Shutdown, and Policies for Scheduled Tasks

`ScheduledFuture.cancel(...)` cancels future schedules and can request interrupting the current run if `true` is used. It does not roll back side effects that already occurred and does not guarantee a running task stops immediately.

~~~java
ScheduledFuture<?> periodic = scheduler.scheduleAtFixedRate(
        this::refresh,
        0, 30, TimeUnit.SECONDS);

// Không tiếp tục các lần chạy định kỳ:
periodic.cancel(false);
~~~

`ScheduledThreadPoolExecutor` also has policies for handling tasks after shutdown:

| Policy | Default of ScheduledThreadPoolExecutor | Meaning |
| --- | --- | --- |
| `executeExistingDelayedTasksAfterShutdownPolicy` | `true` | Scheduled delayed one-shot tasks may continue after shutdown |
| `continueExistingPeriodicTasksAfterShutdownPolicy` | `false` | Periodic tasks do not continue after shutdown |

If application requirements want shutdown to discard delayed tasks not yet due, `setExecuteExistingDelayedTasksAfterShutdownPolicy(false)` can be configured. If periodic tasks need to continue across shutdown under a special workflow, enable the corresponding policy proactively and understand the executor lifecycle. Do not rely on defaults if the application's shutdown contract requires different behavior.

`shutdown()` stops accepting new tasks; `shutdownNow()` attempts to interrupt workers and returns unstarted tasks. With `ScheduledThreadPoolExecutor`, manage Futures of created schedules, cancel them when the owner no longer needs them, and await termination with a timeout. An in-process scheduler does not persist schedules across JVM restarts.

## 14. Why Is Thread.sleep Not an Accurate Scheduler?

`Thread.sleep(duration)` only asks the current thread to pause for at least the specified duration according to API semantics. When sleep ends, the thread still needs to be rescheduled by the operating system. Thus, sleep likewise does not guarantee the thread resumes at the exact desired millisecond.

A loop like:

~~~java
while (running) {
    doWork();
    Thread.sleep(1_000);
}
~~~

actually creates a cadence equal to **the runtime of `doWork` plus the sleep duration**. If the work takes 200 ms, the start interval may be around 1.2 seconds plus scheduler latency, rather than exactly one second. If you need to track periodic marks, use `scheduleAtFixedRate`; if you need a rest interval after processing, use `scheduleWithFixedDelay`.

Nor should you busy-wait until a deadline by continuously reading `nanoTime()`: that consumes CPU, causes contention, and still does not guarantee the OS runs the thread at the exact moment. A scheduler manages deadlines without forcing the application to spin and waste CPU.

## 15. Measuring and Improving Latency in Production

If a task has timing requirements, define metrics first:

| Metric | Interpretation |
| --- | --- |
| Schedule-to-start latency | Time from deadline until the task actually starts |
| Execution duration | Time the task runs |
| End-to-end latency | Time from when the request was created until processing completes |
| Missed deadline count | Number of times lateness exceeds a business-defined threshold |
| Queue/backlog | Number of waiting tasks or backed-up schedules |
| Active worker count | Number of currently executing workers |
| Rejection/cancellation count | Number of rejected or cancelled tasks |

Remediation measures:

1. Keep tasks on the scheduler short; move long I/O to a dedicated executor.
2. Cap concurrency and backlog, avoiding unbounded enqueueing.
3. Avoid lock contention and do not hold monitors long in periodic tasks.
4. Monitor GC pauses, safepoints, CPU utilization, CPU throttling, and thread contention.
5. Use `nanoTime()` for elapsed/lateness; use `Instant`/`ZonedDateTime` for calendar time.
6. Define clearly how missed ticks are handled: catch up, coalesce, skip, or process latest state only.
7. Set I/O timeouts and cooperative cancellation so workers are not held indefinitely.
8. Isolate schedulers by workload group with different latency requirements.
9. Measure percentiles in a production-like environment under realistic load.
10. Set realistic SLOs instead of promising "to the exact millisecond."

If a task controls hardware, executes financial transactions, or issues commands with strict deadlines, evaluate the entire path from scheduler, network, OS, and hardware through completion confirmation. A Java timer is just one component in that chain.

## 16. Case Study Exercise

A service needs to update cache state every 5 seconds. Each update takes 1 to 8 seconds depending on load. The development team chose:

~~~java
scheduler.scheduleAtFixedRate(
        this::refreshCache, 0, 5, TimeUnit.SECONDS);
~~~

**Questions:**

1. If one refresh takes 8 seconds, will the next run start concurrently on another worker?
2. When the previous run finishes, can the fixed-rate schedule start the next run late compared to the nominal mark?
3. If you want to rest 5 seconds after each refresh completes, which API should you choose?
4. If all scheduler workers are blocked on I/O, will another due task start on time?
5. Use `System.currentTimeMillis()` or `System.nanoTime()` to measure lateness?
6. If `refresh` throws an exception escaping Runnable, will subsequent periodic runs continue?
7. If I/O work is moved to another worker executor, what issue must be controlled to prevent backlog?

### Guided Answers

1. No. Executions of the same periodic task do not overlap.
2. Yes. The nominal mark arrived while the previous run was executing; the next run may start late once a worker is ready.
3. `scheduleWithFixedDelay(...)`.
4. No guarantee. A due task still has to wait for a worker and CPU.
5. Use `System.nanoTime()` to measure elapsed duration/lateness.
6. No. An escaping exception causes periodic execution to terminate abnormally and suppresses subsequent runs.
7. Cap the number of running/waiting tasks, define a tick-skipping or coalescing policy, and avoid creating an unbounded backlog.

## 17. Schedule Design Checklist

Before deploying a scheduler, answer:

1. **Schedule type:** One-shot, fixed-rate, fixed-delay, or calendar time?
2. **Deadline definition:** Is the expected mark a relative delay or civil time with a timezone?
3. **Acceptable latency:** What are the allowed p95/p99/max lateness bounds?
4. **Task duration:** Can the task take longer than its period? If so, how are missed ticks handled?
5. **Non-overlap:** Must one run finish before the next starts?
6. **Worker capacity:** Does the scheduler have enough workers for different task groups?
7. **Blocking:** Does the task do I/O or long lock waits? Should heavy parts move to another worker pool?
8. **Backpressure:** Is queue/backlog bounded? When overloaded, will it drop, coalesce, or reject?
9. **Clock:** Is `nanoTime` used for elapsed time and `java.time` for calendar time?
10. **Failure:** An exception can stop a periodic schedule; who monitors and restarts it?
11. **Lifecycle:** Are Futures cancelled and is the executor shut down properly?
12. **Observability:** Are there metrics for lateness, duration, queue, workers, rejections, and missed deadlines?
13. **Environment:** Has it been measured under actual CPU quotas, GC, network load, and production configuration?
14. **Guarantee bounds:** Does the contract state clearly that the scheduler is best-effort rather than hard real-time?

`ScheduledExecutorService` helps describe execution timing and cadence clearly, yet does not exclusively control the CPU or OS scheduler. Fixed-rate tracks nominal marks; fixed-delay measures rest after the previous run finishes. Both experience latency from workers, OS, JVM, GC, JIT, I/O, and system load. When reliable schedules are needed, pick the right kind of time, measure lateness with a monotonic clock, keep scheduler tasks short, control backlogs, and define how missed ticks are handled. That is how to use Java's scheduling APIs with realistic, operable expectations.
