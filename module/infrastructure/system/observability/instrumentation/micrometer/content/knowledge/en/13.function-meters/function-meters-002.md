# FunctionCounter and the Requirement for a Non-Decreasing Count Function

Micrometer's `FunctionCounter` is used to track a cumulative counter that already exists in an application or another library. Instead of calling `increment()` on the meter, Micrometer invokes a reader function to fetch the data source's current value when collecting metrics.

The value returned by the reader function must be **non-decreasing over time within the lifecycle of the data source**. This is the most important contract of `FunctionCounter`. If a value can increase and then decrease—such as queue length or the number of open connections—that is current state and should be represented with a `Gauge`.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, this lesson helps you recognize when to use `FunctionCounter`, how to connect it to an existing counting source, how to guarantee monotonicity, and how to avoid errors when the source resets or changes its lifecycle.

## 1. What is FunctionCounter?

`FunctionCounter` is a type of function-tracking meter. It observes an object and calls a function to read that object's cumulative count. Micrometer does not own the increment operation; the source system remains responsible for updating the value.

For example, a cache library already tracks cumulative cache hits. Instead of copying that count into another counter, you can register a `FunctionCounter` so Micrometer reads the library's metric directly.

```java
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong cacheHits = new AtomicLong();

FunctionCounter.builder("app.cache.hits", cacheHits, value -> value.get())
        .description("Total number of cache hits")
        .register(registry);
```

When the cache records a hit, the data source increments the value:

```java
cacheHits.incrementAndGet();
```

Micrometer reads the current value of `cacheHits` on the next collection. If the source value is 125 at this scrape and 140 at the next scrape, FunctionCounter reports the corresponding cumulative values; the backend can calculate the rate of increase from the difference over time.

### 1.1. FunctionCounter is not a counter with an increment API

With a standard `Counter`, Micrometer manages the increment count:

```java
Counter requests = registry.counter("app.requests.completed");
requests.increment();
```

With `FunctionCounter`, Micrometer only observes a value from another source:

```java
FunctionCounter completed = FunctionCounter.builder(
        "app.requests.completed", externalStats, stats -> stats.completedCount())
        .register(registry);
```

Do not call `increment()` on FunctionCounter. The operation that increases the count must happen on the monitored data source. If the application does not have an existing cumulative source and the application itself controls where events occur, `Counter` is usually simpler and more appropriate.

## 2. Why must the count function be non-decreasing?

A counter represents the total number of events that have occurred within a lifecycle. Therefore, valid values can only stay the same or increase:

\[
f(t_2) \geq f(t_1) \quad \text{when } t_2 > t_1
\]

Examples of monotonic sources:

- Total cache hits since the process started.
- Total messages successfully processed since the worker started.
- Total bytes read from a cumulative statistics source.
- Total connections created since the client was initialized.

Examples of unsuitable values:

- In-flight requests: increases when a request arrives, decreases when it completes.
- Items currently in a queue: increases on enqueue, decreases on dequeue.
- Currently open connections: increases when opened, decreases when closed.
- Current memory in use: can increase or decrease.

Values in the second group represent current state and should use a `Gauge`. If you use them for a FunctionCounter, when the value decreases, the meter no longer honors the counter contract. The backend may interpret the drop as a counter reset or produce negative rates, depending on the system and query.

## 3. How do FunctionCounter, Counter, and Gauge differ?

| Criterion | `Counter` | `FunctionCounter` | `Gauge` |
| --- | --- | --- | --- |
| Meaning | Cumulative event total | Existing cumulative total in an external source | Current state value |
| Who updates the metric? | Application code calls `increment()` | Observed source object | State object is updated |
| What does Micrometer do? | Holds and increments the counter | Calls function to read cumulative value | Calls function to read current value |
| Allowed to decrease? | No | No | Can increase or decrease |
| Example | Number of orders created successfully | Total cache hits from a cache library | Number of in-flight requests |

Quick selection rule:

- Application needs to record each event itself: use `Counter`.
- Another library or object already keeps the cumulative total and provides a reader function: consider `FunctionCounter`.
- Value represents state that can increase or decrease: use `Gauge`.

Do not create a FunctionCounter just to wrap a Counter you already control. Adding a function-tracking layer brings no benefit if the data source is not an independent cumulative counter.

## 4. Registering FunctionCounter with an existing statistics source

The following example simulates a cache component with its own hit counter. `CacheStatistics` is the data source; `CacheMetrics` only connects that source to Micrometer.

```java
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.stereotype.Component;

@Component
final class CacheStatistics {
    private final AtomicLong hits = new AtomicLong();

    void recordHit() {
        hits.incrementAndGet();
    }

    double hitCount() {
        return hits.get();
    }
}

@Component
public class CacheMetrics {
    private final CacheStatistics statistics;

    public CacheMetrics(MeterRegistry registry, CacheStatistics statistics) {
        this.statistics = statistics;

        FunctionCounter.builder(
                        "app.cache.hits", statistics, CacheStatistics::hitCount)
                .description("Total number of cache hits")
                .register(registry);
    }
}
```

In a real Spring example, `CacheStatistics` needs to be created and managed as a bean or provided by the cache library. `CacheMetrics` holds a reference to the data source so it remains alive for as long as the meter needs to observe it.

When a cache hit occurs, the cache component calls `recordHit()`. Micrometer does not need to know where that event occurred; it simply reads the current total via `hitCount()` during metrics collection.

### 4.1. Using FunctionCounter with external libraries

If a library already provides a statistics object, prefer reading the library's official cumulative API. Illustrative example:

```java
FunctionCounter.builder(
        "app.client.responses",
        clientStatistics,
        stats -> stats.totalResponses())
    .description("Total responses reported by the client")
    .tag("client", "inventory")
    .register(registry);
```

Here, `totalResponses()` represents a hypothetical library API. Before using a real API, verify that the value is a cumulative total and is not decremented during the object's lifecycle. Do not pick a getter just because its name contains `count`; it might return a current quantity rather than a total event count.

## 5. Monotonicity and reset behavior

What matters is not just that the value usually increases, but that it does not decrease within the lifecycle scope that the backend treats as the same counter series.

Suppose a source returns:

| Time | Value | Valid for FunctionCounter? |
| --- | ---: | --- |
| 10:00 | 100 | Yes |
| 10:01 | 125 | Yes |
| 10:02 | 125 | Yes, the value may stay the same |
| 10:03 | 141 | Yes |
| 10:04 | 0 | No, the source decreased/reset |
| 10:05 | 8 | After the reset, the new number increases, but the source series violated monotonicity within the current lifecycle |

### 5.1. Resets on process restart

An in-memory cumulative counter normally starts over from 0 when the process restarts. With monitoring systems like Prometheus, a counter time series can drop when a process restarts; Prometheus has a mechanism to detect counter resets when computing `rate()` or `increase()`.

This is different from actively resetting the source to 0 while the same process and the same source are still running. You should not reset a FunctionCounter periodically, after each batch, or daily if the backend treats it as a single continuous counter.

If the source library can reset the count within the same lifecycle, look for another cumulative metric that does not reset, use an application-managed `Counter` to record the events, or choose a representation aligned with the actual semantics. Do not use FunctionCounter to track a value whose contract does not guarantee monotonicity.

### 5.2. Do not turn a counter into a windowed value

An API named something like `hitsLastMinute()` usually returns the hit count within a 1-minute window. This value increases when hits occur and decreases as old hits age out of the window. It is not a cumulative total and is unsuitable for FunctionCounter.

If you need the number of hits in a window, use a cumulative Counter and let the backend calculate `rate()` or `increase()` over the corresponding query range. If you need a pre-calculated windowed hit state maintained by the application, consider a Gauge and document its meaning clearly.

## 6. Return value and cost of the reader function

FunctionCounter is read when the registry collects metrics. The reader function should be fast, safe under concurrent access from multiple threads, and free of side effects.

Do:

- Read an atomic variable or a cumulative counter safely managed by the library.
- Use a getter with constant cost that performs no I/O.
- Return a cumulative numeric value in the same unit throughout the meter's lifecycle.
- Ensure the data source stays alive while the meter is registered.

Avoid:

- Querying a database or making HTTP calls inside the reader function.
- Recomputing totals by iterating over a large collection on every scrape.
- Returning a current count that can decrease.
- Resetting the source periodically.
- Using tags with dynamic IDs to distinguish individual objects.

If a library's getter performs synchronization or heavy computation, examine how the library updates statistics. It may be necessary to maintain a lightweight cumulative snapshot in the application instead of calling an expensive getter on every scrape.

### 6.1. Numeric values and precision

FunctionCounter reads values as floating-point `double`. For integer counters larger than the exact representation limit of `double` (around `2^53`), consecutive integers can no longer be represented exactly. For most typical application counters, this limit is not a practical issue; for systems with extremely large counts or very long runtimes, understand the representation limits and the backend's capabilities.

## 7. Managing the data source lifecycle

FunctionCounter tracks a source object. Ensure that object is kept alive for as long as metrics need to be collected. If the source is a field on a Spring-managed singleton bean, the lifecycle is usually straightforward.

```java
@Component
public class ClientMetrics {
    private final ClientStatistics statistics;

    public ClientMetrics(MeterRegistry registry, ClientStatistics statistics) {
        this.statistics = statistics;

        FunctionCounter.builder(
                        "app.client.completed",
                        this.statistics,
                        ClientStatistics::completedCount)
                .register(registry);
    }
}
```

`ClientStatistics` is an injected dependency held in a field. Avoid creating a temporary data source inside a constructor and dropping the reference after registering the meter. Micrometer function-tracking meters may hold a weak reference to the observed object; the application owner should keep a strong reference so the source is not unexpectedly reclaimed by the garbage collector.

If the data source is replaced on client reconnect or refresh, determine explicitly whether the meter should continue tracking the same cumulative counter. If the new source starts from 0 while the same name and tags are still treated as the same series, that constitutes a reset. You may need to manage meter lifecycle and identity appropriately rather than silently swapping the underlying object.

## 8. Testing FunctionCounter with SimpleMeterRegistry

A unit test can create a mock cumulative source, register a FunctionCounter, and verify the value read from the source at test time:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class FunctionCounterTest {
    @Test
    void readsMonotonicallyIncreasingSourceValue() {
        try (var registry = new SimpleMeterRegistry()) {
            AtomicLong source = new AtomicLong(10);

            FunctionCounter counter = FunctionCounter.builder(
                            "app.cache.hits", source, value -> value.get())
                    .register(registry);

            assertThat(counter.count()).isEqualTo(10.0);

            source.addAndGet(5);
            assertThat(counter.count()).isEqualTo(15.0);

            source.addAndGet(2);
            assertThat(counter.count()).isEqualTo(17.0);
        }
    }
}
```

The test verifies that the meter reads the latest source value without needing to call an increment method on FunctionCounter. The `AtomicLong` source only increases, satisfying the monotonicity contract.

Additional tests can be added at the adapter layer to confirm the library's getter returns a cumulative total rather than a current count or windowed metric. For sources updated by multiple threads, use a thread-safe data type supported by the library and verify that the value does not decrease unexpectedly.

Do not write tests that deliberately reset the source and expect FunctionCounter to behave like a gauge. Instead, test that the adapter only uses a source with cumulative semantics and document the library's reset conditions.

## 9. Reading FunctionCounter in Prometheus

With a Prometheus registry, FunctionCounter is exported as a counter following the registry's naming convention. For example, the meter `app.cache.hits` may be exported as:

```text
app_cache_hits_total
```

The actual name should be confirmed at the `/actuator/prometheus` endpoint, because the naming convention and registry version can affect the final name.

To view the average rate of increase per second over 5 minutes:

```promql
rate(app_cache_hits_total[5m])
```

To view the total increase in hits over 15 minutes:

```promql
increase(app_cache_hits_total[15m])
```

`rate()` and `increase()` are designed for cumulative counters and can handle counter resets caused by process restarts under Prometheus semantics. If the source decreases because the application resets it within the same lifecycle, the results can still be confusing; do not rely on the backend's reset handling as a substitute for FunctionCounter's monotonicity contract.

## 10. Common mistakes

- **Using FunctionCounter for values that can decrease:** in-flight requests or queue depth must be a Gauge.
- **Using FunctionCounter when no cumulative source already exists:** if the application controls the events itself, Counter is usually clearer.
- **Calling increment on FunctionCounter:** the meter only reads the source; update the source object instead.
- **Using a getter that returns a windowed metric:** windowed metrics can decrease as old samples expire.
- **Resetting the source within the same lifecycle:** breaks monotonicity and makes rate/increase hard to interpret.
- **Not keeping the source alive:** a reclaimed source can prevent the meter from reading the expected value.
- **Getter performing I/O:** slows down scrapes and puts extra load on databases or other services.
- **Attaching dynamic tags:** each ID creates another meter identity and causes cardinality to grow rapidly.
- **Confusing current values with cumulative totals:** a getter name containing `count` does not guarantee it is a monotonic counter.

## 11. Checklist for choosing and implementing FunctionCounter

- [ ] The data source already has a cumulative count value.
- [ ] The source value does not decrease during the meter's lifecycle.
- [ ] The getter returns a cumulative total, not current state or a windowed metric.
- [ ] If the application records events itself, using `Counter` directly has been considered.
- [ ] The data source is kept alive by a bean or an owner with a clear lifecycle.
- [ ] The getter is fast, thread-safe, and performs no I/O.
- [ ] Tags have finite and stable cardinality.
- [ ] Reset behavior when the process or source restarts is understood.
- [ ] Unit tests verify FunctionCounter reads the source value accurately using `SimpleMeterRegistry`.
- [ ] Export endpoints and backend queries use the actual exported counter name.

`FunctionCounter` is suitable when another component already owns a cumulative event total and Micrometer only needs to observe that value. The non-decreasing contract allows the backend to interpret the metric as a counter, compute growth rates, and detect resets properly. If the source value can decrease, choose a `Gauge`; if the application controls events directly, consider a standard `Counter`.
