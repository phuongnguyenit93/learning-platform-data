# Declaring the Input Time Unit and Registry Conversion

Micrometer's function-tracking timer is suitable when an object or library already maintains operation count and cumulative total time itself. Instead of calling `record()` for each event, the application provides two functions for Micrometer to read: a count-fetching function and a total-time-fetching function. With FunctionTimer, you must also declare the time unit returned by the total time function.

This input unit is critical. A library may return total time in nanoseconds, microseconds, or milliseconds, while the target registry has its own unit convention. Micrometer uses the declared `TimeUnit` to convert the total time into the registry's base time unit when exporting. That allows the same instrumentation to work across multiple registries without writing unit conversion logic manually for each backend.

## Objectives

After this lesson, you will be able to:

- Explain how FunctionTimer reads two cumulative functions from an object.
- Declare the correct `TimeUnit` for the input total time value.
- Understand how a registry converts data to its base time unit.
- Read `count`, `totalTime`, `mean`, and `baseTimeUnit`.
- Ensure count and total time are non-decreasing cumulative values.
- Distinguish FunctionTimer from Timer and FunctionCounter.

## How does FunctionTimer work?

FunctionTimer tracks two monotonic functions:

- **Count function:** returns the total number of times an event has occurred.
- **Total time function:** returns the total time spent on those events.

Micrometer does not receive individual events. When the registry collects or exports metrics, the implementation reads these functions from the source object and publishes the cumulative values. The backend can use the increases in count and total time over an interval to compute throughput and average latency.

~~~mermaid
flowchart TD
    A[Source object] --> B[Count function]
    A --> C[Total time function]
    B --> D[FunctionTimer]
    C --> D
    E[TimeUnit of input total time] --> D
    D --> F[Convert to registry base time unit]
    F --> G[Registry exports metrics]
    G --> H[Backend computes rate and mean latency]
~~~

Unlike a standard Timer, FunctionTimer does not wrap a block of code to time it itself. It observes cumulative metrics already present in the source object. This is the right choice when integrating with a cache, client, or library that already exposes operation count and total time.

## Declaring the unit of the total time function

The FunctionTimer builder accepts five key arguments:

~~~java
FunctionTimer.builder(
    "cache.gets.latency",
    cacheStats,
    CacheStats::getGetOperationCount,
    CacheStats::getTotalGetLatency,
    TimeUnit.MILLISECONDS
).register(registry);
~~~

The last argument is the unit of the value returned by `getTotalGetLatency()`. If that function returns total milliseconds, declare `MILLISECONDS`. If it returns total nanoseconds, declare `NANOSECONDS`. Micrometer needs this information to interpret the number correctly and convert it to the registry's base unit.

This is not a unit that the backend is forced to receive. The input unit describes the source data; the export unit is decided by the registry. For example, a registry whose base time unit is seconds will convert total milliseconds to seconds before publishing.

### Conversion example

Suppose the source object returns a total time of 2,500 milliseconds:

| Quantity | Value |
|---|---:|
| Source function returns | 2,500 |
| Declared input TimeUnit | MILLISECONDS |
| Example registry base time unit | SECONDS |
| Converted value | 2.5 seconds |

If `SECONDS` is declared by mistake when the source function actually returns milliseconds, Micrometer will treat 2,500 as 2,500 seconds. The exported result will be off by a factor of 1,000. Conversely, if the source returns nanoseconds but milliseconds is declared, the total time is also misinterpreted. Therefore, `TimeUnit` must describe the actual unit of the source function, not the unit you want to see on a dashboard.

## Complete Java example

Suppose a cache statistics class already counts the number of get calls and total processing time. This class stores cumulative values using `AtomicLong`:

~~~java
package example;

import java.util.concurrent.atomic.AtomicLong;

public class CacheStats {
    private final AtomicLong getOperationCount = new AtomicLong();
    private final AtomicLong totalGetLatencyMillis = new AtomicLong();

    public void recordGet(long elapsedMillis) {
        if (elapsedMillis < 0) {
            throw new IllegalArgumentException("elapsedMillis must be non-negative");
        }

        totalGetLatencyMillis.addAndGet(elapsedMillis);
        getOperationCount.incrementAndGet();
    }

    public long getGetOperationCount() {
        return getOperationCount.get();
    }

    public double getTotalGetLatency() {
        return totalGetLatencyMillis.get();
    }
}
~~~

Register the FunctionTimer and specify that the total time function returns milliseconds:

~~~java
package example;

import io.micrometer.core.instrument.FunctionTimer;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import java.util.concurrent.TimeUnit;

public class FunctionTimerDemo {

    public static void main(String[] args) {
        MeterRegistry registry = new SimpleMeterRegistry();
        CacheStats cacheStats = new CacheStats();

        try {
            // Simulate the cache processing three get operations.
            cacheStats.recordGet(20);
            cacheStats.recordGet(40);
            cacheStats.recordGet(60);

            FunctionTimer cacheGets = FunctionTimer.builder(
                    "cache.gets.latency",
                    cacheStats,
                    CacheStats::getGetOperationCount,
                    CacheStats::getTotalGetLatency,
                    TimeUnit.MILLISECONDS
                )
                .description("Cache get count and total get time")
                .tag("cache", "products")
                .register(registry);

            System.out.println("Count: " + cacheGets.count());
            System.out.println(
                "Total (ms): " + cacheGets.totalTime(TimeUnit.MILLISECONDS)
            );
            System.out.println(
                "Total (seconds): " + cacheGets.totalTime(TimeUnit.SECONDS)
            );
            System.out.println(
                "Mean (ms): " + cacheGets.mean(TimeUnit.MILLISECONDS)
            );
            System.out.println("Registry unit: " + cacheGets.baseTimeUnit());
        } finally {
            registry.close();
        }
    }
}
~~~

The three get calls have durations of 20, 40, and 60 milliseconds. Thus count equals 3, total time equals 120 milliseconds, and mean equals 40 milliseconds. When reading the same total time in `SECONDS`, the result is 0.12 seconds.

`SimpleMeterRegistry` is used to illustrate the API and how values are read. The base time unit can vary across registries; check `cacheGets.baseTimeUnit()` or the specific registry's documentation rather than assuming every backend uses seconds.

## How does the registry convert units?

FunctionTimer receives the `TimeUnit` of `totalTimeFunction`. The registry also has its own base time unit, chosen by the implementation to match the target data system. When FunctionTimer is created, Micrometer retains the source unit and converts the total time value to the registry's base time unit.

When calling `totalTime(unit)`, you can request the total time in another unit:

~~~java
double millis = cacheGets.totalTime(TimeUnit.MILLISECONDS);
double seconds = cacheGets.totalTime(TimeUnit.SECONDS);
double nanos = cacheGets.totalTime(TimeUnit.NANOSECONDS);
~~~

The `baseTimeUnit()` method tells you the timer's base unit that the registry uses when publishing metrics. This is how to check which unit the implementation is using:

~~~java
TimeUnit exportUnit = cacheGets.baseTimeUnit();
System.out.println("FunctionTimer base unit: " + exportUnit);
~~~

In business code, you do not need to manually convert the source function into each registry's base time unit. Return a stable unit from the source library and declare the matching `TimeUnit`; Micrometer handles the conversion.

## Meaning of count, total time, and mean

FunctionTimer provides the following primary statistics:

| API | Meaning |
|---|---|
| `count()` | Total number of events according to the source count function |
| `totalTime(unit)` | Total time in the requested unit |
| `mean(unit)` | Total time divided by count, in the requested unit |
| `baseTimeUnit()` | Base time unit used by the registry for exporting |

Mean is the average duration across all events counted in the source functions. For example, if count is 100 and total time is 2,000 milliseconds, the mean is 20 milliseconds.

FunctionTimer is typically exported as two cumulative series corresponding to count and total time. The backend can calculate the rate of increase of each series over the same window. The ratio between the rate of total time increase and the rate of count increase gives the average latency in that window.

## Querying with Prometheus

When using the Prometheus registry, a function timer is typically represented by count and sum series in Prometheus's time unit. Illustrative example:

~~~text
cache_gets_latency_seconds_count{cache="products"} 300
cache_gets_latency_seconds_sum{cache="products"} 12.0
~~~

Average get throughput over five minutes:

~~~promql
rate(cache_gets_latency_seconds_count[5m])
~~~

Average latency over the same window:

~~~promql
rate(cache_gets_latency_seconds_sum[5m])
/
rate(cache_gets_latency_seconds_count[5m])
~~~

The unit of sum in the example is seconds, so the result of the division is also seconds per event. You can multiply by 1,000 to display milliseconds. Specific metric names depend on naming rules and the registry version; inspect the application's export endpoint.

FunctionTimer allows the backend to compute throughput and mean latency from two cumulative functions. It does not retain individual samples, so it does not provide histogram buckets or p95/p99 percentiles like a Timer configured with distributions. If you need tail-latency analysis, use a standard Timer or instrumentation that supports histograms.

## Monotonicity and object lifecycle requirements

Micrometer cannot guarantee that the count function and total time function always increase. When registering a FunctionTimer, the application commits that these two functions are monotonic: values remain unchanged or increase, never decrease.

Conditions that must be met:

- Count is the cumulative number of events from the start of the object's statistics lifecycle.
- Total time is the cumulative total duration for that same scope of events.
- Do not reset either value to 0 while the FunctionTimer is still held by the registry.
- Do not use temporary snapshot values or values representing only a single window if they can decrease.
- Reader functions must be lightweight, safe to invoke repeatedly, and free of side effects.

If the source library resets statistics when clearing the cache or changing epochs, FunctionTimer may observe decreasing values. In that case, the backend may misinterpret the increase or rate. Choose a non-resetting cumulative metric source, or manage the meter and object lifecycle so each data series has a consistent lifecycle.

The source object must remain alive and keep updating while the timer is in use. Do not pass an integer or an immutable wrapper object as the source, because that value cannot change. Nor should you create a new object and re-register with the same name and tags expecting the registry to replace the old source; the registry maintains one meter per combination of name and tags.

For concurrently updated data, use thread-safe counters and accumulators. If count and total time are read separately, a single scrape might observe the two values at slightly different instants. For operational metrics, this small discrepancy is usually acceptable; if an absolutely consistent snapshot is required, the data source must provide an appropriate snapshot mechanism.

## Choosing FunctionTimer or Timer?

| Criterion | FunctionTimer | Timer |
|---|---|---|
| Data source | Two cumulative functions from an existing object | Application records each operation |
| Recording | Registry calls the functions when collecting | Calls record or sample as the operation occurs |
| Count and total time | Yes | Yes |
| Histograms and percentiles | Not the purpose of FunctionTimer | Configurable |
| Best suited for | Integrating libraries that already track count and total time | Measuring operations controlled by the application |

If a cache client already exposes total gets and total latency, FunctionTimer avoids adding a per-operation record call. If you control the processing code yourself and need histograms, p95, or SLOs, Timer is usually more appropriate.

FunctionCounter is the analogous choice when the source only has a cumulative count function and no total time. TimeGauge, on the other hand, is meant for a current duration value—such as the remaining time a lease is valid—not a cumulative duration counter across multiple events.

## Testing time units

You can test input unit declaration with `SimpleMeterRegistry`. For example:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
CacheStats stats = new CacheStats();
stats.recordGet(500);
stats.recordGet(1_500);

FunctionTimer timer = FunctionTimer.builder(
        "cache.gets.latency",
        stats,
        CacheStats::getGetOperationCount,
        CacheStats::getTotalGetLatency,
        TimeUnit.MILLISECONDS
    )
    .register(registry);

assertEquals(2.0, timer.count());
assertEquals(2_000.0, timer.totalTime(TimeUnit.MILLISECONDS));
assertEquals(2.0, timer.totalTime(TimeUnit.SECONDS));
assertEquals(1_000.0, timer.mean(TimeUnit.MILLISECONDS));

registry.close();
~~~

This test suite confirms that an input total time of 2,000 milliseconds is read back as 2,000 milliseconds or 2 seconds. Do not just assert a raw number while ignoring the unit; a numeric comparison might still pass yet carry the wrong meaning if `TimeUnit` was declared incorrectly.

Additional cases worth testing:

- Source returns milliseconds and builder declares `MILLISECONDS`.
- Source returns nanoseconds and builder declares `NANOSECONDS`.
- Reading the same timer in multiple units via `totalTime(unit)`.
- Count and total time do not decrease between collections.
- Source object continues updating after meter registration.
- Not re-registering the same name/tags with a new object assuming the source was replaced.

Testing with `SimpleMeterRegistry` verifies API behavior and read-time conversions. Integration tests with the target registry are needed to confirm the actual base unit and exported metric name.

## Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Latency is 1,000x larger or smaller | Wrong `TimeUnit` declared for the total time function | Use the exact unit actually returned by the source |
| Count does not change | Source object is not updating or count function reads the wrong property | Check the statistics source and method reference |
| Total time decreases | Source resets counters or only provides windowed values | Use monotonic cumulative metrics or manage the meter lifecycle properly |
| Timer does not track new object | Same name/tags already registered so the registry reuses the old meter | Use a proper meter identity and clear registry lifecycle |
| No p95/p99 seen | FunctionTimer only tracks count and total time | Use Timer with histograms if percentiles are needed |
| Wrong mean | Count and total time do not cover the same event scope or unit | Align the definitions of both functions and verify `TimeUnit` |

## Things to remember

- FunctionTimer observes two cumulative functions: count and total time.
- The `TimeUnit` argument in the builder describes the unit of the value returned by `totalTimeFunction`.
- The registry converts total time to the base time unit used by the implementation when exporting.
- `totalTime(unit)` and `mean(unit)` allow reading results in a caller-selected unit.
- Count and total time must be monotonic; Micrometer does not fix or enforce this condition automatically.
- The source object must continue updating over the meter's lifecycle; do not use immutable integers as the source.
- FunctionTimer suits libraries that already maintain cumulative statistics; Timer suits cases where the application measures each operation itself and needs histograms/percentiles.
- Always verify the exported metric name and unit in the target registry.

When the total time function's unit is declared accurately, FunctionTimer lets you reuse cumulative metrics from existing libraries or objects. The registry handles converting to the unit appropriate for the backend, while the application maintains a consistent definition of count and total time.

## References

- [Micrometer: Timers — Function-tracking Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — how to declare two cumulative functions, input units, and conversion according to the registry's base unit.
- [Micrometer Core: FunctionTimer API](https://javadoc.io/doc/io.micrometer/micrometer-core/1.16.6/io/micrometer/core/instrument/FunctionTimer.html) — builder signatures, count, totalTime, mean, and baseTimeUnit.
