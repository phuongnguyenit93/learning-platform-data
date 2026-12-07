# MockClock for Controlling Time Without Real Waiting

Meters that measure duration and time-based state are often difficult to test when relying on the real clock. A test using `Thread.sleep()` can run slowly, fluctuate with machine load, and fail randomly when CI is overloaded. Micrometer provides `MockClock` so tests can actively advance time, making tests for timers, long task timers, and clock-dependent behavior fast and repeatable.

`MockClock` is a `Clock` implementation in `micrometer-core`. When this clock is passed to a registry, meters obtain time from it. Tests can call `clock.add(...)` to advance both wall-clock and monotonic-clock time by a deterministic amount without sleeping threads.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, this is an important technique for testing `Timer.Sample`, `Timer.record(...)`, `LongTaskTimer`, statistical windows, and timed instrumentation. This article focuses on passing the same mock clock into a registry and verifying results with concrete numbers.

## 1. Why Should You Avoid Thread.sleep() in Tests?

A common naive test approach looks like this:

```java
Timer.Sample sample = Timer.start(registry);
Thread.sleep(250);
sample.stop(registry.timer("job.duration"));
```

This test depends on the operating system scheduler. `sleep(250)` only requests that the thread not run for at least that duration; it does not guarantee waking up after exactly 250 ms. On a heavily loaded CI machine, actual elapsed time can be significantly longer.

In addition, each test may have to wait hundreds of milliseconds or several seconds. When there are many tests for timeouts, expiry, retries, and long-running tasks, suite execution time grows rapidly.

With `MockClock`, the test directly expresses what it wants to verify:

```java
Timer.Sample sample = Timer.start(registry);
clock.add(250, TimeUnit.MILLISECONDS);
sample.stop(registry.timer("job.duration"));
```

The clock advances by exactly 250 ms as requested by the test. No thread has to wait and the result is independent of machine load.

## 2. Micrometer's Clock Has Two Time Concepts

The `io.micrometer.core.instrument.Clock` interface provides two concepts:

| API | Unit | Purpose |
| --- | --- | --- |
| `wallTime()` | milliseconds | Calendar-clock point in time, usually used for timestamps |
| `monotonicTime()` | nanoseconds | Measuring elapsed duration |

To measure duration, Micrometer uses monotonic time because it is not adjusted according to system wall clock changes. For example, the machine clock may be NTP-synced or changed by an administrator; an operation's duration still needs to increase steadily and not turn negative just because calendar time changed.

`MockClock.add(amount, unit)` advances the mock clock by the specified amount. Typical usage:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MockClock;

MockClock clock = new MockClock();

long wallBefore = clock.wallTime();
long monotonicBefore = clock.monotonicTime();

clock.add(500, TimeUnit.MILLISECONDS);

assertThat(clock.wallTime() - wallBefore).isEqualTo(500L);
assertThat(clock.monotonicTime() - monotonicBefore)
        .isEqualTo(TimeUnit.MILLISECONDS.toNanos(500));
```

Do not call `System.currentTimeMillis()` or `System.nanoTime()` in the middle of a test that uses `MockClock`, because doing so mixes two different time sources.

## 3. Creating a Registry Using MockClock

Create a `MockClock` and pass it into the registry constructor. Example with `SimpleMeterRegistry`:

```java
import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

MockClock clock = new MockClock();
SimpleMeterRegistry registry = new SimpleMeterRegistry(
        SimpleConfig.DEFAULT,
        clock);
```

The key point is that meters and `Timer.Sample` must use the clock obtained from the same registry. When calling `Timer.start(registry)`, the sample uses the registry's clock. If the test creates a sample from a different clock and then records to a timer belonging to this registry, measured times will no longer be consistent.

In tests, close the registry after use:

```java
try (SimpleMeterRegistry registry = new SimpleMeterRegistry(
        SimpleConfig.DEFAULT, clock)) {
    // Register meters and perform assertions.
}
```

`SimpleMeterRegistry` is well suited for unit tests because meters are updated immediately in memory without needing a scrape endpoint or backend connection. If you are testing a specific registry adapter, pass the same `MockClock` into that registry adapter if its constructor/config permits.

## 4. Testing Timer.Sample Without Real Waiting

`Timer.Sample` records the starting monotonic time from the `MeterRegistry`'s clock. When `stop(timer)` is called, Micrometer reads the current time from the clock, computes the elapsed duration, and records one observation into the passed timer.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class TimerSampleTest {
    @Test
    void recordsElapsedTimeFromMockClock() {
        MockClock clock = new MockClock();

        try (SimpleMeterRegistry registry = new SimpleMeterRegistry(
                SimpleConfig.DEFAULT, clock)) {
            Timer timer = registry.timer("orders.process.duration");

            Timer.Sample sample = Timer.start(registry);
            clock.add(250, TimeUnit.MILLISECONDS);
            sample.stop(timer);

            assertThat(timer.count()).isEqualTo(1L);
            assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(250.0);
        }
    }
}
```

The test proves:

1. The timer has no recordings before the sample stops.
2. `clock.add(250, MILLISECONDS)` advances monotonic time by exactly 250 ms.
3. `sample.stop(timer)` records one observation into the timer.
4. `count` equals 1 and total duration equals 250 ms.

There is no need to place assertions on actual test execution time. The outcome is completely controlled by the mock clock.

## 5. Testing Timer.record(Runnable)

If you only need to measure a synchronous block of code, `Timer.record(Runnable)` can measure the duration directly. In a test, the work block can advance `MockClock`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

@Test
void recordRunnableMeasuresMockClockDuration() {
    MockClock clock = new MockClock();

    try (SimpleMeterRegistry registry = new SimpleMeterRegistry(
            SimpleConfig.DEFAULT, clock)) {
        Timer timer = registry.timer("cache.refresh.duration");

        timer.record(() -> clock.add(125, TimeUnit.MILLISECONDS));

        assertThat(timer.count()).isEqualTo(1L);
        assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(125.0);
    }
}
```

`Timer.record(...)` reads timestamps before and after running the lambda from the registry's clock. When the lambda advances the mock clock, the difference is recorded into the timer.

If the work throws an exception, the timer must still record the elapsed time. This can be verified with a dedicated test:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

@Test
void recordRunnableRecordsDurationWhenWorkFails() {
    MockClock clock = new MockClock();

    try (SimpleMeterRegistry registry = new SimpleMeterRegistry(
            SimpleConfig.DEFAULT, clock)) {
        Timer timer = registry.timer("payment.call.duration");

        assertThatThrownBy(() -> timer.record(() -> {
            clock.add(80, TimeUnit.MILLISECONDS);
            throw new IllegalStateException("gateway unavailable");
        })).isInstanceOf(IllegalStateException.class);

        assertThat(timer.count()).isEqualTo(1L);
        assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(80.0);
    }
}
```

The test verifies both that the duration is recorded on the error path and that the original exception still propagates outward. Do not catch exceptions in production just so the timer can record; the `record` API is responsible for recording duration during call completion.

## 6. Testing an Active LongTaskTimer

`LongTaskTimer` measures tasks that are still running. Unlike a regular Timer, it can provide the count of active tasks and their current total duration before the task finishes.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.LongTaskTimer;
import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

@Test
void tracksActiveTaskDuration() {
    MockClock clock = new MockClock();

    try (SimpleMeterRegistry registry = new SimpleMeterRegistry(
            SimpleConfig.DEFAULT, clock)) {
        LongTaskTimer timer = LongTaskTimer.builder("batch.import.active")
                .register(registry);

        LongTaskTimer.Sample sample = timer.start();
        clock.add(3, TimeUnit.SECONDS);

        assertThat(timer.activeTasks()).isEqualTo(1L);
        assertThat(timer.duration(TimeUnit.SECONDS)).isEqualTo(3.0);

        sample.stop();

        assertThat(timer.activeTasks()).isZero();
    }
}
```

While the sample has not stopped, `activeTasks()` is 1 and `duration(...)` reflects the elapsed time. After `sample.stop()`, the task is no longer active. MockClock enables testing the in-flight state accurately without keeping the test thread asleep for three seconds.

With multiple concurrent tasks, `LongTaskTimer.duration(unit)` represents the sum of durations of active tasks in the requested unit. Verify `activeTasks()` and duration at a point in time explicitly controlled by the test.

## 7. Testing an Observation Creating a Timer with MockClock

When using `DefaultMeterObservationHandler`, an observation is converted into a timer upon stopping. If the registry uses `MockClock`, the test can actively advance time between starting and stopping the observation:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;

@Test
void observationTimerUsesRegistryMockClock() {
    MockClock clock = new MockClock();

    try (SimpleMeterRegistry meters = new SimpleMeterRegistry(
            SimpleConfig.DEFAULT, clock)) {
        ObservationRegistry observations = ObservationRegistry.create();
        observations.observationConfig().observationHandler(
                DefaultMeterObservationHandler.builder(meters).build());

        Observation.createNotStarted("inventory.reserve", observations)
                .lowCardinalityKeyValue("warehouse", "primary")
                .observe(() -> clock.add(400, TimeUnit.MILLISECONDS));

        Timer timer = meters.get("inventory.reserve")
                .tag("warehouse", "primary")
                .tag("error", "none")
                .timer();

        assertThat(timer.count()).isEqualTo(1L);
        assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(400.0);
    }
}
```

The crucial requirement is that `MockClock` must be passed into the `MeterRegistry` used by the metrics handler. ObservationRegistry does not have its own clock for measuring Timers in this example; the handler uses the provided registry to record duration.

If the application uses a tracing handler at the same time, traces may use a separate clock or tracer. A metrics duration test does not automatically control timestamps for all span exporters. Configure the tracer's clock separately if you need to test tracing timestamps.

## 8. MockClock and Statistics Expiration Time

Some distribution statistics on Timer and DistributionSummary use a time window to compute `max` or retain data per configuration. When you need to test expiration behavior, you can configure `expiry` and advance MockClock past that window.

Example declaring a Timer with a short max statistic lifetime:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

@Test
void timeWindowMaxExpiresWhenMockClockAdvances() {
    MockClock clock = new MockClock();
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry(
            SimpleConfig.DEFAULT, clock)) {
        Timer timer = Timer.builder("http.server.request.duration")
                .distributionStatisticExpiry(Duration.ofSeconds(2))
                .distributionStatisticBufferLength(1)
                .register(registry);

        timer.record(900, TimeUnit.MILLISECONDS);
        assertThat(timer.max(TimeUnit.MILLISECONDS)).isEqualTo(900.0);

        clock.add(3, TimeUnit.SECONDS);
        assertThat(timer.max(TimeUnit.MILLISECONDS)).isZero();
    }
}
```

With a single-buffer configuration and a two-second expiry, once the clock advances beyond the window, the old max expires. If using a buffer length greater than one, data may persist across multiple windows; expiration time depends on `expiry × bufferLength` and how the registry implements the rolling window.

This is a test for time-window statistics like max, not a test that clears the entire Timer history. `count` and `totalTime` are cumulative timer metrics; they do not reset to zero just because the old window's max expired.

## 9. Distinguishing Directly Recorded Duration from Clock-Measured Duration

Timer APIs offer two different ways to record:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
@Test
void recordsKnownDurationWithoutAdvancingClock() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        Timer timer = registry.timer("external.operation.duration");
        timer.record(250, TimeUnit.MILLISECONDS);

        assertThat(timer.count()).isEqualTo(1L);
        assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(250.0);
    }
}
```

This call records a known duration; it does not need to wait for the clock to advance. This is a good choice when testing a logic branch that receives a duration from an external source.

```java
Timer.Sample sample = Timer.start(registry);
clock.add(250, TimeUnit.MILLISECONDS);
sample.stop(timer);
```

This approach tests the exact elapsed-time measurement mechanism based on the registry's clock. Use it when you need to verify start/stop instrumentation or execution-time measurement code.

Do not use `timer.record(250, MILLISECONDS)` to claim that `Timer.Sample` is using the right clock; the two code paths test two different behaviors.

## 10. Testing Step Registries Requires Controlling Both Clock and Publisher

Step registries such as Datadog or Influx aggregate metrics periodically and send batches. `MockClock` can control the time read by the registry, but advancing the clock does not automatically ensure the scheduler runs the publish task.

When testing a step registry, you need to control both factors:

1. The clock passed into the registry to determine step boundaries.
2. Publish/scheduler invocations controlled so the test knows precisely when a batch is exported.

A test can subclass the registry in test code to expose the publish method, or inject a scheduler/test executor if the adapter supports it. After advancing MockClock across a step boundary, invoke the publisher under test control and verify the sent batch. Do not use `Thread.sleep(step)` to wait for the scheduler because it makes tests slow and unstable.

MockClock only controls the time source used by the registry; it does not simulate the network, automatically run scheduled tasks, or replace a fake HTTP server. Separate clock/aggregation tests from HTTP communication tests when the goal is to verify each layer individually.

## 11. Common Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Advanced MockClock but Timer did not change | Registry is using `Clock.SYSTEM` or a different clock | Pass MockClock into the registry's constructor/config |
| Timer.Sample measures near 0 duration | Sample and registry use different clocks or test did not advance clock | Use `Timer.start(registry)` and advance the injected clock |
| Still using `Thread.sleep()` in tests | Measurements not yet switched to MockClock | Use `clock.add(amount, unit)` |
| Counter does not change when clock advances | Counter does not depend on time | Call `increment()`; clock does not auto-increment counters |
| LongTaskTimer is no longer active | Sample already stopped or test looked up the wrong timer | Keep sample active until assertion and check the right meter |
| Max has not expired after advancing clock | Expiry/buffer length creates a longer window than expected | Compute `expiry × bufferLength` and configure explicitly |
| Step registry does not publish after `clock.add()` | Scheduler has not run | Control publisher/test scheduler separately |
| Test timestamp differs from system time | Code uses `Instant.now()` instead of registry clock | Inject `Clock` into timestamp logic or separate from meter tests |
| Tests share MockClock across multiple tests | Time is carried over from previous test | Create a new MockClock for each test |

## 12. Workflow for Writing Deterministic Time Tests

When testing time-dependent meters, follow this sequence:

1. Identify whether the API measures elapsed time, wall-clock timestamp, or rolling window.
2. Create a new `MockClock` for the test.
3. Pass that clock into the registry before creating meters.
4. Start the sample or task after the registry has been created.
5. Use `clock.add(amount, unit)` to advance time according to the scenario.
6. Stop the sample/task or trigger publish according to the lifecycle.
7. Assert count, total time, active tasks, max, or expected output.
8. Close the registry and do not share mutable clocks across tests.
9. If testing a step registry, control the publisher/scheduler separately from the clock.

`MockClock` turns time into test-controlled data. By passing it into the registry, tests can verify Timer, LongTaskTimer, Observation, and windowed statistics without real waiting. Use mock clocks for unit tests of timing; keep separate integration tests for schedulers, networking, and backend export so each test verifies one clear responsibility.

## References

- [Micrometer 1.18: Testing](https://docs.micrometer.io/micrometer/reference/concepts/testing.html)
- [Micrometer 1.18: Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer 1.18: Long Task Timers](https://docs.micrometer.io/micrometer/reference/concepts/long-task-timers.html)
- [Micrometer Clock API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/Clock.html)
- [Micrometer MockClock API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/MockClock.html)
