# FunctionTimer Tracking a Count Function Together with Cumulative Total Time

## Objectives

Some libraries and infrastructure components already track the number of operations along with the total time spent. For example, a cache may provide the total number of get operations and the total latency of those gets; a connection pool or client library may also expose similar cumulative statistics.

If the application already has an object holding these two metrics, it is not necessary to measure each operation again with a Timer. Micrometer provides FunctionTimer to read two functions from a state object:

- A count function returning the total number of times an event has occurred.
- A time function returning the cumulative total time of all those events.

Micrometer retrieves these values when the registry collects or exports metrics. FunctionTimer does not receive individual `record()` calls and does not accumulate time into the source object itself.

After this lesson, you will be able to choose the right use case for FunctionTimer, register it with the builder, supply the count and total time functions, select the TimeUnit, read count/totalTime/mean, understand the monotonicity requirement, and test the meter.

## What is FunctionTimer?

FunctionTimer is a form of timer that tracks two cumulative functions:

1. **Count function:** returns the number of operations that have occurred since the start of the statistics object's lifecycle.
2. **Total time function:** returns the total time spent across all those operations.

Both values must stay the same or increase over time. They must not decrease. Micrometer cannot enforce this condition itself; when registering a FunctionTimer, the application commits that the two supplied functions are monotonic.

For example, a cache already provides:

- `getOperationCount()`: total number of cache reads since the cache was created.
- `getTotalGetLatencyNanos()`: total duration of all cache reads, measured in nanoseconds.

You can register a FunctionTimer bound to that cache stats object. The registry will read the two cumulative values and convert them into metrics according to the monitoring backend's conventions.

### When should you use it?

FunctionTimer is suitable when an existing object already provides both:

- A cumulative counter for a type of operation.
- The cumulative total duration for that exact same type of operation.

For example:

- Cache get statistics.
- Request statistics from an HTTP client or database client that already exposes call counts and total latency.
- Operation statistics from a third-party library where the application does not directly control individual recording points.

If the application owns the processing flow itself and can measure each operation individually, a standard Timer is usually easier to understand and more flexible.

## Registering FunctionTimer with the builder

The builder API takes the metric name, the source object, two value-reader functions, and the time unit of the total time function:

~~~java
FunctionTimer.builder(
        "cache.gets.latency",
        cacheStats,
        CacheStats::getGetOperationCount,
        CacheStats::getTotalGetLatencyNanos,
        TimeUnit.NANOSECONDS
)
.description("Cache get count and total processing time")
.tags("cache", "products")
.register(registry);
~~~

Parameter meanings:

| Parameter | Meaning |
|---|---|
| name | Stable metric name |
| obj | Object holding the cumulative statistics state |
| countFunction | Function returning the total number of operations |
| totalTimeFunction | Function returning the total duration of the operations |
| totalTimeFunctionUnit | Unit of the value returned by totalTimeFunction |
| description | Description of the metric's meaning |
| tags | Analysis dimensions with a controlled set of values |

The example above states that `getTotalGetLatencyNanos()` returns nanoseconds, so `TimeUnit.NANOSECONDS` must be passed. Micrometer converts the total time to the appropriate base unit for the registry when exporting data.

FunctionTimer can also be registered via the `registry.more().timer(...)` API. The static builder on FunctionTimer is convenient when configuring description, tags, and registering the meter in one place.

## Building a source statistics object

If the existing library does not yet provide suitable statistics, the application can create an object that holds both cumulative values. The example below uses `LongAdder` for concurrent updates:

~~~java
import java.util.concurrent.atomic.LongAdder;

public final class CacheStats {
    private final LongAdder getOperationCount = new LongAdder();
    private final LongAdder totalGetLatencyNanos = new LongAdder();

    public void recordGet(long elapsedNanos) {
        if (elapsedNanos < 0) {
            throw new IllegalArgumentException("elapsedNanos must be non-negative");
        }

        totalGetLatencyNanos.add(elapsedNanos);
        getOperationCount.increment();
    }

    public long getGetOperationCount() {
        return getOperationCount.sum();
    }

    public double getTotalGetLatencyNanos() {
        return totalGetLatencyNanos.sum();
    }
}
~~~

Each time a cache get finishes, instrumentation calls `recordGet(elapsedNanos)`. The two getter functions simply read the cumulative totals:

~~~java
long started = System.nanoTime();
try {
    cache.get(key);
} finally {
    cacheStats.recordGet(System.nanoTime() - started);
}
~~~

This example includes gets that end with an exception. If the metric is defined only for successful operations, update count and total time in the success branch; what matters is that both source functions always follow the same definition and only increase over time.

~~~java
FunctionTimer cacheGetTimer = FunctionTimer
        .builder(
                "cache.gets.latency",
                cacheStats,
                CacheStats::getGetOperationCount,
                CacheStats::getTotalGetLatencyNanos,
                TimeUnit.NANOSECONDS
        )
        .description("Cumulative statistics for cache reads")
        .register(registry);
~~~

In a real application, if the cache or library already provides count and total latency, use those getters directly. Do not create a second counter just to serve FunctionTimer if the data source already carries the same meaning.

`LongAdder` is well suited for concurrent updates from multiple threads because it reduces contention when accumulating. However, reading two `LongAdder` instances involves two separate reads rather than an atomic snapshot of both values together. Under concurrent updates, count and total time may reflect two very close—but not strictly identical—points in time. For operational dashboards, this brief discrepancy is usually acceptable; if the business requires a strictly consistent snapshot, the source statistics mechanism must provide a synchronized snapshot.

Reader functions must be lightweight and fast. They are called when the registry collects metrics, so do not perform database queries, HTTP calls, or long lock waits inside them.

## Reading count, totalTime, and mean

After registration, FunctionTimer provides the following reader methods:

~~~java
double count = cacheGetTimer.count();
double totalSeconds = cacheGetTimer.totalTime(TimeUnit.SECONDS);
double meanMillis = cacheGetTimer.mean(TimeUnit.MILLISECONDS);
~~~

Suppose the cache has recorded three get operations:

| Get call | Duration |
|---:|---:|
| 1 | 2 ms |
| 2 | 4 ms |
| 3 | 6 ms |

The cumulative values are:

- `count = 3`.
- `totalTime(MILLISECONDS) = 12`.
- `mean(MILLISECONDS) = 12 / 3 = 4`.

`count()` returns the total number of operations; `totalTime(unit)` returns the total time spent after converting to the requested unit; `mean(unit)` is the average duration per operation. If count is 0, mean returns 0.

These are cumulative metrics provided by the source object. They are not the duration of only the most recent call or of a short window. The backend can calculate the rate of change of count and total time to analyze a specific time interval.

## Monotonicity condition of the two functions

This is the most critical requirement when using FunctionTimer.

### Count must be non-decreasing

The count function must represent the total number of operations from the beginning of the statistics lifecycle:

~~~java
long getGetOperationCount() {
    return totalGetCount;
}
~~~

If the cache had 100 gets and then 20 more occur, the value must go from 100 to 120. Never return the number of gets in the last minute if that value can drop back to 0 in the next minute.

### Total time must be non-decreasing

The total time function must also be a cumulative sum:

~~~java
double getTotalGetLatencyNanos() {
    return totalGetLatencyNanos;
}
~~~

If the total time is already 500 ms, new operations can only increase the total, for example to 540 ms. Never return the latency of the latest request or the total time of a recently completed window.

### Do not reset the source object while the meter is active

Some statistics APIs have reset, clear, or recreate methods when a cache is cleared. If count or total time drops back to 0 while the FunctionTimer remains registered with the same name and tags, the monotonicity contract is broken.

Check the lifecycle of the source object:

- Does the statistics object reset when the cache is cleared?
- Are metrics reinitialized when reconnecting to an external system?
- Is there any rollover or replacement of the source object?
- Do the getters return cumulative metrics starting from the same baseline?

If the source can reset, do not bind it directly to a FunctionTimer within the same meter lifecycle. You can choose a standard Timer to record individual operations, or redesign the lifecycle boundary and metric identity in a stable way with controlled cardinality.

### Do not pass an immutable integer as the source object

Do not pass a `long`, `Long`, `int`, or `Integer` value as `obj`:

~~~java
// Wrong: an immutable integer cannot reflect changes over time.
FunctionTimer.builder(
        "cache.gets.latency",
        Long.valueOf(100),
        value -> value,
        value -> value.doubleValue(),
        TimeUnit.NANOSECONDS
);
~~~

FunctionTimer holds the source object and invokes the functions to read current values. An immutable integer wrapper cannot mutate itself after registration. Pass a stateful statistics object that changes over time or a library object managing cumulative metrics.

## Distinguishing FunctionTimer from standard Timer

Both meters represent operation count and total time, but their data collection mechanisms differ:

| Criterion | Timer | FunctionTimer |
|---|---|---|
| Data source | Application code records each duration | Reads two cumulative functions from a source object |
| Recording | `record()`, `recordCallable()`, `Sample` | No record operation on the meter |
| Count | Number of times the Timer was recorded | Value returned by the count function |
| Total time | Timer accumulates durations itself | Value returned by the total time function |
| Histogram/percentile | Configurable if supported by the registry | No individual sample distribution to build histograms/percentiles |
| Suitable when | Application controls instrumentation points | Library already provides cumulative count and total time |

FunctionTimer only observes two cumulative totals. It does not know the duration of each individual operation, so it cannot compute p95, p99, or histograms from these functions. If latency percentiles are required, use a Timer with an appropriate histogram or obtain the distribution from a source system that supports it.

Do not register both a Timer and a FunctionTimer for the same operation just to count twice. Only use them side by side when they measure different scopes or when there is an explicit comparison purpose.

## How registries export FunctionTimer

One advantage of FunctionTimer is that it lets each registry choose a representation suited to its monitoring backend.

- For backends that accept cumulative values like Prometheus, count and total time are typically exported as cumulative series.
- For some push registries, Micrometer may normalize them into rates of increase per publishing interval.

As a result, instrumentation code does not have to compute rates differently for each backend.

For example, Prometheus may display a pair of count and total time series with suffixes depending on the base unit, such as:

~~~text
cache_gets_latency_seconds_count 1200
cache_gets_latency_seconds_sum 3.6
~~~

Actual names depend on the registry, metric naming rules, and Micrometer version. Check the application's export endpoint before writing queries.

From the cumulative series, PromQL can calculate throughput:

~~~promql
rate(cache_gets_latency_seconds_count[5m])
~~~

And mean latency over a five-minute window:

~~~promql
rate(cache_gets_latency_seconds_sum[5m])
/
rate(cache_gets_latency_seconds_count[5m])
~~~

If there are multiple instances, aggregate the numerator and denominator before dividing to obtain a weighted mean:

~~~promql
sum by (cache) (
  rate(cache_gets_latency_seconds_sum[5m])
)
/
sum by (cache) (
  rate(cache_gets_latency_seconds_count[5m])
)
~~~

Replace metric names and labels with the actual data from your backend. For push registries, check how the registry normalizes values per publishing interval before applying rate-style queries.

## Testing FunctionTimer

You can use `SimpleMeterRegistry` to test that the meter reads the two cumulative functions correctly:

~~~java
import io.micrometer.core.instrument.FunctionTimer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;

class FunctionTimerTest {
    @Test
    void readsCumulativeCountAndTotalTimeFromSource() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            CacheStats stats = new CacheStats();

            FunctionTimer timer = FunctionTimer
                    .builder(
                            "cache.gets.latency",
                            stats,
                            CacheStats::getGetOperationCount,
                            CacheStats::getTotalGetLatencyNanos,
                            TimeUnit.NANOSECONDS
                    )
                    .register(registry);

            stats.recordGet(TimeUnit.MILLISECONDS.toNanos(2));
            stats.recordGet(TimeUnit.MILLISECONDS.toNanos(4));
            stats.recordGet(TimeUnit.MILLISECONDS.toNanos(6));

            assertThat(timer.count()).isEqualTo(3.0);
            assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(12.0);
            assertThat(timer.mean(TimeUnit.MILLISECONDS)).isEqualTo(4.0);
        } finally {
            registry.close();
        }
    }
}
~~~

This test verifies that the meter reads the latest state from the object after registration. FunctionTimer does not need `record()` called for each operation; the source object changes, and the registry/meter reads the cumulative functions.

Add the following checks in real projects:

- Count does not decrease when new operations occur.
- Total time does not decrease when new operations occur.
- The total time function unit is declared accurately.
- The source object does not reset during the meter's lifecycle.
- Getters do not perform I/O or slow work.
- Tags are stable and have finite cardinality.
- Exported metrics have the expected names and units.

## Common mistakes

**Returning windowed metrics instead of cumulative metrics.** Count or total time may decrease as the window slides. Use cumulative totals from the same starting baseline.

**Using a resettable source.** When cache clearing or client reconnection resets metrics to 0, the registered meter will no longer honor the monotonicity contract.

**Mistaking totalTimeFunctionUnit.** If the function returns nanoseconds while MILLISECONDS is declared, Micrometer converts the total time incorrectly. The unit must accurately describe the returned data.

**Using immutable numeric objects.** Long or Integer cannot update itself after registration. Pass a state object with getters reading cumulative values.

**Expecting percentiles or histograms.** FunctionTimer only has count and total time and does not store individual observations. Use Timer if latency distributions are needed.

**Putting heavy work inside getters.** Getters are invoked when the registry collects metrics. Do not call databases or network services from the count function or total time function.

**Using unstable tags.** Do not attach request IDs, cache entry IDs, or user data to tags. Use cache names, operation types, or groups with a finite value set.

## Checklist for adopting FunctionTimer in an application

1. The source object already has cumulative count and cumulative total time.
2. Both functions never decrease during the meter's lifecycle.
3. The unit returned by the total time function matches the TimeUnit passed into the builder.
4. The source object has a sufficiently long lifecycle and does not reset unexpectedly.
5. Getters are fast, perform no I/O, and are safe when invoked concurrently with updates.
6. Use FunctionTimer.builder(...) to register the exact object and both functions.
7. Do not use FunctionTimer if histograms, max, or per-sample percentiles are required.
8. Tags have finite cardinality.
9. Test count, totalTime, mean, and monotonicity.
10. Inspect exported data and how the backend normalizes cumulative values or rates.

## Conclusion

FunctionTimer is a suitable choice when a source object already maintains two cumulative metrics: operation count and total time spent. Micrometer reads these two functions when the registry collects metrics, and lets the registry decide how to export them according to the backend. For reliable data, count and total time must be monotonic and not reset during the meter's lifecycle, the total time function must declare the correct unit, and getters must be lightweight. If you need to record individual operations or analyze histograms/percentiles, use a standard Timer.

## References

- [Micrometer - Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): Function-tracking Timers section, builder, and the requirement for two monotonic cumulative functions.
- [Micrometer - FunctionTimer API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/FunctionTimer.html): builder signatures, count, totalTime, mean, and baseTimeUnit.
- [Micrometer - MeterRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/MeterRegistry.html): registering function timers and the role of the source object.
