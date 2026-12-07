# Negative Values, Long-Running Tasks, and Time Accumulation Limits

Timer measures the execution time and the number of times an operation is recorded. When designing instrumentation, you must properly handle negative durations, zero durations, long-running tasks, and very large accumulated total times. These cases affect `count`, `total time`, `max`, histograms, and how the backend interprets latency.

Micrometer `Timer` is suited for operations with clear start and end points. Recorded time values must be non-negative. For tasks that run for a long time and are still in progress, `Timer` can only record once the task finishes; `LongTaskTimer` is better suited for observing the number of active tasks and how long they have been running.

## 1. What Does a Timer Record?

A Timer typically provides at least:

- **count:** the number of recordings.
- **total time:** the sum of durations across recordings.
- **max:** the largest duration within the statistics window maintained by the implementation.
- **Histogram or percentiles:** duration distribution, if configured and supported by the registry.

For example, if three requests have durations of 20 ms, 40 ms, and 100 ms respectively:

\[
\text{count}=3,\qquad
\text{total time}=160\text{ ms}
\]

The average can be calculated by dividing total time by count, but when evaluating operational latency, also look at percentiles or histograms to spot the tail of the distribution. A very slow request can be hidden if you only look at the average.

Timer is a meter for measured events that have completed. When an operation has started but has not finished, that execution has not yet incremented the Timer's count or total time. Thus, a Timer does not on its own tell you how many tasks are currently between start and end points.

## 2. Negative Values Are Not Valid Durations

Negative durations typically arise from:

- Subtracting two timestamps taken from a wall clock while the system clock was adjusted backward.
- Invalid input data, such as a client passing a negative processing duration.
- Mixing up the order of start and end timestamps.
- Using negative default or sentinel values to represent missing data.

Micrometer `Timer` only accepts non-negative durations. Recordings with a negative amount are ignored; they are not counted as normal duration samples. Do not rely on this ignore behavior to mask bugs in the business layer. Validate input data before calling Timer and record invalid durations separately if tracking is needed.

Example validating a `Duration` coming from external data:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;

public class LatencyRecorder {

    private final Timer latency;
    private final Counter invalidDuration;

    public LatencyRecorder(Timer latency, Counter invalidDuration) {
        this.latency = latency;
        this.invalidDuration = invalidDuration;
    }

    public void record(Duration duration) {
        if (duration == null || duration.isNegative()) {
            invalidDuration.increment();
            return;
        }

        latency.record(duration);
    }
}
~~~

Here, negative durations are classified as invalid data and kept out of the latency distribution. The `invalidDuration` counter should have bounded tags and must not include the offending input value.

### Zero Duration

A zero duration is a non-negative value and can be recorded. Such a recording still increments `count`, while `total time` increases by 0. This can occur when an operation is shorter than the measurement source's resolution or when the application receives a zero duration from input data.

Do not automatically clamp negative durations to 0 to avoid losing data. Doing so turns invalid data into an ultra-fast latency sample, skewing count and distributions. Only record a zero duration when it is genuinely a valid measurement.

## 3. Using a Monotonic Clock to Measure Elapsed Time

Measuring execution time requires a monotonic clock—a time source that advances with elapsed time and is unaffected by system date/time adjustments. Do not subtract two `System.currentTimeMillis()` values to measure latency because the wall clock can be altered by NTP synchronization, administrator adjustments, or virtualization environments.

Micrometer `Timer.Sample` uses the registry's clock to capture monotonic marks at start and stop. This prevents measurements from becoming negative simply because the wall clock was adjusted.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class ReportService {

    private final MeterRegistry registry;
    private final ReportRepository repository;

    public ReportService(
        MeterRegistry registry,
        ReportRepository repository
    ) {
        this.registry = registry;
        this.repository = repository;
    }

    public Report generate(ReportRequest request) {
        Timer.Sample sample = Timer.start(registry);
        try {
            return repository.generate(request);
        } finally {
            sample.stop(
                registry.timer(
                    "reports.generate.duration",
                    "result", "completed"
                )
            );
        }
    }
}
~~~

The example above measures time until the repository method returns or throws an error. If you need to distinguish `success` and `failure`, select `result` in each completion branch and stop the sample with the corresponding Timer. Do not hardcode a fixed outcome if the operation can end in multiple ways.

For a duration computed from two external timestamps, clarify the clock source and timestamp ordering. Whenever possible, retain a `Timer.Sample` instead of calculating durations manually from wall-clock times.

## 4. Recording Durations Using Timer APIs

Micrometer provides several recording methods:

~~~java
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.TimeUnit;

Timer timer = registry.timer("orders.process.duration");

// Record a value with an explicit unit.
timer.record(25, TimeUnit.MILLISECONDS);

// Record a duration interval.
timer.record(java.time.Duration.ofMillis(40));

// Measure synchronous execution time, even if the operation throws an exception.
timer.record(() -> orderService.process(order));
~~~

When using `record(long, TimeUnit)`, always pass the exact unit of `amount`. Confusing `MILLISECONDS` with `SECONDS` can skew latency by a factor of a thousand while the code continues running normally.

With `record(Runnable)` or its overloads, Timer measures the execution time of the wrapped code. If you need to measure the entire operation including waiting for an asynchronous result, do not merely wrap a call returning a `CompletableFuture`, because that call can return immediately after submission. Stop a `Timer.Sample` inside the completion callback or use an appropriate long-running measurement mechanism.

## 5. Long-Running Tasks: When Should You Use LongTaskTimer?

Timer is suited for the latency of completed operations. For tasks that may run for many minutes or hours, using Timer alone will not show duration while the task is still running. The backend only receives the measurement once the task finishes.

`LongTaskTimer` is designed to observe active tasks. It provides the number of currently running tasks and the total time those active tasks have consumed at the moment of collection.

~~~java
import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
public class ExportService {

    private final LongTaskTimer exportInProgress;

    public ExportService(MeterRegistry registry) {
        this.exportInProgress = LongTaskTimer.builder("exports.in.progress")
            .description("Export tasks currently in progress")
            .tag("format", "csv")
            .register(registry);
    }

    public void export() {
        LongTaskTimer.Sample sample = exportInProgress.start();
        try {
            performLargeExport();
        } finally {
            sample.stop();
        }
    }
}
~~~

When `start()` is called, `LongTaskTimer` begins tracking an active task. While the task has not stopped, the registry can collect the active task count and active elapsed time. Once `sample.stop()` is called, that task is no longer part of the active set.

`LongTaskTimer` does not completely replace `Timer`:

| Question | Appropriate Meter |
| --- | --- |
| How many tasks are running right now? | `LongTaskTimer` or a state `Gauge` |
| How long have currently running tasks been active? | `LongTaskTimer` |
| How long did a completed task take in total? | `Timer` |
| How many tasks have completed? | `Counter` or Timer's `count` |

If you need both in-progress state and final completion latency, you can use `LongTaskTimer` for active duration and `Timer` for completion duration. Ensure each sample is stopped exactly once and tags follow a shared convention.

## 6. Measuring Asynchronous Tasks and Ensuring Sample Completion

For asynchronous tasks, the sample must stay alive until the work actually finishes. Do not stop the sample immediately after submission:

~~~java
Timer.Sample sample = Timer.start(registry);

return reportClient.generateAsync(request)
    .whenComplete((report, error) -> {
        String result = error == null ? "success" : "failure";

        sample.stop(
            registry.timer(
                "reports.generate.duration",
                "result", result
            )
        );
    });
~~~

If the task has timeouts or cancellations, decide which callback is responsible for finalizing the measurement. A task must be recorded only once; avoid calling `stop` in both a timeout branch and a completion callback if both can execute. For very long tasks, you can track in-flight state with `LongTaskTimer.Sample` and record a `Timer` when the final result arrives.

## 7. Limits When Converting Duration to Nanoseconds

Micrometer `Timer` normalizes durations to a time unit appropriate for the registry, and the API allows querying total time by `TimeUnit`. When using `Timer.record(Duration)`, Java needs to convert `Duration` to nanoseconds. `Duration.toNanos()` can throw `ArithmeticException` if the value exceeds the range of a `long` in nanoseconds.

The representation limit of signed 64-bit nanoseconds is roughly 292 years for a single duration. Real operations are usually much shorter, but systems can encounter issues when converting huge durations or invalid input data.

~~~java
import java.time.Duration;

Duration duration = Duration.ofDays(2);

try {
    long nanos = duration.toNanos();
    timer.record(nanos, java.util.concurrent.TimeUnit.NANOSECONDS);
} catch (ArithmeticException ex) {
    invalidDurationCounter.increment();
    // Log or handle out-of-range data according to application rules.
}
~~~

You do not need to convert every `Duration` to nanoseconds manually without a reason. You can call `timer.record(duration)` directly for durations within the representable range. If input data could be very large, validate before converting and choose an appropriate unit when using the amount/unit API.

## 8. Accumulation Limits for Total Time and Count

Total time is the sum of durations across multiple recordings, not wall-clock uptime since the application started. If a Timer records 10,000 calls taking 2 seconds each, total time increases by 20,000 seconds.

Some implementations store accumulated time internally using signed integer nanoseconds. With a signed `long` representation, the maximum nanosecond range is roughly 292 years of cumulative duration. This is the sum of durations across all recordings, not process uptime; many concurrent operations can make the total grow faster than real wall time.

Accumulator details depend on the implementation and registry version. Do not assume all backends, exporters, or storage engines have identical numeric precision and range. The `totalTime(TimeUnit)` API returns a floating-point number in the requested unit; backend conversion and storage may have their own limits.

Count also has representation limits if an implementation uses finite integers. With extremely high event volumes, understand the data types and reset rules of your registry/backend. In day-to-day operations, it is more important to know whether a metric is cumulative or step-based:

- **Cumulative registry:** count and total time generally represent totals since the process or meter started.
- **Step registry:** count and total time may represent amounts accumulated within a publishing step and roll over on each export interval.

Do not add step values as if they were cumulative counters, and do not assume every registry returns the same semantics for a given query timestamp. Check the type of registry in use and how the backend ingests metrics.

## 9. Max Is Not Necessarily the All-Time Maximum

A Timer can provide `max`, but in many Micrometer implementations `max` is a time-windowed statistic. If no new samples arrive within the configured interval, the max value can return to 0 after the window expires.

Therefore:

- Do not interpret `max` as the slowest duration over the entire application lifetime.
- Use histograms or percentiles when you need to analyze latency distributions.
- Choose `expiry`, buffer length, and statistic configurations based on registry capabilities.
- If you need to retain extreme latency events long-term, design a separate metric or log/trace with clear semantics.

Histograms have limits too. If buckets are configured for typical latencies while a task runs for hours, the value may fall into the highest bucket or overflow bucket. Select bucket ranges and SLAs aligned with valid operation times; do not expand limits indefinitely if doing so adds unnecessary overhead.

## 10. Do Not Use Timer to Measure Unbounded Wait Times

If a task can wait indefinitely or span multiple scrape intervals, a Timer only yields a measurement after finishing. While waiting, dashboards will not see the latency of that task. Consider:

- `LongTaskTimer` to track active tasks and their elapsed time so far.
- `Gauge` to track the number of queued or active tasks if backed by a reliable state source.
- `Counter` to count completed, failed, or timed-out tasks.
- `Timer` to measure the completion duration of each task.

Combining meters answers questions about both current state and final outcomes. For example, queue depth climbs, active task count hits a limit, `LongTaskTimer` reveals prolonged active runtime, and `Timer` upon completion shows final latency.

## 11. Testing Negative Durations, Zero, and Conversion Limits

`SimpleMeterRegistry` can verify basic Timer behavior without a backend:

~~~java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;

class TimerDurationTest {

    @Test
    void recordsZeroAndPositiveDurationButIgnoresNegativeDuration() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        Timer timer = registry.timer("jobs.duration");

        timer.record(0, TimeUnit.MILLISECONDS);
        timer.record(25, TimeUnit.MILLISECONDS);

        long countAfterValidSamples = timer.count();

        timer.record(-10, TimeUnit.MILLISECONDS);

        assertThat(countAfterValidSamples).isEqualTo(2L);
        assertThat(timer.count()).isEqualTo(2L);
        assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(25.0);

        registry.close();
    }
}
~~~

Testing large `Duration` conversion:

~~~java
import java.time.Duration;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

assertThatThrownBy(
    () -> Duration.ofSeconds(Long.MAX_VALUE).toNanos()
).isInstanceOf(ArithmeticException.class);
~~~

Additional tests should cover:

- Negative durations from input data are detected and do not increment Timer count.
- Zero durations are only recorded when semantically valid.
- `Timer.Sample` stops exactly once on both success and exception paths.
- Asynchronous tasks are measured until the future completes.
- `LongTaskTimer` decrements active tasks after the sample stops.
- Long-running tasks still appear in the active task count during scrapes.
- Histogram configurations have buckets matching valid system latencies.

`SimpleMeterRegistry` verifies behavior in memory. To confirm step semantics, histograms, max windows, or actual export behavior, integration tests against the corresponding registry and backend are needed.

## 12. Workflow for Selecting Meters and Protecting Measurements

When designing time measurements:

1. Determine whether the operation has a clear endpoint or can run long in the background.
2. Use `Timer` for latency of completed operations; use `LongTaskTimer` for tasks needing observation while still running.
3. Use `Timer.Sample` or `record` APIs instead of manually subtracting wall-clock timestamps.
4. Validate negative, `null`, and out-of-range durations before recording.
5. Use the exact `TimeUnit` when recording amounts and avoid unnecessary nanosecond conversions.
6. Understand `count`, `total time`, `max`, and histograms according to registry semantics.
7. Check accumulators, step intervals, retention, and numeric limits of your backend.
8. Test negative durations, zero, exceptions, timeouts, and long-running tasks.

`Timer` delivers useful latency metrics when durations are valid and semantics are well understood. `LongTaskTimer` adds visibility into work currently in progress. Controlling negative durations, conversion ranges, and cumulative total time helps keep metrics accurate as applications run long-term or handle heavy load.
