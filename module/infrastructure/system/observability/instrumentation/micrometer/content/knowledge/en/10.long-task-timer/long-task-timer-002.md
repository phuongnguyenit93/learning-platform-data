# Active Task Count, Total Duration, and Maximum Duration of Current Tasks

A regular `Timer` records duration after an execution finishes. While a task is still running, the dashboard may not yet see that measurement. For long-running tasks such as data synchronization, report generation, batch processing, or calling external services, operators often need to know right away how many tasks are active and how long they have been running.

Micrometer `LongTaskTimer` serves this question. Each call to `start()` creates a sample representing a running task. While the sample remains active, the meter provides the number of running tasks, the total elapsed time of all running tasks, and the maximum duration among them. When `stop()` is called on the sample, that task is no longer counted in the active statistics.

## How Does LongTaskTimer Differ from Timer?

Both meters measure time, but they answer different questions:

| Characteristic | `Timer` | `LongTaskTimer` |
|---|---|---|
| When measurement starts | When `record(...)` or `Timer.start(registry)` is called | When `LongTaskTimer.start()` is called |
| When metrics are available | After the execution finishes | As soon as the sample is active; readable before the task finishes |
| `count` | Total number of completed recordings | Number of currently running tasks (`activeTasks`) |
| Duration | Duration statistics of completed runs | Total elapsed time of currently running tasks |
| Maximum value | Depending on configuration, may reflect the maximum of recorded runs | Largest duration among running tasks at the time of reading |
| After the task finishes | The observation is retained in cumulative statistics | The sample is removed from active statistics |

`LongTaskTimer` is neither a counter of total started jobs nor a historical total duration of all jobs ever run. When a task finishes, the active task count and total active duration decrease accordingly. The `max` value can also decrease when the longest-running task finishes and the remaining tasks are shorter.

If you need both ongoing duration and the duration distribution of completed runs, you can use `LongTaskTimer` and `Timer` in parallel for the same operation. LongTaskTimer helps observe the current state; Timer stores statistics after the operation finishes.

## Registering a LongTaskTimer

You can register the meter using the builder and attach tags with a bounded set of values:

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;

public class ReportMetrics {
    private final LongTaskTimer reportTimer;

    public ReportMetrics(MeterRegistry registry) {
        this.reportTimer = LongTaskTimer.builder("reports.generation")
                .description("Duration of currently running report generation tasks")
                .tag("report_type", "monthly")
                .register(registry);
    }

    public long activeReports() {
        return reportTimer.activeTasks();
    }

    public double activeDurationSeconds() {
        return reportTimer.duration(TimeUnit.SECONDS);
    }

    public double longestActiveSeconds() {
        return reportTimer.max(TimeUnit.SECONDS);
    }
}
```

`activeTasks()` returns the number of unstopped samples. `duration(unit)` returns the total elapsed time of all active samples, converted to the requested unit. `max(unit)` returns the largest duration among currently active samples. When no tasks are running, the active duration values are zero.

The `report_type` tag in the example has a fixed value. In a real application, you can use groups such as `daily`, `monthly`, or `adhoc`, but do not put `reportId`, customer names, or individual filenames into tags. Every tag combination creates a separate meter and can cause cardinality to grow rapidly.

## Starting and Stopping a Task

`LongTaskTimer.start()` returns a `LongTaskTimer.Sample`. Keep the sample scoped to a single execution and call `stop()` when the work finishes:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
public class ReportService {
    private final LongTaskTimer reportTimer;
    private final ReportGenerator generator;

    public ReportService(MeterRegistry registry, ReportGenerator generator) {
        this.reportTimer = LongTaskTimer.builder("reports.generation")
                .tag("report_type", "monthly")
                .register(registry);
        this.generator = generator;
    }

    public Report generate(ReportRequest request) {
        LongTaskTimer.Sample sample = reportTimer.start();
        try {
            return generator.generate(request);
        } finally {
            sample.stop();
        }
    }
}
```

The code above registers the meter once in the constructor and reuses it across report generation runs. `finally` ensures the sample is stopped both when the generator returns normally and when it throws an exception. If you forget to call `stop()`, the task continues to be counted as running and its duration keeps increasing even though the actual work has ended.

In a Spring Boot application, the straightforward approach is to inject `MeterRegistry` into the service and register the meter once in the constructor or a configuration bean. Do not create a new LongTaskTimer per business invocation; reuse the same meter with a stable name and tags.

A fuller example combining LongTaskTimer to track current tasks and Timer to record duration after completion:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class ExportService {
    private final MeterRegistry registry;
    private final LongTaskTimer activeExports;
    private final Timer completedExports;
    private final ExportWorker worker;

    public ExportService(MeterRegistry registry, ExportWorker worker) {
        this.registry = registry;
        this.worker = worker;
        this.activeExports = LongTaskTimer.builder("exports.active")
                .tag("format", "csv")
                .register(registry);
        this.completedExports = Timer.builder("exports.duration")
                .tag("format", "csv")
                .register(registry);
    }

    public ExportFile export(ExportRequest request) {
        LongTaskTimer.Sample active = activeExports.start();
        Timer.Sample completed = Timer.start(registry);
        try {
            return worker.export(request);
        } finally {
            active.stop();
            completed.stop(completedExports);
        }
    }
}
```

In this combined example, `MeterRegistry registry` must be declared and stored as a field in the constructor so `Timer.start(registry)` can use it. While the export is running, `exports.active` reflects the active task count and duration. When the export finishes, the LongTaskTimer sample is stopped while the Timer records a completed observation, even if the worker throws an exception. The two meters can share the same tags because they serve two different views.

## Interpreting the Three Current Task Measurements

Suppose at scrape time there are three running tasks:

| Task | Elapsed Time |
|---|---:|
| A | 12 seconds |
| B | 7 seconds |
| C | 4 seconds |

The corresponding LongTaskTimer values are:

\[
activeTasks = 3
\]

\[
duration = 12 + 7 + 4 = 23\text{ seconds}
\]

\[
max = 12\text{ seconds}
\]

`activeTasks` helps detect work piling up or failing to drop back to normal levels. `duration` is the cumulative elapsed time of all still-running tasks; when multiple tasks run in parallel, it can increase faster than wall-clock time. `max` indicates how long the longest currently active task has been running.

These values change over time and can decrease as tasks complete. They are not monotonic counters. Do not apply counter `rate()` interpretation to these active duration values.

## Using LongTaskTimer with Asynchronous Tasks

For work running on an executor, start the sample inside the task body if you want to measure actual processing time and exclude queue wait time:

```java
CompletableFuture<Report> future = CompletableFuture.supplyAsync(() -> {
    LongTaskTimer.Sample active = reportTimer.start();
    try {
        return generator.generate(request);
    } finally {
        active.stop();
    }
}, executor);
```

The sample starts when the worker actually runs the lambda and stops when `generator.generate(...)` finishes. If you want to track the time the task spends waiting in the executor as well, create the sample before submitting and stop it when the future completes. In that case, the measurement represents the time from task submission to completion, including queue wait.

For an API returning a future from an external client, the sample must live until the completion callback:

```java
LongTaskTimer.Sample active = remoteCallTimer.start();
try {
    return client.callAsync(request)
            .whenComplete((response, error) -> active.stop());
} catch (RuntimeException exception) {
    active.stop();
    throw exception;
}
```

`whenComplete(...)` runs when the future completes normally, completes exceptionally, or is cancelled, so the sample is stopped when the asynchronous lifecycle ends. The `catch` block handles the case where `callAsync(...)` throws a synchronous exception before returning a future. If a callback has multiple completion branches or a custom cancellation mechanism, ensure the sample is stopped only once.

Choose the starting point based on the operational question. Start before submission to measure the total age of the work in the system; start inside the worker to measure actual processing time. You can create a separate Timer for queue wait if you need to separate the two phases.

## Observing via Endpoints and Backends

When using Spring Boot Actuator, inject the `MeterRegistry` configured by Spring Boot and expose the metrics endpoint according to the application's policy. The `/actuator/metrics` endpoint can display the meter's measurements if the registry supports them. The measurement names and representation of LongTaskTimer depend on the registry.

With a scrape backend such as Prometheus, LongTaskTimer is exported as measurements reflecting active tasks. Exact metric names and suffixes may vary by registry version; check the application's exposition endpoint before writing queries. Do not assume all backends use the same metric names or structure.

LongTaskTimer is especially useful with scrape-based monitoring because the backend can read the number of running tasks before they finish. However, a task that starts and ends between two scrapes may not appear in any active sample. If you need statistics on every execution, including short tasks, record a `Timer` as well.

## Testing Sample Lifecycle

`SimpleMeterRegistry` allows testing active task counts without needing a backend:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class LongTaskTimerTest {
    @Test
    void tracksOnlyTasksThatHaveNotStopped() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        LongTaskTimer timer = LongTaskTimer.builder("test.jobs.active")
                .register(registry);

        LongTaskTimer.Sample first = timer.start();
        LongTaskTimer.Sample second = timer.start();

        assertThat(timer.activeTasks()).isEqualTo(2);
        assertThat(timer.duration(TimeUnit.MILLISECONDS)).isGreaterThanOrEqualTo(0);
        assertThat(timer.max(TimeUnit.MILLISECONDS)).isGreaterThanOrEqualTo(0);

        first.stop();
        assertThat(timer.activeTasks()).isEqualTo(1);

        second.stop();
        assertThat(timer.activeTasks()).isZero();
        assertThat(timer.duration(TimeUnit.MILLISECONDS)).isZero();

        registry.close();
    }
}
```

The test verifies that two running samples are counted as two; after stopping one sample, the active task count drops to one; after stopping the remaining sample, the active count and total active duration return to zero. Do not assert duration against a fixed number because results depend on machine speed and test execution scheduling.

For asynchronous tasks, verify that the sample remains active while the future has not completed and is stopped after the completion callback. You should also test exception and cancellation paths to avoid leaked samples.

## Common Mistakes

| Symptom | Common Cause | How to Check |
|---|---|---|
| `activeTasks()` increases without decreasing | Some termination paths do not call `sample.stop()` | Use `finally` or a completion callback covering success, failure, and cancellation |
| Short tasks do not appear on the dashboard | Tasks finish between two scrapes | Add a `Timer` to record every completion |
| Total `duration` exceeds wall-clock time | Multiple tasks run in parallel and their durations are summed | Interpret this as total active duration, not wall-clock duration |
| `max()` drops after a task finishes | The longest-running task was removed from the active set | This is expected behavior; `max` is not a historical maximum |
| Measured duration is longer than processing time | Sample started before submission and includes queue wait | Start the sample inside the worker if you only want execution duration |
| Active task count does not match | Sample was stopped too early, stopped repeatedly, or not stopped on cancellation | Review each sample's lifecycle and all termination paths |

## Implementation Checklist

- [ ] LongTaskTimer is registered once with a stable name and tags.
- [ ] Each execution creates its own sample using `start()`.
- [ ] Every termination path stops the sample, including exceptions and cancellation.
- [ ] `activeTasks()` is understood as the number of running tasks, not total completed tasks.
- [ ] `duration()` is understood as the total elapsed time of currently active tasks.
- [ ] `max()` is understood as the largest duration among currently active tasks, not a historical maximum.
- [ ] The sample starting point is explicitly chosen to either include or exclude queue wait.
- [ ] An additional `Timer` is used if duration statistics for all completions are needed.
- [ ] Samples have been tested while running, on completion, on error, and on cancellation.
- [ ] Tags contain only bounded value groups, never per-task IDs.

`LongTaskTimer` shows the state of tasks that are still running: their count, their total age, and the longest current task. Each sample must be stopped at the right time so that metrics accurately reflect the work's lifecycle. When historical duration after completion is needed, combine it with a `Timer` to have both the current view and cumulative statistics.
