# Implementing bindTo with Controlled Names, Tags, and Observed Objects

`MeterBinder` is Micrometer's extension point for grouping the registration of a related set of meters into a single component. The interface defines the `bindTo(MeterRegistry registry)` method; when called, the binder registers Counters, Gauges, Timers, or other meters into the passed-in registry.

A well-designed binder describes the measurements of a specific component or state source. It uses stable names, tags with controlled value sets, and observed objects with an appropriate lifecycle. For a Gauge or FunctionCounter, the binder typically keeps a reference to the data source and registers a reader function on that source. When state changes, the application updates the data source itself; it does not register a new meter on every change.

In Spring Boot, beans implementing `MeterBinder` are automatically bound to the application-managed MeterRegistries. In a standalone Micrometer application, you must call `bindTo(registry)` on the registry you intend to use. The `bindTo` method accepts a registry as a parameter so the same binder can register meters into multiple different registries.

## 1. What problem does MeterBinder solve?

A component such as a cache, queue, or connection pool may require multiple measurements:

- A Gauge for the current number of elements.
- A FunctionCounter for total cumulative evictions or errors from a data source.
- A Timer for the duration of an operation.
- A Counter for events actively recorded by the component.

If each service registers these meters individually, names, tags, and measurement logic can become duplicated or inconsistent. `MeterBinder` consolidates the declarations in one place, allowing business code to focus on component behavior.

A binder typically has three responsibilities:

1. Receives a data source or state object to observe.
2. Registers meters with appropriate names, tags, descriptions, and units inside `bindTo`.
3. Allows the component owning the state to update the data over the application lifecycle.

A binder is neither a new registry nor a place to store metrics history. It simply connects the application's data sources to the meters in the registry.

## 2. Structure of MeterBinder

The interface resides in the `io.micrometer.core.instrument.binder` package:

~~~java
package io.micrometer.core.instrument.binder;

import io.micrometer.core.instrument.MeterRegistry;

public interface MeterBinder {
    void bindTo(MeterRegistry registry);
}
~~~

An implementation receives a registry and registers meters:

~~~java
final class ApplicationMetrics implements MeterBinder {
    @Override
    public void bindTo(MeterRegistry registry) {
        registry.counter("application.events");
    }
}
~~~

This example only illustrates the contract. In a real application, a binder should register meaningful meters tied to the state or behavior of a specific component.

Do not hold a global registry inside the binder. Use the `registry` parameter of `bindTo` to register meters into the exact registry requested by the framework or application.

## 3. Designing Meter Names and Tags

Meter names should describe the quantity or state and remain stable across deployments. The common convention is lowercase, dot-separated segments:

| Meter name | Meaning |
|---|---|
| `cache.entries` | Current number of entries in the cache |
| `cache.evictions` | Total number of times entries were evicted from the cache |
| `queue.depth` | Current number of waiting items |
| `worker.active` | Number of active workers |
| `connection.pool.active` | Number of connections currently in use |

Tags represent classification dimensions of the same quantity. For example, a binder can add `cache=catalog` or `pool=primary` if the value set is predetermined.

~~~java
Gauge.builder("cache.entries", cacheState, CacheState::entryCount)
        .tag("cache", "catalog")
        .description("Current number of entries in the catalog cache")
        .register(registry);
~~~

Do not put the following values into metric names or tags:

- Cache keys, user IDs, order IDs, or request IDs.
- File names or URLs with dynamic paths/queries.
- Exception messages or queries with interpolated parameters.
- Timestamps or UUIDs generated per run.

These values can create a new meter ID for every object or request, causing cardinality to grow unboundedly. If you need granular identifiers for investigation, use logs or traces; metrics should aggregate along stable dimensions.

## 4. Choosing the Right Meter Type for the Data Source

MeterBinder does not choose the meter type for the designer. You must choose based on semantics:

| Requirement | Appropriate meter | Reason |
|---|---|---|
| Current number of items in a queue | Gauge | State that can increase or decrease |
| Total cache evictions | Counter or FunctionCounter | Cumulative event, non-decreasing |
| Duration of a cache load | Timer | Measures a completed operation |
| Currently running cache loads and their elapsed duration | LongTaskTimer | Observes in-progress tasks |
| Payload size distribution | DistributionSummary | Non-time numeric quantity |

With a Counter, the application actively calls `increment()` when an event occurs. A FunctionCounter observes an external cumulative numeric source, such as total cache evictions. Do not use a FunctionCounter for a value that can decrease; this meter type requires a data source with monotonically cumulative semantics.

A Gauge represents a snapshot at collection time. Do not use a Gauge to count total events, and do not use a Counter to represent the current number of items.

## 5. Example: Binding a Gauge and FunctionCounter from a State Object

Suppose the application has a catalog cache. The component needs to track the current number of entries and total evictions. First, create a long-lived state object:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;

final class CacheState {
    private final AtomicInteger entries = new AtomicInteger();
    private final LongAdder evictions = new LongAdder();

    int entryCount() {
        return entries.get();
    }

    long evictionCount() {
        return evictions.sum();
    }

    void entryAdded() {
        entries.incrementAndGet();
    }

    void entryRemoved() {
        entries.updateAndGet(value -> Math.max(0, value - 1));
    }

    void recordEviction() {
        evictions.increment();
    }
}
~~~

Next, the binder registers meters backed by this exact object:

~~~java
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;

final class CacheMetrics implements MeterBinder {
    private final CacheState state;

    CacheMetrics(CacheState state) {
        this.state = state;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder("cache.entries", state, CacheState::entryCount)
                .tag("cache", "catalog")
                .description("Current number of catalog cache entries")
                .register(registry);

        FunctionCounter.builder(
                        "cache.evictions",
                        state,
                        CacheState::evictionCount)
                .tag("cache", "catalog")
                .description("Total number of catalog cache evictions")
                .register(registry);
    }
}
~~~

When the cache changes, the application updates `CacheState`:

~~~java
state.entryAdded();
state.recordEviction();
~~~

The Gauge reads `entryCount()` whenever it is sampled. The FunctionCounter reads the cumulative eviction total. The binder only registers the meters; it does not need to re-run `bindTo` after each state change.

A Micrometer Gauge typically holds a weak reference to the observed object. In this example, `CacheMetrics` holds `CacheState` in a field, and the bean owning the binder has application lifetime. Thus, the data source retains a strong reference for the entire duration it needs to be measured.

## 6. Why Does bindTo Take MeterRegistry as a Parameter?

An application may have multiple registries, for instance one registry exporting to Prometheus and another exporting to a different backend. The same binder can be invoked with each registry to register the corresponding meters.

This leads to two principles:

- The binder holds the data source and naming/tagging rules; the specific registry is passed in when binding.
- Do not store a Counter, Gauge, or Timer registered in the first registry in a field and reuse it for another registry.

Example to avoid:

~~~java
final class BadMetricsBinder implements MeterBinder {
    private Counter counter;

    @Override
    public void bindTo(MeterRegistry registry) {
        if (counter == null) {
            counter = registry.counter("jobs.completed");
        }
    }
}
~~~

If the binder is bound to a second registry, the `counter` field still points to the meter of the first registry. Subsequent operations may update only one backend.

For meters backed by directly updated state like Gauge or FunctionCounter, let the binder register them into each registry using the shared data source. For Counters/Timers that must be called from business paths, design per-registry meter access or use the appropriate registry/composite mechanism; do not keep a single registry-specific meter in a singleton binder and assume every registry receives the measurements.

## 7. Integrating MeterBinder with Spring Boot

In a Spring Boot application with Actuator and Micrometer, beans implementing `MeterBinder` are automatically bound by the framework to the context-managed MeterRegistries. You can declare the binder as a bean:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CacheMetricsConfiguration {
    @Bean
    CacheState cacheState() {
        return new CacheState();
    }

    @Bean
    CacheMetrics cacheMetrics(CacheState state) {
        return new CacheMetrics(state);
    }
}
~~~

Spring Boot detects the `CacheMetrics` bean and calls `bindTo(registry)` when configuring the registry. The application does not need to call `cacheMetrics.bindTo(registry)` again when using this automatic mechanism.

Micrometer-provided binders are also used by Spring Boot to collect platform metrics, such as JVM, operating system, executor, or cache information depending on dependencies and configuration. Enable only the binders you need and inspect the exported tags.

If you are not using Spring Boot, you can register manually:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
CacheState state = new CacheState();
CacheMetrics binder = new CacheMetrics(state);

binder.bindTo(registry);
~~~

The application must manage the registry lifecycle manually if the registry holds resources that need to be released.

## 8. Configuring Common Tags and MeterFilter

Common tags apply shared dimensions such as `application` or `environment` to meters in a registry. Configuration should take place before binders register meters:

~~~java
registry.config().commonTags(
        "application", "catalog-service",
        "environment", "production"
);

cacheMetrics.bindTo(registry);
~~~

Common tags must be stable and have a small number of values. Do not use arbitrary request IDs, customer IDs, or tenant IDs as common tags.

`MeterFilter` can restrict or deny meters by name/tag upon registration. For example:

~~~java
registry.config().meterFilter(
        MeterFilter.denyNameStartsWith("debug.")
);
~~~

If a filter denies a meter registered by a binder, that meter will not appear as expected. When investigating missing metrics, check the binder, `MeterFilter`, naming convention, and registry exporter.

## 9. Binding Multiple Related Meters

A single binder can register multiple meters belonging to the same component. For example, an executor binder can register:

- A Gauge for the number of active tasks.
- A Gauge for the queue size.
- A Gauge for the current number of threads.
- A FunctionCounter for the total number of completed tasks if the data source exposes a cumulative counter.

The meters should share a consistent tagging convention, such as `executor=reporting`, so dashboards can filter for the same component. Each name still needs to represent a single well-defined quantity.

Do not turn a single binder into the registration point for every metric in the entire application. Split binders by component or data source, such as `CacheMetrics`, `QueueMetrics`, and `WorkerPoolMetrics`. This structure helps readers identify where state is owned and where measurements are declared.

## 10. A Binder Can Be Bound to Multiple Registries

Because `bindTo` takes a registry as a parameter, the same binder can serve multiple registries. Each registry manages its own meters, even though they all read from the same state object.

~~~java
CacheState state = new CacheState();
CacheMetrics binder = new CacheMetrics(state);

SimpleMeterRegistry first = new SimpleMeterRegistry();
SimpleMeterRegistry second = new SimpleMeterRegistry();

binder.bindTo(first);
binder.bindTo(second);

state.entryAdded();
~~~

When each registry polls its meters, the Gauge in both registries reads from the same `CacheState`. This is well suited for shareable state data sources.

Not every binder implementation is automatically safe to bind multiple times. Avoid side effects inside `bindTo`, avoid mutating business state during meter registration, and do not assume `bindTo` is called only once across the entire application. If a binder creates listeners or callbacks, listener registration and deregistration must follow an appropriate lifecycle.

## 11. Testing MeterBinder

You can use `SimpleMeterRegistry` to verify that a binder registers the right meter names, tags, and types:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class CacheMetricsTest {
    @Test
    void bindsGaugeAndFunctionCounterToRegistry() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        CacheState state = new CacheState();
        CacheMetrics binder = new CacheMetrics(state);

        binder.bindTo(registry);

        state.entryAdded();
        state.entryAdded();
        state.recordEviction();

        assertThat(registry.get("cache.entries")
                .tag("cache", "catalog")
                .gauge()
                .value()).isEqualTo(2.0);

        assertThat(registry.get("cache.evictions")
                .tag("cache", "catalog")
                .functionCounter()
                .count()).isEqualTo(1.0);
    }
}
~~~

This test verifies that the Gauge reads the updated state from the same object and the FunctionCounter reflects the cumulative event total.

You should also check:

1. The binder registers all expected meters.
2. Names, tags, descriptions, and units follow conventions.
3. The data source retains a strong reference throughout the measurement lifetime.
4. FunctionCounter does not decrease and is not used for state sources that can drop.
5. The same binder can be bound to two registries if required by the application.
6. `MeterFilter` and common tags do not unexpectedly drop or alter meters.

`SimpleMeterRegistry` is suitable for unit tests, but it does not verify backend formatting. For Prometheus or other registries, write integration tests to verify the scrape endpoint or exported output.

## 12. Common Pitfalls

**Registering meters on every execution.** A binder should register meters in `bindTo`; updating state or recording measurements happens on the business path. Do not call `bindTo` again after every event.

**Storing the first registry's meter in a field and using it for every registry.** Meters belong to a specific registry. Register meters into the current registry parameter, or design per-registry reference management.

**Using unbounded dynamic names and tags.** Each name/tag combination can create a time series. Choose a finite set of values and normalize them before registration.

**Using a Gauge for cumulative event counts.** A Gauge reads current state. Use a Counter or FunctionCounter for total events depending on the data source.

**Using a FunctionCounter for a source that can decrease.** FunctionCounter assumes monotonically cumulative values. Use a Gauge if the value represents state that can go up or down.

**Not keeping the Gauge's observed object alive.** A Gauge may hold a weak reference; if the object is reclaimed, measurements can become NaN. The binder or state-owning component must retain a strong reference.

**Calling bindTo manually in Spring Boot when the binder is already a bean.** Spring Boot automatically binds `MeterBinder` beans. Calling it manually as well can cause redundant registration or make the configuration flow confusing.

**Placing business side effects inside bindTo.** Binding should only register instrumentation. Do not warm caches, open business connections, or mutate application state when the framework binds meters.

## 13. MeterBinder Design Checklist

Before introducing a binder into an application, verify:

- [ ] The binder groups meters belonging to the same component or data source.
- [ ] `bindTo` registers meters into the exact registry passed in.
- [ ] Meter names are stable and accurately describe the measured quantity.
- [ ] Tags are fixed, have a finite value set, and contain no dynamic IDs.
- [ ] Meter types match semantics: Gauge for state, Counter/FunctionCounter for cumulative events, Timer for durations.
- [ ] Objects observed by Gauges have a sufficient lifetime and hold a strong reference.
- [ ] FunctionCounters read non-decreasing cumulative sources.
- [ ] The binder does not store a meter from one registry to use with another registry.
- [ ] Spring Boot automatically binds `MeterBinder` beans; do not invoke manually again without reason.
- [ ] Unit tests verify meters, tags, and values after state changes.
- [ ] Exporter tests are included if backend format verification is needed.

## 14. Conclusion

`MeterBinder` encapsulates the registration of a component's meters inside the `bindTo(MeterRegistry)` method. A binder should hold data sources with an appropriate lifecycle, register meters with stable names and tags, and then let the application update data sources or record events through the proper APIs.

In Spring Boot, declare the binder as a bean so the framework binds it to the registry automatically. In standalone applications, call `bindTo` for each registry you need to use. Design binders to be independent of any specific registry, control cardinality, retain references to Gauge objects, and test both registration and measurement reading behavior. This organization yields consistent instrumentation that scales cleanly as an application adds more components or metrics backends.

## References

- [Micrometer – Meter Binders](https://docs.micrometer.io/micrometer/reference/concepts/meter-binders.html)
- [Micrometer – Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html)
- [Micrometer – Function Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html)
- [Spring Boot – Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
