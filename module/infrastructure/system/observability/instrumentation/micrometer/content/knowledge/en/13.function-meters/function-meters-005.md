# Distinguishing Between Reading Existing Cumulative Counts and Calling increment or record Directly

Not every application needs to call `increment()` or `record(...)` itself whenever an event occurs. Some libraries and components already maintain their own cumulative metrics, such as total cache accesses or total completed processing time. When those cumulative values can be read, Micrometer provides Function meters to retrieve metrics from a function instead of updating the meter on every event.

`FunctionCounter` reads a cumulative count value, while `FunctionTimer` reads the execution count and cumulative total time. The registry invokes these functions when it needs to observe the meter. Unlike active `Counter` and `Timer` meters, instrumentation code does not call `increment()` or `record(...)` for each event; instead, it supplies a data source that is updated elsewhere.

The deciding point is that the source value must have cumulative and monotonic semantics. If the source drops to 0, fluctuates with current state, or gets reset while the meter is still being exported, the backend may misinterpret rates and totals.

## Two ways to record metrics

Micrometer can receive measurements in two ways:

1. **Direct updates:** the application calls `Counter.increment()` or `Timer.record(...)` right when an event happens. The meter accumulates the updates itself.
2. **Reading cumulative values:** the application registers a `FunctionCounter` or `FunctionTimer` with an object and functions that read values already accumulated by that object. The registry retrieves the current value when observing the meter.

| Need | Active meter | Function meter |
|---|---|---|
| Count events | `Counter.increment()` | `FunctionCounter` reads the already-accumulated total |
| Measure count and total time | `Timer.record(...)` | `FunctionTimer` reads the already-accumulated count and total time |
| Who updates the data? | Instrumentation code updates the meter | The state-owning component updates the data; Micrometer only reads |
| When is the metric retrieved? | When the event calls the recording API | When the registry or backend observes the meter |
| Can record individual observations to build distributions? | `Timer` supports configurable histograms/percentiles | FunctionTimer only provides count and total time and cannot reconstruct individual observations |

Use active meters when the application controls where events occur and needs to record each occurrence. Function meters are suitable when a library already maintains reliable cumulative values and exposes an API to read them.

## FunctionCounter reads a cumulative counter

`FunctionCounter` takes a function that returns a cumulative count from an object. For example, an internal cache counter already tracks total hits using `LongAdder`:

```java
import java.util.concurrent.atomic.LongAdder;

public class CacheStatistics {
    private final LongAdder hits = new LongAdder();

    public void recordHit() {
        hits.increment();
    }

    public double hitCount() {
        return hits.sum();
    }
}
```

Register that cumulative source with Micrometer:

```java
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.MeterRegistry;

public class CacheMetrics {
    public CacheMetrics(MeterRegistry registry, CacheStatistics statistics) {
        FunctionCounter.builder(
                        "cache.hits",
                        statistics,
                        CacheStatistics::hitCount)
                .description("Total number of cache hits")
                .register(registry);
    }
}
```

In this example, `CacheStatistics` is the only place updating the hit count. `FunctionCounter` merely reads `hitCount()` when the registry observes the meter. Do not also call `registry.counter("cache.hits").increment()` for those same hits, because doing so creates a second counting source and easily leads to inconsistent metrics or double counting.

The function's return value must be a cumulative total that does not decrease over the meter's lifecycle. `LongAdder.sum()` is suitable if it only increments and `reset()` is never called. Do not use the current number of cache entries, active requests, or queue length as a FunctionCounter; those quantities can both increase and decrease and belong in a `Gauge`.

The reader function must be fast, free of side effects, and safe under concurrent calls. Do not perform I/O, query a database, or increment a counter inside the reader function. The registry may sample the measurement repeatedly throughout the application's lifetime; the getter should only return existing cumulative state.

## FunctionTimer reads existing count and total time

Some libraries already store the total number of completions and total execution time. If both values are maintained on the same object, a `FunctionTimer` can be registered:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.LongAdder;

public class JobStatistics {
    private final LongAdder completed = new LongAdder();
    private final LongAdder totalNanos = new LongAdder();

    public void recordCompletion(long elapsedNanos) {
        if (elapsedNanos < 0) {
            throw new IllegalArgumentException("Duration must not be negative");
        }
        completed.increment();
        totalNanos.add(elapsedNanos);
    }

    public long completedCount() {
        return completed.sum();
    }

    public double totalTimeNanos() {
        return totalNanos.sum();
    }
}
```

Register the FunctionTimer with the unit of the total time function:

```java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.FunctionTimer;
import io.micrometer.core.instrument.MeterRegistry;

public class JobMetrics {
    public JobMetrics(MeterRegistry registry, JobStatistics statistics) {
        FunctionTimer.builder(
                        "jobs.execution",
                        statistics,
                        JobStatistics::completedCount,
                        JobStatistics::totalTimeNanos,
                        TimeUnit.NANOSECONDS)
                .description("Job completion count and total execution time")
                .register(registry);
    }
}
```

`FunctionTimer` reads two quantities: completion count and total completion time. `TimeUnit.NANOSECONDS` tells Micrometer that the value returned by `totalTimeNanos()` is in nanoseconds so it can convert appropriately when exporting data. The count function must return the cumulative count; the total time function must return the cumulative total time in the declared unit.

Both values must reflect the same set of events. For instance, only increment `completed` when a job completes and add the exact duration of that same completion to `totalNanos`. If count includes failed jobs while total time only includes successful jobs, the mean derived from total/count will no longer describe a coherent set of observations.

When multiple threads update concurrently, the two reader functions may be invoked at two very close instants. A scrape might see count just incremented while total time has not yet been updated, or vice versa, depending on the source update order. This brief discrepancy is usually acceptable for operational metrics; if an absolutely consistent snapshot is required, the data source must provide a synchronized snapshot mechanism and reading both count and total must use that same snapshot.

## Backends derive rate and mean duration

A function meter does not emit a new event every time its reader function is called. It provides the current cumulative value for the backend to store as a time series. From sampled points over time, the backend can compute growth rate or change over a window.

With FunctionCounter, if total hits are 1,000, 1,050, and 1,130 across consecutive scrapes, the backend can derive hits per second over the respective intervals. When the application restarts and the source counter returns to 0, the backend can handle the reset if the metric is properly represented as a counter.

With FunctionTimer, the backend can compute the rate of increase of count and total time. Mean duration over a window is derived as:

\[
\text{mean duration} =
\frac{\text{rate of total time}}{\text{rate of count}}
\]

Illustrative PromQL example when the registry exports the timer following Prometheus conventions:

```promql
sum by (service) (
  rate(jobs_execution_seconds_sum[5m])
)
/
sum by (service) (
  rate(jobs_execution_seconds_count[5m])
)
```

Exact metric names depend on the meter name and the registry's normalization rules. The query divides the rate of total time increase by the rate of completion count increase over the same window, yielding the average duration per completion. Handle the case where count does not increase within the window to avoid interpreting an undefined division.

## Do not use FunctionCounter for instantaneous values

FunctionCounter carries cumulative counter semantics, so the source value must not decrease. The following metric is unsuitable:

```java
// Wrong semantics for FunctionCounter: entry count can increase and decrease.
FunctionCounter.builder("cache.entries", cache, c -> c.size())
        .register(registry);
```

The current number of entries is state at the moment of reading. Use a `Gauge` to represent it:

```java
Gauge.builder("cache.entries", cache, c -> c.size())
        .register(registry);
```

Similarly, currently open connections, pending tasks, and current queue capacity are quantities that can increase or decrease, so use `Gauge`. Requests received, retries performed, or total messages processed are cumulative quantities, which can fit Counter or FunctionCounter depending on who owns the data.

## Do not arbitrarily reset or replace cumulative sources

If a FunctionCounter's source is reset to 0 while the meter still exists, the time series drops abruptly. The backend may interpret that as a counter reset caused by a process restart, even though the application merely reset statistics. If the source is replaced with a new object, the meter might read a lower value than before or no longer reflect the same lifecycle.

Rules to uphold:

1. Do not call `reset()` on the source counter while the meter is still being exported.
2. Do not reuse the same meter name and tags for multiple sources with different cumulative lifecycles.
3. If a new cycle must begin, represent that cycle with a controlled-lifecycle identifier or create a new metric under an explicit design; do not put random IDs into tags.
4. If a library only provides instantaneous values or counters that reset periodically, choose `Gauge` or switch to an active meter suited to the semantics.
5. When the application restarts, understand that in-memory JVM accumulators may restart; the backend must compute counters per series and handle resets properly.

Do not try to force a FunctionCounter to increase by returning `Math.max(previous, current)` or keeping an auxiliary variable just to mask resets. That produces fabricated data and can hide bugs in the data source. Fix the source lifecycle or choose the right meter type.

## Choosing among Counter, Timer, and Function meters

| Scenario | Suitable choice | Reason |
|---|---|---|
| Application controls order-created events itself | `Counter` | Call `increment()` right at the point where the event occurs |
| Cache library already tracks monotonic total hits | `FunctionCounter` | Reads the existing total, avoiding parallel updates to two counters |
| Application needs histograms and percentiles of each execution | `Timer` | Records every observation and configures distributions |
| Library already maintains cumulative count and total duration | `FunctionTimer` | Reads the two existing values so the backend can derive mean and rate |
| Running tasks or current cache size | `Gauge` | Value can increase and decrease |

FunctionTimer has no individual duration data for each observation. Thus it cannot accurately derive p95, p99, or histograms from count and total time alone. If distributions or percentiles are needed, record each occurrence with `Timer`, or use a histogram exposed by the data source.

## Testing Function meters

You can use `SimpleMeterRegistry` and a small cumulative source to verify that the meter reads values accurately:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.LongAdder;

import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class FunctionCounterTest {
    @Test
    void readsExistingMonotonicCount() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        LongAdder source = new LongAdder();

        FunctionCounter counter = FunctionCounter.builder(
                        "test.events", source, LongAdder::sum)
                .register(registry);

        assertThat(counter.count()).isZero();

        source.add(3);
        assertThat(counter.count()).isEqualTo(3.0);

        source.add(2);
        assertThat(counter.count()).isEqualTo(5.0);

        registry.close();
    }
}
```

The test does not call `increment()` on FunctionCounter. It updates the data source and then reads the meter back to confirm that FunctionCounter reflects the current cumulative value. For FunctionTimer, verify that count and total time both increase for a completion, and verify that the time unit is declared accurately.

Beyond unit tests, check the data at the exporter/backend to confirm the metric is represented as the appropriate counter or timer type. `SimpleMeterRegistry` verifies reading behavior inside the JVM, but does not prove the backend scrapes properly, handles resets properly, or applies the right unit.

## Common errors

| Symptom | Common cause | Resolution |
|---|---|---|
| FunctionCounter drops to 0 | Source was reset or replaced with a new object | Keep a monotonic cumulative source within the meter lifecycle |
| Counter double-counted | Updating an active meter while also reading the same source via FunctionCounter | Choose a single recording source |
| FunctionCounter always 0 | Function reads the wrong object or source is not updated | Check the reader function and where the underlying data is updated |
| FunctionTimer mean is wrong | Count and total time represent two different event sets or wrong unit | Align update conditions and declare `TimeUnit` accurately |
| No p95 or p99 | FunctionTimer only provides count and total time | Use Timer or a histogram with distribution data |
| Using FunctionCounter for queue size | Queue value can decrease | Use Gauge for current state |

## Implementation checklist

- [ ] The data source already has cumulative values and a fast, concurrency-safe reader API.
- [ ] FunctionCounter only reads non-decreasing monotonic values.
- [ ] FunctionTimer reads count and total time for the same set of executions.
- [ ] The unit of the total time function is declared accurately.
- [ ] The meter is registered once and is not updated redundantly via active APIs.
- [ ] The source is not reset while the meter is still being exported.
- [ ] Instantaneous or decreasing values are represented with Gauge.
- [ ] Use a separate Timer or histogram if percentiles and distributions are needed.
- [ ] Unit tests confirm the meter reads source metrics accurately.
- [ ] Integration tests verify the exporter and backend receive the right metric type, unit, and reset behavior.

Function meters serve as a bridge between cumulative data already owned by another component and the Micrometer observability system. `FunctionCounter` reads a monotonic total; `FunctionTimer` reads count and total time. When choosing the right source, right unit, and right lifecycle, an application can export existing metrics without re-instrumenting individual events. When direct updates or per-observation analysis are needed, use active `Counter` and `Timer` meters.
