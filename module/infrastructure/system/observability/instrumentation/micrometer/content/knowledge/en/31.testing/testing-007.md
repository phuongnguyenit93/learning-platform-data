# Testing Step Registry Rollovers and Distribution Statistics Windows

Measurements in Micrometer do not always retain values over the same time span. Step-based registries such as `StepMeterRegistry` return values from the most recently completed step, whereas `max` and percentiles on `Timer` or `DistributionSummary` typically use their own time-bounded statistics window. If a test merely records a few samples and reads immediately, the result may match the implementation yet surprise the test author.

A reliable testing approach is to control the `Clock` instead of waiting in real time. `MockClock` lets you advance the clock before or after a step boundary, inspect each window's measurements, and verify that stale data expires. This article focuses on two areas of testing: `StepMeterRegistry` rollover and distribution statistics expiration.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module. This module guides you in instrumenting Java applications with Micrometer using counters, gauges, timers, distribution summaries, and controlled tags; integrating with Spring Boot; exporting metrics to monitoring systems; controlling cardinality; testing instrumentation; and interpreting operational measurements.

## Learning Objectives

After this lesson, you will be able to:

- Explain step windows and the data published after a step completes.
- Distinguish step registry values from process-lifetime cumulative metrics.
- Use `MockClock` to test rollovers without `Thread.sleep()`.
- Create a small `StepMeterRegistry` for tests and control the step interval.
- Verify count, total time, and transitioning into the next step.
- Distinguish step windows from the time window used for max and percentiles.
- Configure expiry and buffer length for deterministic distribution statistics tests.
- Distinguish client-side percentiles from percentile histograms.
- Avoid tests that depend on schedulers, network exporters, or real wall-clock execution time.

## 1. Two Types of Time Windows

Micrometer can store or publish statistics in different ways depending on the registry and meter type.

**Step window** is the configured reporting interval for a push registry. When crossing into a new step, `StepCounter`, `StepTimer`, and `StepDistributionSummary` transition the just-completed step's data into publishable state. Getters on step meters return data from the most recently completed step, not the cumulative total since process startup.

**Distribution time window** is the window during which statistics such as max or percentiles (when enabled) retain samples. This window is controlled by `expiry` and `bufferLength` in `DistributionStatisticConfig`. It can be longer or shorter than a single step.

| Property | Step window | Distribution time window |
| --- | --- | --- |
| Purpose | Finalize measurements for a reporting period | Retain samples for recent max and percentiles |
| Main configuration | `StepRegistryConfig.step()` | `DistributionStatisticConfig.expiry` and `bufferLength` |
| Common components | `StepCounter`, `StepTimer`, `StepDistributionSummary` | `TimeWindowMax`, `TimeWindowPercentileHistogram` |
| On window transition | Prior step data moves to completed state | Old buckets rotate or expire |
| Example values | Count and total time over the last 10 seconds | Max within a recent statistics window |

A `StepTimer` can use both mechanisms. Count and total time are split by step, whereas max and percentiles are calculated over a time window. Therefore, do not assume all fields in a `HistogramSnapshot` share the same time boundaries.

## 2. StepMeterRegistry Rollover

`StepMeterRegistry` is the base class for push registries whose data is normalized per step. Several registry implementations use this model to aggregate data before sending it to a backend.

With a 10-second step, reporting intervals can be visualized as follows:

```mermaid
flowchart LR
    A["00–10s<br/>Record A"] --> B["10s<br/>Rollover"]
    B --> C["10–20s<br/>Record B"]
    C --> D["20s<br/>Rollover"]
    D --> E["20–30s<br/>No samples"]
    E --> F["30s<br/>Rollover"]
    B --> G["Publish step 00–10s"]
    D --> H["Publish step 10–20s"]
    F --> I["Publish step 20–30s"]
```

For example:

- In the first step, the Timer records twice.
- When the clock crosses the 10-second boundary, the first step completes.
- `count` and `totalTime` now reflect the just-finished step.
- Subsequent recordings belong to the next step.
- When the next step completes, read values switch to that step's data.
- A step with no samples returns 0 for count and total time.

This differs from `SimpleMeterRegistry` or `PrometheusMeterRegistry`, which accumulate count and total time over the meter's lifetime. When writing tests, you must know which category the registry belongs to before deciding expected values.

### Do Not Use Thread.sleep() to Wait for a Step

Tests like this are unstable:

```java
timer.record(Duration.ofMillis(100));
Thread.sleep(10_000);
assertThat(timer.count()).isEqualTo(1);
```

The test has to wait in real time, slowing down the suite and risking errors due to the scheduler, machine load, or CI latency. If the test drifts across a step boundary, results also become hard to reproduce.

`MockClock` lets you advance time intentionally:

```java
MockClock clock = new MockClock();

clock.add(Duration.ofSeconds(10));
```

`MockClock` controls both wall time and monotonic time. Step registries use wall time to determine step boundaries; Timers use monotonic time to measure duration. There is no need to wait for the system clock.

## 3. Creating a StepMeterRegistry for Tests

`StepMeterRegistry` is an abstract class because each concrete registry must define how to publish data and its base time unit. You can create a small registry strictly for testing:

```java
package io.micrometer.core.instrument.step;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Clock;

final class TestStepMeterRegistry extends StepMeterRegistry {

    private static final StepRegistryConfig CONFIG =
            new StepRegistryConfig() {
                @Override
                public String prefix() {
                    return "test";
                }

                @Override
                public String get(String key) {
                    return null;
                }

                @Override
                public Duration step() {
                    return Duration.ofSeconds(10);
                }

                @Override
                public boolean enabled() {
                    return false;
                }
            };

    TestStepMeterRegistry(Clock clock) {
        super(CONFIG, clock);
    }

    @Override
    protected void publish() {
        // Test does not send data over the network.
    }

    @Override
    protected TimeUnit getBaseTimeUnit() {
        return TimeUnit.SECONDS;
    }
}
```

Several points about this test registry:

- The step is fixed at 10 seconds to keep tests easy to read.
- The clock is passed from the test, rather than using `Clock.SYSTEM`.
- `enabled=false` prevents the registry from starting an automatic push scheduler.
- `publish()` is empty because the test only verifies meter semantics, not a network exporter.
- Base time unit is seconds; when reading `totalTime`, you can request milliseconds.

Place the test class in the test source tree under package `io.micrometer.core.instrument.step` so it can access package-private members if the test wants to invoke polling hooks. Do not put this test registry into production code.

If you only need to test `StepTimer` behavior, there is no need to call `start()` on the registry. Reading `count` or `totalTime` after `MockClock` advances past a step boundary triggers retrieval of the completed step's value. In tests that need to verify polling or publish schedules separately, test the scheduler via a controllable layer; do not mix scheduler testing with Timer data testing.

## 4. Testing Timer Rollover to the Next Step

JUnit 5 and AssertJ example:

```java
package io.micrometer.core.instrument.step;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import org.junit.jupiter.api.Test;

class StepTimerRolloverTest {

    @Test
    void exposesValuesFromTheLastCompletedStep() {
        MockClock clock = new MockClock();

        try (TestStepMeterRegistry registry =
                     new TestStepMeterRegistry(clock)) {

            Timer timer = registry.timer("job.execution");

            timer.record(Duration.ofMillis(120));
            timer.record(Duration.ofMillis(180));

            // First step has not completed yet.
            assertThat(timer.count()).isZero();
            assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isZero();

            // Advance the clock to the 10-second step boundary.
            clock.add(Duration.ofSeconds(10));

            assertThat(timer.count()).isEqualTo(2L);
            assertThat(timer.totalTime(TimeUnit.MILLISECONDS))
                    .isEqualTo(300.0);

            // New sample belongs to the second step.
            timer.record(Duration.ofMillis(250));

            // Published value remains the first step until the second step finishes.
            assertThat(timer.count()).isEqualTo(2L);
            assertThat(timer.totalTime(TimeUnit.MILLISECONDS))
                    .isEqualTo(300.0);

            clock.add(Duration.ofSeconds(10));

            assertThat(timer.count()).isEqualTo(1L);
            assertThat(timer.totalTime(TimeUnit.MILLISECONDS))
                    .isEqualTo(250.0);

            // Third step has no samples.
            clock.add(Duration.ofSeconds(10));

            assertThat(timer.count()).isZero();
            assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isZero();
        }
    }
}
```

This test verifies three consecutive steps:

| Step | Recorded samples | Value after rollover |
| --- | --- | --- |
| 0–10 seconds | 120 ms, 180 ms | count=2, total=300 ms |
| 10–20 seconds | 250 ms | count=1, total=250 ms |
| 20–30 seconds | No samples | count=0, total=0 ms |

Assertions before rollover confirm new data is not yet treated as completed-step data. Assertions after rollover confirm the meter moves to the new step rather than accumulating the entire history.

If you want to test a Counter, you can use the same registry:

```java
Counter requests = registry.counter("job.requests");

requests.increment(3);

clock.add(Duration.ofSeconds(10));

assertThat(requests.count()).isEqualTo(3.0);
```

A step registry Counter represents events belonging to the most recently completed step. With a cumulative registry, the same recording continues to accumulate across reads.

## 5. Testing Empty Steps and Multi-Step Jumps

An important test case is having no data in the next step. The value of the newly completed step must return to 0:

```java
timer.record(Duration.ofMillis(90));

clock.add(Duration.ofSeconds(10));
assertThat(timer.count()).isEqualTo(1L);

clock.add(Duration.ofSeconds(10));
assertThat(timer.count()).isZero();
```

Also test when the clock jumps across multiple steps:

```java
timer.record(Duration.ofMillis(90));

clock.add(Duration.ofSeconds(30));

assertThat(timer.count()).isZero();
```

When skipping multiple steps, old data is no longer the value of the most recently completed step. Tests should reflect the implementation's rollover policy instead of assuming old data is kept indefinitely.

Do not use one large advance to replace all boundary tests. Include at least one test advancing step-by-step and one test jumping across multiple steps if the application can pause for long periods or be suspended.

## 6. Distribution Statistics Have Their Own Window

Timer and DistributionSummary can publish max, percentiles, or histograms. These statistics do not necessarily share the same lifetime as count and total time.

In standard implementations, max is managed by `TimeWindowMax`. Percentile histograms, when enabled, are managed by `TimeWindowPercentileHistogram`. These structures use `expiry` and `bufferLength` settings.

Approximate data retention duration:

`window retention = expiry × bufferLength`

For example:

| expiry | bufferLength | Approximate max retention |
| --- | ---: | ---: |
| 10 seconds | 1 | 10 seconds |
| 10 seconds | 2 | 20 seconds |
| 10 seconds | 3 | 30 seconds |
| 1 minute | 3 | 3 minutes |

In `StepMeterRegistry`, the default histogram expiry is typically set to the step size; the default `bufferLength` is 3. Consequently, `max` can still appear after `count` and `totalTime` have rolled over to the next step.

This is why tests should not assert that `max` always resets immediately at a step boundary. Test each statistic type separately with explicit configuration.

## 7. Testing Timer.max Expiration

You can use `SimpleMeterRegistry` with `MockClock` to isolate distribution statistics from a step registry:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class TimerDistributionWindowTest {

    @Test
    void expiresMaxWithoutResettingCumulativeCountAndTotal() {
        MockClock clock = new MockClock();

        try (SimpleMeterRegistry registry =
                     new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock)) {

            Timer timer = Timer.builder("http.request.duration")
                    .distributionStatisticExpiry(Duration.ofSeconds(10))
                    .distributionStatisticBufferLength(1)
                    .publishPercentiles(0.5, 0.95)
                    .register(registry);

            timer.record(Duration.ofMillis(100));
            timer.record(Duration.ofMillis(300));

            assertThat(timer.count()).isEqualTo(2L);
            assertThat(timer.totalTime(TimeUnit.MILLISECONDS))
                    .isEqualTo(400.0);
            assertThat(timer.max(TimeUnit.MILLISECONDS))
                    .isEqualTo(300.0);

            clock.add(Duration.ofSeconds(11));

            // Max has expired per the time window.
            assertThat(timer.max(TimeUnit.MILLISECONDS)).isZero();

            // SimpleMeterRegistry still retains cumulative count and total.
            assertThat(timer.count()).isEqualTo(2L);
            assertThat(timer.totalTime(TimeUnit.MILLISECONDS))
                    .isEqualTo(400.0);
        }
    }
}
```

The test uses `bufferLength=1` so the window is easy to observe. After the clock advances past expiry, reading `max` triggers rotation and discards the old value.

If using the default `bufferLength` of 3, `max` can survive longer than one expiry. When writing tests, explicitly set `expiry` and `bufferLength` rather than relying on defaults not stated in the test.

`count` and `totalTime` in `SimpleMeterRegistry` are cumulative. Thus, `max` can drop to 0 while `count` and `totalTime` stay unchanged. This is expected behavior, not data loss.

## 8. Testing DistributionSummary Using the Same Principle

`DistributionSummary` records the distribution of non-duration values, such as payload size, batch item count, or bytes processed.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class DistributionSummaryWindowTest {

    @Test
    void expiresWindowMaxButKeepsCumulativeAmount() {
        MockClock clock = new MockClock();

        try (SimpleMeterRegistry registry =
                     new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock)) {

            DistributionSummary summary =
                    DistributionSummary.builder("batch.payload.size")
                            .distributionStatisticExpiry(Duration.ofSeconds(10))
                            .distributionStatisticBufferLength(1)
                            .register(registry);

            summary.record(128);
            summary.record(512);

            assertThat(summary.count()).isEqualTo(2L);
            assertThat(summary.totalAmount()).isEqualTo(640.0);
            assertThat(summary.max()).isEqualTo(512.0);

            clock.add(Duration.ofSeconds(11));

            assertThat(summary.max()).isZero();
            assertThat(summary.count()).isEqualTo(2L);
            assertThat(summary.totalAmount()).isEqualTo(640.0);
        }
    }
}
```

Timer and DistributionSummary follow the same time-window statistics principles, though unit semantics differ. Timer normalizes time units according to the registry; DistributionSummary preserves the recorded quantity and can apply a scale if business logic requires.

## 9. Distinguishing Percentiles from Percentile Histograms

Micrometer supports two common ways to export percentiles:

| Approach | Configuration | Where percentiles are computed | Aggregable across tags? |
| --- | --- | --- | --- |
| Client-side percentile | `publishPercentiles(0.5, 0.95)` | Inside the application | No |
| Percentile histogram | `publishPercentileHistogram()` | Backend computes from buckets | Yes, if supported by backend |

Client-side percentiles produce approximate values per `Meter.Id`. If there are `region` or `endpoint` tags, per-meter percentiles cannot be summed or averaged to produce a valid service-wide percentile.

Percentile histograms send buckets so the backend can compute percentiles. With Prometheus, you can use `histogram_quantile()` over buckets summed along the desired dimensions.

Configuration example:

```java
Timer timer = Timer.builder("http.request.duration")
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1)
        )
        .minimumExpectedValue(Duration.ofMillis(1))
        .maximumExpectedValue(Duration.ofSeconds(10))
        .register(registry);
```

SLO boundaries add buckets at business thresholds you want to monitor. Choosing an appropriate value range limits the number of buckets and histogram memory usage.

Do not enable both client-side percentiles and percentile histograms out of habit. For backends supporting aggregable histograms, histograms are usually more flexible. Some backends or clients have specific constraints on exporting both data types under the same metric name.

## 10. Step Rollover and Histograms Can Reflect Different Timings

A `StepTimer` can show:

- `count` has moved to the new step.
- `totalTime` has moved to the new step.
- `max` still retains the peak value from the active statistics window.
- Percentiles still reflect samples inside the histogram's ring buffer.

Example with `step=10s`, `expiry=10s`, and `bufferLength=3`:

| Time | Step count/total | Max/percentile |
| --- | --- | --- |
| 0–10 seconds | Recording step 1 | Has new samples |
| 10 seconds | Step 1 completes, step 2 starts | Step 1 samples remain inside time window |
| 20 seconds | Step 2 completes | Old samples may still remain in ring buffer |
| 30 seconds | Step 3 completes | Old buckets begin expiring upon rotation |
| After full retention time | Steps continue rolling over normally | Old sample max/percentiles are gone |

Exact timing depends on how the clock is sampled and when polls occur. Do not write tests assuming `max` will drop to 0 right at a single step boundary when `bufferLength` is greater than 1.

If you need to verify expiry, write a dedicated test with explicit `expiry` and `bufferLength`. If you need to verify step rollover, focus on step `count` and `totalTime`.

## 11. Distinguishing StepMeterRegistry from Prometheus Cumulative Registry

Not all registries use step semantics.

`StepMeterRegistry` fits push exporters that need periodic aggregation. `PrometheusMeterRegistry` operates on a pull model, and standard counters/histograms are exported cumulatively.

| Characteristic | Step registry | Prometheus registry |
| --- | --- | --- |
| Model | Periodic push | Prometheus scrape |
| Counter/Timer count | Most recently completed step | Cumulative over meter lifetime |
| Rollover | Yes | Does not reset cumulative count/sum/histograms |
| Max | Time-window statistic | Timer's time-window max |
| Histogram buckets | Depends on registry and export semantics | Cumulative buckets |
| Testing | MockClock and step boundaries | Inspect exposition and cumulative progression |

A rollover test on `StepMeterRegistry` does not prove a Prometheus counter resets. When testing an application using Prometheus, inspect the exposition after multiple recordings and verify `count`/`sum` increase cumulatively.

With Prometheus histograms, buckets are cumulative counters. `rate()` can compute the rate of increase over a query range; there is no need to wait for the registry to reset buckets.

## 12. Inspecting Snapshots and Distribution Fields

Timer and DistributionSummary provide `takeSnapshot()` to retrieve distribution data at test time:

```java
HistogramSnapshot snapshot = timer.takeSnapshot();

long count = snapshot.count();
double total = snapshot.total();
double max = snapshot.max();

ValueAtPercentile[] percentiles = snapshot.percentileValues();
CountAtBucket[] buckets = snapshot.histogramCounts();
```

Fields to inspect:

| Field | Meaning |
| --- | --- |
| `count` | Sample count in snapshot per implementation semantics |
| `total` | Total duration or total amount |
| `max` | Peak value per time window |
| `percentileValues` | Configured percentile values |
| `histogramCounts` | Sample counts per bucket |

Do not assume every registry supports all fields. If percentiles or histograms are not enabled, the snapshot may omit corresponding data. Some backends convert or export data in custom formats.

Tests should check the exact capabilities configured. For example, if only SLO buckets are configured, check bucket boundaries and counts instead of expecting client-side percentile values to appear.

## 13. Boundary and Race Condition Tests

Rollover often happens concurrently with meter recording in real applications. Single-threaded tests with `MockClock` verify basic semantics, but do not prove all concurrent scenarios.

Divide tests into layers:

1. **Deterministic unit test:** one thread records samples and advances `MockClock` across step boundaries.
2. **Boundary test:** record immediately before, exactly at, and immediately after a boundary.
3. **Idle test:** record no samples across one or more steps.
4. **Long-gap test:** clock jumps across multiple steps.
5. **Concurrency test:** multiple threads record to the same meter during step rollover.
6. **Exporter integration test:** confirm actual payloads are constructed and sent at the right cadence.

For boundary tests, use specific intervals:

```java
timer.record(Duration.ofMillis(100));

clock.add(Duration.ofMillis(9_999));
assertThat(timer.count()).isZero();

clock.add(Duration.ofMillis(1));
assertThat(timer.count()).isEqualTo(1L);
```

This verification clarifies behavior right at the 10-second boundary. However, if an implementation polls on a schedule with its own delay, verify the registry's contract and test the supported rollover mechanism.

Do not have multiple threads mutate `MockClock` simultaneously in simple tests. If concurrency testing is needed, hold the clock fixed while workers record, then advance the clock after workers synchronize completion. This separates rollover bugs from test coordination bugs.

## 14. Testing the Exporter Without Confusing It with Rollover

`StepTimer` unit tests verify how meters return measurements. They do not verify that an exporter sends the right payload.

With a custom registry, you can capture data inside `publish()`:

```java
@Override
protected void publish() {
    Timer timer = find("job.execution").timer();

    if (timer != null) {
        publishedCount = timer.count();
        publishedTotal = timer.totalTime(TimeUnit.SECONDS);
    }
}
```

This illustrates a test registry with an in-memory sink. The `publishedCount` and `publishedTotal` fields need to be declared on the test registry. After advancing the clock and invoking the test publish hook, you can assert the captured payload snapshot.

For registry implementations with concrete exporters, prefer a mock HTTP server or fake sender supported by the implementation. Check:

- Endpoint and HTTP method.
- Payload contains the right metric names and tags.
- Count/sum values correspond to the completed step.
- A single step is not published repeatedly outside policy.
- Send failures do not drop data unexpectedly.
- `close()` and shutdown do not drop final data needing flushing.

Do not use a `StepTimer` unit test to conclude the HTTP exporter succeeded. The two layers require separate tests.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `Thread.sleep()` to wait for rollover | Slow and flaky tests | Use `MockClock` |
| Thinking `StepTimer.count()` is lifetime total | Wrong assertions after multiple steps | Compare against most recently completed step |
| Thinking Prometheus also resets per step | Misunderstands cumulative counters/histograms | Test per Prometheus registry semantics |
| Assuming `max` resets right when step ends | Test fails when `bufferLength` > 1 | Check `expiry × bufferLength` |
| Relying on default expiry in tests | Results depend on registry defaults | Set `expiry` and `bufferLength` explicitly |
| Checking only `count` | Misses `total`, `max`, and percentiles | Test each statistic individually |
| Enabling `publishPercentiles` then summing across tags | Aggregated result is invalid | Use percentile histograms if backend supports them |
| Failing to test empty steps | Stale values may be mistaken for new data | Add idle-step tests |
| Advancing clock across many steps expecting old data to remain | Wrong expected value | Check policy when multiple steps are missed |
| Testing rollover without testing exporter | Misses payload/network bugs | Write separate integration tests |
| Using `Clock.SYSTEM` in tests | Depends on real time | Inject `MockClock` |
| Running concurrent writers and advancing clock at the same time | Hard to diagnose failure cause | Synchronize writers before advancing clock |

## 16. Testing Checklist

Before finalizing tests for a step registry or distribution statistics, confirm:

1. Is the registry step-based or cumulative?
2. Is the step duration configured explicitly?
3. Does the test inject `MockClock` instead of `Clock.SYSTEM`?
4. Are `count` and `totalTime` checked before and after rollover?
5. Are there tests for empty steps and multi-step jumps?
6. Are `expiry` and `bufferLength` set explicitly when testing `max`/percentiles?
7. Does the test distinguish `count`/`sum` from `max`/percentiles?
8. Do histogram buckets match what the backend supports?
9. Is there a separate test for Prometheus cumulative semantics?
10. Does the exporter have separate payload and send-failure tests?
11. Does the test avoid `Thread.sleep()` and real-time-dependent schedulers?
12. Do concurrency tests synchronize writes and clock advances?

## Conclusion

Step registries and distribution statistics use different time windows. `StepTimer` publishes the `count` and `totalTime` of the most recently completed step; `max` and percentiles are usually kept in a time window governed by `expiry` and `bufferLength`. A meter can therefore show the count of the new step while `max` still reflects a value from an earlier window.

Use `MockClock` for deterministic rollover testing, set `expiry` and `bufferLength` explicitly when testing distribution statistics, and separate meter-semantics tests from exporter tests. Never use `Thread.sleep()` to wait for steps, and do not apply `StepMeterRegistry` reset expectations to a Prometheus cumulative registry. Layer-by-layer testing helps catch timing mismatches, stale data, and metric interpretation errors before putting dashboards into operation.

## References

- [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — Timer, StepTimer, TimeWindowMax, and percentile windows.
- [Micrometer Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html) — client-side percentiles, percentile histograms, and SLO buckets.
- [StepMeterRegistry Javadoc](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/step/StepMeterRegistry.html) — step-based push registry.
- [StepTimer Javadoc](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/step/StepTimer.html) — count, total time, max, and rollover.
- [MockClock Javadoc](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/MockClock.html) — controlling wall time and monotonic time in tests.
- [Micrometer Prometheus](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html) — cumulative histograms and Timer series in Prometheus.
