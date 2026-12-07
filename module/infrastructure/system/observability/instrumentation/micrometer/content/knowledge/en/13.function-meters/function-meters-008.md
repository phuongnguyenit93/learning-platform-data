# Verifying Metrics from a Cache or Library Providing Internal Statistics

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, the application does not always own every event to be measured directly. Caches, connection pools, HTTP clients, or background processing libraries may already maintain statistics such as hit/miss counts, load counts, total load time, or active connections. Micrometer provides *function meters* to read those metrics from the source object and export them through `MeterRegistry`.

The two commonly used function meter types are `FunctionCounter` and `FunctionTimer`. They allow Micrometer to fetch cumulative values from reader functions on an object at the time the registry collects metrics. This lesson uses Caffeine cache statistics as an example, explains how to reconcile source values against the meter, check units and object lifecycles, and shows when to use an existing binder instead of creating custom function meters.

## 1. What problem do function meters solve?

Suppose a cache library already counts hits and misses. If the application manually calls `Counter.increment()` at every cache access site, instrumentation may be duplicated or missed when there are multiple access paths. Function meters allow reading metrics that the library has already accumulated:

```java
FunctionCounter hits = FunctionCounter.builder(
        "product.cache.hits",
        cache,
        currentCache -> currentCache.stats().hitCount())
    .register(registry);
```

Micrometer holds the meter and invokes the reader function when metrics need to be retrieved. The application does not call `hits.increment()`; the counter value comes from `cache.stats().hitCount()`.

This is useful when:

- The library already has cumulative statistics and exposes stable getters.
- The application wants to export internal statistics through the same metrics system.
- It is impossible or unnecessary to modify the library's internal code to instrument individual events.
- You want a unified way to export metrics from multiple components through Micrometer.

A function meter is an adapter that reads existing metrics. It does not generate new statistics on its own and does not replace the source library's measurement mechanism.

## 2. Distinguishing FunctionCounter, FunctionTimer, and directly recorded meters

Standard `Counter` and `Timer` meters receive updates when the application calls `increment()` or `record(...)`. Function meters read counters/statistics already accumulated by the source object.

| Meter | How it updates | Suitable source data | Meaning |
| --- | --- | --- | --- |
| `Counter` | Application calls `increment()` | Application-instrumented events | Cumulative event count |
| `FunctionCounter` | Micrometer calls reader function | A monotonically increasing count from a library | Cumulative event count managed by a library |
| `Timer` | Application calls `record(...)` or stops a sample | Individual executions controlled by the application | Recorded count and durations |
| `FunctionTimer` | Micrometer reads count and total time | Cumulative statistics object from a library | Count and total time recorded by the library |
| `Gauge` | Micrometer reads current state | Values that can increase or decrease | State at sampling time |

The value of a `FunctionCounter` must be monotonically non-decreasing. Both functions of a `FunctionTimer` must also return cumulative count and total time, non-decreasing throughout the meter's lifecycle. If the source is a current value that can increase and decrease—such as cache size or open connections—use a `Gauge`.

Do not register both a `Counter` and a `FunctionCounter` with the same name/tags to represent the same data. Likewise, do not use both a `Timer` and a `FunctionTimer` with the same identity for the same statistic. The same name and tags in a registry constitute the same meter identity; different meter types can cause conflicts or misconfigured semantics.

## 3. Statistics source from Caffeine

Caffeine can record statistics when the cache is built with `recordStats()`. Without enabling this option, statistics values may remain 0.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CacheConfiguration {
    @Bean
    Cache<String, Product> productCache() {
        return Caffeine.newBuilder()
            .maximumSize(10_000)
            .recordStats()
            .build();
    }
}
```

Once statistics are enabled, the cache provides `cache.stats()` with cumulative values such as:

- `hitCount()`: number of times an entry was found in the cache.
- `missCount()`: number of times an entry was not found.
- `loadCount()`: total number of loads.
- `totalLoadTime()`: total time spent on loads, measured in nanoseconds.
- `loadSuccessCount()` and `loadFailureCount()`: number of successful and failed loads.

These are the cache's metrics since the cache's statistics collector started operating. `stats()` provides a statistics snapshot at the moment of the call; function meters should invoke the getter on the live cache to read the latest snapshot, rather than holding onto an old snapshot created once.

## 4. Registering FunctionCounter for hits and misses

You can create two function counters to export hit and miss counts:

```java
import com.github.benmanes.caffeine.cache.Cache;
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class ProductCacheMetrics {
    private final Cache<String, Product> cache;
    private final FunctionCounter hits;
    private final FunctionCounter misses;

    public ProductCacheMetrics(
            MeterRegistry registry,
            Cache<String, Product> productCache) {
        this.cache = productCache;

        this.hits = FunctionCounter.builder(
                "product.cache.hits",
                cache,
                current -> current.stats().hitCount())
            .description("Number of product cache hits")
            .register(registry);

        this.misses = FunctionCounter.builder(
                "product.cache.misses",
                cache,
                current -> current.stats().missCount())
            .description("Number of product cache misses")
            .register(registry);
    }
}
```

The `cache` field keeps a strong reference to the source object throughout the bean's lifecycle. This is important because function meters may only hold a weak reference to the observed object; if the source object is garbage-collected, the meter can no longer continue reading statistics.

The two function counters do not increment per request themselves. When the cache experiences a hit or miss, Caffeine updates its own statistics. On the next scrape or sample, Micrometer reads the new values from `cache.stats()`.

## 5. Registering FunctionTimer for load count and total load time

When a library provides both execution count and cumulative total time, `FunctionTimer` can represent those two values as a timer:

```java
import io.micrometer.core.instrument.FunctionTimer;
import java.util.concurrent.TimeUnit;

FunctionTimer loads = FunctionTimer.builder(
        "product.cache.load",
        cache,
        current -> current.stats().loadCount(),
        current -> current.stats().totalLoadTime(),
        TimeUnit.NANOSECONDS)
    .description("Cumulative time spent loading products into cache")
    .register(registry);
```

Parameter meanings:

1. The source object is the cache holding the statistics.
2. The count function returns the cumulative number of loads.
3. The total time function returns the cumulative load duration.
4. `TimeUnit.NANOSECONDS` declares the unit of the value returned by the total time function.

Micrometer converts total time into the unit appropriate for the backend when exporting. With Prometheus, timers are typically represented with `_count` and `_sum` in seconds. Always declare the source unit accurately; if you pass nanoseconds while declaring milliseconds, timing results will be off by a factor of one million.

`FunctionTimer` has no individual duration data for each load. It only knows the total count and cumulative total time. Therefore, mean duration can be calculated, but p95/p99 cannot be reconstructed from these two values. If histograms or percentiles are required, instrument individual executions with `Timer`, or use a library binder that supports detailed distributions.

## 6. Organizing a complete bean

The example below groups the cache's function meters into one bean. In the application, both the cache and the metrics bean are singletons, so the source object remains alive long enough for Micrometer to read.

```java
import com.github.benmanes.caffeine.cache.Cache;
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.FunctionTimer;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.concurrent.TimeUnit;

@Component
public class ProductCacheMetrics {
    private final Cache<String, Product> cache;
    private final FunctionCounter hits;
    private final FunctionCounter misses;
    private final FunctionTimer loads;

    public ProductCacheMetrics(
            MeterRegistry registry,
            Cache<String, Product> productCache) {
        this.cache = productCache;

        this.hits = FunctionCounter.builder(
                "product.cache.hits", cache,
                current -> current.stats().hitCount())
            .description("Number of product cache hits")
            .register(registry);

        this.misses = FunctionCounter.builder(
                "product.cache.misses", cache,
                current -> current.stats().missCount())
            .description("Number of product cache misses")
            .register(registry);

        this.loads = FunctionTimer.builder(
                "product.cache.load", cache,
                current -> current.stats().loadCount(),
                current -> current.stats().totalLoadTime(),
                TimeUnit.NANOSECONDS)
            .description("Cumulative time spent loading products into cache")
            .register(registry);
    }
}
```

The `hits`, `misses`, and `loads` fields retain meter references so code can use them in tests or lookups. Recording remains managed by the cache; do not call `increment()` or `record()` on the function meters.

## 7. Verifying source metrics against Micrometer metrics

To confirm that function meters reflect the library accurately, create a scenario with predictable outcomes. With a Caffeine cache that has `recordStats()` enabled:

1. Access an absent key: triggers one miss and one load if using a loading method.
2. Access the same key again: triggers one hit.
3. Read `cache.stats()` to obtain the source values.
4. Read `FunctionCounter.count()` and `FunctionTimer.count()/totalTime(...)` to compare.

Test example:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.FunctionTimer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CacheFunctionMetersTest {
    @Test
    void mirrorsCaffeineCumulativeStatistics() {
        Cache<String, String> cache = Caffeine.newBuilder()
            .recordStats()
            .build();

        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        FunctionCounter hits = FunctionCounter.builder(
                "test.cache.hits", cache,
                current -> current.stats().hitCount())
            .register(registry);

        FunctionCounter misses = FunctionCounter.builder(
                "test.cache.misses", cache,
                current -> current.stats().missCount())
            .register(registry);

        FunctionTimer loads = FunctionTimer.builder(
                "test.cache.load", cache,
                current -> current.stats().loadCount(),
                current -> current.stats().totalLoadTime(),
                TimeUnit.NANOSECONDS)
            .register(registry);

        cache.get("product-1", key -> "book"); // miss and load
        cache.get("product-1", key -> "unused"); // hit

        assertEquals(cache.stats().hitCount(), hits.count(), 0.0);
        assertEquals(cache.stats().missCount(), misses.count(), 0.0);
        assertEquals(cache.stats().loadCount(), loads.count());
        assertTrue(loads.totalTime(TimeUnit.NANOSECONDS) >= 0.0);
    }
}
```

This test verifies that function meters read the same statistics that the cache provides. Load duration can be very short, so do not assert a fixed duration value. What must be verified is that the unit is declared accurately and total time is non-negative.

## 8. Checking source monotonicity and resets

Function counters carry an essential contract: the reader function must return a non-decreasing cumulative value. If the library resets statistics to 0 while the meter still exists, the function counter value drops and violates counter semantics. Monitoring systems may misinterpret rates or detect resets improperly.

Before registering a function meter, verify:

- The getter returns a cumulative total since the object was created or since a stable baseline.
- The value does not decrease during the meter's lifecycle.
- No periodic stats reset runs under the same name/tags.
- If the cache is replaced or reset, meter and source object lifecycles are managed accordingly.

If a library only provides per-window statistics and values can decrease, do not force that data into a `FunctionCounter`. You can use a `Gauge` for a current value, or build your own `Counter` by tracking deltas through a clearly stateful mechanism that handles resets properly.

With `FunctionTimer`, count and total time must also be cumulative. If count increases while total time resets or decreases, average and rate calculations will no longer be reliable.

## 9. Checking units, sampling frequency, and getter cost

Function meters are read when the registry collects or exports metrics. Reader functions should be lightweight, repeatable, and free of side effects. Getters should not:

- Call databases or HTTP services.
- Perform operations that can block for a long time.
- Mutate or reset source statistics.
- Allocate large objects or recompute entire datasets on every scrape.

For `FunctionTimer`, the unit of the total time function must match the `TimeUnit` passed into the builder. For `DistributionSummary` or other `Gauge` meters, units must also be consistent across the source, meter, and dashboard.

Micrometer does not recover individual events missed between two scrapes. It reads the current cumulative snapshot. To view event rates, apply `rate()` on the counter in the backend; to view average duration over an interval, divide the rate of increase of `_sum` by the rate of increase of `_count`.

PromQL examples, assuming the exporter normalizes metric names as follows:

```promql
rate(product_cache_hits_total[5m])
```

Load rate per second:

```promql
rate(product_cache_load_seconds_count[5m])
```

Average load time over a 5-minute window:

```promql
rate(product_cache_load_seconds_sum[5m])
/
rate(product_cache_load_seconds_count[5m])
```

Actual metric names depend on the registry's naming rules and exporter version; check the exposition endpoint before using queries.

## 10. When to use an existing binder?

Several popular libraries already have Micrometer integrations or `MeterBinder` implementations. Binders typically understand internal structures, metric names, tags, and supported statistics fields. If a binder provides all the data you need, prefer it over manually registering function meters for the same metrics.

Function meters are suitable when:

- No binder exists for the library in use.
- The existing binder does not export a required statistics field.
- The application needs to map a custom cumulative getter to Micrometer.
- You want a small adapter for an internal statistics object.

Do not enable both a binder and duplicate function meters for the same metric unintentionally. Doing so can create redundant metrics, increase cardinality, and cause dashboards to double-count when aggregating.

## 11. Common errors

| Symptom | Causes to check |
| --- | --- |
| FunctionCounter always 0 | Source statistics not enabled (such as `recordStats()`), or getter reads a stale snapshot |
| FunctionCounter drops after some time | Source reset or getter does not return a cumulative value |
| FunctionTimer has count but wrong time | Wrong `TimeUnit` declared, or getter returns a different unit than declared |
| Function meter stops updating | Source object was garbage-collected or bean lacks a strong reference to it |
| Meter value differs from `cache.stats()` | Compared at two different instants while the cache is still receiving requests; synchronize or read sequentially |
| Prometheus missing expected metric | Registry/exporter does not export that meter, wrong metric name, or meter registered on a different registry |
| Cache metrics double-counted | Binder and function meter both export the same statistic, or manual instrumentation duplicates events |
| No p95 data from FunctionTimer | FunctionTimer only reads count and total time; Timer/histogram is needed for distributions |

When reconciling metrics, create a test interval with no concurrent requests for accurate comparison. Under real load, the cache may change between two reads so small differences are not necessarily bugs. What matters is that the source and function meter increase together under the same definition, unit, and lifecycle.

## 12. Principles for application

Function meters help bring cumulative statistics from a cache or library into `MeterRegistry` without re-instrumenting individual events. Use `FunctionCounter` for monotonic count values; use `FunctionTimer` when the source supplies cumulative count and total time; use `Gauge` for state that can increase and decrease. Keep the source object alive long enough, do not reset counters during the meter lifecycle, and declare the time unit accurately.

Before deploying, confirm source statistics are enabled, run a scenario with predictable results, compare source getters against function meters, and inspect data at the export endpoint. If the library already has a suitable binder, use the binder as the unified instrumentation source and avoid exporting the same statistic twice.
