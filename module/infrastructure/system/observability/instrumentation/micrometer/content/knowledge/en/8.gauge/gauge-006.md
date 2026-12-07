# Why a Gauge Becomes NaN or Disappears After Garbage Collection

A Gauge is used to observe a value at the moment the registry reads the meter. That value might be queue depth, open connection count, pending task count, or current cache size. Unlike a Counter, a Gauge does not accumulate events; it samples the state of an object or data source.

A common bug is a Gauge that works on startup but later returns `NaN`, stops producing data points, or disappears from dashboards. A characteristic cause in Micrometer is that the object observed by the Gauge no longer has a strong reference and is reclaimed by the garbage collector. This article explains Gauge reference lifecycles, how to keep objects alive for the proper duration, and how to distinguish garbage collection issues from other causes of `NaN`.

## 1. A Gauge Observes State at Read Time

A Micrometer Gauge is typically created from an object and a value-reading function:

~~~java
Gauge.builder("queue.depth", queue, Queue::size)
        .description("Number of pending jobs")
        .register(registry);
~~~

When the registry collects metrics, Micrometer calls `Queue::size` on the `queue` object to retrieve the current value. If the queue has 12 elements at scrape time, the Gauge reports 12. When the queue drops to 4, the next read reports 4.

A Gauge fits values that can rise or fall:

- Number of tasks waiting in a queue.
- Number of connections currently in use.
- Number of running requests.
- Number of elements currently in a cache or collection.
- Memory currently in use, if the measurement source provides the current value.

A Gauge is a sampling operation. If the queue spikes from 0 to 100 and drops back to 0 between two scrapes, the dashboard may never see the peak of 100. When you need to count total events or measure the distribution of occurrences, using a Counter or Timer is more appropriate.

## 2. Why Can the Object Observed by a Gauge Be Reclaimed by the Garbage Collector?

To avoid having the registry retain every measured object indefinitely, Micrometer's Gauge holds a **weak reference** to the observed object by default. A weak reference allows the garbage collector to reclaim the object when nothing else holds a strong reference to it.

This is intentional behavior: a long-lived registry should not accidentally keep alive every business object ever registered as a Gauge. However, it also means application code must manage the lifecycle of the observed object.

Error-prone example:

~~~java
Gauge.builder(
        "queue.depth",
        new AtomicInteger(0),
        AtomicInteger::get
).register(registry);
~~~

The new `AtomicInteger` is only passed in at registration time. After the expression completes, if no other strong reference holds this object, it can be collected. The Gauge may still remain in the registry, yet have no object left to read a value from. Micrometer returns `NaN` for that measurement.

Because garbage collection does not happen on a fixed schedule, the bug may not appear immediately. The application may export metrics normally at startup, and only after some time or under memory pressure start showing `NaN`. Running a quick test for a few seconds is not enough to prove a Gauge has a proper lifecycle.

## 3. Keeping the Observed Object Alive with a Strong Reference

The recommended approach is to store the state object in a field whose lifecycle is at least as long as the Gauge's lifecycle. In Spring Boot, a singleton component can hold an `AtomicInteger` and register the Gauge once in its constructor:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class QueueMetrics {
    private final AtomicInteger pendingJobs = new AtomicInteger();

    public QueueMetrics(MeterRegistry registry) {
        Gauge.builder("queue.pending", pendingJobs, AtomicInteger::get)
                .description("Number of jobs waiting to be processed")
                .baseUnit("jobs")
                .register(registry);
    }

    public void jobEnqueued() {
        pendingJobs.incrementAndGet();
    }

    public void jobDequeued() {
        pendingJobs.updateAndGet(current -> Math.max(0, current - 1));
    }
}
~~~

Here `QueueMetrics` is a Spring singleton and holds `pendingJobs` in a `final` field. The Gauge holds a weak reference to the `AtomicInteger`, while the component retains a strong reference. Consequently, the object continues to exist while the component is alive, and the Gauge can read the new value on every scrape.

If the actual state lives in a collection, store that collection itself in a field:

~~~java
private final Queue<Job> pendingJobs = new ConcurrentLinkedQueue<>();

public QueueMetrics(MeterRegistry registry) {
    Gauge.builder("queue.pending", pendingJobs, Queue::size)
            .description("Number of jobs waiting in queue")
            .register(registry);
}
~~~

When adding or taking jobs from the queue, the Gauge reads the current size directly. There is no need to create a new object for each update.

Principles to follow:

- The observed object must have a clear owner in the application.
- The object's lifetime must cover the desired lifetime of the Gauge.
- Register the Gauge once when initializing the component or creating a resource with a well-defined lifecycle.
- Update state inside the object; do not create a new Gauge per request.
- When a resource ends its lifecycle, remove the corresponding meter if needed and manage re-registration deliberately.

## 4. Using strongReference(true) Only When Truly Needed

Micrometer's `Gauge.Builder` has a `strongReference(true)` option so the Gauge holds a strong reference to the observed object:

~~~java
Gauge.builder("queue.depth", temporaryState, QueueState::depth)
        .strongReference(true)
        .register(registry);
~~~

With this option, the registry keeps the object alive through the Gauge. It can be useful when the object's lifecycle is managed by the registry or when a reference cannot be kept in another component.

However, do not use `strongReference(true)` as a default fix for every Gauge. The registry usually outlives business objects. If the Gauge holds a strong reference to the object, the object and the entire object graph it references may never be collected. Registering many Gauges for short-lived objects can cause memory growth and create a memory leak.

Prefer storing the object in a field of the component or resource owner. Only enable `strongReference(true)` when you have clearly determined that the registry must own the object's lifecycle and have a plan to remove the meter when the resource ends.

## 5. NaN Can Come from the Measurement Source, Not Just Garbage Collection

`NaN` (Not a Number) is a special floating-point value. When a Gauge reports `NaN`, check both the observed object and the value-computing function.

### Object Has Been Collected

This is the common case with weak references: the object has no strong reference remaining, is reclaimed by GC, and the Gauge cannot sample it. Check whether the object is held in a field, singleton bean, cache, or living resource owner.

### Measurement Function Intentionally Returns NaN

For example, a Gauge calculating a percentage ratio:

~~~java
Gauge.builder("cache.hit.ratio", cacheStats, stats -> {
    long total = stats.hits() + stats.misses();
    return total == 0
            ? Double.NaN
            : (double) stats.hits() / total;
}).register(registry);
~~~

Here `NaN` is returned intentionally by the measurement function when there have been no accesses yet. This is not evidence that the object was GC'd. If business requirements treat the no-data state as 0%, you can return `0.0`; if you want to represent undefined, standardize how the backend and dashboards handle `NaN`.

Do not mechanically replace every `NaN` with `0`. The value `0` means a measurement was taken and the actual state equals `0`; `NaN` means there is no valid numeric result. These two states carry different meanings.

### Calculations Producing Invalid Values

Division by zero, arithmetic on uninitialized data, or an invalid sentinel can produce `NaN` or infinity. Check the logic of the `ToDoubleFunction` and the source data before returning a value.

### Callback Cannot Read Valid State

If the reader function depends on a closed resource, a replaced object, or unready data, the result may not reflect actual state. Clearly define valid states, initialization timing, and behavior when the resource stops operating.

## 6. Distinguishing NaN, Disappearing Time Series, and Failed Scrapes

Seeing a blank panel does not definitively mean the object was GC'd. Distinguish the following cases:

| Symptom | Possible cause | How to verify |
|---|---|---|
| Metric still exists but value is `NaN` | Gauge object was GC'd or measurement function returned `NaN` | Check object lifecycle and callback logic |
| Metric disappears from query results | Meter not registered, exporter drops the value, series became stale, or query filters incorrectly | Check the export endpoint and query the backend directly |
| Multiple metrics disappear together | Scrape/export failed, application stopped, or endpoint is unreachable | Check target status, logs, and connectivity |
| Gauge has a steady value of 0 | Object still exists and reader returns 0, or actual state is 0 | Cross-check with application state |
| Gauge changes inaccurately compared to reality | Observing an old object, updating the wrong source, or callback miscalculates | Check the captured object and update sites |

In Micrometer, a collected object can turn a Gauge measurement into `NaN`. Depending on the registry, exporter, and backend, `NaN` may be exported as-is, treated as an invalid sample, or omitted from data points displayed by dashboards. Therefore, check the metrics endpoint and backend before drawing conclusions.

With Prometheus, check scrape status separately using:

~~~promql
up{job="checkout-service"}
~~~

If `up` equals 0 or the target is DOWN, investigate scraping, networking, or the endpoint. If `up` equals 1 yet the Gauge has value `NaN`, scraping succeeded and the issue may lie in the object or measurement function. Querying the Gauge series directly helps separate source data from panel configuration.

## 7. Do Not Arbitrarily Replace the Observed Object

Another bug occurs when application code replaces the state object after the Gauge is registered:

~~~java
private QueueState state = new QueueState();

public void resetState() {
    state = new QueueState();
}
~~~

If the Gauge was created with the initial `state` object, it continues observing that object. Reassigning the `state` field to a new object does not automatically switch the Gauge to the new object. The old object may be GC'd, turning the Gauge into `NaN`; the new object is not tracked by the old Gauge.

There are two better designs:

**Keep a stable object and update its contents.** For example, keep an `AtomicInteger` or a `QueueState` with mutable fields and mutate values inside. This is usually the simplest option for a service's state.

**Explicitly manage meter lifecycle when a resource is genuinely replaced.** When the old resource ends, remove the old meter with `registry.remove(meter)` if needed, then register a new Gauge for the new resource. Synchronize the replacement operation and avoid creating large numbers of series with unbounded tags.

Note that a registry typically identifies meters by name and tag set. Re-registering a Gauge with the same name and tags should not be treated as replacing the observed object. Keep the object stable or follow an explicit remove/register procedure.

## 8. Testing Gauge and Object Lifecycle

You can use `SimpleMeterRegistry` to confirm that a Gauge reads new state from a strongly referenced object:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class QueueGaugeTest {

    @Test
    void readsTheCurrentValueFromTheObservedObject() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        AtomicInteger pendingJobs = new AtomicInteger(2);

        Gauge gauge = Gauge.builder(
                "queue.pending",
                pendingJobs,
                AtomicInteger::get
        ).register(registry);

        assertThat(gauge.value()).isEqualTo(2.0);

        pendingJobs.set(5);
        assertThat(gauge.value()).isEqualTo(5.0);

        registry.close();
    }
}
~~~

The test keeps `pendingJobs` in a local variable for the duration of the test, so the object still has a strong reference. The test also proves the Gauge reads the current value rather than storing a copy at registration time.

Do not write unit tests that rely on calling `System.gc()` and expect the object to definitely be collected. GC timing is non-deterministic; `System.gc()` is only a hint to the JVM. Such tests tend to be flaky across environments. Instead:

- Test that the callback returns the right value when state changes.
- Separately test logic returning `NaN` when state is undefined, if that is the intended convention.
- Keep the object alive in tests to check normal Gauge behavior.
- Use heap inspection or controlled integration tests when investigating real object lifecycles.
- Check the export endpoint after the application has run long enough and experienced GC activity.

## 9. Diagnostic Procedure When a Gauge Becomes NaN or Disappears

When encountering the issue, follow this order to isolate the cause:

1. **Check scrape/export.** With Prometheus, see if the target is UP. With OTLP, inspect exporter and Collector logs. If an entire group of metrics disappears together, start with connectivity and the process.
2. **Check the metrics endpoint.** Look for the exact Gauge name, tags, and exported value. Determine whether the meter is missing, has value `NaN`, or still has a valid number.
3. **Check the observed object.** Identify which object was passed to `Gauge.builder`; locate a strong reference in a bean, field, or resource owner.
4. **Check lifecycle.** Look for temporary object creation, field reassignment, collection clearing, resource closing, or scope termination that leaves the old object unretained.
5. **Check the callback.** Read the `ToDoubleFunction`, checking for zero denominators, uninitialized values, and edge states.
6. **Check duplicate registration.** Confirm the same name and tags are not re-registered with a different object expecting the registry to swap references automatically.
7. **Cross-check backend and dashboard.** If the endpoint has valid numbers yet the panel is blank, check the query, tag filters, time range, and how the backend handles `NaN`.

## 10. Checklist for a Stable Gauge Lifecycle

Before putting a Gauge into production, verify:

- The observed object has a clear owner and is kept alive for the entire period measurement is needed.
- No temporary object is passed without holding a strong reference.
- The Gauge is registered once and state is updated on the same object.
- `strongReference(true)` is used only when deliberately accepting that the registry keeps the object alive.
- The measurement function does not unintentionally produce `NaN` or infinity.
- The value `0` and an undefined state are clearly distinguished.
- Tests verify the Gauge reads updated state.
- Export endpoint, backend, and dashboards are verified independently.

A Gauge is only useful when the object it observes still exists and the measurement function returns a meaningful value. Keeping the object lifecycle stable, registering the meter exactly once, and checking both the callback and the metrics export path will prevent `NaN` bugs or data gaps after garbage collection.
