# Weak References and the Responsibility to Keep Objects Alive

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, `Gauge` is used to read a value that can change over time, such as queue length, open connection count, or pending task count. Micrometer typically holds a **weak reference** to the object the gauge observes. Consequently, registering a gauge does not mean the registry will keep that object alive in memory.

If the application has no remaining strong references to the object, the garbage collector (GC) can reclaim it. When that happens, the gauge can no longer read a value and typically returns `NaN` when sampled. The responsibility of keeping the object alive belongs to the application: the observed object needs a lifecycle aligned with the meter's lifecycle.

## 1. A Gauge Observes an Object Rather Than Accumulating Events

A gauge consists of a meter identifier and a way to read a value from the registered object. For example, an `AtomicInteger` can represent the number of pending tasks:

```java
import io.micrometer.core.instrument.Gauge;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger pendingTasks = new AtomicInteger(2);

Gauge.builder("worker.queue.depth", pendingTasks, AtomicInteger::get)
    .register(registry);

pendingTasks.incrementAndGet();
pendingTasks.addAndGet(2);
```

When the registry retrieves metrics, `AtomicInteger::get` reads the current value. After the updates above, the gauge returns 5 if the object is still alive. Micrometer does not receive a "set gauge to 5" command to store an independent value; it invokes the reader function on the observed object.

This characteristic fits states that can rise and fall:

- Number of elements currently in a queue.
- Number of connections currently in use.
- Number of running tasks.
- Current size of a cache or collection.
- Amount of memory currently in use, if the reading source is meaningful and has reasonable cost.

If you need to count how many times an event occurred, use `Counter`. If you need to measure duration, use `Timer`. A Gauge answers the question "what is the current value?" rather than storing every value that ever appeared.

## 2. Why Micrometer Uses Weak References

A registry typically lives for the entire lifecycle of the application. If every gauge held a strong reference to its observed object, the registry could unintentionally retain objects that the rest of the application has stopped using. This could prevent the GC from reclaiming objects and cause unintended memory retention.

Therefore, a gauge typically holds a `WeakReference` to the source object. Weak references allow the GC to reclaim the object when nothing else holds a strong reference to it. The registry still keeps the meter and the meter's identity, but does not necessarily keep the source object alive.

```mermaid
flowchart TD
    A[MeterRegistry] -->|holds meter| B[Gauge]
    B -->|WeakReference| C[Source object]
    D[Spring bean or application component] -->|strong reference| C
    E[GC] -->|reclaims only when no strong reference remains| C
```

In the diagram, `MeterRegistry` can continue holding `Gauge`, while the source object is kept alive by a field in a bean. When the bean or managing component ends its lifecycle and no other strong references remain, the object can be reclaimed by the GC; the gauge then has no value left to read.

When the weak reference has been cleared because the object was reclaimed, the gauge typically returns `NaN`. It does not automatically turn into 0, because 0 means the application measured an empty state, whereas `NaN` indicates the data source can no longer be read. Backends or dashboards may handle this value in their own ways, so `NaN` should not be interpreted as an empty queue.

## 3. Common Mistake: Registering Only a Local Object

The following example carries a lifecycle risk:

```java
void registerQueueGauge(MeterRegistry registry) {
    AtomicInteger queueDepth = new AtomicInteger(4);

    Gauge.builder("worker.queue.depth", queueDepth, AtomicInteger::get)
        .register(registry);
}
```

After the method finishes, if no other strong reference points to `queueDepth`, the object becomes eligible for GC reclamation. The gauge remaining in the registry does not guarantee the source object is still alive. When GC runs is non-deterministic; the metric may work for a while and then switch to `NaN`.

A similar risk occurs when passing a newly created object inline:

```java
Gauge.builder(
        "worker.queue.depth",
        new AtomicInteger(4),
        AtomicInteger::get)
    .register(registry);
```

Without storing the object elsewhere, the application has no strong reference to sustain its lifecycle. Do not rely on the GC not having run yet to conclude a gauge is registered properly.

## 4. Keeping the Source Object in a Long-Lived Bean

In a Spring Boot application, the standard approach is to store the observed object in a field of a bean with a sufficiently long lifecycle. The Spring `ApplicationContext` keeps singleton beans alive while the application runs; the bean's field provides a strong reference to the source object.

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.concurrent.atomic.AtomicInteger;

@Component
public class QueueMetrics {
    private final AtomicInteger queueDepth = new AtomicInteger();

    public QueueMetrics(MeterRegistry registry) {
        Gauge.builder(
                "worker.queue.depth",
                queueDepth,
                AtomicInteger::get)
            .description("Number of tasks waiting in the worker queue")
            .register(registry);
    }

    public void taskEnqueued() {
        queueDepth.incrementAndGet();
    }

    public void taskDequeued() {
        queueDepth.updateAndGet(current -> Math.max(0, current - 1));
    }
}
```

Here there are two distinct reference relationships:

1. `MeterRegistry` manages the meter and gauge.
2. The `QueueMetrics` bean holds `queueDepth` via a `final` field, ensuring the object retains a strong reference as long as the bean is alive.

When the queue changes, the application updates the same `queueDepth` object. Do not create a new `AtomicInteger` on every enqueue/dequeue, because the gauge still observes the object originally registered.

If the actual data source is a queue or collection, keep that collection itself in the queue-managing component and register the gauge on that collection:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;

@Component
public class PendingOrderQueue {
    private final Queue<Order> queue = new ConcurrentLinkedQueue<>();

    public PendingOrderQueue(MeterRegistry registry) {
        Gauge.builder("orders.queue.depth", queue, Queue::size)
            .description("Number of orders waiting for processing")
            .register(registry);
    }

    public void enqueue(Order order) {
        queue.add(order);
    }

    public Order poll() {
        return queue.poll();
    }
}
```

The bean keeps `queue` alive and all operations update the same queue. This example only illustrates object lifecycle; real applications must choose a queue structure and synchronization mechanism suited to processing requirements.

## 5. When to Use strongReference(true)

In Micrometer versions that support it, the gauge builder has a `strongReference(true)` option to instruct the meter to keep a strong reference to the observed object:

```java
Gauge.builder("worker.queue.depth", queueDepth, AtomicInteger::get)
    .strongReference(true)
    .register(registry);
```

When using this option, the object is retained by the gauge through the meter and cannot be reclaimed by the GC simply because the application dropped other references. Check the API of the Micrometer version your project uses before applying it, as availability and configuration depend on the version.

A strong reference is useful when the object lifecycle is designed to be tied to the meter lifecycle and having the registry retain the object is intentional. However, it can also extend the object's lifecycle longer than expected. If the registry is long-lived while the object ought to be freed after a task, a strong reference can increase retained memory.

In Spring applications, it is usually easier to manage if the bean or state-owning component holds the source object in a field. Only enable `strongReference(true)` when you want the registry to directly take responsibility for keeping the object alive and understand the registry/meter lifecycle.

## 6. Repeated Registration Does Not Replace the Observed Object

Meters are identified by name and tags within the same registry. If a gauge is already registered, a subsequent call with the same name and tags returns the existing gauge. It does not replace that gauge's source object.

```java
AtomicInteger firstQueue = new AtomicInteger(2);
AtomicInteger secondQueue = new AtomicInteger(9);

Gauge first = Gauge.builder(
        "worker.queue.depth", firstQueue, AtomicInteger::get)
    .register(registry);

Gauge second = Gauge.builder(
        "worker.queue.depth", secondQueue, AtomicInteger::get)
    .register(registry);
```

Both builders have the same name and default tags, so `second` reuses the already registered gauge. The gauge still observes `firstQueue`; registering `secondQueue` does not switch the reading source to the second object.

If you need to switch to a different state source, design a clear meter lifecycle: use a stable object and update its contents, or actively manage removing the old meter and registering a new meter when the identity truly changes. Do not use repeated registration as a mechanism to update a gauge's source.

## 7. The Object Must Live at Least as Long as Observation Is Needed

The lifecycle of the source object must cover the entire period during which the monitoring system can read the gauge. Consider the following cases:

| Gauge source | Lifecycle risk | Appropriate organization |
| --- | --- | --- |
| Local `AtomicInteger` in a method | No strong reference remains after the method returns | Move to a field of a state-managing bean |
| Temporary queue/collection | Object may be GC'd after work completes | Register gauge on a collection that lives with the queue manager |
| Singleton cache | Usually lives with `ApplicationContext` | Store cache in a bean field and measure current size |
| Per-request object | Once the request ends, the object may no longer be needed | Do not register a global gauge per request; use `Timer`/`Counter` or tracing as appropriate |
| Per-tenant/job object | Many objects may exist and end independently | Consider meter count, timely meter removal, and tag cardinality |

Do not create a gauge per request merely to observe a transient value. Gauges are designed to sample the state of a living object; for single-shot measurements, `Timer` or `DistributionSummary` is usually more appropriate.

## 8. The Gauge Reader Function Should Be Lightweight and Safe

The reader function is called when the registry samples or an exporter collects metrics. Therefore, the reader function should:

- Be fast, non-blocking, and avoid calling remote services.
- Produce no side effects or alter business state.
- Be safe when invoked concurrently with threads updating the object.
- Return a numeric value with clear meaning and consistent units.

For example, reading an `AtomicInteger` is a lightweight operation:

```java
Gauge.builder("worker.queue.depth", queueDepth, AtomicInteger::get)
    .register(registry);
```

Do not call a database or HTTP API inside a gauge reader function to fetch metrics. A single scrape may read many meters; if each gauge triggers an I/O query, the metrics endpoint will slow down, cause backpressure on the system, and potentially cause metric collection to fail.

With concurrent collections, choose structures with thread-safe reading mechanisms. A gauge value is a point-in-time snapshot at read time; it does not necessarily reflect an atomically consistent transactional state across multiple related objects.

## 9. Testing Gauge Lifecycle and Values

Unit tests should verify that the gauge reads the same source object and reflects updates to the object while it remains kept alive:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;

class QueueGaugeTest {
    @Test
    void readsCurrentValueFromTheSameSourceObject() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        AtomicInteger queueDepth = new AtomicInteger(2);

        Gauge.builder("worker.queue.depth", queueDepth, AtomicInteger::get)
            .register(registry);

        assertEquals(2.0, registry.get("worker.queue.depth")
            .gauge().value());

        queueDepth.set(7);

        assertEquals(7.0, registry.get("worker.queue.depth")
            .gauge().value());
    }
}
```

The test keeps the `queueDepth` variable in method scope and verifies that the gauge reads the current value. This is a test of observation behavior, not a GC test.

Do not write tests that rely on `System.gc()` to assert the exact moment an object is reclaimed. GC is not guaranteed to run immediately upon that call; reclamation timing depends on the JVM, memory, and reachability. Such tests are often flaky across runs. Instead, verify lifecycle design through bean fields or verify strong reference configuration in the Micrometer version being used.

At the integration level, check the application's metrics endpoint across multiple scrapes, update the source object between reads, and confirm the gauge value changes as expected. If the gauge disappears or returns `NaN`, check whether the source object is still strongly referenced before concluding the exporter has a bug.

## 10. Common Mistakes

| Symptom | Cause to check |
| --- | --- |
| Gauge works initially then returns `NaN` | Source object was only held by a weak reference and has been reclaimed by GC |
| Gauge is always 0 | Reader function is reading a different object, source object is not updated, or metric targets the wrong state type |
| Registering a new object yet gauge still reads the old object | A gauge with the same name/tags already exists; registry reused the first registered meter |
| Memory grows after enabling strong reference | Registry retains the object strongly longer than the application intended |
| Metrics endpoint is slow | Gauge reader function performs I/O, holds long locks, or does expensive computation |
| Per-request gauge disappears after request finishes | Source object has a shorter lifecycle than the meter and has no remaining strong reference |

When investigating, identify the exact object the gauge reads, locate where a strong reference to it is held, check the lifecycle of the owning bean or collection, and then examine GC and strong reference settings. Simply seeing the meter in the registry does not prove the source object is still alive.

## 11. Application Principles

A gauge uses weak references by default to prevent the registry from inadvertently retaining objects no longer used by the application. Therefore, when registering a gauge, always clearly determine where the source object is kept alive and whether its lifecycle covers the observation period. In Spring Boot, keeping the object in a field of a state-managing bean is usually the clearest and easiest approach to control.

Only use a strong reference when you want the meter to retain the object and have accounted for lifecycle and memory. Keep the reader function fast, non-blocking, and safe for concurrent access. When the source object is no longer alive, treat `NaN` as a sign of a lost measurement source; do not interpret it as the value 0. Proper lifecycle management helps a Gauge reflect operational state steadily and avoid unintended memory retention.
