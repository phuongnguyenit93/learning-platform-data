# Detecting Threshold Breaches While a Task Has Not Yet Finished

Some operations in a Java application can run for many seconds or minutes: generating large reports, importing data, synchronizing inventory, batch processing, running migrations, or executing a background workflow. If only `Timer` is used, the operation's duration is typically recorded when the operation finishes. While the work is still running, Timer metrics do not reveal how long the current execution has lasted.

Micrometer provides **LongTaskTimer** to observe active tasks. When a task starts, the application creates a sample; for as long as the sample remains open, the registry can export the number of running tasks, the total duration of running tasks, and the maximum duration among them. Consequently, the monitoring system can detect a task running past a threshold without waiting for it to complete.

LongTaskTimer is well suited for monitoring the status of long-running work. If you also need duration statistics for completed runs, combine it with a Timer under a separate metric name.

## 1. Why a Regular Timer Is Not Enough

Timer measures the execution count and duration of recorded operations. With `timer.record(...)`, the duration is updated after the code block exits.

For example, a report generation task starts at 10:00 and ends at 10:08. For most of that time, Timer has no completed sample for the current run. If the goal is to detect immediately when the task has been running for over 5 minutes, looking solely at a regular Timer will not provide enough information at the 5-minute mark.

LongTaskTimer tracks the elapsed time of each open sample. While the task is still running, active duration values can already be read and exported to the backend.

| Monitoring Need | Timer | LongTaskTimer |
|---|---|---|
| Counting completions | Yes | Not its primary purpose |
| Duration distribution of completed runs | Yes, when configured appropriately | Does not retain history of stopped runs |
| Number of tasks currently running | Not directly | Yes |
| Total duration of running tasks | Not directly | Yes |
| Maximum duration among running tasks | Not directly | Yes |
| Detecting a long-running task before completion | Not suitable | Suitable |

An application can use both meter types to answer two different questions: LongTaskTimer tells how ongoing work is behaving; Timer tells what durations completed runs had.

## 2. Three Key Measurements of LongTaskTimer

LongTaskTimer provides three key pieces of information:

- `activeTasks()`: number of active samples, i.e., tasks that have started without calling `stop()`.
- `duration(TimeUnit)`: total accumulated duration of all still-active samples, converted to the requested unit.
- `max(TimeUnit)`: largest duration among still-active samples.

For example, at a given point three tasks are running:

| Task | Elapsed Time |
|---|---:|
| Customer import | 40 seconds |
| Report generation | 320 seconds |
| Inventory sync | 90 seconds |

Corresponding observed values:

- `activeTasks()` = 3
- `duration(SECONDS)` = 450 seconds
- `max(SECONDS)` = 320 seconds

If the alert threshold is 300 seconds, the `max` value indicates that at least one active task has crossed the threshold. LongTaskTimer does not necessarily indicate which of those three tasks has been running the longest; if you need to identify a specific run, use logs or traces with a correlation ID.

Once a sample is stopped, it is no longer included in active measurements. Therefore, `activeTasks()`, `duration(...)`, and `max(...)` can decrease when tasks finish. They describe the current state of open samples, not the cumulative history of all runs.

## 3. Registering LongTaskTimer in Spring Boot

You can register LongTaskTimer through `MeterRegistry` like other meters:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;

import java.util.concurrent.TimeUnit;

import org.springframework.stereotype.Component;

@Component
public class ReportTaskMetrics {

    private final LongTaskTimer reportGeneration;

    public ReportTaskMetrics(MeterRegistry registry) {
        this.reportGeneration = LongTaskTimer.builder(
                "report.generation.active"
            )
            .description("Currently active report generation tasks")
            .register(registry);
    }

    public LongTaskTimer.Sample start() {
        return reportGeneration.start();
    }

    public long activeTasks() {
        return reportGeneration.activeTasks();
    }

    public double longestActiveTaskSeconds() {
        return reportGeneration.max(TimeUnit.SECONDS);
    }
}
```

The metric name `report.generation.active` describes the state of running work. Common tags such as `service`, `environment`, or `region` can be configured at the registry level to distinguish environments and services.

Do not put individual report IDs, filenames, or user IDs into LongTaskTimer tags. Those values can change per run and create very high cardinality. LongTaskTimer aggregates active samples within the same meter; use logs or traces to correlate with a specific task.

## 4. Starting and Stopping Samples with the Proper Lifecycle

Each time a task begins, call `start()` to create a `LongTaskTimer.Sample`. When the work ends, call `stop()`. Ensure the sample is stopped even if the task throws an exception or is cancelled.

Example with a report generation service:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import org.springframework.stereotype.Service;

@Service
public class ReportService {

    private final ReportTaskMetrics metrics;
    private final ReportGenerator generator;

    public ReportService(
            ReportTaskMetrics metrics,
            ReportGenerator generator
    ) {
        this.metrics = metrics;
        this.generator = generator;
    }

    public Report generate(ReportRequest request) {
        LongTaskTimer.Sample sample = metrics.start();

        try {
            return generator.generate(request);
        } finally {
            sample.stop();
        }
    }
}
```

The sample exists for the entire time `generator.generate(...)` runs. During this interval, the backend can observe active duration. The `finally` block ensures the sample is closed when the operation returns normally or terminates with an exception.

If you forget to call `stop()`, the sample can keep being counted as active after business logic has finished. Then the active task count and maximum duration will be incorrect. Tie the sample lifecycle to the actual lifecycle of the work.

## 5. Detecting Threshold Breaches While a Task Is Still Running

Suppose policy states a report generation run should not exceed 5 minutes. Set the threshold:

\[
T = 300\text{ seconds}
\]

While the task remains active, LongTaskTimer continuously provides ongoing duration to the next scrape or publish. If `max(TimeUnit.SECONDS)` exceeds 300, at least one running task has crossed the threshold.

You can read the value directly in code for internal checks or monitoring logic:

```java
double longestRunningSeconds =
    reportTaskMetrics.longestActiveTaskSeconds();

if (longestRunningSeconds > 300) {
    // Record an attention-worthy state or emit an internal signal.
}
```

The snippet above only checks the value at the moment it is called. It does not automatically generate an alert in Prometheus. In production systems, it is usually better to let the metrics backend evaluate the condition periodically and send alerts to the alerting system.

### Configuring Alerting in Prometheus

Exported metric series names depend on the registry and naming convention. After inspecting the application's metrics endpoint, suppose LongTaskTimer is exported as the series:

```text
report_generation_active_seconds_max
```

You can define an alert rule:

```yaml
groups:
  - name: long-running-tasks
    rules:
      - alert: ReportGenerationRunningTooLong
        expr: report_generation_active_seconds_max > 300
        labels:
          severity: warning
        annotations:
          summary: "A report generation task is running longer than 5 minutes"
          description: "The maximum duration among active report generation tasks has exceeded 300 seconds."
```

The condition is evaluated based on scraped Prometheus samples. Confirm the actual series name at the `/actuator/prometheus` endpoint before deploying the rule to production; do not assume every registry or version exports the exact same name.

When running multiple instances, you can aggregate by service and environment using PromQL, depending on the available tag set:

```promql
max by (service, environment) (
  report_generation_active_seconds_max
) > 300
```

This aggregation preserves the maximum value across instances of the same service/environment. If you want to know the number of instances or running tasks, use the corresponding active count series and pick an appropriate aggregation, such as `sum` for the total number of active tasks.

## 6. Understanding Limitations of Scrape-Cycle Detection

LongTaskTimer enables observing running tasks before completion, yet detection on the backend still depends on collection timing.

For example, Prometheus scrapes every 15 seconds. A task crosses the 5-minute threshold at 10:05:02 and finishes at 10:05:08. If the previous scrape was at 10:04:59 and the next is at 10:05:14, the sample has already stopped before Prometheus reads the over-threshold value. Alerts based on LongTaskTimer may miss that run.

Therefore:

- LongTaskTimer helps detect long-running tasks if the backend collects a sample while the task is still active.
- Shorter scrape intervals increase observation odds, yet do not guarantee catching every threshold breach.
- If every threshold breach must be persisted, the application needs to record an event when the threshold is crossed, such as incrementing a Counter once per run.
- You can record an additional Timer when the task finishes to retain the duration distribution of completed runs.

If the requirement is immediate detection at the moment the threshold is crossed, independent of the scrape cycle, the application can check runtime via an appropriate coordinator or watchdog and emit an event. LongTaskTimer still provides observational metrics for dashboards and status verification.

## 7. Combining LongTaskTimer with Timer

LongTaskTimer and Timer complement each other. A LongTaskTimer reports active tasks, while Timer records duration when an execution finishes.

Use two distinct metric names because they are two meter types with different semantics:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.TimeUnit;

public class ImportMetrics {

    private final LongTaskTimer activeImports;
    private final Timer completedImports;

    public ImportMetrics(MeterRegistry registry) {
        this.activeImports = LongTaskTimer.builder(
                "customer.import.active"
            )
            .description("Currently active customer imports")
            .register(registry);

        this.completedImports = Timer.builder(
                "customer.import.duration"
            )
            .description("Duration of completed customer imports")
            .publishPercentileHistogram()
            .register(registry);
    }

    public void run(Runnable importOperation) {
        LongTaskTimer.Sample activeSample = activeImports.start();

        try {
            completedImports.record(importOperation);
        } finally {
            activeSample.stop();
        }
    }

    public long activeCount() {
        return activeImports.activeTasks();
    }

    public double longestActiveSeconds() {
        return activeImports.max(TimeUnit.SECONDS);
    }
}
```

In the example, LongTaskTimer is opened before the import begins and closed after the operation completes. Timer records the duration of the completed import. While the import is still running, LongTaskTimer supplies active duration; once the import ends, Timer gains a new duration sample.

The two metrics have separate names because registering the same name and tags with two different meter types in the same registry creates an identity conflict. Configuring histograms on Timer helps the backend analyze completion duration distributions, such as p95 or p99, if the registry and backend support that configuration.

## 8. Multiple Concurrent Tasks and Interpreting max

A LongTaskTimer can track multiple samples simultaneously. Each call to `start()` creates an independent sample. Observed values aggregate the samples still active in that meter.

Example:

| Sample | State | Current Duration |
|---|---|---:|
| A | Running | 45 seconds |
| B | Running | 410 seconds |
| C | Stopped | No longer counted |
| D | Running | 120 seconds |

Then:

- `activeTasks()` = 3
- `duration(SECONDS)` = 575 seconds
- `max(SECONDS)` = 410 seconds

The `max` value indicates that the longest-running active sample has been running for 410 seconds. It does not identify sample B's ID. If you need to investigate a specific task, log correlation IDs in logs/traces and set metric tags at a bounded task-type level, such as `operation=monthly-report`.

If multiple job types have different thresholds, create separate LongTaskTimers per operation type or use tags with a bounded set of values. Do not lump workloads with vastly different SLAs into one meter where a single shared threshold makes no sense.

## 9. Testing Lifecycle and Threshold Conditions

You can use `SimpleMeterRegistry` to verify that a sample is counted on start and removed from the active task count on stop:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class LongTaskTimerTest {

    @Test
    void tracksActiveTaskUntilSampleStops() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        LongTaskTimer timer = LongTaskTimer.builder("report.generation.active")
            .register(registry);

        LongTaskTimer.Sample sample = timer.start();

        assertThat(timer.activeTasks()).isEqualTo(1);

        sample.stop();

        assertThat(timer.activeTasks()).isZero();
    }
}
```

This test checks the active lifecycle. If you want to test threshold breach logic without waiting in real time, you can use a mock clock supported by your project's Micrometer version, start the sample, advance the clock past the threshold, and inspect `max(TimeUnit.SECONDS)`. Testing alert rules and exported series names requires integration tests with the corresponding registry/backend.

Do not use long `Thread.sleep(...)` calls in unit tests just to wait for a task to exceed a threshold. A controllable clock keeps tests fast and deterministic.

## 10. Common Mistakes

- **Using Timer to alert before a task finishes:** a regular Timer records duration after the operation completes; LongTaskTimer is better suited for active state.
- **Forgetting to call `sample.stop()`:** the task has finished yet continues being counted as active, corrupting active count and duration.
- **Stopping the sample too early:** if measuring only job submission into an executor, actual worker processing time is excluded from the sample.
- **Stopping the sample too late:** if callbacks fail to run when a task is cancelled or fails, the sample can outlive actual execution.
- **Assuming LongTaskTimer stores completed task history:** samples are removed from active measurements on stop; use Timer or events to store completion data.
- **Setting thresholds without considering scrape interval:** a task can breach the threshold and finish between two collections.
- **Using task ID as a tag:** every run creates a new time series; use logs/traces to track specific IDs.
- **Using the same name for Timer and LongTaskTimer:** two different meter types require distinct names in the same registry.
- **Treating `max` as the largest duration of all tasks ever run:** `max` on LongTaskTimer reflects only still-active samples.

## 11. Long-Running Task Alerting Implementation Checklist

- [ ] Determine the exact start and end points of a task.
- [ ] Create one LongTaskTimer per group of tasks sharing the same meaning and threshold.
- [ ] Call `start()` when work actually begins running.
- [ ] Call `sample.stop()` in `finally` or the corresponding completion callback.
- [ ] Monitor `activeTasks()`, `duration(...)`, and `max(...)` as needed.
- [ ] Confirm the actual series names exported by the registry.
- [ ] Set alerts based on max duration of active tasks.
- [ ] Choose a scrape interval balancing detection needs and collection cost.
- [ ] Use a Counter if every threshold breach must be recorded, even when tasks finish between scrapes.
- [ ] Pair with Timer if duration distributions of completed runs are needed.
- [ ] Use logs/traces to pinpoint specific tasks; do not use task IDs as metric tags.
- [ ] Test success, exception, cancellation, and timeout paths so samples are always closed.

LongTaskTimer helps observe the duration of tasks that are still running. By tracking `max(TimeUnit)`, the backend can alert when an active task exceeds a threshold before it ends, provided a sample is collected during that period. Combining LongTaskTimer with Timer and Counter provides current state, completion duration statistics, and records of threshold breaches that occurred.

## References

- [Micrometer Long Task Timers](https://docs.micrometer.io/micrometer/reference/concepts/long-task-timers.html) — concepts, registration, and active task measurements.
- [Micrometer LongTaskTimer API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/LongTaskTimer.html) — `start()`, `activeTasks()`, `duration(...)`, and `max(...)`.
- [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — recording duration and distributions of completed executions.
