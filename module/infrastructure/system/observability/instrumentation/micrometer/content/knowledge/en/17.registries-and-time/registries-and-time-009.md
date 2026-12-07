# Verifying the Same Measurement Across Registries with Different Publishing Semantics

Micrometer keeps the measurement API relatively consistent across backends, yet each `MeterRegistry` can publish time and cumulative data differently. Some registries export counts and total time as cumulative values; step-based registries can normalize deltas in each interval into per-second rates. In addition, the base time unit depends on the registry: one backend may use seconds while another uses milliseconds.

Therefore, when verifying the same measurement across multiple registries, do not compare raw numbers in the output directly. You need to identify publishing semantics, normalize units, and compare over the same time window. `FunctionTimer` illustrates this difference most clearly: it observes two cumulative functions from a data source, then lets the registry choose the representation suitable for its backend.

## 1. The same measurement can be published in multiple ways

Suppose a cache tracks read count and total read time. After running for a while, the data source has:

- Total reads: 1,000.
- Total read time: 250 seconds.

A cumulative registry can publish those two cumulative values directly. A step registry with a 10-second interval can publish the rate generated in the past interval. If during the last 10 seconds there were 100 reads and total read time increased by 25 seconds, the corresponding step-normalized values are:

| Quantity | Cumulative value | Delta in 10 seconds | Step-normalized value |
|---|---:|---:|---:|
| Read count | 1,000 | 100 | 10 reads/second |
| Total read time | 250 seconds | 25 seconds | 2.5 seconds/second |
| Average time per read | 250 ms | 25 seconds / 100 reads | 250 ms |

The cumulative and step-normalized numbers differ, yet they describe the exact same activity source. Taking the ratio of total time to read count yields an average time of 250 ms in both representations.

This is why you must distinguish **source value**, **published unit**, and **time window**. Looking only at 10 or 1,000 without knowing whether the registry exports a rate or a cumulative count makes it very easy to misinterpret throughput.

## 2. Registry determines the base time unit

Timer APIs provide overloads taking `TimeUnit` when recording or reading time; `Duration` can also be passed when recording. Timer automatically converts values into the base unit used by the registry when publishing.

Key APIs:

~~~java
timer.record(250, TimeUnit.MILLISECONDS);
timer.record(Duration.ofMillis(250));

double millis = timer.totalTime(TimeUnit.MILLISECONDS);
double seconds = timer.totalTime(TimeUnit.SECONDS);
TimeUnit publishedUnit = timer.baseTimeUnit();
~~~

For example, the same 250 ms duration can be represented as:

| Read unit | Equivalent value |
|---|---:|
| Nanoseconds | 250,000,000 |
| Microseconds | 250,000 |
| Milliseconds | 250 |
| Seconds | 0.25 |

The value recorded into the Timer remains the exact same duration. The registry simply picks the base unit appropriate for the receiving system.

Never assume all registries use seconds or milliseconds. Read `baseTimeUnit()` from the specific meter or call `totalTime(TimeUnit)` with a common unit when comparing. For `FunctionTimer`, the same rule applies to `totalTime(TimeUnit)` and `baseTimeUnit()`.

The source data unit must also be declared accurately. When creating a FunctionTimer, the `totalTimeFunctionUnit` parameter describes the unit returned by the total-time function. It is not the registry's output unit.

## 3. Timer records events; FunctionTimer observes accumulators

Both meter types serve similar goals yet gather data differently:

| Characteristic | Timer | FunctionTimer |
|---|---|---|
| Data source | Application records each execution | An object providing cumulative count and total-time functions |
| How updated | Calling `record()`, `recordCallable()`, or stopping `Timer.Sample` | Micrometer reads the source functions when needed |
| Required data | Duration of each individual execution | Already-accumulated count and total time |
| Monotonicity | Timer manages count and total time | Application must guarantee both source functions do not decrease |
| Best fit | Application code directly controls each operation | A library or component already provides cumulative count and total-time trackers |

If the application can time each operation, Timer is usually the natural choice:

~~~java
Timer timer = Timer.builder("cache.get")
        .description("Cache lookup duration")
        .register(registry);

timer.record(() -> cache.get(key));
~~~

If a cache or library already exposes total call count and total time since startup, FunctionTimer can observe those functions directly without re-recording every operation into a Timer.

Do not use DistributionSummary instead of Timer merely because both support distributions. Timer handles time unit conversions according to the registry automatically; DistributionSummary is for non-time numeric quantities.

## 4. FunctionTimer requires two monotonically increasing cumulative functions

FunctionTimer tracks:

1. Count function: total number of times the event occurred.
2. Total-time function: total duration of all events.

Both functions must stay flat or increase over time and must never decrease. Micrometer cannot verify the monotonicity of the data source by itself; by registering a FunctionTimer, the application guarantees that the supplied functions have these semantics.

The registry reads count and total time via two separate functions. Under concurrent updates, the two reads may not happen at the exact same instant, so a single snapshot can have a tiny discrepancy between count and total time. These are operational metrics for observing trends, not transaction records for exact reconciliation.

Example data source:

~~~java
import java.util.concurrent.atomic.AtomicLong;

final class CacheGetStats {
    private final AtomicLong count = new AtomicLong();
    private final AtomicLong totalNanos = new AtomicLong();

    void record(long elapsedNanos) {
        if (elapsedNanos < 0) {
            throw new IllegalArgumentException("elapsedNanos must be non-negative");
        }

        count.incrementAndGet();
        totalNanos.addAndGet(elapsedNanos);
    }

    long count() {
        return count.get();
    }

    double totalNanos() {
        return totalNanos.get();
    }
}
~~~

Registering FunctionTimer on that source:

~~~java
CacheGetStats stats = new CacheGetStats();

FunctionTimer cacheGetTimer = FunctionTimer
        .builder(
                "cache.get.latency",
                stats,
                CacheGetStats::count,
                CacheGetStats::totalNanos,
                TimeUnit.NANOSECONDS
        )
        .description("Cache get operations and cumulative latency")
        .tags("cache", "catalog")
        .register(registry);
~~~

The `TimeUnit.NANOSECONDS` argument indicates that `totalNanos()` returns total time in nanoseconds. The registry converts total time to its own base time unit.

The data source must have a long enough lifetime for the registry to read it. Do not pass a primitive or immutable wrapper such as `Long` directly as the observed object and expect the value to mutate. Also do not re-register the same name and tags with a new object to replace the old source; a registry manages one meter per identity.

## 5. Why must count and total time be monotonic?

Cumulative registries can directly export the source's count and total time. Step registries need to compare the new value against the previous step's value to compute the delta.

Suppose the source has:

| Point | Cumulative count | Cumulative total time |
|---|---:|---:|
| Step start | 900 | 225 seconds |
| Step end | 1,000 | 250 seconds |

The delta in the step is 100 calls and 25 seconds. If the source resets to 0 between two reads, a step registry may observe a drop and fail to deduce how many events actually occurred. Likewise, if total time is replaced by a smaller number, the delta no longer reflects newly incurred duration.

Do not use FunctionTimer if the data source resets counters daily, per batch, or on every reconnect without maintaining a monotonic accumulator. You can use Timer to record individual events, or maintain a monotonic accumulator at the application layer when long-term totals are needed.

## 6. Cumulative registries and step-normalized registries

Micrometer supports registries with different export behaviors. One key difference is cumulative versus step-normalized:

| Semantics | Cumulative registry | Step-based registry |
|---|---|---|
| Count value | Total since source started | Delta in the step, normalized to a rate |
| Total time | Cumulative total from source | Delta of total time in the step, normalized per second |
| After no events | Cumulative value stays unchanged | Rate for an empty step can return to 0 |
| Backend side | Typically uses rate/increase functions to compute speed or delta | Values are already normalized per export cycle |
| What to check | Source resets and query syntax | Step duration, rollover timing, and how the backend ingests rates |

`StepMeterRegistry` is the base class for periodic-export registries. It normalizes count and sum into per-second rates across the publishing interval. `StepFunctionTimer` is used to implement FunctionTimer for this group of registries.

Do not conclude that all push backends behave identically merely because they use HTTP push or scheduled sends. Inspect the actual registry implementation and configuration. Some registries allow selecting cumulative or delta temporality; how to switch depends on the implementation.

## 7. Example of the same FunctionTimer source on two registries

A single data source can be registered independently into multiple registries. Each registry owns its own meter while reading the same state object:

~~~java
CacheGetStats stats = cache.getStats();

FunctionTimer prometheusTimer = FunctionTimer
        .builder(
                "cache.get.latency",
                stats,
                CacheGetStats::count,
                CacheGetStats::totalNanos,
                TimeUnit.NANOSECONDS
        )
        .tags("cache", "catalog")
        .register(prometheusRegistry);

FunctionTimer pushTimer = FunctionTimer
        .builder(
                "cache.get.latency",
                stats,
                CacheGetStats::count,
                CacheGetStats::totalNanos,
                TimeUnit.NANOSECONDS
        )
        .tags("cache", "catalog")
        .register(pushRegistry);
~~~

In this example, both registries use the same name, tags, and data source. The Prometheus registry typically publishes cumulative values; a registry extending StepMeterRegistry publishes count and total time as per-second rates for the step. Both know the source returns total time in nanoseconds and convert it to their respective base units.

Do not pass the FunctionTimer instance from the first registry to the second registry. A meter belongs to the registry where it is registered. Register the same data source into each registry, or use CompositeMeterRegistry to manage multiple registries behind one facade.

## 8. Interpreting the same result across cumulative and step

Suppose the data source records:

- 1,000 reads since startup.
- 250 seconds total read time since startup.
- Over the past 10-second step, 100 additional reads occurred.
- Over the same step, total time increased by 25 seconds.

A cumulative registry may represent:

| Measurement | Value |
|---|---:|
| Count | 1,000 calls |
| Total time | 250 seconds |
| Mean | 250 ms/call |

A step registry may represent:

| Measurement | Value |
|---|---:|
| Count rate | 10 calls/second |
| Total time rate | 2.5 seconds/second |
| Mean | 250 ms/call |

To cross-check two registries, convert the values to the same meaning:

- Cumulative count requires taking the difference between two points if comparing against a single step's count.
- Step count rate must be multiplied by step duration to estimate calls within the step.
- Cumulative total time requires taking the difference if comparing against a step.
- Step total time rate must be multiplied by step duration to estimate total time within the step.
- Mean duration can be compared directly after converting to the same TimeUnit.

Do not compare a cumulative count of 1,000 against a count rate of 10 calls/second and conclude one registry lost data. They represent two different quantities.

## 9. Normalizing units before comparing

For Timer or FunctionTimer, use read APIs with a unit parameter:

~~~java
double totalMillis = functionTimer.totalTime(TimeUnit.MILLISECONDS);
double totalSeconds = functionTimer.totalTime(TimeUnit.SECONDS);
TimeUnit baseUnit = functionTimer.baseTimeUnit();
~~~

When comparing:

~~~java
assertThat(timerA.totalTime(TimeUnit.MILLISECONDS))
        .isCloseTo(timerB.totalTime(TimeUnit.MILLISECONDS),
                within(1.0));
~~~

This example compares two Timers measuring the same period with the same cumulative semantics. If one meter is step-normalized, align the data to the same window before comparing.

Do not read `Measurement.getValue()` and assume all registries return the same unit. For time-based meters, check `baseTimeUnit()`, `getId().getBaseUnit()`, and the exporter's conventions. Some backends also append a suffix to the time-series name, such as `_seconds`; a name suffix is no substitute for checking actual units.

## 10. Testing Timer with MockClock

`Timer.Sample` takes its start mark from the registry's clock. Using `MockClock` enables testing durations without waiting in real time:

~~~java
MockClock clock = new MockClock();

SimpleMeterRegistry simpleRegistry =
        new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);

PrometheusMeterRegistry prometheusRegistry =
        new PrometheusMeterRegistry(PrometheusConfig.DEFAULT, clock);

Timer simpleTimer = Timer.builder("job.duration").register(simpleRegistry);
Timer prometheusTimer = Timer.builder("job.duration").register(prometheusRegistry);

Timer.Sample simpleSample = Timer.start(simpleRegistry);
Timer.Sample prometheusSample = Timer.start(prometheusRegistry);

clock.add(250, TimeUnit.MILLISECONDS);

simpleSample.stop(simpleTimer);
prometheusSample.stop(prometheusTimer);

assertThat(simpleTimer.totalTime(TimeUnit.MILLISECONDS))
        .isCloseTo(250.0, within(1.0));
assertThat(prometheusTimer.totalTime(TimeUnit.MILLISECONDS))
        .isCloseTo(250.0, within(1.0));
~~~

Two Timers are created in two different registries sharing the same mock clock. Both samples measure the same 250 ms interval. When read, both are converted to milliseconds so the comparison uses the same unit.

This test verifies recording and time conversion at the Micrometer layer. It does not verify the final time series of every exporter; with Prometheus, you can additionally inspect the scrape output to confirm published names and units.

## 11. Testing FunctionTimer with a cumulative data source

FunctionTimer can be tested using SimpleMeterRegistry:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
CacheGetStats stats = new CacheGetStats();

FunctionTimer timer = FunctionTimer
        .builder(
                "cache.get.latency",
                stats,
                CacheGetStats::count,
                CacheGetStats::totalNanos,
                TimeUnit.NANOSECONDS
        )
        .register(registry);

stats.record(TimeUnit.MILLISECONDS.toNanos(100));
stats.record(TimeUnit.MILLISECONDS.toNanos(150));

assertThat(timer.count()).isEqualTo(2.0);
assertThat(timer.totalTime(TimeUnit.MILLISECONDS))
        .isCloseTo(250.0, within(1.0));
assertThat(timer.mean(TimeUnit.MILLISECONDS))
        .isCloseTo(125.0, within(1.0));
~~~

This test verifies that count and total-time sources are read correctly, and that the nanosecond source unit is converted to milliseconds. SimpleMeterRegistry is a minimal registry well-suited for unit tests that keeps values in memory; it does not simulate all step-export behaviors of a push backend.

## 12. Verifying a step registry with clock and publishing interval

For registries extending StepMeterRegistry, tests must account for step boundaries:

1. Create the registry with a MockClock and a fixed step duration, e.g., 10 seconds.
2. Register FunctionTimer on the same cumulative data source.
3. Record a batch of events and update the source's count/total time.
4. Advance MockClock past the step boundary so the registry rolls over.
5. Verify that count and total time are normalized into per-second rates for the completed step.
6. With no events in the next step, verify that the new step's rate can drop to 0.

Do not test a step registry by reading the meter immediately after recording and assuming the value has rolled over. Values may belong to the current or previous step depending on the clock and publish timing. Synchronize test checkpoints with the step boundary.

If you do not want to build a custom test registry, use the actual push implementation with a short step configured in an integration test. Control the clock, scheduler, and publisher so results are reproducible.

## 13. Inspecting Prometheus output

Prometheus typically receives cumulative time series. For Timers, the Prometheus registry exports durations in seconds along with corresponding count/sum series. Inspect the scrape endpoint rather than inferring from log formatting.

For example, a Timer logically named `job.duration` can be represented as series such as:

~~~text
job_duration_seconds_count
job_duration_seconds_sum
~~~

With FunctionTimer, count and total time are also exported in the registry's Prometheus format. When throughput is needed, use PromQL `rate()` or `increase()` on the cumulative series:

~~~promql
rate(cache_get_latency_seconds_count[5m])
~~~

Rate of cumulative total time:

~~~promql
rate(cache_get_latency_seconds_sum[5m])
~~~

Average duration per call over the window:

~~~promql
rate(cache_get_latency_seconds_sum[5m])
/
rate(cache_get_latency_seconds_count[5m])
~~~

Do not apply `rate()` a second time to a value the registry has already normalized into a per-second rate. For step-based registries, use queries suited to the exported data type and backend guidelines.

## 14. Clock and time in testing

Micrometer uses the registry's Clock to measure time and manage time-dependent structures. `Timer.Sample` starts from the registry's clock; step registries also use the clock to determine rollover times.

Some principles:

- Use the same MockClock across registries when comparing the same simulated time interval.
- Do not use `Thread.sleep()` in unit tests to create a measured interval; tests become slow and dependent on OS scheduling.
- Distinguish elapsed time from calendar points in time. When measuring duration, use Timer or Sample instead of subtracting two `System.currentTimeMillis()` values.
- When testing step registries, control both the clock and step boundaries.
- When testing push exporters, separate recording measurements from waiting for the publisher and inspecting payloads.

Clock makes tests repeatable, though it does not replace integration tests. Real backends also have their own scrape/push intervals, naming rules, units, and aggregation temporality.

## 15. CompositeMeterRegistry and reading time values

CompositeMeterRegistry allows a single meter to be distributed to multiple child registries. Each child registry can have its own base time unit and export behavior.

When comparing or reading values, query the meter on each child registry and request the same unit:

~~~java
Timer prometheusTimer = prometheusRegistry.get("job.duration").timer();
Timer otherTimer = otherRegistry.get("job.duration").timer();

double prometheusMillis = prometheusTimer.totalTime(TimeUnit.MILLISECONDS);
double otherMillis = otherTimer.totalTime(TimeUnit.MILLISECONDS);
~~~

Do not assume a raw `Measurement` value fetched from the composite always shares the same unit across child registries. With TimeGauge or FunctionTimer, use unit-aware read APIs and check each meter's base unit.

If you need to export the same measurement to multiple backends, CompositeMeterRegistry is convenient for shared instrumentation. Yet when verifying results, inspect the output of each child registry individually because they may differ in cumulative/step semantics, base units, and naming conventions.

## 16. Common errors

**Comparing raw numbers between a seconds registry and a milliseconds registry.** Convert to a common TimeUnit before comparing.

**Comparing cumulative count against count rate.** One is the total since startup, the other is a step's rate. Align both to the same time window.

**Using a FunctionTimer source that can reset.** Step registries need monotonically increasing values to compute deltas. Use Timer or a monotonic accumulator if the source resets.

**Declaring the wrong totalTimeFunction unit.** If the source returns nanoseconds but MILLISECONDS is declared, durations will be off by orders of magnitude.

**Applying rate twice.** Cumulative registries need rate/increase in backends like Prometheus; step registries may already export per-second rates.

**Reading step values before rollover and concluding data is lost.** Align tests with step boundaries and publishing intervals.

**Using Timer for a source that already has cumulative count and total-time accumulators without wanting to record every event.** FunctionTimer is suited for this kind of data source.

**Using FunctionTimer when the application controls each execution.** Timer is usually simpler and carries fewer assumptions.

**Registering the same FunctionTimer with a new object under the same name/tags.** The registry keeps the first registered meter. Keep one stable stats object and update that object.

## 17. Cross-registry verification checklist

Before concluding two registries publish the same measurement, verify:

- [ ] Both meters use the same data source or the exact same set of events.
- [ ] Names and tags represent the same meaning.
- [ ] Meter types are the same or semantically equivalent.
- [ ] The FunctionTimer source unit is declared accurately.
- [ ] Each meter's base time unit has been identified.
- [ ] Cumulative and step-normalized semantics are distinguished.
- [ ] Count and total time are aligned to the same window before comparing.
- [ ] Mean duration is converted to the same TimeUnit.
- [ ] Clock and step boundaries are controlled in tests.
- [ ] Scrape/push output has been verified at the exporter layer.
- [ ] Rate is not applied twice and no high-cardinality tags are used.

## 18. Conclusion

Micrometer keeps the instrumentation API uniform, while the registry determines the base time unit and how data is published. With Timer, record durations with an explicit TimeUnit and read them back in a common unit. With FunctionTimer, supply monotonically increasing cumulative count and total-time functions, and declare the source total-time unit accurately.

Cumulative registries can export cumulative totals; step-based registries can normalize interval deltas into per-second rates. When verifying the same measurement, normalize units and time windows, control clocks and step boundaries, and inspect exporter outputs. Following these steps prevents confusing counts with rates, seconds with milliseconds, and cumulative values with periodic metrics.

## References

- [Micrometer – Timers and Function-tracking Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer – Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html)
- [Micrometer – Custom Meter Registry](https://docs.micrometer.io/micrometer/reference/guides/custom-meter-registry.html)
- [Micrometer – StepMeterRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/step/package-summary.html)
