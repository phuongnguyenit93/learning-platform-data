# Testing LongTaskTimer Before, During, and After Task Completion

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, `LongTaskTimer` is used to observe work that can run for a long time and whose status needs to be known while it is still executing. Unlike a regular `Timer`, which records a sample when the operation completes, `LongTaskTimer` provides the number of active tasks along with their current duration. Therefore, a task can be tested before it starts, while it is running, and after it stops to verify the instrumentation lifecycle.

A good test must verify three things: before starting, there are no active tasks; after starting, task count and duration increase with the clock; after `Sample.stop()`, the task disappears from active statistics. `MockClock` can be used to control time without relying on `Thread.sleep()`.

## 1. What Does LongTaskTimer Observe?

`LongTaskTimer` fits long-running operations such as report generation, data imports, batch jobs, system synchronization, or processing a multi-minute background task. It answers the questions:

- How many tasks are currently running?
- What is the total elapsed time of currently running tasks?
- How long has the longest-running active task been running?

Three main measurements:

| API | Meaning |
| --- | --- |
| `activeTasks()` | Number of active samples |
| `duration(TimeUnit)` | Current total duration of all active samples |
| `max(TimeUnit)` | Largest duration among active samples |

If no samples are active, the current duration values return to 0. `LongTaskTimer` does not keep a duration history of completed tasks; once a sample is stopped, it is no longer included in active measurements.

## 2. Distinguishing LongTaskTimer from Timer

The two meter types answer two different questions:

| Aspect | `Timer` | `LongTaskTimer` |
| --- | --- | --- |
| Goal | Statistics for completed executions | Tracking executions still in progress |
| When recorded | When `record(...)` finishes or sample is stopped | From `start()` onward and updated while sample remains active |
| Main data | Count, total time, max, and distribution if configured | Active task count, total active duration, max active duration |
| After task finishes | Sample remains in Timer's cumulative statistics | Sample is removed from active statistics |
| Typical question | How long did completed tasks take? | Is any task currently running too long? |

In production applications, both are often used: `LongTaskTimer` to detect stalled or abnormally long-running tasks; `Timer` to analyze latency of tasks after completion. Do not use `LongTaskTimer` to replace all distribution statistics of `Timer`.

## 3. Creating a LongTaskTimer and Starting a Sample

Register the meter once during component initialization:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class ReportMetrics {
    private final LongTaskTimer activeReports;

    public ReportMetrics(MeterRegistry registry) {
        this.activeReports = LongTaskTimer.builder("reports.active")
            .description("Reports currently being generated")
            .register(registry);
    }

    public LongTaskTimer.Sample startReport() {
        return activeReports.start();
    }
}
```

`start()` returns a `LongTaskTimer.Sample`. The sample represents a specific execution. When the work finishes, call `sample.stop()` exactly once to remove that sample from active measurements.

Do not create a new `LongTaskTimer` for each report. Keep a shared meter and create a separate sample for each execution. The meter can be updated concurrently by multiple threads; each sample must belong to the specific task it tracks.

## 4. State Before the Task Starts

Immediately after creating the meter and before calling `start()`, no tasks are active:

```java
import java.util.concurrent.TimeUnit;

LongTaskTimer timer = LongTaskTimer.builder("reports.active")
    .register(registry);

assertThat(timer.activeTasks()).isZero();
assertThat(timer.duration(TimeUnit.SECONDS)).isZero();
assertThat(timer.max(TimeUnit.SECONDS)).isZero();
```

This is the test baseline. If the active count is non-zero, check whether the test uses a registry shared with other tests or an old sample was left unstopped. Using a fresh registry for each test helps isolate state.

In a real application, a task sitting in an executor queue is not yet a running task. Only call `start()` when a worker actually begins processing if the goal is to measure active execution. If started at submission time, queue wait time is also counted in active duration and active count will include tasks that have not acquired a worker yet.

## 5. State While the Task Is Running

After calling `start()`, `activeTasks()` increases. `duration(unit)` begins reflecting the sample's elapsed time; `max(unit)` reflects the longest-running active sample.

```java
LongTaskTimer.Sample sample = timer.start();

assertThat(timer.activeTasks()).isEqualTo(1);
assertThat(timer.duration(TimeUnit.SECONDS)).isGreaterThanOrEqualTo(0.0);
assertThat(timer.max(TimeUnit.SECONDS)).isGreaterThanOrEqualTo(0.0);
```

In tests using a mock clock, you can advance the clock by a deterministic amount and compare duration against the expected value. In production, these values are updated against the clock when the registry reads the meter or the exporter collects data.

`duration()` is the sum of durations of all active samples. If three tasks run concurrently for 10 seconds, total duration can be near 30 seconds, even though only 10 seconds of wall-clock time passed. `max()` is the duration of the longest active sample, not the total duration.

## 6. State After the Task Finishes

When the work completes, stop the sample:

```java
sample.stop();

assertThat(timer.activeTasks()).isZero();
assertThat(timer.duration(TimeUnit.SECONDS)).isZero();
assertThat(timer.max(TimeUnit.SECONDS)).isZero();
```

After stopping, the sample is no longer counted in active statistics. This behavior must be verified across every completion path, including success, exception, and cancellation while the task is running.

`LongTaskTimer` does not retain the just-completed duration like a `Timer`. If a dashboard needs to know how long completed tasks took, also record a regular `Timer`. You can use `Timer.Sample` or `Timer.record(...)` in the same processing block to collect completed durations.

## 7. Always Stop the Sample with finally

If a task throws an exception and code skips `sample.stop()`, the active count will retain a task that is no longer running. This is a common instrumentation bug and causes dashboards to report stuck jobs even after the worker exited.

```java
LongTaskTimer.Sample sample = activeReports.start();
try {
    return reportService.generate(reportId);
}
finally {
    sample.stop();
}
```

Put `stop()` in `finally` so the sample is closed whether the method returns normally or throws an exception. Do not call `stop()` in both `catch` and `finally`, because a sample only needs to be stopped once. If the code has multiple return branches, `finally` prevents missing a branch.

## 8. Combining LongTaskTimer with Timer to See Active and Completed

The example below tracks running report tasks as well as the duration of completed runs:

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.util.function.Supplier;

@Component
public class ReportExecutionMetrics {
    private final LongTaskTimer active;
    private final Timer completed;

    public ReportExecutionMetrics(MeterRegistry registry) {
        this.active = LongTaskTimer.builder("reports.active")
            .description("Reports currently being generated")
            .register(registry);
        this.completed = Timer.builder("reports.execution")
            .description("Duration of completed report generations")
            .register(registry);
    }

    public Report generate(Supplier<Report> operation) {
        LongTaskTimer.Sample activeSample = active.start();
        try {
            return completed.record(operation);
        }
        finally {
            activeSample.stop();
        }
    }
}
```

While the operation runs, `LongTaskTimer` reflects the active task. When the operation finishes, `Timer` records count and duration; `finally` stops the active sample. If the operation throws an exception, `Timer.record(...)` still records execution time before the exception propagates, while `finally` guarantees the active sample is closed.

In an async system, place `active.start()` inside the worker, at the point where work actually begins. Calling it on the caller before enqueueing will include queue wait time in the metric.

## 9. Testing Before, During, and After with MockClock

You do not need `Thread.sleep()` to test duration. `MockClock` lets you advance time actively; `SimpleMeterRegistry` accepts this clock upon initialization.

```java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LongTaskTimerLifecycleTest {
    @Test
    void reportsTaskBeforeDuringAndAfterExecution() {
        MockClock clock = new MockClock();
        SimpleMeterRegistry registry =
            new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
        LongTaskTimer timer = LongTaskTimer.builder("reports.active")
            .register(registry);

        // Before: no sample is active yet.
        assertEquals(0, timer.activeTasks());
        assertEquals(0.0, timer.duration(TimeUnit.SECONDS), 0.001);

        LongTaskTimer.Sample sample = timer.start();

        // During: one sample is active.
        assertEquals(1, timer.activeTasks());
        clock.add(Duration.ofSeconds(4));
        assertEquals(4.0, timer.duration(TimeUnit.SECONDS), 0.001);
        assertEquals(4.0, timer.max(TimeUnit.SECONDS), 0.001);

        sample.stop();

        // After: the sample has left the active set.
        assertEquals(0, timer.activeTasks());
        assertEquals(0.0, timer.duration(TimeUnit.SECONDS), 0.001);
        assertEquals(0.0, timer.max(TimeUnit.SECONDS), 0.001);

        registry.close();
    }
}
```

The test advances the clock by exactly 4 seconds and verifies duration while the sample is active. After stopping the sample, active count, total duration, and max active duration return to 0. Use a small tolerance when comparing floating-point numbers to avoid dependence on floating-point representation.

## 10. Testing Multiple Concurrent Tasks

A `LongTaskTimer` can track multiple samples simultaneously. `activeTasks()` counts the samples, `duration()` sums the time of all running samples, and `max()` takes the longest sample.

```java
LongTaskTimer.Sample first = timer.start();
clock.add(Duration.ofSeconds(2));
LongTaskTimer.Sample second = timer.start();
clock.add(Duration.ofSeconds(3));

assertEquals(2, timer.activeTasks());
assertEquals(8.0, timer.duration(TimeUnit.SECONDS), 0.001);
assertEquals(5.0, timer.max(TimeUnit.SECONDS), 0.001);

first.stop();
assertEquals(1, timer.activeTasks());
assertEquals(3.0, timer.duration(TimeUnit.SECONDS), 0.001);
assertEquals(3.0, timer.max(TimeUnit.SECONDS), 0.001);

second.stop();
assertEquals(0, timer.activeTasks());
```

At the end point, the first sample has been running for 5 seconds and the second for 3 seconds. Total duration is 8 seconds and max is 5 seconds. When the first sample stops, only the second sample remains with a duration of 3 seconds.

This is why `duration()` cannot be interpreted as system-wide wall-clock time. When multiple tasks overlap, total active time exceeds real elapsed time.

## 11. Testing the Exception Path

A test should confirm the sample is stopped even if business logic fails:

```java
LongTaskTimer.Sample sample = timer.start();
try {
    throw new IllegalStateException("report failed");
}
finally {
    sample.stop();
}
```

In an actual test, call the service method instrumented with `LongTaskTimer`, catch the exception in the test, and then verify `activeTasks()` equals 0. Do not only check that the exception is thrown; verify the meter state after the method exits.

If the sample remains active after an exception, cleanup code or a handler may not have run. Putting `stop()` in the `finally` block at the exact boundary that owns the sample makes the lifecycle easy to test and avoids depending on whether the caller catches errors.

## 12. Cancellation and Queued Tasks

Distinguish two cases:

- **Task cancelled before the worker starts:** `LongTaskTimer.start()` has not been called yet, so there is no active sample to stop. You can record a separate Counter for cancelled/rejected tasks if statistics are needed.
- **Task cancelled while running:** the sample is already active. The worker must go through `finally` to stop the sample when interrupted or exiting processing logic.

Do not stop the sample just because the caller cancelled a `Future` if background work keeps running. Cancelling a Future does not guarantee the worker code has stopped immediately; the sample must track the task's actual lifecycle. If a task ignores interruption, it is still an active task and LongTaskTimer continues to reflect that.

## 13. Inspecting the Meter via Actuator and Exporter

With Spring Boot Actuator, the `/actuator/metrics` endpoint can be used to inspect the LongTaskTimer meter by its registered name, for example:

```text
GET /actuator/metrics/reports.active
```

Measurements typically reflect active task count, duration, and max duration; exact measurement names depend on the Micrometer/Spring Boot version. If using a Prometheus registry, inspect `/actuator/prometheus` to see how the registry maps LongTaskTimer into exposition format.

Do not assume series names are identical across all backends. Inspect the actual output and verify time units, tags, and values changing as samples start/stop. LongTaskTimer is usually exported as current-state gauges/measurements; do not apply cumulative counter queries such as `rate()` to active count or active duration unless the backend defines them as counters.

## 14. Common Mistakes

| Symptom | Causes to check |
| --- | --- |
| `activeTasks()` does not return to 0 | Missing `sample.stop()` on exception/cancel path or sample retained |
| Duration is 0 right after start | Clock has not advanced or sample was not started |
| Duration exceeds wall-clock time | Multiple samples active concurrently; duration is their sum |
| `max()` is smaller than `duration()` | Normal when multiple tasks are active; max only takes the longest sample |
| Duration of completed tasks is missing | LongTaskTimer only measures active samples; use Timer to retain completed history |
| Flaky tests | Using `Thread.sleep()` instead of `MockClock` |
| Active count rises while task sits in queue | `start()` called at submit time instead of worker start |
| Future cancelled yet active remains elevated | Worker has not actually stopped or does not handle interrupt |
| Exporter lacks expected series | LongTaskTimer name/format depends on registry and exporter version |

When investigating, check where `start()` is called, every path calling `stop()`, the actual task state, and exporter semantics. If you need completed duration history, inspect a separate Timer instead of looking for that data in LongTaskTimer.

## 15. Principles of Application

Create one shared `LongTaskTimer` per work type and create one `Sample` per execution. Call `start()` when the task actually begins running, read `activeTasks()`, `duration()`, and `max()` while the task is active, and call `stop()` in `finally` to close the lifecycle.

Test all three states—before, during, and after—and add cases for multiple concurrent samples and exception/cancellation. Use `MockClock` with `SimpleMeterRegistry` to verify time repeatably without sleeping. Combine `LongTaskTimer` with `Timer` when both in-flight status and completed task latency statistics are needed; verify export names and units at the Actuator endpoint or real backend.
