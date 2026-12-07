# Measure In-Progress Tasks with LongTaskTimer and Completed Results with Timer

In this hands-on exercise, you will instrument a report export task that can run for several seconds. While the task is running, the system needs to know how many tasks are still active and how long they have been running. When the task finishes, the system needs to record the completion duration to analyze latency and classify outcomes as success or error.

Two meters address two different questions:

- LongTaskTimer tells you which work is still running, the number of active tasks, and their durations at the time metrics are read.
- Timer records the duration of an execution after it finishes, along with count and total time.

You will build a service that measures a report export task, write a test that holds the task in an active state using CountDownLatch, inspect metrics before and after completion, and then extend tests for the error path and multiple concurrent tasks.

## 1. Exercise Objectives

After completing this exercise, you will be able to:

1. Register a LongTaskTimer to track tasks that are still running.
2. Use Timer.Sample to measure the duration of an execution from start to finish.
3. Record Timer measurements for both success and error paths.
4. Understand why a Timer has not incremented its count while a task is still running.
5. Observe active task count and duration before the task completes.
6. Test lifecycle behavior without using Thread.sleep to control ordering.
7. Distinguish the duration of active tasks from the total duration of completed tasks.

## 2. Problem Context

A billing service exports monthly revenue reports. A single report export may:

- Read data from multiple tables.
- Aggregate numbers.
- Generate a CSV file.
- Save the file to object storage.

Operators need to know how many exports are currently running and how long the longest active task has been running. After an export finishes, dashboards need duration and outcome to analyze latency and error rates.

We choose the following metrics contract:

| Meter | Type | Tags | Meaning |
|---|---|---|---|
| report.export.active | LongTaskTimer | report_type | Number of active export tasks and their current duration |
| report.export.duration | Timer | report_type, outcome | Duration of each finished export |

Tag values are bounded:

- report_type: monthly.
- outcome: success or error.

Do not add report ID, user ID, file name, or request ID to metric tags. Specific identifiers should be recorded in logs or traces.

## 3. Project Setup

The example uses Java 17+, Micrometer Core, JUnit 5, and AssertJ. If the application already uses Spring Boot Actuator, use the Micrometer version managed by Spring Boot dependency management.

With Maven, main dependency:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-core</artifactId>
</dependency>
~~~

Test dependencies:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.assertj</groupId>
    <artifactId>assertj-core</artifactId>
    <scope>test</scope>
</dependency>
~~~

With Gradle:

~~~kotlin
implementation("io.micrometer:micrometer-core")
testImplementation("org.junit.jupiter:junit-jupiter")
testImplementation("org.assertj:assertj-core")
~~~

Installing Prometheus is not required for the unit tests. We will use SimpleMeterRegistry to read meters in memory.

## 4. Create the Export Task Measurement Service

Create the `ReportExportService` class. The service receives `MeterRegistry` via its constructor and registers three meters:

- One shared LongTaskTimer for monthly exports.
- One Timer for the success outcome.
- One Timer for the error outcome.

~~~java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.Callable;

public final class ReportExportService {

    private final MeterRegistry registry;
    private final LongTaskTimer activeExports;
    private final Timer successfulExports;
    private final Timer failedExports;

    public ReportExportService(MeterRegistry registry) {
        this.registry = registry;

        this.activeExports = LongTaskTimer
                .builder("report.export.active")
                .description("Currently running monthly report exports")
                .tag("report_type", "monthly")
                .register(registry);

        this.successfulExports = Timer
                .builder("report.export.duration")
                .description("Completed monthly report export duration")
                .tag("report_type", "monthly")
                .tag("outcome", "success")
                .register(registry);

        this.failedExports = Timer
                .builder("report.export.duration")
                .description("Failed monthly report export duration")
                .tag("report_type", "monthly")
                .tag("outcome", "error")
                .register(registry);
    }

    public <T> T execute(Callable<T> operation) throws Exception {
        LongTaskTimer.Sample activeSample = activeExports.start();
        Timer.Sample completedSample = Timer.start(registry);
        boolean success = false;

        try {
            T result = operation.call();
            success = true;
            return result;
        } finally {
            try {
                activeSample.stop();
            } finally {
                completedSample.stop(
                        success ? successfulExports : failedExports
                );
            }
        }
    }
}
~~~

The key point lies in the two samples:

- `activeSample` starts when the work begins and stops in `finally`.
- `completedSample` also starts at that moment, but only records into the target Timer when stopped.

The `success` variable defaults to `false`. Only when the operation returns normally does it become `true`. Therefore, checked exceptions, `RuntimeException`, and `Error` all pass through `finally` and are recorded into the `error` outcome Timer; the original exception is still rethrown to the caller.

The nested `finally` block ensures `completedSample` is still stopped if stopping the LongTaskTimer throws a `RuntimeException`. In a typical registry, both stop operations are fast and do not perform network I/O.

## 5. Why Use Both Meters?

Timer and LongTaskTimer do not replace each other:

| Question | LongTaskTimer | Timer |
|---|---|---|
| How many tasks are currently running? | Yes, via activeTasks() | No |
| How long have active tasks been running? | Yes, via duration() and max() | No measurement until stopped |
| Count completed executions? | Not its primary purpose | Yes, via count() |
| Total duration of completed executions? | No | Yes, via totalTime() |
| Analyze latency by outcome? | Not suitable as the primary meter | Yes, via tags and distribution |
| See a hung task before it finishes? | Yes | No, because the Timer is not recorded yet |

LongTaskTimer shows ongoing state. Timer provides the history of completed executions. If you only use a Timer, a hung task will not show up in counts or percentiles yet. If you only use a LongTaskTimer, you lack duration statistics for completed executions.

## 6. Write a Test Inspecting an In-Progress Task

The test needs to hold the task mid-execution to read the LongTaskTimer before completion. Use two CountDownLatches:

- `started` signals that the worker has entered the operation.
- `release` allows the worker to proceed and finish.

~~~java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;

class ReportExportServiceTest {

    @Test
    void observesActiveTaskAndRecordsTimerAfterCompletion() throws Exception {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            ReportExportService service = new ReportExportService(registry);

            LongTaskTimer active = registry.get("report.export.active")
                    .tag("report_type", "monthly")
                    .longTaskTimer();

            Timer success = registry.get("report.export.duration")
                    .tags("report_type", "monthly", "outcome", "success")
                    .timer();

            Timer error = registry.get("report.export.duration")
                    .tags("report_type", "monthly", "outcome", "error")
                    .timer();

            Future<String> result = executor.submit(() ->
                    service.execute(() -> {
                        started.countDown();
                        if (!release.await(5, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                    "Test did not release the export task"
                            );
                        }
                        return "monthly-report.csv";
                    })
            );

            assertThat(started.await(5, TimeUnit.SECONDS)).isTrue();

            // Task is running but has not been allowed to finish yet.
            assertThat(active.activeTasks()).isEqualTo(1);
            assertThat(active.duration(TimeUnit.MILLISECONDS))
                    .isGreaterThanOrEqualTo(0.0);

            // Timer only records duration after the operation completes.
            assertThat(success.count()).isZero();
            assertThat(error.count()).isZero();

            release.countDown();

            assertThat(result.get(5, TimeUnit.SECONDS))
                    .isEqualTo("monthly-report.csv");

            assertThat(active.activeTasks()).isZero();
            assertThat(success.count()).isEqualTo(1);
            assertThat(error.count()).isZero();
            assertThat(success.totalTime(TimeUnit.MILLISECONDS))
                    .isGreaterThanOrEqualTo(0.0);
        } finally {
            release.countDown();
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
            registry.close();
        }
    }
}
~~~

This test does not depend on an exact duration. It checks the state before and after releasing the worker:

| Point in time | activeTasks | Timer success count | Timer error count |
|---|---:|---:|---:|
| Before submit | 0 | 0 | 0 |
| Worker waiting for release | 1 | 0 | 0 |
| Worker completed successfully | 0 | 1 | 0 |

Latches make test ordering deterministic. Do not use `Thread.sleep` hoping the worker has started or has not finished yet.

## 7. Test the Error Path

When the operation throws an exception, the LongTaskTimer must still stop and the error Timer must increment its count:

Add the method below to the same `ReportExportServiceTest` class from the previous section and place the static import `assertThatThrownBy` at the top of the test file.

~~~java
@Test
void stopsActiveSampleAndRecordsErrorWhenOperationFails() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    try {
        ReportExportService service = new ReportExportService(registry);

        LongTaskTimer active = registry.get("report.export.active")
                .tag("report_type", "monthly")
                .longTaskTimer();

        Timer error = registry.get("report.export.duration")
                .tags("report_type", "monthly", "outcome", "error")
                .timer();

        assertThatThrownBy(() ->
                service.execute(() -> {
                    throw new IllegalStateException("Storage unavailable");
                })
        ).isInstanceOf(IllegalStateException.class)
         .hasMessage("Storage unavailable");

        assertThat(active.activeTasks()).isZero();
        assertThat(error.count()).isEqualTo(1);
    } finally {
        registry.close();
    }
}
~~~

Add the static import:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
~~~

The exception still reaches the caller. Instrumentation only records duration and outcome; it does not turn failures into successful results.

## 8. Observe Multiple Concurrent Tasks

LongTaskTimer aggregates active tasks sharing the same meter identity. If two exports with the same `report_type` run concurrently:

- `activeTasks()` equals 2.
- `duration()` reflects the total running duration of active samples.
- `max()` reflects the longest-running active task.
- When one task finishes, `activeTasks()` decreases to 1.
- The completed Timer increments count as each task finishes.

Extend the test in Section 6 using a fixed thread pool with two workers and two separate latch pairs. Release only the first worker, verify `activeTasks()` is 1 and Timer count is 1; then release the second worker and verify `activeTasks()` returns to 0 and Timer count is 2.

Do not add active duration to completed Timer total time to infer the system's wall-clock time. With two tasks running concurrently for 10 seconds each, the Timer's total duration can be near 20 seconds even though actual elapsed wall-clock time is only about 10 seconds.

## 9. Expose Metrics While Tasks Are Incomplete

If using Spring Boot Actuator and a Prometheus registry, expose the Prometheus endpoint in the application configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
~~~

While an export task is waiting, call the scrape endpoint and look for the `report.export.active` meter. The exact series depend on the naming convention and exporter version; typically LongTaskTimer exports the active task count and the duration of running tasks.

After the worker finishes:

- The active task count returns to 0.
- Active duration is no longer reported as a running task.
- The `report.export.duration` Timer has the count and total time of the completed execution.

Do not assume backend series names without checking the scrape output. Use the actual endpoint to confirm metric names and tags.

## 10. Interpret Both Meters on a Dashboard

Create two separate sections:

**Running Tasks**

- Number of active export tasks.
- Total duration of active tasks.
- Maximum duration among active tasks.

**Completed Tasks**

- Completed exports count by outcome.
- Average duration by outcome.
- p95/p99 if histograms or appropriate percentiles are enabled.
- Error rate over a time window.

Example PromQL queries for the Timer if the exporter names metrics according to Prometheus conventions:

~~~promql
sum by (outcome) (
  rate(report_export_duration_seconds_count[5m])
)
~~~

Average duration:

~~~promql
sum by (outcome) (
  rate(report_export_duration_seconds_sum[5m])
)
/
sum by (outcome) (
  rate(report_export_duration_seconds_count[5m])
)
~~~

Metric names may vary depending on the exporter and naming convention. Replace them with the names observed in the scrape output.

## 11. Distinguish Active Time from Completed Duration

The two values can differ because measurement boundaries can differ:

- LongTaskTimer starts when the worker begins processing.
- Timer.Sample in the example starts right before calling the operation.

In this example, the two samples start at nearly the same time. In a real application, decide clearly whether you want to measure from request receipt, queue enqueueing, or when the worker actually starts.

If the goal is to measure queue wait time plus processing time, start both samples before submitting. If the goal is to measure worker execution, start the LongTaskTimer inside the worker. Do not compare the two meters if they use different boundaries without stating that clearly in the name or description.

## 12. Avoid Stopping LongTaskTimer Too Early in Asynchronous Code

A common mistake is starting a LongTaskTimer before submitting a future and stopping it immediately when the method returns:

~~~java
LongTaskTimer.Sample sample = activeTimer.start();
CompletableFuture<Result> future = client.callAsync();
sample.stop(); // Wrong if you want to measure how long the async work actually runs
return future;
~~~

The code above only measures request submission time. If you want to track the entire async work, stop the sample when the future completes:

~~~java
LongTaskTimer.Sample active = activeTimer.start();
Timer.Sample completed = Timer.start(registry);

CompletableFuture<Result> future;
try {
    future = client.callAsync();
} catch (RuntimeException | Error error) {
    active.stop();
    completed.stop(errorTimer);
    throw error;
}

return future.whenComplete((result, error) -> {
    try {
        active.stop();
    } finally {
        completed.stop(error == null ? successTimer : errorTimer);
    }
});
~~~

In a real application, classify `CancellationException` separately if cancellation has operational meaning. You also need to determine which future represents the work to be measured, because cancelling a dependent future does not automatically guarantee the upstream future or worker has stopped.

If the completion callback runs on an event-loop, only perform fast metric stop operations; do not execute blocking work in the callback.

## 13. Control Cardinality

The `outcome` tag must be a bounded set of values. Do not create a separate Timer per report ID:

~~~java
// Do not do this: each reportId can create a new meter.
registry.timer(
        "report.export.duration",
        "report_id", reportId
);
~~~

Use stable classification tags:

~~~java
registry.timer(
        "report.export.duration",
        "report_type", "monthly",
        "outcome", "success"
);
~~~

If you need to investigate a specific export, log the report ID in structured logs or trace attributes. Metrics should be used for aggregation.

## 14. Common Mistakes

**Using only Timer for long-running tasks.** Timer only records duration when the sample stops; hung tasks have no completed count or duration yet. Add a LongTaskTimer.

**Using only LongTaskTimer.** When a task finishes, active information disappears. Use a Timer to store statistics of completed executions.

**Stopping LongTaskTimer right after async submission.** That only measures submission time, not work duration. Stop in the completion callback.

**Not stopping samples in finally.** Exceptions can leave active tasks lingering forever and prevent the Timer from recording. Stop both samples in `finally`.

**Sharing one sample across multiple tasks.** Each execution must have its own `LongTaskTimer.Sample` and `Timer.Sample`.

**Putting report ID into tags.** Dynamic tags create high cardinality. Only use `report_type` and `outcome` with bounded value sets.

**Adding active duration to completed duration.** These are two different time sets; under concurrency, total duration can exceed wall-clock time.

**Using Thread.sleep in tests.** Use CountDownLatch to control start and finish points.

**Closing the registry while workers are still running.** Release workers and wait for Futures to complete before closing the registry.

## 15. Extension Exercises

After the basic tests pass, try adding:

1. A `task_type` tag with two values: `monthly` and `daily`.
2. A `cancelled` outcome if the service supports cancellation.
3. Run two tasks in parallel and verify `activeTasks()` is 2, 1, and 0 in sequence.
4. Add a timeout for the task and distinguish timeout from ordinary errors.
5. Enable a histogram for the completed Timer and inspect bucket configuration in the scrape output.
6. Expose metrics via Actuator and verify the LongTaskTimer series while a task is active.
7. Build a dashboard with one panel for active tasks and one panel for completed duration.
8. Simulate a task that never finishes; determine a timeout or cancellation mechanism to prevent active tasks from being held indefinitely.

## 16. Completion Criteria

The exercise is considered complete when:

- [ ] LongTaskTimer is registered with a stable name and tags.
- [ ] Timers are registered for `success` and `error` outcomes.
- [ ] Each run creates a separate `LongTaskTimer.Sample`.
- [ ] Each run creates a separate `Timer.Sample`.
- [ ] While the task is held active, `activeTasks()` equals 1.
- [ ] While the task is running, Timer count remains 0.
- [ ] When the task succeeds, `activeTasks()` returns to 0 and Timer success count increments by 1.
- [ ] When the task fails, `activeTasks()` returns to 0 and Timer error count increments by 1.
- [ ] Business exceptions still propagate to the caller.
- [ ] Tests use latches or deterministic synchronization mechanisms, not relying on sleep.
- [ ] Tags do not contain IDs or unbounded values.
- [ ] Raw metrics or scrape endpoint verified if an exporter is present.

## 17. Conclusion

LongTaskTimer and Timer complement each other when measuring long-running tasks. LongTaskTimer provides an instantaneous view of still-active work; Timer records duration after each execution finishes. Starting both samples at the proper measurement boundary and stopping them in `finally` covers both successes and failures.

In the lab, CountDownLatch holds the worker active so tests can observe LongTaskTimer before completion. After releasing the worker, the active task count returns to 0 and the Timer count increments exactly once. When moving to asynchronous code, stop samples in the completion callback rather than right after submission. Keep tag cardinality low so metrics reflect operational state without creating too many time series.

## References

- [Micrometer – Long Task Timers](https://docs.micrometer.io/micrometer/reference/concepts/long-task-timers.html)
- [Micrometer – Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer – MeterRegistry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html)
- [Micrometer – Prometheus Registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html)
- [Java – CountDownLatch](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
