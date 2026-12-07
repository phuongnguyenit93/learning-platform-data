# Clock and Its Role in Recording vs. Publishing

Metrics can reflect current state, cumulative event counts, or the duration of an operation. For time-related measurements, Micrometer needs a consistent time source to know when an operation starts, when it finishes, and how much time has elapsed in a statistical interval. The Clock abstraction provides that time source to the registry and meters.

Clock is not a meter, nor does it determine when the backend scrapes or receives data. It provides two types of time with distinct purposes: wall time and monotonic time. Understanding both helps avoid duration measurement errors when the operating system clock is adjusted, and enables testing metrics without waiting in real time.

## 1. What is Clock in Micrometer?

Micrometer defines the Clock interface so measurement components obtain time through a unified abstraction. Clock has two important read operations:

- wallTime(): current calendar time, usually expressed in milliseconds since the Unix epoch.
- monotonicTime(): a monotonic time counter, usually expressed in nanoseconds; only the difference between two readings is meaningful for measuring elapsed intervals.

A registry exposes the Clock it uses via the clock() API. Meters that measure duration can rely on the registry's clock rather than creating a separate time source. The system's default clock is usually Clock.SYSTEM.

Clock decouples measurement logic from the concrete time source. In a real application, the registry typically uses the system clock. In tests, a mock clock can be passed in to advance time deterministically and verify results predictably.

## 2. Distinguishing wall time and monotonic time

The two time types serve two different purposes:

| Property | wallTime | monotonicTime |
| --- | --- | --- |
| Meaning | Calendar point in time, convertible to date and time. | Forward-moving counter for measuring elapsed intervals. |
| Reference point | Unix epoch. | Arbitrary system-provided origin; not a calendar timestamp. |
| Unit in Clock API | Milliseconds. | Nanoseconds. |
| Can jump backward or forward? | Yes, e.g. NTP sync, OS clock adjustments, or time configuration changes. | Designed not to be affected by calendar clock adjustments; only use differences between readings. |
| Used for | Timestamps, last refresh time, calendar time. | Duration, latency, timeouts, and task intervals. |

### Wall time example

Suppose a sync job completes at 2026-11-23 10:15:00 UTC. A timestamp based on wall time can be formatted into a date and time so operators know when the last successful sync occurred.

### Monotonic time example

A request starts at monotonic time A and finishes at monotonic time B. Duration is calculated as B - A. You do not need to know what calendar date A corresponds to; only the difference between the two readings matters.

Do not use monotonicTime as a timestamp for displaying date and time. Conversely, do not use wallTime to measure durations because the calendar clock can jump when the OS syncs or is adjusted.

## 3. Why does measuring duration require a monotonic clock?

The calendar clock can change while an operation is running. For example:

1. A request starts at wall time 10:00:00.
2. The operating system adjusts the clock backward by 30 seconds.
3. The request finishes at wall time 10:00:05.

Subtracting the start timestamp from the end timestamp can yield a negative result or less than the actual elapsed time. This corrupts Timers, timeouts, or latency metrics.

A monotonic clock is designed for computing time differences. Even if the wall clock is adjusted, the monotonic difference continues reflecting elapsed time according to the monotonic clock.

Nanoseconds is the unit of representation for monotonicTime, which does not mean every platform measures with one-nanosecond precision. Actual resolution and accuracy depend on the OS, JVM, and hardware. Treat it as a unit for expressing small time intervals, not a guarantee of physical precision.

## 4. Timer uses the registry's Clock

Timer measures execution count and operation durations. When using Timer.Sample, Micrometer captures the start time from the registry's Clock and uses the same time source when stopping the sample.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class InvoiceService {

    private final MeterRegistry registry;
    private final Timer invoiceTimer;

    public InvoiceService(MeterRegistry registry) {
        this.registry = registry;
        this.invoiceTimer = Timer.builder("invoice.generate")
                .description("Time spent generating an invoice")
                .register(registry);
    }

    public Invoice generate(InvoiceCommand command) {
        Timer.Sample sample = Timer.start(registry);
        try {
            return generateInvoice(command);
        } finally {
            sample.stop(invoiceTimer);
        }
    }

    private Invoice generateInvoice(InvoiceCommand command) {
        // Perform invoice generation.
        return new Invoice();
    }
}
~~~

Sample holds the start mark using the registry's clock. On stop, the duration is recorded into the Timer. Use try/finally so the operation is still recorded when an exception occurs; if you only record successes, define that explicitly as a separate metric with distinct semantics.

There is no need to call System.currentTimeMillis() manually to time requests. Using Timer.Sample is both clearer in intent and allows tests to control the registry's clock.

### Measuring directly with monotonicTime

When integrating a custom timing algorithm, you can read the clock from the registry:

~~~java
long startedAt = registry.clock().monotonicTime();
try {
    performOperation();
} finally {
    long elapsedNanos = registry.clock().monotonicTime() - startedAt;
    operationTimer.record(elapsedNanos, TimeUnit.NANOSECONDS);
}
~~~

This is the proper way to use a monotonic clock for durations. However, Timer.Sample is usually easier to read and carries less risk of forgetting to use the same time source. Compute the difference manually only when there is a specific reason, such as storing the start time in a separate context or combining it with custom measurement logic.

## 5. LongTaskTimer also measures intervals with Clock

LongTaskTimer tracks active, ongoing tasks. When start() is called, the sample records the start time; while the sample remains active, the meter can publish the number of active tasks and their elapsed duration. When stop() is called, the sample leaves the active set.

~~~java
LongTaskTimer.Sample sample = longTaskTimer.start();
try {
    runLongImport();
} finally {
    sample.stop();
}
~~~

Running duration must be computed using a monotonic clock so it is not affected by OS clock adjustments. LongTaskTimer uses the clock attached to the registry; therefore, in tests, a mock clock passed to the registry also controls sample timing.

For asynchronous tasks, stop the sample when the work actually finishes in the worker. Do not stop immediately after submitting the task, and do not leave the sample active after the work has completed.

## 6. Clock and step-based registries

Some registries use a step model. Instead of only retaining cumulative figures over the entire process lifetime, they export measurements across configurable time intervals called steps. For example, a step may be one minute long; measurements for each step are finalized or transitioned to the next step according to the registry's mechanism.

Clock provides the time basis for meters and step mechanisms that need to determine elapsed time or step boundaries. Details of whether wall time or monotonic time is used and how boundaries align depend on the registry implementation.

Distinguish three concepts:

- **Clock** supplies time for computing durations and determining internal meter/registry time.
- **Step** defines the statistical window the registry uses to aggregate or export measurements.
- **Scheduler** executes periodic work, such as invoking publish operations on a cadence.

Clock does not launch a publish job by itself. Periodic data sending also depends on the scheduler, step configuration, and registry lifecycle. Do not assume changing the Clock changes the data-sending schedule.

## 7. Clock in pull and push models

The role of Clock when exporting metrics also depends on how the backend receives data:

| Model | How data is collected | Role of Clock |
| --- | --- | --- |
| Pull, e.g. Prometheus | Backend actively scrapes the endpoint on its own schedule. | The registry's Clock supports measuring durations and time-based values; scrape timing is configured and controlled by Prometheus. |
| Push, e.g. periodic sending registries | Application or registry sends data on a configured cadence. | Clock can participate in determining measurement time and step boundaries; the scheduler/registry manages when publishing runs. |
| SimpleMeterRegistry in tests | Does not automatically send data to a backend. | Clock enables testing timed measurements without waiting in real time. |

With Prometheus, if the scrape interval is 15 seconds, Prometheus itself decides when to call the endpoint. Changing the application's Clock does not make Prometheus scrape faster or slower. With step-based push registries, changing the step or scheduler configuration directly relates to the export cadence; Clock is the time source the implementation uses during calculations.

## 8. Using a mock Clock for sleep-free testing

Testing time with Thread.sleep() is slow and prone to flakiness due to OS scheduling. Micrometer provides MockClock to advance time on demand.

Example with SimpleMeterRegistry:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class ClockTest {

    @Test
    void timerUsesTheRegistryClock() {
        MockClock clock = new MockClock();
        SimpleMeterRegistry registry =
                new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
        Timer timer = registry.timer("invoice.generate");

        Timer.Sample sample = Timer.start(registry);
        clock.add(250, TimeUnit.MILLISECONDS);
        sample.stop(timer);

        assertThat(timer.count()).isEqualTo(1);
        assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(250.0);
    }
}
~~~

MockClock lets the test advance the clock by exactly 250 milliseconds. The Timer records duration according to the clock passed into the registry, so the test does not have to wait 250 milliseconds in real life.

Registry constructors and MockClock APIs can vary across Micrometer versions. Use the API matching your project's dependencies; the principle remains creating the registry with a mock clock and controlling that clock in the test.

## 9. Testing wall time and monotonic time

Both concepts can be verified separately:

~~~java
MockClock clock = new MockClock();

long wallBefore = clock.wallTime();
long monotonicBefore = clock.monotonicTime();

clock.add(2, TimeUnit.SECONDS);

long wallElapsedMillis = clock.wallTime() - wallBefore;
long monotonicElapsedNanos = clock.monotonicTime() - monotonicBefore;

assertThat(wallElapsedMillis).isEqualTo(2_000);
assertThat(monotonicElapsedNanos).isEqualTo(2_000_000_000L);
~~~

This snippet illustrates that the two reads have different units and purposes. In application tests, prefer verifying the observable behavior of Timer or LongTaskTimer rather than coupling too tightly to Clock internals.

Useful test scenarios:

1. Advance MockClock by a fixed interval and verify Timer records the exact duration.
2. Start a LongTaskTimer.Sample, advance the clock, and verify active duration increases.
3. Stop the sample and verify active task count decreases.
4. Verify business code does not use wall time to calculate durations.
5. Verify historical timestamps use wall time and are interpreted in clear units.

## 10. Do not mix the registry Clock with a separate time source

A subtle bug occurs when Timer.Sample uses the registry's clock while custom timing code uses System.nanoTime() or System.currentTimeMillis(). In tests, MockClock only controls the registry's time; direct calls to the system clock still run on real time.

Inconsistent example:

~~~java
long started = System.currentTimeMillis();
Timer.Sample sample = Timer.start(registry);
~~~

Here the two start marks belong to two different time sources. If one piece of logic uses the first mark to calculate duration while Timer.Sample uses the second, results can become untestable and inconsistent.

Choose one time source per purpose:

- For meter durations, use Timer.Sample or registry.clock().monotonicTime().
- For calendar timestamps, use registry.clock().wallTime() or an explicitly injected business Clock.
- For job scheduling, use the scheduler and its timing configuration.

If business logic needs a separate Clock to govern calendar dates, such as calculating payment due dates or cutoff dates, inject java.time.Clock into the business class. Do not use that business time source as a replacement for a monotonic clock when measuring latency.

## 11. Resolution, accuracy, and timing overhead

Nanosecond units do not guarantee one-nanosecond clock resolution. On some platforms, consecutive reads may return the same value or advance only in steps larger than one nanosecond.

A few principles:

- Use monotonic time for durations and compare differences between two reads.
- Do not interpret an absolute monotonic value as time of day.
- Do not assume a nanosecond unit implies nanosecond accuracy.
- Avoid reading the clock unnecessarily on extremely hot code paths.
- Do not persist a monotonic timestamp across JVM restarts or send it to another machine for comparison.

For extremely short operations, the overhead of calling the clock can constitute a significant portion of the measurement. Measure overhead in a realistic environment and choose an instrumentation level suited to your goals.

## 12. Common errors

| Error | Consequence | How to handle |
| --- | --- | --- |
| Using currentTimeMillis to compute latency | Calendar clock can jump, yielding wrong or negative durations. | Use Timer.Sample or monotonicTime. |
| Using monotonicTime to display date/time | Value has no epoch origin and cannot be converted to a calendar timestamp. | Use wallTime for calendar timestamps. |
| Assuming Clock controls when Prometheus scrapes | Misunderstands responsibility between application and pull backend. | Scrape interval is configured by Prometheus. |
| Assuming changing Clock changes the push schedule | Confuses time source with scheduler. | Configure the registry's scheduler and step. |
| Mixing MockClock with System.nanoTime | Tests can no longer control the entire measurement. | Use registry.clock() or Timer.Sample consistently. |
| Treating nanoseconds as an accuracy guarantee | Overestimates platform measurement capability. | Distinguish display unit from actual resolution. |
| Using an epoch timestamp as a duration | Mixes an absolute point in time with an elapsed interval. | Compute differences from the monotonic clock. |
| Using Thread.sleep in timed unit tests | Slow and flaky tests. | Use MockClock to advance time deterministically. |

## 13. Checklist when working with Clock

- [ ] Identified whether a calendar point in time or an elapsed interval is needed.
- [ ] Durations are computed with a monotonic clock.
- [ ] Calendar timestamps are obtained with wall time.
- [ ] Timer.Sample or registry.clock() is used consistently.
- [ ] System.currentTimeMillis is not mixed with monotonic durations.
- [ ] Distinguished Clock, step window, and scheduler.
- [ ] Understood that a pull backend's scrape interval is controlled by the backend.
- [ ] MockClock is used for time testing instead of Thread.sleep where appropriate.
- [ ] Units and resolution limits are clearly noted when interpreting results.
- [ ] Monotonic timestamps are never persisted or compared across processes or hosts.

Clock provides a consistent time foundation for Micrometer measurements. Wall time answers when an event happened; monotonic time answers how long an operation took. A registry may use Clock in recording and managing statistical windows, while the scheduler and backend decide the cadence of publishing or collecting data. Keeping these three responsibilities distinct leads to more accurate metrics and more reliable tests.

## References

- [Micrometer Clock API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/Clock.html)
- [Micrometer Timer API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/Timer.html)
- [Micrometer MeterRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/MeterRegistry.html)
