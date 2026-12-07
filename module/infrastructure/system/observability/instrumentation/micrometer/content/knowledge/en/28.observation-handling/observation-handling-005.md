# Timer on Completion and LongTaskTimer for Still-Active Operations

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, `Timer` and `LongTaskTimer` both measure time, yet they answer two different operational questions. `Timer` records duration when an execution finishes. `LongTaskTimer` tracks executions currently in progress, showing how many tasks are active right now and how long they have been running.

For short requests, `Timer` is usually enough to compute throughput, mean duration, and completion percentiles. For reports, batches, exports, or workflows taking several minutes, using only `Timer` can leave dashboards blind while work is hung. Combining both provides visibility into completion history and in-flight status.

## 1. Two Timer Types Answer Two Different Questions

`Timer` measures completed executions. Each recording contributes to the count, total time, and configured distribution statistics. While an operation is still running, no duration sample is recorded yet.

`LongTaskTimer` measures operations still active. Calling `start()` begins tracking a sample. As long as the sample has not stopped, the active task count and elapsed time are reflected during meter scrapes/reads. Calling `stop()` removes the sample from the active set.

| Characteristic | `Timer` | `LongTaskTimer` |
| --- | --- | --- |
| When samples appear | When execution finishes | As soon as the sample starts and while still active |
| Primary metrics | Count, total duration, max/histogram/percentile per config | Active task count, total running duration, and max active duration |
| Used for | Throughput, latency of completions, p95/p99 | Running tasks, hung tasks, long unfinished operations |
| Percentile histograms | Configurable | Not the purpose of LongTaskTimer |
| Sample lifecycle | Recorded once on completion | `start()` then `stop()` exactly once |

Do not treat `LongTaskTimer` as a `Timer` for larger durations. They have different semantics and should often be used side by side for the same type of work.

## 2. Why Is Timer Not Enough for Long Tasks?

Suppose a report takes 12 minutes to generate. With only a `Timer`, the dashboard sees zero completed duration observations for those full 12 minutes. If the job deadlocks or waits indefinitely on a dependency, the system might never record a duration sample at all.

`LongTaskTimer` begins recording state the moment the work actually starts. While the job runs, dashboards can show:

- How many reports are currently being generated.
- Cumulative elapsed time across active reports.
- How long the longest active report has been running.

When the job finishes, `LongTaskTimer.Sample.stop()` removes the sample from active state. `Timer` records the completed duration for historical analysis. If the job hangs, `LongTaskTimer` continues showing it as active—giving a signal to investigate before any `Timer` sample arrives.

## 3. Registering Timer and LongTaskTimer

Both meter types can be registered once in an instrumentation bean:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class ReportMetrics {
    private final Timer completed;
    private final LongTaskTimer active;

    public ReportMetrics(MeterRegistry registry) {
        this.completed = Timer.builder("reports.generation")
            .description("Duration of completed report generation tasks")
            .register(registry);

        this.active = LongTaskTimer.builder("reports.generation.active")
            .description("Report generation tasks currently running")
            .register(registry);
    }

    public Timer completedTimer() {
        return completed;
    }

    public LongTaskTimer activeTimer() {
        return active;
    }
}
```

`Timer` and `LongTaskTimer` should have clear names so dashboards distinguish completed data from active data. A shared business prefix is fine, but meter identifiers must not conflict. Register meters once and reuse them throughout the application's lifecycle.

## 4. Using Both for the Same Synchronous Operation

A straightforward approach is to start both a `Timer.Sample` and a `LongTaskTimer.Sample` when the work begins. In `finally`, stop the `LongTaskTimer` and record completed duration into the `Timer`:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class ReportService {
    private final Timer completedTimer;
    private final LongTaskTimer activeTimer;
    private final MeterRegistry registry;

    public ReportService(ReportMetrics metrics, MeterRegistry registry) {
        this.completedTimer = metrics.completedTimer();
        this.activeTimer = metrics.activeTimer();
        this.registry = registry;
    }

    public Report generate(String reportType) {
        Timer.Sample completedSample = Timer.start(registry);
        LongTaskTimer.Sample activeSample = activeTimer.start();

        try {
            return generateReport(reportType);
        }
        finally {
            activeSample.stop();
            completedSample.stop(completedTimer);
        }
    }

    private Report generateReport(String reportType) {
        // Read data, aggregate, and build the report.
        return new Report(reportType);
    }
}
```

`LongTaskTimer` begins tracking as soon as the worker enters `generate()`. `Timer.Sample` records duration when the method ends. `finally` ensures both samples stop even if `generateReport()` throws an exception.

`Timer.start(registry)` uses the clock of the supplied registry. Using the same registry as the target meter keeps measurements consistent with the application's clock configuration.

## 5. Sample Lifecycle Must Be Managed Properly

A `LongTaskTimer.Sample` represents one active execution. Each sample must be stopped exactly once when work finishes. Forgetting `stop()` leaves `LongTaskTimer` reporting the task as still running even after the work has ended.

Safe pattern:

The snippet below assumes `registry`, `activeTimer`, and `completedTimer` are injected into the bean:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

LongTaskTimer.Sample activeSample = activeTimer.start();
Timer.Sample completedSample = Timer.start(registry);

try {
    performWork();
}
catch (RuntimeException exception) {
    // Optionally increment an error counter or report error to Observation.
    throw exception;
}
finally {
    activeSample.stop();
    completedSample.stop(completedTimer);
}
```

Do not place `stop()` only in the success branch. Exceptions, timeouts, and cancellations must all go through cleanup. If a task is cancelled before starting, no `LongTaskTimer` sample is created; if cancelled while running, the worker's execution path must flow through `finally` to stop the sample.

## 6. Measuring from Worker Start, Excluding Queue Wait from Active Duration

With executors, submission time and worker start time can be far apart. If the goal is measuring how many tasks are actively consuming workers, call `LongTaskTimer.start()` inside the task after the worker starts.

Here is a method in a bean with `registry`, `activeTimer`, and `completedTimer` injected:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public CompletableFuture<Report> submitReport(
        String reportType,
        Executor executor) {
    return CompletableFuture.supplyAsync(() -> {
        LongTaskTimer.Sample activeSample = activeTimer.start();
        Timer.Sample completedSample = Timer.start(registry);
        try {
            return generateReport(reportType);
        }
        finally {
            activeSample.stop();
            completedSample.stop(completedTimer);
        }
    }, executor);
}
```

In this example, `LongTaskTimer` reflects processing on the worker. Time spent waiting in the queue is excluded from active duration. To observe queue wait or end-to-end duration, create a separate Timer across submission and worker start/completion boundaries.

For `@Async`, place the sample inside the async method after the executor has handed the task to a worker. Measuring around the `@Async` call from the caller usually measures only task submission and obtaining the `Future`, not the full background job.

## 7. Using LongTaskTimer with Observation

Observation provides the start, scope, error, and stop lifecycle. With the default meter observation handler, an Observation usually creates a Timer when the Observation ends. This fits measuring completed durations, but it does not automatically mean every Observation is tracked with a `LongTaskTimer`.

If active metrics are needed for a specific Observation type, you can add a dedicated `ObservationHandler`. The handler starts the `LongTaskTimer` in `onStart`, saves the sample in the context, and stops the sample in `onStop`:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

public final class LongTaskObservationHandler
        implements ObservationHandler<Observation.Context> {

    private static final String OBSERVATION_NAME = "reports.generate";
    private final LongTaskTimer activeTimer;

    public LongTaskObservationHandler(LongTaskTimer activeTimer) {
        this.activeTimer = activeTimer;
    }

    @Override
    public void onStart(Observation.Context context) {
        if (OBSERVATION_NAME.equals(context.getName())) {
            context.put(LongTaskTimer.Sample.class, activeTimer.start());
        }
    }

    @Override
    public void onStop(Observation.Context context) {
        LongTaskTimer.Sample sample = context.get(LongTaskTimer.Sample.class);
        if (sample != null) {
            sample.stop();
        }
    }

    @Override
    public boolean supportsContext(Observation.Context context) {
        return true;
    }
}
```

Register the handler once while configuring `ObservationRegistry`:

```java
observationRegistry.observationConfig()
    .observationHandler(new LongTaskObservationHandler(activeTimer));
```

The handler filters by Observation name to track only the target operation type. It uses the Observation's context to store the sample, giving each Observation its own sample. When the Observation ends via success or exception, `onStop` stops the `LongTaskTimer` sample.

If the default handler is already recording a `Timer`, adding this handler makes the same Observation emit both completed duration and in-flight active state. Verify actual Observation names and handler ordering in your application; avoid registering the handler multiple times or starting samples for unnecessary Observations.

## 8. LongTaskTimer Does Not Provide Percentiles of Running Tasks

`LongTaskTimer` is designed to track active state. It does not replace `Timer` histograms and does not provide percentile distributions of completed executions.

To answer "what is the p95 report generation time?", use a `Timer` with histograms or appropriate client-side percentiles enabled. To answer "how many reports are running right now and how long has the longest active report been running?", use `LongTaskTimer`.

The two meter types complement each other:

- `Timer` for the history of completed runs.
- `LongTaskTimer` for the current state of running executions.

Do not infer p95 from `LongTaskTimer.duration()` or `max()`. Those values describe the set of active samples at read time, not the distribution of all executions over a historical window.

## 9. Reading LongTaskTimer Metrics

Commonly used APIs include:

| API | Meaning |
| --- | --- |
| `activeTasks()` | Number of currently active samples |
| `duration(TimeUnit)` | Total elapsed time across active samples |
| `max(TimeUnit)` | Maximum elapsed duration among active samples |
| `start()` | Starts a new sample |
| `Sample.stop()` | Stops the sample and returns its duration |

Example reading directly in code:

```java
import java.util.concurrent.TimeUnit;

long activeCount = activeTimer.activeTasks();
double activeDurationSeconds = activeTimer.duration(TimeUnit.SECONDS);
double longestActiveSeconds = activeTimer.max(TimeUnit.SECONDS);
```

Active duration values increase over time even without new tasks completing. When a sample stops, it leaves the active set; therefore `activeTasks()` and total active duration can decrease. This is normal stateful gauge behavior, not a counter reset.

## 10. Exporting to Prometheus and Querying Active Tasks

The Prometheus registry maps `LongTaskTimer` into series describing active tasks. Exact names depend on registry normalization rules and Micrometer version; there are typically series for active count, total active duration, and max active duration. Inspect `/actuator/prometheus` for exact metric names.

The example expressions below use illustrative normalized names:

```promql
reports_generation_active_count
```

Total seconds of reports currently running:

```promql
reports_generation_duration_sum
```

Duration of the longest-running active report:

```promql
reports_generation_max
```

These are current state values, not cumulative counters; do not apply `rate()` to them. Across multiple instances, you can `sum` the active count to see total tasks running service-wide, while max duration typically uses `max` to find the longest task across all instances:

```promql
sum(reports_generation_active_count)
```

```promql
max(reports_generation_max)
```

For the completed `Timer`, a 5-minute average query looks like:

```promql
sum(rate(reports_generation_seconds_sum[5m]))
/
sum(rate(reports_generation_seconds_count[5m]))
```

If p95 is needed, enable histograms on `Timer` and use `histogram_quantile()` on `_bucket`. `LongTaskTimer` does not replace `Timer` histograms.

## 11. Tag Design and Cardinality

`LongTaskTimer` often needs tags to distinguish work groups, such as `job_type=report|invoice` or `queue=critical|default`. The value set should be small and stable.

Never attach `jobId`, `userId`, arbitrary file paths, or request IDs to tags. Every new value can create a distinct active series. To inspect a specific running task, use logs, traces, or a job-tracking tool with identifiers; metrics should describe groups of tasks.

If you want one `LongTaskTimer` per job type, use `MeterProvider` to create meters with controlled tags or pre-register known meters. Do not create new meters with unbounded dynamic tags on every submission.

## 12. Handling Exceptions, Cancellation, and Timeouts

Samples must stop along every exit path:

- **Success:** stop the `LongTaskTimer` and record duration into the `Timer`.
- **Exception:** stop the sample in `finally`; the `Timer` still records the duration of the failed execution. A separate error outcome counter can be added.
- **Timeout:** if a timeout exits the worker via exception or interrupt, `finally` stops the sample. If only the caller stops waiting while the worker keeps running, `LongTaskTimer` should continue reflecting the active task.
- **Cancellation before worker starts:** no `LongTaskTimer` sample exists yet, so there is no active task to stop.
- **Cancellation while worker is running:** the worker should exit through `finally`. If code ignores interrupts and keeps running, `LongTaskTimer` rightly continues reporting active.

Do not stop the sample from a caller callback simply because `Future.cancel()` returned `true` if the background work might still be running. The stop point must correspond to when the worker actually finishes.

## 13. Testing Timer and LongTaskTimer

You can verify both meter types with `SimpleMeterRegistry` and latches to hold a task active during assertions:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LongTaskTimerTest {
    @Test
    void exposesTaskWhileRunningAndTimerAfterCompletion() throws Exception {
        MeterRegistry registry = new SimpleMeterRegistry();
        Timer completed = registry.timer("reports.generation");
        LongTaskTimer active = registry.more().longTaskTimer("reports.generation.active");
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<?> future = executor.submit(() -> {
                Timer.Sample timerSample = Timer.start(registry);
                LongTaskTimer.Sample activeSample = active.start();
                started.countDown();
                try {
                    release.await();
                }
                catch (InterruptedException exception) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(exception);
                }
                finally {
                    activeSample.stop();
                    timerSample.stop(completed);
                }
            });

            started.await();
            assertEquals(1, active.activeTasks());
            assertEquals(0, completed.count());

            release.countDown();
            future.get(5, TimeUnit.SECONDS);

            assertEquals(0, active.activeTasks());
            assertEquals(1, completed.count());
        }
        finally {
            release.countDown();
            executor.shutdownNow();
        }
    }
}
```

The test holds the task active to confirm `LongTaskTimer` increments before `Timer` has any completion sample. After releasing the latch, `LongTaskTimer` active count drops to 0 and `Timer` count increases to 1. Avoid using `Thread.sleep()` to assert fixed durations; execution timing depends on the scheduler and test machine.

## 14. Common Mistakes

| Symptom | Causes to inspect |
| --- | --- |
| Timer has no samples while job is running | Timer records only when the sample finishes |
| LongTaskTimer active count never drops | A branch skipped `Sample.stop()` or Observation was not stopped |
| LongTaskTimer does not show queued tasks | Sample started before worker began or metric is only started inside the worker |
| Timer duration is shorter than caller wait time | Timer measures processing, excluding queue wait or caller-side callbacks |
| LongTaskTimer max drops to 0 after job finishes | Max describes only still-active samples; this is normal behavior |
| No p95 from LongTaskTimer | LongTaskTimer is not a histogram of completed runs |
| Cancelled task still shows active | Worker has not actually stopped or ignored interrupt; inspect real lifecycle |
| Active count doubles | Sample started at multiple layers for the same operation or handler registered twice |
| PromQL uses `rate()` on active count | Active count and active duration are stateful gauges, not counters |

When diagnosing, inspect active count, active max, Timer count/rate, queue wait, and executor state together. Check where samples start and stop; with Observation, verify the handler is registered once and `onStop` is always invoked.

## 15. Application Guidelines

Use `Timer` to measure durations of completed executions and analyze throughput, mean, and p95/p99. Use `LongTaskTimer` to track the count and elapsed time of executions still running. For long-running tasks, combine both meters: start `LongTaskTimer` when the worker actually begins running, stop it in `finally`, and record completed duration into `Timer`.

When using Micrometer Observation, the default handler normally creates a `Timer` when the Observation ends; tracking active status requires dedicated `LongTaskTimer` instrumentation or a custom `ObservationHandler` (or enabling the active option if supported). Choose clear start/stop boundaries, handle exceptions/cancellations, use low-cardinality tags, and check the actual exported metrics. Both timer types complement each other: one describes finished work, and the other reveals what work is still underway.

## References

- [Micrometer: Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer: Long Task Timers](https://docs.micrometer.io/micrometer/reference/concepts/long-task-timers.html)
- [Micrometer: Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html)
