# Distinguishing Running Task Duration from Completed Task Statistics

In module `OBSERVABILITY_INSTRUMENTATION_MICROMETER`, `Timer` and `LongTaskTimer` both measure time, yet they answer two different operational questions. `Timer` records the duration of an execution when that run finishes. `LongTaskTimer` tracks executions that are still running so that the monitoring system can observe them before completion.

This difference matters for long-running work such as generating reports, importing data, batch processing, system synchronization, or running background tasks. If only `Timer` is used, a stuck task may not have produced any completion duration sample yet. `LongTaskTimer` shows how long the task has remained active and how many tasks are currently running. When both perspectives are needed, record them simultaneously using both meters.

## 1. Two Different Questions

`Timer` is commonly used to answer:

- How long did a completed operation take?
- How many executions have finished?
- What is the distribution of completion durations, such as p95 or p99?

`LongTaskTimer` is commonly used to answer:

- How many tasks are currently running?
- What is the total elapsed time of currently running tasks?
- How long has the longest-running active task been running?

| Aspect | `Timer` | `LongTaskTimer` |
| --- | --- | --- |
| Start of measurement | When calling `record(...)` or `Timer.Sample.start` | When calling `LongTaskTimer.start()` |
| When metrics appear | When the execution finishes and is recorded | Throughout the time the task is running |
| Execution count | Has `count` of recorded runs | Has `activeTasks` of runs still executing |
| Duration | Total and distribution of completed durations | Elapsed duration of still-active tasks |
| Completion percentiles/histograms | Configurable depending on registry | Not the purpose of this meter |
| When the task stops | Records a completed sample | Removes that task from the active set |

The two meters complement each other. `Timer` describes completion history; `LongTaskTimer` describes the current state of work.

## 2. Why Timer Alone Is Not Enough for Long Tasks

For a typical synchronous operation, `Timer.record(...)` only records duration after the function returns or throws an exception:

```java
Timer reportTimer = registry.timer("reports.generate.duration");

reportTimer.record(() -> reportService.generate(reportId));
```

Suppose `reportService.generate(...)` runs for 15 minutes. During that period, the timer has no completion sample for the ongoing execution. If the task gets stuck at minute 12 and never finishes, dashboards relying solely on completion duration may fail to show that the task is hung.

This is not a flaw in `Timer`: it measures completion duration as intended. To track ongoing progress, a meter is needed that can expose metrics before the work ends. That is the role of `LongTaskTimer`.

## 3. LongTaskTimer Records Active State

You can create a `LongTaskTimer` using the builder and register it in `MeterRegistry`:

```java
LongTaskTimer reportTaskTimer = LongTaskTimer.builder("reports.generate.active")
    .description("Currently active report generation tasks")
    .register(registry);
```

Each time a task begins, call `start()` to obtain a `LongTaskTimer.Sample`:

```java
LongTaskTimer.Sample sample = reportTaskTimer.start();
try {
    reportService.generate(reportId);
} finally {
    sample.stop();
}
```

From the time `start()` is called until `stop()` is called, the sample is counted as an active task. During that time, the registry can read measurements such as:

```java
import java.util.concurrent.TimeUnit;

long activeCount = reportTaskTimer.activeTasks();
double activeDurationSeconds = reportTaskTimer.duration(TimeUnit.SECONDS);
double longestActiveSeconds = reportTaskTimer.max(TimeUnit.SECONDS);
```

- `activeTasks()` indicates the number of unstopped samples.
- `duration(unit)` indicates the total elapsed duration of active samples.
- `max(unit)` indicates the largest duration among active samples.

These values only describe tasks still running at read time. Once a sample is stopped, that task no longer contributes to the active count and active duration. When no tasks remain active, active duration values return to the no-work state; exact representation depends on the registry.

## 4. Always Stop the Sample in finally

A `LongTaskTimer` sample must be stopped when the work finishes, whether it finishes normally or with an exception. If `stop()` is omitted, the meter continues treating the task as running and active metrics increase inaccurately.

```java
LongTaskTimer.Sample sample = reportTaskTimer.start();
try {
    return reportService.generate(reportId);
} finally {
    sample.stop();
}
```

`finally` executes whether `return` or an exception exits the `try` block. Placing `sample.stop()` here ensures the measurement lifecycle ends together with the execution lifecycle that the sample represents.

If the task is divided into multiple stages, clearly define which boundary is considered the entire task. For example, if report generation time includes querying data, rendering the file, and writing the file, start the sample before the first stage and stop after the last stage. Do not stop the sample right after creating a job if actual processing still runs on a background worker.

## 5. Recording LongTaskTimer and Timer Simultaneously

When both running status and completion duration distribution are required, register two separate meters. `LongTaskTimer` tracks active samples; `Timer` records a sample when the execution completes.

In the example, `Timer.Sample` must be created from the same `MeterRegistry` used to register `completedReports`. The bean below holds the registry in a field and illustrates completely how to measure both views:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class ReportMetrics {
    private final MeterRegistry registry;
    private final LongTaskTimer activeReports;
    private final Timer completedReports;
    private final ReportService reportService;

    public ReportMetrics(MeterRegistry registry, ReportService reportService) {
        this.registry = registry;
        this.reportService = reportService;
        this.activeReports = LongTaskTimer.builder("reports.generate.active")
            .description("Currently active report generation tasks")
            .register(registry);
        this.completedReports = Timer.builder("reports.generate.duration")
            .description("Duration of completed report generation tasks")
            .publishPercentileHistogram()
            .register(registry);
    }

    public byte[] recordGeneration(String reportId) {
        LongTaskTimer.Sample activeSample = activeReports.start();
        Timer.Sample completedSample = Timer.start(registry);
        try {
            byte[] result = reportService.generate(reportId);
            completedSample.stop(completedReports);
            return result;
        } catch (RuntimeException | Error exception) {
            completedSample.stop(completedReports);
            throw exception;
        } finally {
            activeSample.stop();
        }
    }
}
```

Here:

1. `activeSample` begins measuring the running task.
2. `completedSample` begins measuring duration for the completion timer.
3. When the service returns or throws an exception, the timer records the completed duration.
4. `finally` stops the `LongTaskTimer` sample, removing the task from the active group.

If you need to distinguish success and failure, create two timers with the same name but different `result` tags, then call `completedSample.stop(successTimer)` or `completedSample.stop(failureTimer)` in the respective branch. Do not add individual report IDs to tags; IDs belong in logs or traces.

## 6. Example for Asynchronous Background Tasks

For background tasks, the method submitting a job to an executor may finish very quickly while the real work continues. If you stop `LongTaskTimer.Sample` as soon as submission finishes, the meter only measures submission time, not job processing time.

Start and stop the sample where the work actually executes:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class ReportWorker {
    private final LongTaskTimer activeReports;
    private final ReportService reportService;

    public ReportWorker(MeterRegistry registry, ReportService reportService) {
        this.activeReports = LongTaskTimer.builder("reports.worker.active")
            .description("Report jobs currently processed by workers")
            .register(registry);
        this.reportService = reportService;
    }

    public void process(String reportId) {
        LongTaskTimer.Sample sample = activeReports.start();
        try {
            reportService.generate(reportId);
        } finally {
            sample.stop();
        }
    }
}
```

The executor can call `process(reportId)` on a worker thread. The sample lives throughout the entire time `generate` actually runs and is stopped when the worker finishes or fails. If the task is split across multiple callbacks or threads, explicitly pass the object managing the sample lifecycle and ensure it is stopped only once when the work actually finishes.

## 7. Interpreting Metrics with Multiple Concurrent Tasks

Suppose three tasks are running:

- Task A has been running for 10 seconds.
- Task B has been running for 6 seconds.
- Task C has been running for 2 seconds.

At scrape time, `activeTasks()` is 3, total `duration(...)` is approximately 18 seconds, and `max(...)` is approximately 10 seconds. After Task A finishes, the active task count drops to 2; total active duration drops to approximately 8 seconds, and maximum active duration drops to approximately 6 seconds.

This does not mean the system spent only 8 seconds processing B and C. It is the total elapsed time of tasks still running at the time of observation. Once a task ends, it leaves the active measurement.

Therefore, do not use `LongTaskTimer.duration(...)` as the historical total time spent across all jobs. If historical duration is needed, use `Timer`. Do not use `activeTasks()` as the total number of jobs received; it is the number of jobs active at the exact moment of reading.

## 8. Exporting Metrics and Observing in Monitoring Systems

The registry/exporter determines how `LongTaskTimer` is presented. For supported backends, measurements typically reflect the active task count, total active duration, and maximum active duration. Metric names, units, and suffix conventions depend on the registry, so inspect the actual export endpoint rather than assuming identical names across all backends.

With Spring Boot Actuator, you can inspect the meter in the application via the metrics endpoint if exposed:

```text
/actuator/metrics/reports.generate.active
```

This endpoint lets you inspect the registered meter and the measurements provided by the registry. The Prometheus endpoint or corresponding backend endpoint shows how the meter is exported externally. When setting up dashboards, observe at least:

- Number of active tasks.
- Duration of the longest active task.
- Total active duration, especially when multiple tasks run in parallel.
- p95/p99 completion duration from the corresponding `Timer`.
- Error rate or completion count if the application has additional instrumentation.

If the active task count steadily rises without dropping, workers may be blocked, samples may not be getting stopped, or tasks may be hung. If max active duration exceeds an operational threshold, check logs/traces to locate the specific task; do not put the task's ID into metric tags for tracing.

## 9. Testing LongTaskTimer

`SimpleMeterRegistry` can be used to verify the number of active samples and behavior after stopping. Tests should hold samples in a controlled scope and verify that the active task count drops back to 0 after `stop()`:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LongTaskTimerTest {
    @Test
    void tracksTaskWhileItIsRunning() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        LongTaskTimer timer = LongTaskTimer.builder("reports.active")
            .register(registry);

        LongTaskTimer.Sample sample = timer.start();

        assertEquals(1, timer.activeTasks());
        assertEquals(1, registry.get("reports.active").longTaskTimer().activeTasks());

        sample.stop();

        assertEquals(0, timer.activeTasks());
    }
}
```

For integration testing, you can start the application, initiate a task with a controllable wait time, read the metrics endpoint while the task is still running, then finish the task and read again. The test should verify both before and after completion states to detect leaked samples.

Do not use long fixed-duration `Thread.sleep()` calls if you can synchronize with a latch or signaling mechanism in the test. The goal is to create an interval during which the task is guaranteed to be active so the meter can be read.

## 10. Common Mistakes

| Symptom | Cause to Investigate |
| --- | --- |
| Active task count increases without decreasing | Failing to call `sample.stop()`, exception path skipping cleanup, or sample not spanning the entire work lifecycle |
| LongTaskTimer only measures job submission time | Sample is stopped when submission finishes rather than when the worker completes |
| Timer does not show hung tasks | Timer only records a sample after the operation completes; add LongTaskTimer |
| LongTaskTimer has no p95 history | The meter describes active state, not completed duration distribution; use Timer in parallel |
| Total active duration drops when a job finishes | Expected semantics: the job has left the active set |
| Active count is 0 even though a job is still running | Sample was stopped too early or measurement boundaries do not cover the actual worker |
| Meter does not appear on dashboard | Registry does not support exporting that meter type, endpoint is not exposed, or meter was registered in a different registry |

When investigating, locate where `start()` and `stop()` are called, inspect every termination path including `return`, exceptions, `cancel`, and timeouts, and compare them against the worker's execution boundaries. If you need to know which step a specific task is stuck on, combine traces and logs containing the task ID.

## 11. Application Principles

Use `LongTaskTimer` when you need to observe tasks that are still running, especially for long-running work or work at risk of hanging. Use `Timer` to record the duration of completed executions and analyze histograms/percentiles. Both meters can measure the same operation, but they must have distinct names and clear meanings.

Register the meter once in an instrumentation-management bean, start the sample at the true execution boundary, and stop the sample in `finally` when the task ends. For asynchronous jobs, the sample must follow the worker's lifecycle rather than job submission time. When dashboards show active tasks running abnormally long, use logs and tracing to pinpoint the specific work; metrics provide the aggregate signal of running status.
