# Multiple Concurrent Tasks Sharing One LongTaskTimer

Micrometer LongTaskTimer is designed to observe operations that may run for a long time and need to be known as still active when the monitoring system samples them. When multiple tasks of the same type run concurrently, the application can register a single shared LongTaskTimer and call `start()` separately for each execution.

Each call to `start()` returns an independent Sample. That Sample represents one specific run and must be `stop()`-ed when that exact run finishes. Thus, one meter can track many concurrent tasks without needing to create a separate meter per task or put task IDs in tags.

## 1. What Does LongTaskTimer Measure?

A regular Timer records duration when the operation finishes. If a request runs for 30 seconds and has not yet ended, the Timer does not record that execution until it completes.

LongTaskTimer provides a different perspective: it tracks active tasks and their durations while the tasks have not yet finished. Common metrics of interest include:

- Number of currently active tasks.
- Total elapsed time of active tasks.
- Duration of the longest currently active task.

For example, a report-generation service may run multiple reports at the same time. While they are running, the dashboard needs to know how many reports are currently active and whether any report has been running too long. LongTaskTimer fits this question.

LongTaskTimer does not retain a full history of each completed task. Once a Sample is `stop()`-ed, that task no longer belongs to the active task group. If you need duration distribution statistics for completed runs, record a regular Timer as well.

## 2. One LongTaskTimer Can Track Multiple Tasks

LongTaskTimer is a meter registered in the MeterRegistry. It can accept multiple concurrent `start()` calls. Each call creates a dedicated Sample, allowing tasks to start and finish independently.

You can visualize it as:

~~~text
                    One Registered LongTaskTimer
                               |
                +--------------+--------------+
                |              |              |
             start()         start()         start()
                |              |              |
             Sample A       Sample B       Sample C
                |              |              |
             Task A         Task B         Task C
                |              |              |
             stop()         stop()         stop()
                |              |              |
                +--------------+--------------+
                               |
                    active task count decreases
~~~

Example:

~~~java
LongTaskTimer reportTimer = LongTaskTimer.builder("reports.execution")
    .description("Currently running report generation tasks")
    .register(registry);

LongTaskTimer.Sample first = reportTimer.start();
LongTaskTimer.Sample second = reportTimer.start();

try {
    // Two tasks can continue running concurrently.
} finally {
    first.stop();
    second.stop();
}
~~~

The two Samples represent two different executions. When one Sample stops, the other Sample continues to be tracked. There is no need to register a new meter for each run.

### Distinguishing the Shared Meter from an Individual Sample

| Object | Lifecycle | Responsibility |
|---|---|---|
| LongTaskTimer | Usually application or bean lifecycle | Defines the meter and stable tag set |
| Sample | Scoped to a single execution | Starts and stops the measurement of that task |
| MeterRegistry | Metrics configuration lifecycle | Manages meters and exports metrics |

This is a key principle when designing concurrent instrumentation: share the meter, keep the Sample per execution.

Do not store an active Sample in a shared field and let every task stop that field. One task could stop another task's Sample, corrupting active count and duration. Each invocation must hold its Sample locally on the stack or in a dedicated context belonging to that task.

## 3. Register the Meter Once, Call start() for Each Run

A metrics class can hold a LongTaskTimer as a field and provide wrapper methods around the work:

~~~java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.function.Supplier;

@Component
public class ReportMetrics {
    private final LongTaskTimer reportTimer;

    public ReportMetrics(MeterRegistry registry) {
        this.reportTimer = LongTaskTimer.builder("reports.execution")
            .description("Currently running report generation tasks")
            .tag("operation", "generate")
            .register(registry);
    }

    public <T> T track(Supplier<T> operation) {
        LongTaskTimer.Sample sample = reportTimer.start();
        try {
            return operation.get();
        } finally {
            sample.stop();
        }
    }
}
~~~

Each call to `track()`:

1. Obtains a new Sample from the same LongTaskTimer.
2. Executes the work.
3. Stops that exact Sample in `finally`.
4. Returns the result or propagates the work's exception.

The `try/finally` structure guarantees the Sample is stopped whether the task completes normally or throws an exception. If the Sample is not stopped, the meter continues to treat the task as active and its duration keeps increasing in subsequent scrapes.

For operations that do not return a value, you can provide an overload accepting `Runnable`:

~~~java
public void track(Runnable operation) {
    LongTaskTimer.Sample sample = reportTimer.start();
    try {
        operation.run();
    } finally {
        sample.stop();
    }
}
~~~

These two overloads are convenience methods of the application class. What matters is that the Sample is created inside each call and stopped only within that same call.

## 4. Multiple Threads Calling One Meter

LongTaskTimer is designed to record multiple active tasks. Multiple threads can call `start()` concurrently on the same meter and receive separate Samples.

Example with three workers:

~~~java
public void generateReport(ReportRequest request) {
    LongTaskTimer.Sample sample = reportTimer.start();
    try {
        reportGenerator.generate(request);
    } finally {
        sample.stop();
    }
}
~~~

If three threads execute `generateReport()` concurrently:

- LongTaskTimer is registered only once.
- Each thread has its own Sample.
- `activeTasks()` reflects the number of active Samples.
- When one thread finishes, only that thread's Sample is stopped.
- The remaining tasks continue to be included in active duration.

There is no need to synchronize the entire piece of work just to update LongTaskTimer. The registry and meter implementation handle concurrent recording. However, any business state used by the tasks still needs its own synchronization mechanism if mutable data is shared.

### Avoid Creating a Meter per Task

Do not do the following:

~~~java
public void generateReport(String reportId) {
    LongTaskTimer timer = LongTaskTimer.builder("reports.execution")
        .tag("report_id", reportId)
        .register(registry);

    LongTaskTimer.Sample sample = timer.start();
    try {
        reportGenerator.generate(reportId);
    } finally {
        sample.stop();
    }
}
~~~

This approach puts the report ID in a tag and creates a time series per report. As the number of reports grows, cardinality grows with it. In addition, the meter is repeatedly registered on the business execution path.

Register the meter with tags that have a bounded set of values, such as work type or worker pool:

~~~java
LongTaskTimer.builder("reports.execution")
    .tag("report_type", "monthly")
    .register(registry);
~~~

If you need to distinguish multiple task groups, use multiple stable tag values such as `monthly`, `daily`, or `export`. Do not use per-run unique IDs as tags.

## 5. Integrating with Executor and Asynchronous Tasks

When using `ExecutorService`, determine the exact point to start measuring. If you want to measure the time the task is actually executing, call `start()` inside the `Runnable` or `Callable`, after the worker begins running.

~~~java
public Future<Report> submitReport(ReportRequest request) {
    return executor.submit(() -> {
        LongTaskTimer.Sample sample = reportTimer.start();
        try {
            return reportGenerator.generate(request);
        } finally {
            sample.stop();
        }
    });
}
~~~

This counts only execution time on the worker. The time the task spends sitting in the queue before a worker picks it up is not included in LongTaskTimer.

If you want to observe both queue wait time and execution time, measure the two stages separately:

- Wait time: record from submission to when the worker starts using a Timer or an appropriate metric.
- Long execution time: use LongTaskTimer from when the worker starts until completion.

Do not merge two different quantities into a single meter if the dashboard needs to distinguish queue saturation from actual processing time.

### Tasks Rejected Before Execution

If the executor rejects a task before the `Runnable` starts, no Sample has been created, so there is no active task to stop. If the application creates a Sample at submission time, a rejected task can leave a Sample that is never stopped.

This is an important reason to start measuring at the point where the task actually executes when the goal is to track active work.

### Tasks Cancelled While Running

If a running task is interrupted or cancelled, processing must exit through `finally` so the Sample is stopped. Do not rely on `Future.cancel()` automatically stopping the Sample, because the Future does not know which Sample is in use.

~~~java
Future<?> future = executor.submit(() -> {
    LongTaskTimer.Sample sample = reportTimer.start();
    try {
        reportGenerator.generate(request);
    } finally {
        sample.stop();
    }
});

// If cancelling a running task, code inside the task must respond to interrupt
// and go through finally to close the Sample.
future.cancel(true);
~~~

If the task ignores interrupts and keeps running, the Sample remains active until the method actually finishes. This reflects reality: the task is still consuming resources.

## 6. Tracking Multiple Task Types with Controlled Tags

A single LongTaskTimer can measure all tasks of the same kind. If you need to group by job type, register separate meters using a small set of tags:

~~~java
private final LongTaskTimer monthlyReportTimer;
private final LongTaskTimer dailyReportTimer;

public ReportMetrics(MeterRegistry registry) {
    monthlyReportTimer = LongTaskTimer.builder("reports.execution")
        .tag("report_type", "monthly")
        .register(registry);

    dailyReportTimer = LongTaskTimer.builder("reports.execution")
        .tag("report_type", "daily")
        .register(registry);
}
~~~

Each meter has a different identity due to different tag values. Runs of the same type share their corresponding meter while still keeping separate Samples.

You can select the timer using an enum or a map with a fixed set of keys. Avoid creating meters from arbitrary input strings:

~~~java
private LongTaskTimer timerFor(ReportType type) {
    return switch (type) {
        case DAILY -> dailyReportTimer;
        case MONTHLY -> monthlyReportTimer;
    };
}
~~~

Tags can be used for operation, worker pool, or task type when the value set is small and stable. Do not use task ID, user ID, filename, or request content.

## 7. Reading Active Count and Active Duration

LongTaskTimer provides values for observing running tasks:

~~~java
long active = reportTimer.activeTasks();
double totalActiveSeconds =
    reportTimer.duration(TimeUnit.SECONDS);
double longestActiveSeconds =
    reportTimer.max(TimeUnit.SECONDS);
~~~

These values have distinct meanings:

- `activeTasks()`: number of active tasks at the time of reading.
- `duration(unit)`: total elapsed duration of currently active tasks.
- `max(unit)`: duration of the longest currently active task.

Suppose three tasks are active for 10, 20, and 30 seconds respectively:

| Measurement | Value |
|---|---:|
| Active tasks | 3 |
| Total active duration | 60 seconds |
| Longest active duration | 30 seconds |

When the 30-second task finishes, the active count becomes 2, total active duration holds only the current sum of the remaining two tasks, and `max` reflects the longest active task among those remaining.

These values are not the total duration of every task since application startup. Stopped Samples are no longer part of active duration. If you need historical completion duration statistics, combine it with a regular Timer.

## 8. Combining LongTaskTimer and Timer

LongTaskTimer answers the question "which tasks are still running right now and how long have they been running?". Timer answers the question "how long did completed executions take?".

Both can be recorded on the same operation:

~~~java
private final MeterRegistry registry;
private final LongTaskTimer activeReportTimer;
private final Timer completedReportTimer;

public ReportMetrics(MeterRegistry registry) {
    this.registry = registry;
    activeReportTimer = LongTaskTimer.builder("reports.execution.active")
        .description("Currently running report generation tasks")
        .register(registry);

    completedReportTimer = Timer.builder("reports.execution.duration")
        .description("Completion time for report generation")
        .register(registry);
}

public Report generate(ReportRequest request) {
    LongTaskTimer.Sample activeSample = activeReportTimer.start();
    Timer.Sample completedSample = Timer.start(this.registry);

    try {
        return reportGenerator.generate(request);
    } finally {
        activeSample.stop();
        completedSample.stop(completedReportTimer);
    }
}
~~~

In this example, `registry` needs to be held in a field to create `Timer.Sample`. You can replace creating `Timer.Sample` with `Timer.record(...)` if you do not need to share the exact same measurement boundary for dynamic labels.

When using both, clearly define:

- LongTaskTimer is used to alert on tasks running too long or too many concurrent active tasks.
- Timer is used to analyze completion times, throughput, and histograms/percentiles if configured.
- The two metrics have separate names and descriptions so dashboards do not misinterpret them.

If you only care about short tasks and post-completion latency distribution, Timer is usually enough. LongTaskTimer is particularly useful for long work, streaming, batch, migration, export, or operations that can take many minutes.

## 9. Testing Multiple Concurrent Samples

An important test is proving that two tasks can run concurrently on one LongTaskTimer and stop independently. You can use `CountDownLatch` to control ordering and avoid relying on `sleep`.

~~~java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ConcurrentLongTaskTimerTest {

    @Test
    void tracksTwoConcurrentTasksIndependently() throws Exception {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            LongTaskTimer timer = LongTaskTimer.builder("reports.execution")
                .register(registry);

            ExecutorService executor = Executors.newFixedThreadPool(2);
            CountDownLatch started = new CountDownLatch(2);
            CountDownLatch release = new CountDownLatch(1);

            try {
                Runnable task = () -> {
                    LongTaskTimer.Sample sample = timer.start();
                    try {
                        started.countDown();
                        if (!release.await(5, TimeUnit.SECONDS)) {
                            throw new IllegalStateException("test timed out");
                        }
                    } catch (InterruptedException exception) {
                        Thread.currentThread().interrupt();
                        throw new RuntimeException(exception);
                    } finally {
                        sample.stop();
                    }
                };

                Future<?> first = executor.submit(task);
                Future<?> second = executor.submit(task);

                assertTrue(started.await(5, TimeUnit.SECONDS));
                assertEquals(2, timer.activeTasks());

                release.countDown();
                first.get(5, TimeUnit.SECONDS);
                second.get(5, TimeUnit.SECONDS);

                assertEquals(0, timer.activeTasks());
            } finally {
                release.countDown();
                executor.shutdownNow();
            }
        }
    }
}
~~~

This test verifies:

1. Two tasks call `start()` on the same meter.
2. Once both have started, `activeTasks()` equals 2.
3. When the latch is released, each task stops its own Sample.
4. After both complete, `activeTasks()` returns to 0.

In real tests, also test exception, interruption, and cancellation paths. Every termination path must pass through `finally` so no active Sample is left behind.

## 10. Common Mistakes

- **Creating a new LongTaskTimer per task:** increases the number of meters and can cause high cardinality. Register one meter per task type with stable tags.
- **Sharing a single Sample across multiple tasks:** one task may mistakenly stop another task's measurement. Each `start()` call must hold its own Sample.
- **Not calling `stop()`:** active tasks get stuck in metrics and duration keeps increasing.
- **Calling `stop()` multiple times or from multiple callbacks:** makes measurement lifecycle hard to control; only one place should be responsible for ending the Sample.
- **Starting at submission instead of at execution:** metrics include queue wait time even when the goal is only execution time.
- **Assuming `cancel()` automatically stops the Sample:** the task must exit through `finally` or a controlled completion callback.
- **Using LongTaskTimer to replace Timer:** LongTaskTimer does not provide a complete history of finished tasks.
- **Attaching task IDs to tags:** creates a time series per task and increases cardinality.
- **Sharing one meter across work types without the same semantics:** dashboards become hard to explain; use tags with bounded values or separate meters.
- **Testing only a single task:** misses Sample-sharing bugs or concurrency handling issues.

## 11. Implementation Checklist

- [ ] LongTaskTimer is registered once in the registry.
- [ ] Every execution calls `start()` to create an independent Sample.
- [ ] The Sample is kept per task or invocation.
- [ ] The Sample is `stop()`-ed in `finally` on all termination paths.
- [ ] Asynchronous tasks start measuring at the actual execution point.
- [ ] Cancellation and interruption do not leak Samples.
- [ ] Tags use only low-cardinality, stable dimensions.
- [ ] Meters are not created by task ID or request data.
- [ ] A separate Timer is used if history and completion duration distributions are needed.
- [ ] Multiple concurrently running and independently finishing tasks are tested.
- [ ] Dashboards distinguish active count, active duration, and completed duration.

When multiple tasks of the same kind run concurrently, use one shared registered LongTaskTimer and create an independent Sample for each execution. Each Sample must be stopped at the right time, including when the task fails or is cancelled. This organization keeps the number of meters stable while still enabling observation of the count and duration of active tasks.
