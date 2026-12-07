# LongTaskTimer Tracks the Duration of Running Tasks

In Java applications, some operations run long enough that operators need to observe them while they are still executing: generating large reports, importing data, synchronizing with external systems, batch processing, or running a multi-step workflow. If only a Timer is used, the operation's duration metrics are usually recorded only when the operation finishes. A task that is stuck or running too long may not yet appear in completion time statistics.

Micrometer provides `LongTaskTimer` to track currently executing tasks. Each start creates a separate sample; the sample is stopped when the task actually finishes. While a sample remains active, the registry can read the number of running tasks and their elapsed duration. This helps detect long-running tasks before they complete.

## 1. What Questions Does LongTaskTimer Answer?

LongTaskTimer is suited for questions about work currently in progress:

- How many report generation runs are currently executing?
- How many seconds has the longest-running sync task been executing so far?
- What is the total elapsed time of all currently active import tasks?
- Is any workflow running beyond its expected duration?
- Is a job group bottlenecked by unfinished tasks?

The key point is that LongTaskTimer observes the duration of active samples. When a sample is stopped, it no longer contributes to the active values.

## 2. Distinguishing LongTaskTimer from Timer

Both meters relate to time, but they answer different questions:

| Criterion | Timer | LongTaskTimer |
| --- | --- | --- |
| Observation target | Recorded executions, usually after completion. | Executions that are still currently active. |
| When duration metrics appear | After the operation is recorded or finishes. | While the operation is still running. |
| Primary question | How long does an operation usually take? | How many operations are running and how long have they been running? |
| Useful data | Count, total duration, distribution, or percentiles depending on registry/configuration. | Number of active samples, current total duration of running samples, and maximum duration among them. |
| When the sample finishes | The completion duration is recorded in the Timer. | The sample is removed from the active task set. |

For example, a report takes 12 minutes to complete. During those 12 minutes, a Timer-based dashboard may not have a duration record for this run yet. LongTaskTimer can show that the report is still running and that its duration is increasing.

Both meters can be used together. LongTaskTimer helps detect tasks running too long; Timer helps analyze the latency of completed runs. If you only care about running tasks, LongTaskTimer may be sufficient. If you need both alerts for stuck tasks and completion time distributions, record both under the same operation definition.

## 3. The Sample Model of LongTaskTimer

A LongTaskTimer is registered in a MeterRegistry. Each time a task starts, call `start()` to obtain a `LongTaskTimer.Sample`. A Sample represents exactly one execution.

Key operations:

- `start()` begins tracking an execution and returns a Sample.
- `Sample.stop()` ends that tracking instance. The Sample is no longer counted as an active task.
- `activeTasks()` returns the number of currently active samples.
- `duration(TimeUnit)` returns the total elapsed duration of currently active samples, in the requested unit.
- `max(TimeUnit)` returns the largest duration among currently active samples, in the requested unit.

The `duration` and `max` values describe the set of tasks running at the time of reading. They are not the historical total duration of every task that has ever completed. When a task finishes, it is removed from the active set, so `activeTasks`, `duration`, and `max` can decrease.

## 4. Registering a LongTaskTimer

Example of registering a meter for periodic report generation runs:

~~~java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class ReportMetrics {

    private final LongTaskTimer reportGeneration;

    public ReportMetrics(MeterRegistry registry) {
        this.reportGeneration = LongTaskTimer.builder("reports.generation")
                .description("Execution time of report generation tasks currently running")
                .tag("job_type", "monthly")
                .register(registry);
    }

    public LongTaskTimer reportGeneration() {
        return reportGeneration;
    }
}
~~~

The meter is registered once when Spring creates the bean. The tag `job_type=monthly` is a fixed value with a controlled value domain. If the application has multiple job types, register meters according to a bounded list of job types or use one meter with the corresponding tag.

Do not register a new LongTaskTimer for each run. A meter represents a type of activity; a Sample represents a specific execution.

## 5. Starting and Stopping a Sample with the Proper Lifecycle

When the operation begins, create a Sample. Stop the Sample in a `finally` block to ensure the sample is ended both when the operation succeeds and when an exception is thrown:

~~~java
import io.micrometer.core.instrument.LongTaskTimer;
import org.springframework.stereotype.Service;

@Service
public class ReportService {

    private final ReportMetrics metrics;

    public ReportService(ReportMetrics metrics) {
        this.metrics = metrics;
    }

    public Report generateMonthlyReport() {
        LongTaskTimer.Sample sample = metrics.reportGeneration().start();
        try {
            return generateReportData();
        } finally {
            sample.stop();
        }
    }

    private Report generateReportData() {
        // Perform the long-running report generation.
        return new Report();
    }
}
~~~

The starting point must correspond to when the work actually begins. If a Sample is created before a job sits in a queue for several minutes, LongTaskTimer will include that wait time as well. If the goal is to measure execution time, call `start()` when the worker begins processing. If queue wait time needs to be tracked, measure time in the queue separately using an appropriate meter or timestamp.

Similarly, only call `stop()` when the work actually finishes. For asynchronous tasks, do not stop the sample immediately after submitting the task; the sample must be stopped in the worker's completion handling.

## 6. Tracking Multiple Concurrent Tasks

A LongTaskTimer can track multiple concurrent samples. Each execution must hold its own Sample:

~~~java
LongTaskTimer.Sample first = timer.start();
LongTaskTimer.Sample second = timer.start();

// Both samples are active at the same time.
// Stop each sample when its own task finishes.
first.stop();
second.stop();
~~~

While both samples are active, `activeTasks()` returns 2. `duration(TimeUnit.SECONDS)` is the sum of the elapsed time of both samples at the time of reading; `max(TimeUnit.SECONDS)` is the duration of the longest-running active sample.

Do not store a single Sample in a shared field across multiple requests or jobs. If runs overwrite each other's Sample, a task may not be stopped properly and the metrics will be inaccurate. Keep the Sample in a local variable for the execution or in a dedicated context attached to the task.

## 7. Handling Asynchronous Tasks and Cancellation

For tasks running on an executor, the Sample needs to closely follow the execution lifecycle inside the worker. For example:

~~~java
public CompletableFuture<Report> generateAsync() {
    LongTaskTimer.Sample sample = metrics.reportGeneration().start();
    try {
        return CompletableFuture.supplyAsync(() -> {
            try {
                return generateReportData();
            } finally {
                sample.stop();
            }
        }, executor);
    } catch (RuntimeException submissionFailure) {
        sample.stop();
        throw submissionFailure;
    }
}
~~~

In the example, the Sample is stopped after the work inside the executor completes. If submission fails synchronously, the `catch` block also stops the Sample to avoid leaving behind a phantom active task.

If the system supports task cancellation, you need to determine the exact point when the work actually stops and call `stop()` once in the completion/cancellation path. Cancelling a `CompletableFuture` does not always mean the background work stops immediately; if the worker continues running, do not stop the Sample prematurely. You can use a centralized completion mechanism to ensure all paths—success, failure, cancellation, and submission rejection—end the Sample exactly once.

## 8. Interpreting the Three Active Measurements

Suppose three reports are currently running with durations of 20, 35, and 50 seconds respectively:

| Measurement | Value | Interpretation |
| --- | ---: | --- |
| activeTasks() | 3 | Three reports are currently running. |
| duration(SECONDS) | 105 | Total elapsed time of the three active reports. |
| max(SECONDS) | 50 | The longest-running report in the current set has been running for 50 seconds. |

If the 50-second report completes and its Sample is stopped, the measurements will reflect the remaining two reports: `activeTasks()` becomes 2, the total active duration becomes around 55 seconds, and `max(SECONDS)` becomes around 35 seconds at the next read.

This is an important difference from historical metrics. LongTaskTimer does not retain the just-completed 50 seconds in active `duration` or `max`. To collect completion time statistics, use a separate Timer.

## 9. Naming and Tagging LongTaskTimer

The name should describe the type of work being tracked, for example:

| Meter Name | Meaning |
| --- | --- |
| reports.generation | Report generation runs currently executing. |
| imports.execution | Data import runs currently executing. |
| sync.execution | Synchronization runs currently active. |
| batch.processing | Batch processing runs currently executing. |
| workflow.execution | Workflows not yet completed. |

Tags should be stable grouping dimensions with a small set of values:

- `job_type`: `monthly`, `daily`, `reconciliation`.
- `operation`: `full_sync`, `incremental_sync`.
- `queue`: a statically configured queue name.
- `region`: a managed deployment region code.

Do not use `job_id`, `request_id`, `user_id`, filenames, dynamic URLs, or customer details as tags. A task can create a Sample, but it should not create a new tag value for every run. If you need to investigate a specific job, use logs or traces with appropriate identifiers.

## 10. Reading LongTaskTimer in Monitoring Systems

LongTaskTimer can export quantities about active tasks, typically including the number of running samples, current total duration, and current maximum duration. The exact metric names, units, and representations depend on the registry and Micrometer version.

With a Prometheus registry, open the application's metrics endpoint and check the actual names before writing queries. Some conventions may represent these quantities with suffixes similar to `active_count`, `duration_sum`, and `max`; do not assume all versions share the same names or units.

Once the metric names are confirmed, common query questions are:

- How many tasks are active by job type?
- How long has the longest-running active task been running so far?
- What is the current total duration of running tasks by service or queue?
- Is any task exceeding its allowed operational time threshold?

If the active count metric is exported as `reports_generation_active_count`, you can group by job type:

~~~promql
sum by (job_type) (reports_generation_active_count)
~~~

If the max duration metric is exported in seconds as `reports_generation_max`, you can find the maximum value by job type:

~~~promql
max by (job_type) (reports_generation_max)
~~~

The two names above are illustrative examples for writing queries; replace them with the names and units read from the exposition endpoint of the registry in use.

For alerting, set thresholds based on the SLA or expected operational duration of the task type. For example, if a report normally finishes in 10 minutes, a task running for more than 30 minutes may require investigation. Thresholds must be based on actual workload characteristics, not chosen arbitrarily just because a number looks large.

## 11. Scrape Interval and Short Tasks

LongTaskTimer provides metrics while a task is running, yet the backend still observes only on its scrape or collection schedule. If a task starts and finishes completely between two scrapes, the backend may not see that sample.

For example, Prometheus scrapes every 15 seconds while a task runs for only 3 seconds. The task may start after the first scrape and finish before the next scrape. LongTaskTimer is still useful for long tasks, but it does not replace Timer for gathering statistics on all short executions.

Choose a scrape interval suited to the minimum duration that needs to be detected and the capacity of the monitoring system. If you need to count all short runs, use a Counter; if you need completion durations and latency distributions, use a Timer.

## 12. Testing LongTaskTimer

You can use `SimpleMeterRegistry` to test the Sample lifecycle:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class LongTaskTimerTest {

    @Test
    void tracksOnlySamplesThatAreStillActive() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        LongTaskTimer timer = LongTaskTimer.builder("reports.generation")
                .register(registry);

        LongTaskTimer.Sample first = timer.start();
        LongTaskTimer.Sample second = timer.start();

        assertThat(timer.activeTasks()).isEqualTo(2);
        assertThat(timer.duration(TimeUnit.NANOSECONDS)).isGreaterThanOrEqualTo(0.0);

        first.stop();
        assertThat(timer.activeTasks()).isEqualTo(1);

        second.stop();
        assertThat(timer.activeTasks()).isZero();
    }
}
~~~

The test verifies that two Samples operate independently and the running task count decreases as each Sample is stopped. Integration tests can verify that the registry exports the expected measurements and units that the monitoring system will collect.

## 13. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Not calling `stop()` when the task finishes | The Sample continues to be treated as active for the process lifetime. | Use `finally` or a centralized completion mechanism. |
| Stopping the Sample right after submitting a background task | Actual execution time is not tracked. | Stop the Sample inside the worker when the work completes. |
| Sharing a single Sample across multiple runs | Runs overwrite or mistakenly stop each other's samples. | Keep a dedicated Sample per execution. |
| Using LongTaskTimer for every short request | Increases instrumentation overhead without providing useful insight into running tasks. | Use Timer for completion latency of short operations. |
| Assuming `duration` is a historical total | Misinterprets metrics when tasks finish. | Understand it as the total duration of active samples at the time of reading. |
| Using tags containing job IDs | Cardinality grows with the number of runs. | Use bounded job-type tags; look up IDs via logs/traces. |
| Ignoring error or cancellation paths | A Sample may remain active after the work has stopped. | Cover success, exception, cancellation, and submission failure. |
| Expecting to see tasks shorter than the scrape interval | The backend may miss the task between scrapes. | Use Timer/Counter alongside or adjust the collection interval. |

## 14. Pre-Release Checklist

- [ ] Tasks are long enough or need to be observed while still running.
- [ ] The questions answered by LongTaskTimer and Timer are clearly distinguished.
- [ ] The meter is registered once per task type.
- [ ] Each execution has its own Sample.
- [ ] The Sample starts at the exact moment the work actually begins.
- [ ] The Sample is stopped on all completion, error, and cancellation paths.
- [ ] For asynchronous tasks, the Sample follows the worker lifecycle rather than submission time.
- [ ] Tags have a bounded domain and do not contain per-run IDs.
- [ ] Metric names, units, and alert thresholds have clear semantics.
- [ ] Actual metric names have been verified on the registry's endpoint.
- [ ] Scrape interval matches the type of tasks that need to be detected.
- [ ] Tests confirm that Samples are added to and removed from the active set at the right times.

LongTaskTimer is useful when operations teams need to see ongoing work and its duration before completion. Each Sample must be tied to a single execution and stopped according to its lifecycle; combine LongTaskTimer with Timer when you need both active task monitoring and completion time analysis.
