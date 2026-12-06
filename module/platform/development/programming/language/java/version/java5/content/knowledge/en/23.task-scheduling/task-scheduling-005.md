# Tasks Exceeding Their Period and Non-Overlapping Execution

When scheduling periodic work, execution duration can exceed the period interval. For example, a data synchronization task is scheduled every 30 seconds, yet sometimes takes 50 seconds to complete. Without understanding scheduling policies clearly, an application can produce overlapping runs, process the same data concurrently, contend on resources, or accumulate work.

In modern Java, `ScheduledExecutorService` provides two important periodic policies:

- **Fixed rate** via `scheduleAtFixedRate`: determines cadence based on scheduled start marks.
- **Fixed delay** via `scheduleWithFixedDelay`: calculates a rest interval after the previous run finishes.

For a periodic task registered exactly once, the executor guarantees that executions of that task itself **do not overlap**. If one run extends beyond the period, the next run may start late or run immediately after the previous one finishes. However, if the same work is registered multiple times or triggered from multiple sources, separate registrations can still run concurrently.

## 1. Scheduling Period and Execution Duration Are Two Different Quantities

Let:

- `P`: the desired period between scheduled start times.
- `T`: the actual duration of a single run.
- `D`: the delay from when the previous run completes to when the next run starts.

With fixed rate, the schedule is anchored to the initial cadence. Scheduled start times are `t0`, `t0 + P`, `t0 + 2P`, ... If `T` is greater than `P`, a run finishes after the next scheduled start time. The executor does not overlap runs of the same periodic task; the next run may start late, immediately after the previous one, and then continue following the anchored schedule.

With fixed delay, the next run is only scheduled after the previous run finishes and an additional `D` has elapsed. Thus, the distance between two start times is approximately `T + D`.

```text
FIXED RATE (P = 30s, task duration T = 50s)

Lịch bắt đầu dự kiến:
0s          30s          60s          90s
|------------|------------|------------|
[------ run 1: 50s ------]
                         [------ run 2: 50s ------]
                                                      [run 3 ...]

Các lần chạy của cùng periodic task không chồng lặp.
Lần kế tiếp có thể bắt đầu trễ và có thể nối sát lần trước.

FIXED DELAY (D = 30s, task duration T = 50s)

0s                         50s                         130s
|--------------------------|---------------------------|
[------ run 1: 50s ------]  <--- wait 30s ---> [run 2 ...]

Khoảng nghỉ D bắt đầu sau khi lần chạy trước hoàn tất.
```

Do not confuse period `P` with execution duration `T`. A schedule of "every 30 seconds" does not mean every run is guaranteed to start exactly every 30 seconds under high system load.

## 2. Fixed Rate: Keeping Cadence by Scheduled Start Time

`scheduleAtFixedRate` takes an initial wait time, a period, and a time unit:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);

ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        new Runnable() {
            public void run() {
                refreshMetrics();
            }
        },
        0,
        30,
        TimeUnit.SECONDS
);
```

Executions are scheduled at a fixed rate based on the scheduled start time of the first run and the period. If a run takes longer than the period:

- The executor does not execute two runs of the same periodic task concurrently.
- The next run may start late.
- If the schedule is already overdue, the next run may start immediately after the previous one finishes, with no extra rest interval.
- The API does not create a separate thread for each tick and does not run executions of the same periodic task in parallel to "catch up."

Fixed rate is appropriate when schedule cadence matters, such as emitting periodic metrics or checking status on a cadence. However, if the task routinely takes longer than the period, runs can follow back-to-back and keep a worker almost constantly busy.

### 2.1. Fixed Rate Is Not a Real-Time Guarantee

`scheduleAtFixedRate` does not guarantee the task starts accurately at each clock mark. The schedule can be delayed by:

- Scheduler threads being busy running other tasks.
- The operating system not yet scheduling CPU for the worker.
- A previous task taking longer than expected.
- The JVM performing garbage collection or experiencing high system load.
- External resources such as databases or networks responding slowly.

If the requirement is "run at 08:00 local time every day," `scheduleAtFixedRate` does not automatically handle calendar rules, DST changes, or system clock adjustments. You need to calculate the next point in time using `java.time` (Java 8+) or use an appropriate calendar/cron scheduler.

## 3. Fixed Delay: Waiting After Work Completes

`scheduleWithFixedDelay` defines the rest interval between when one run finishes and when the next run begins:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);

ScheduledFuture<?> future = scheduler.scheduleWithFixedDelay(
        new Runnable() {
            public void run() {
                synchronizeRemoteData();
            }
        },
        0,
        30,
        TimeUnit.SECONDS
);
```

If `synchronizeRemoteData()` takes 50 seconds, the executor waits an additional 30 seconds before starting the next run. The start cadence thus naturally stretches according to actual processing time.

Fixed delay fits work that:

- Needs a rest interval after each processing run.
- Has execution duration varying with data volume or external system latency.
- Should not burst immediately after an overly long execution.
- Needs to reduce pressure on dependent services after each synchronization pass.

For example, if an endpoint check task sometimes takes 8 seconds, using a 20-second fixed delay ensures a 20-second pause after each check finishes.

## 4. Comparing Fixed Rate and Fixed Delay

| Criterion | `scheduleAtFixedRate` | `scheduleWithFixedDelay` |
| --- | --- | --- |
| Reference point for schedule | Scheduled start times on a period | Previous completion time plus delay |
| When task runs longer than configured interval | Next run is late; may start immediately after previous | Still waits the full delay after previous finishes |
| Overlap of same periodic task | No | No |
| Start-to-start spacing | Usually close to period when task is fast; may run back-to-back when overdue | Actual runtime plus delay |
| Best suited for | Scheduled cadence | Resting for an interval after each completion |
| Risk when task is frequently too slow | Runs may execute back-to-back with little rest | Total cycle automatically stretches |

### Choosing by Business Meaning

- Choose **fixed rate** if scheduled times matter and the task needs to maintain a schedule cadence while tolerating late runs when the system is busy.
- Choose **fixed delay** if a steady pause after each completion is needed and you do not want the next run to start immediately when the previous one is late.
- If the requirement is to **skip missed ticks**, keep only one active run, or coalesce multiple ticks into one processing pass, model that policy explicitly. Do not infer that fixed rate automatically skips all missed ticks.

## 5. Non-Overlapping Guarantee Applies to a Single Periodic Registration

The `ScheduledExecutorService` contract guarantees that successive executions of the same periodic task do not overlap. Even when the scheduler has multiple workers, the next execution of the same periodic registration starts only after the previous one finishes.

Example:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(4);

Runnable onePeriodicTask = new Runnable() {
    public void run() {
        rebuildIndex();
    }
};

// Chỉ đăng ký một periodic task.
scheduler.scheduleAtFixedRate(
        onePeriodicTask, 0, 1, TimeUnit.MINUTES);
```

With one registration as above, `rebuildIndex()` is not called concurrently by two runs of that periodic task itself. This property holds even if `rebuildIndex()` takes over a minute.

### 5.1. Multiple Registrations Can Still Overlap

The following code creates **two independent periodic registrations**:

```java
Runnable job = new Runnable() {
    public void run() {
        rebuildIndex();
    }
};

scheduler.scheduleAtFixedRate(job, 0, 1, TimeUnit.MINUTES);
scheduler.scheduleAtFixedRate(job, 0, 1, TimeUnit.MINUTES);
```

The executor only guarantees non-overlap for runs within each registration. Two different registrations can run concurrently on two workers. Similarly, a run invoked directly from a request handler or another executor is not part of that periodic registration chain.

Situations that easily create multiple trigger sources:

- The application creates multiple service instances and each registers the same job.
- Multiple nodes in a cluster run the schedule without leader election or a distributed lock.
- A job is both invoked by the scheduler and manually triggered by an admin endpoint.
- A retry run is submitted to a worker pool while the next periodic run continues to trigger.

If business logic requires single system-wide execution, the non-overlap guarantee of one `ScheduledFuture` inside a single JVM is insufficient. An inter-process coordination mechanism is needed, such as a database lease, distributed lock, or designating one node as the scheduler leader.

## 6. Using AtomicBoolean to Skip Duplicate Triggers from Multiple Sources

When the same job can be triggered by a periodic scheduler and another source, `AtomicBoolean` can be used to allow only one execution at a time within the same JVM:

```java
import java.util.concurrent.atomic.AtomicBoolean;

final class NonOverlappingJob implements Runnable {
    private final AtomicBoolean running = new AtomicBoolean(false);

    public void run() {
        if (!running.compareAndSet(false, true)) {
            // Đã có một lần chạy; bỏ qua trigger này.
            return;
        }

        try {
            performWork();
        } finally {
            running.set(false);
        }
    }

    private void performWork() {
        // Xử lý công việc.
    }
}
```

`compareAndSet(false, true)` is an atomic operation: only one caller succeeds in transitioning state from idle to running. Triggers arriving while the job is running are skipped.

This is a **skip while running** policy. It fits when a new run only needs to process the latest state and duplicate triggers do not need queuing. If every trigger represents a distinct piece of work that must not be lost, it must not be skipped like this example; a queue or durable job storage mechanism is needed.

`AtomicBoolean` only guards triggers within the same process. Two application instances on two machines have two separate `AtomicBoolean` instances, so they can still run concurrently.

### 6.1. Avoid Resetting the Flag Outside finally

If `performWork()` throws an exception and the flag is not reset, all future triggers are skipped:

```java
if (running.compareAndSet(false, true)) {
    performWork();      // Nếu ném lỗi...
    running.set(false); // ...dòng này không chạy.
}
```

Always place the state-release action in `finally`. If you need to distinguish a failed job from a running job, store separate status and metrics; do not use a single boolean to represent the entire business lifecycle.

## 7. A Periodic Task Throwing an Exception Stops Future Runs

An important distinction of a periodic task: if an execution throws an unhandled exception, subsequent executions are suppressed (they stop running).

```java
ScheduledFuture<?> future = scheduler.scheduleWithFixedDelay(
        new Runnable() {
            public void run() {
                refreshCache(); // Nếu ném RuntimeException...
            }
        },
        0,
        30,
        TimeUnit.SECONDS
);
```

If `refreshCache()` throws an exception out of `run()`:

- The current execution terminates abnormally.
- The periodic task is no longer scheduled for future execution.
- `ScheduledFuture` transitions to an abnormally completed state.
- Calling `future.get()` throws `ExecutionException` with the root cause; for a periodic task still running normally, `get()` does not return after each cycle and keeps waiting until the task is cancelled or terminates abnormally.

### 7.1. If Errors Are Transient and You Want the Cycle to Continue

Catch expected exceptions inside the task, log the error, and apply an appropriate retry/backoff policy:

```java
Runnable periodicJob = new Runnable() {
    public void run() {
        try {
            refreshCache();
            recordSuccess();
        } catch (RuntimeException ex) {
            recordFailure(ex);
            // Không ném lại nếu chính sách yêu cầu chu kỳ sau tiếp tục.
        }
    }
};

ScheduledFuture<?> future = scheduler.scheduleWithFixedDelay(
        periodicJob, 0, 30, TimeUnit.SECONDS);
```

Do not catch all `Throwable`s and ignore them. Severe errors such as `OutOfMemoryError` should not be treated as routine business errors. If an error indicates state is no longer safe, let the task terminate abnormally and let the monitoring layer handle it.

If the task continues after an error, verify whether incomplete data state can be recovered on the next run. Simply logging and continuing is insufficient if the previous operation produced partial side effects.

### 7.2. Monitoring the Future of a Periodic Task

```java
if (future.isDone()) {
    try {
        future.get();
    } catch (java.util.concurrent.ExecutionException ex) {
        reportFailure(ex.getCause());
    } catch (java.util.concurrent.CancellationException ex) {
        recordCancelled();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
}
```

`isDone()` on a periodic future usually remains `false` while the schedule is active. It becomes `true` when the periodic task is cancelled or terminates abnormally. Status can be monitored via metrics or a separate monitoring component instead of busy polling.

## 8. Long Tasks Should Not Monopolize Scheduler Workers from Other Jobs

`ScheduledThreadPoolExecutor` uses a worker pool to run due tasks. With a single-worker pool, a long-running periodic task can cause other independent tasks to start late.

Example:

```java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

scheduler.scheduleWithFixedDelay(
        new Runnable() {
            public void run() {
                generateLargeReport(); // Có thể mất vài phút.
            }
        },
        0, 1, TimeUnit.MINUTES);

scheduler.scheduleAtFixedRate(
        new Runnable() {
            public void run() {
                publishHealthMetric();
            }
        },
        0, 10, TimeUnit.SECONDS);
```

If `generateLargeReport()` occupies the worker for a long time, `publishHealthMetric()` may be delayed despite its short period. Choose one of these approaches:

- Use a multi-worker scheduler if independent jobs can run concurrently.
- Separate scheduling triggers from heavy processing workers: the scheduler emits signals, and a worker pool processes them.
- Separate executors by job group so a long job does not delay other critical jobs.
- Limit I/O duration and processing time of each run.

Increasing the worker count does not make the same periodic registration overlap, yet allows **different tasks** to run in parallel. Check thread safety of shared resources.

### 8.1. Scheduler Emits Triggers Only, Worker Pool Does Heavy Work

A role-separation pattern:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(1);
ExecutorService workers = Executors.newFixedThreadPool(4);

Runnable trigger = new Runnable() {
    public void run() {
        workers.execute(new Runnable() {
            public void run() {
                performHeavyWork();
            }
        });
    }
};

scheduler.scheduleWithFixedDelay(
        trigger, 0, 30, TimeUnit.SECONDS);
```

This pattern avoids having the scheduler directly do heavy work, yet **can introduce overlap**: the worker pool receives a new task every cycle even if the previous task is still running. If non-overlapping is required, a guard like `AtomicBoolean` in section 6 or a bounded queuing/coalescing mechanism is needed.

If using `AtomicBoolean`, place the guard around submission and execution so the flag is reset only after the worker completes, not immediately when the trigger finishes submitting. Example:

```java
final AtomicBoolean running = new AtomicBoolean(false);

Runnable trigger = new Runnable() {
    public void run() {
        if (!running.compareAndSet(false, true)) {
            return; // Bỏ tick khi worker trước vẫn chạy.
        }

        try {
            workers.execute(new Runnable() {
                public void run() {
                    try {
                        performHeavyWork();
                    } finally {
                        running.set(false);
                    }
                }
            });
        } catch (RejectedExecutionException ex) {
            running.set(false);
            recordRejected(ex);
        }
    }
};
```

In the example, the flag is reset inside the worker after work finishes; if submission is rejected, it is reset right in the catch block. If the worker pool has a rejection handler that silently discards tasks, the guard could remain held forever because the worker does not run to reset the flag. Therefore, use an explicit reporting rejection policy or design a completion callback that guarantees releasing the state.

## 9. Choosing a Policy When a Cycle Is Missed

When a task takes longer than its period, the business question is not only fixed rate vs. fixed delay; you must also decide **what missed ticks mean**.

| Policy | Desired Behavior | Suggested Implementation |
| --- | --- | --- |
| Run as soon as possible | Stay close to cadence, accept back-to-back runs | `scheduleAtFixedRate` with one periodic registration |
| Rest after completion | Never burst back-to-back; always rest after processing | `scheduleWithFixedDelay` |
| Skip trigger while running | Run only once at a time; duplicate triggers need not be kept | `AtomicBoolean` guard with skip |
| Coalesce multiple triggers | Multiple triggers while busy require only one subsequent run | Pending/coalescing flag or capacity-1 queue |
| Must not lose work | Every request is a unit that must be processed | Durable queue or bounded queue with backpressure |
| Only one node may run | Distributed schedule across a cluster | Leader election, lease, or distributed lock |

Do not pick a policy merely because the API is easy to call. For instance, an aggregate status report on the latest state can usually coalesce ticks; processing individual invoices or events must not drop triggers if each event is a separate piece of work.

## 10. Cancelling Periodic Tasks and Stopping the Scheduler

`scheduleAtFixedRate` and `scheduleWithFixedDelay` return `ScheduledFuture<?>`. A registration can be cancelled:

```java
ScheduledFuture<?> future = scheduler.scheduleWithFixedDelay(
        periodicJob, 0, 30, TimeUnit.SECONDS);

// Ngăn các lần thực thi tiếp theo.
future.cancel(false);
```

- `cancel(false)` prevents the next run and does not request interrupting the currently running execution.
- `cancel(true)` may request interrupting the thread running the task.
- Cancelling the Future does not replace shutting down the scheduler if the application owns the scheduler.
- If the task is running, cancellation does not guarantee the code has exited immediately; the task must cooperate with interruption.

When the application stops, the owner must stop producers, cancel schedules that are no longer needed, and shut down the executor according to lifecycle policy. Do not let services borrowing a scheduler arbitrarily close a shared scheduler.

## 11. Common Mistakes

| Misconception | What Actually Happens | Fix |
| --- | --- | --- |
| Fixed rate creates a new thread for each tick | Runs of the same registration do not overlap | Understand late schedules and next-run timing |
| A task longer than its period will run in parallel with itself | Executor serializes runs of the same periodic task | No extra guard needed if there is only one registration |
| Fixed rate automatically skips all missed ticks | The next run may start right after the previous one to continue the schedule | Define an explicit skip/coalesce policy if needed |
| Fixed delay is measured from the start of the previous run | Delay starts after the previous run finishes | Choose based on the desired rest duration |
| Registering the same Runnable twice still does not overlap | Two independent periodic registrations can run concurrently | Register once or use a guard |
| Increasing pool size makes one periodic task run in parallel | One periodic registration still does not overlap | Pool size only helps different tasks run concurrently |
| Task throws an exception and the schedule still continues | An exception escaping a periodic run suppresses subsequent runs | Catch expected errors and log, or let the task stop intentionally |
| `get()` on a periodic Future returns after each cycle | Future only completes when cancelled or terminated abnormally | Use metrics/status to observe activity |
| `get(timeout)` timing out means the task stopped | The task may still be running | Handle timeout and cancellation separately |
| A single-worker scheduler fits every kind of job | Long jobs can delay other jobs | Separate pools or increase workers by required isolation |
| `AtomicBoolean` protects the entire cluster | It only protects within one JVM | Use distributed coordination if needed |
| Scheduler guarantees exact wall-clock timing | Thread scheduling and system load can cause delays | Use an appropriate calendar scheduler and monitor lateness |

## 12. Practice Exercises

### Exercise 1 — Choosing Fixed Rate or Fixed Delay

A data sync task takes between 5 and 40 seconds. Business requirements specify always resting at least 15 seconds after each sync finishes.

**Answer:** use `scheduleWithFixedDelay` with a 15-second delay. Fixed rate does not guarantee a rest interval after a run completes; if the schedule is overdue, the next run may start immediately.

### Exercise 2 — Task Running Longer Than Period

A periodic task is registered once with `scheduleAtFixedRate` and a 10-second period, yet one run takes 25 seconds. Do two executions of the same registration run concurrently?

**Answer:** no. The next run starts late; if the schedule is already overdue, it may start immediately after the previous run finishes. There is no overlap between runs of the same periodic registration.

### Exercise 3 — Same Runnable Registered Twice

A `Runnable` object is submitted to `scheduleAtFixedRate` twice on a scheduler with two workers. Can there be two concurrent `run()` calls?

**Answer:** yes. These are two distinct periodic registrations. The non-overlap guarantee applies only to executions within the same registration. Use a single registration or an atomic guard if business logic requires skipping while running.

### Exercise 4 — Why Does the Schedule Stop After One Error?

A periodic task throws a `RuntimeException` on the third run. Why do subsequent runs not execute?

**Answer:** an uncaught exception causes the periodic computation to terminate abnormally; the executor suppresses future executions and the Future completes exceptionally. If the error is recoverable and continuation is needed, catch expected exceptions inside `run()`, log them, and apply a clear retry policy.

### Exercise 5 — Scheduler Trigger and Worker Pool

A scheduler submits a heavy task to a worker pool every 20 seconds. The task takes 45 seconds. Why can overlap occur even though the periodic trigger has only one registration?

**Answer:** the periodic `run()` only submits the task and finishes quickly; the next trigger can submit a new task while the previous worker is still running. To avoid overlap, the guard must be held until the worker finishes, or appropriate queuing/coalescing must be used.

## Key Takeaways

- `scheduleAtFixedRate` maintains cadence based on scheduled start times; when a task runs long, the next run is delayed and may follow back-to-back after the previous one.
- `scheduleWithFixedDelay` starts counting the delay after the previous run finishes; suitable when a rest interval after work is needed.
- Executions of **the same periodic registration** do not overlap, even when the task takes longer than the period.
- Registering the same Runnable multiple times, manual triggers, or submitting to a worker pool can create independent runs executing concurrently.
- If skipping or coalescing triggers is needed, design the policy explicitly; `AtomicBoolean` protects only within a single JVM.
- An exception escaping a periodic task suppresses subsequent runs; catch expected errors and observe Future/metrics per policy.
- Separate the scheduler from the worker pool when heavy work could delay other jobs; if separated, control overlap at the worker layer.
- Scheduling does not guarantee absolute real-time execution. Choose policies according to business needs, monitor lateness, and manage cancellation/lifecycle clearly.
