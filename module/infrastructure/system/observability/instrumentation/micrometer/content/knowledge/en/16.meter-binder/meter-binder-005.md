# Retaining References for Gauges Created in a Binder

`MeterBinder` often registers meters used to observe the state of a component in an application. With `Gauge`, merely registering the meter is not enough: the object from which the gauge reads its value must remain alive in memory when the registry collects measurements. Micrometer holds a weak reference to the gauge's source object to prevent the registry from inadvertently extending the lifetime of every measured object.

Therefore, if you create a temporary object directly inside `bindTo(...)` and pass only that object to `Gauge.builder(...)`, the object may be reclaimed by the garbage collector after the method finishes. When that happens, the gauge typically returns `NaN` because there is no longer an object to read. The right approach is to retain a strong reference to the source object in a long-lived bean or component, such as a `final` field on the binder itself.

## Why Does a Gauge Need to Keep Its Source Object?

A Gauge reads a value at the time it is observed. For example, a gauge can read queue length, open connections, or pending tasks. It does not accumulate updates like `Counter` and does not record individual operation durations like `Timer`.

When registering a gauge, the application provides:

- The meter name and tags.
- The object holding the state to observe.
- The function that reads the value from that object.

Micrometer retains the reader function and meter identity, while the reference to the source object is normally a weak reference. This design is intentional: the registry should not keep a cache, queue, or component alive solely because a gauge is observing it.

```mermaid
flowchart TD
    A[MeterRegistry] --> B[Gauge]
    B --> C[Weak reference]
    C -.-> D[State object]
    E[Long-lived Bean or MeterBinder] -->|strong reference| D
    D --> F[Current value]
    B -->|reads on scrape/observe| F
```

The source object must be held by another owner via a strong reference. That owner can be a service, a component managing a queue, or a singleton binder managed by Spring. If no strong reference to the object remains anywhere, the garbage collector can reclaim it even though the gauge is still in the registry.

## What Happens When the Source Object Is Reclaimed?

When the source object no longer exists, the gauge cannot invoke the reader function on it. Micrometer represents this situation with `NaN` rather than treating the value as 0.

This matters when reading dashboards:

- `0` means the object still exists and the reader function returned zero.
- `NaN` may indicate that the source object was reclaimed by the garbage collector or that the measured value is invalid.
- A missing metric series may mean the meter was never registered, was denied by a filter, or has not yet been collected by the exporter/backend.

Never interpret `NaN` as an empty queue. Inspect the source object's lifecycle and how the binder retains its reference.

## Incorrect Example: Creating Only a Local Object Inside bindTo

The following binder creates a local `AtomicInteger` and registers a gauge:

```java
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;

public class QueueMetrics implements MeterBinder {
    @Override
    public void bindTo(MeterRegistry registry) {
        AtomicInteger queueDepth = new AtomicInteger();

        Gauge.builder("worker.queue.depth", queueDepth, AtomicInteger::get)
                .description("Number of tasks waiting to be processed")
                .register(registry);
    }
}
```

After `bindTo(...)` returns, the local variable `queueDepth` is no longer a reachable strong reference from the binder. The gauge only holds a weak reference to the source object, so the object can be collected during a subsequent GC cycle. The bug may not show up immediately at startup; dashboards might display normal values for a while and then turn into `NaN`.

Storing a `Gauge` field does not solve this problem either. Holding a reference to the meter is not the same as holding a strong reference to the source object that the meter observes.

## Correct Approach: Keeping the State Source in a Binder Field

Make the state object a field of the binder. The binder retains a strong reference to that field throughout its lifetime:

```java
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;

public class QueueMetrics implements MeterBinder {
    private final AtomicInteger queueDepth;

    public QueueMetrics(AtomicInteger queueDepth) {
        this.queueDepth = queueDepth;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder("worker.queue.depth", queueDepth, AtomicInteger::get)
                .description("Number of tasks waiting to be processed")
                .register(registry);
    }
}
```

In this example, the binder does not create new state inside `bindTo(...)`; it receives the object from an external owner and holds it in a `final` field. When the registry reads the gauge, `AtomicInteger::get` reads the current value of that exact object.

You can let the binder create and own the state if that state truly belongs to the binder's lifecycle:

```java
public class QueueMetrics implements MeterBinder {
    private final AtomicInteger queueDepth = new AtomicInteger();

    public void taskQueued() {
        queueDepth.incrementAndGet();
    }

    public void taskStarted() {
        queueDepth.updateAndGet(value -> Math.max(0, value - 1));
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder("worker.queue.depth", queueDepth, AtomicInteger::get)
                .description("Number of tasks waiting to be processed")
                .register(registry);
    }
}
```

In this case, `queueDepth` is created once when the binder is instantiated and kept alive by the field. The state-updating methods and the gauge reference the same counter. The application must invoke `taskQueued()` and `taskStarted()` at the exact points where the queue changes; the gauge only reads the value and never increments or decrements it automatically.

With a real queue, let the component owning the queue update the state and have the binder read that same state. Do not maintain two independent queue-length variables if they can drift out of sync when multiple threads add or take tasks.

## Managing Binders with Spring Boot

Spring Boot Actuator auto-configures the registry and discovers beans implementing `MeterBinder` to bind meters. You can declare the binder as a Spring bean:

```java
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QueueMetricsConfiguration {
    @Bean
    AtomicInteger queueDepthState() {
        return new AtomicInteger();
    }

    @Bean
    QueueMetrics queueMetrics(AtomicInteger queueDepthState) {
        return new QueueMetrics(queueDepthState);
    }
}
```

Spring manages the singleton lifecycle of both the `QueueMetrics` bean and the state bean. The binder holds a reference to `queueDepthState`, so the source object stays alive as long as the binder is managed by the container. In larger applications, prefer a domain-named state class rather than using a generic `AtomicInteger` bean for many different metrics.

If the state already belongs to another service or component, the binder can inject that component directly:

The two classes below are two separate classes in the same package; Spring manages them as two singleton beans.

```java
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.stereotype.Component;

@Component
public class QueueState {
    private final AtomicInteger depth = new AtomicInteger();

    public int depth() {
        return depth.get();
    }

    public void queued() {
        depth.incrementAndGet();
    }

    public void started() {
        depth.updateAndGet(value -> Math.max(0, value - 1));
    }
}

@Component
public class QueueMetrics implements MeterBinder {
    private final QueueState queueState;

    public QueueMetrics(QueueState queueState) {
        this.queueState = queueState;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder("worker.queue.depth", queueState, QueueState::depth)
                .register(registry);
    }
}
```

In this example, `QueueMetrics` retains a strong reference to `QueueState`; Spring itself also manages both beans. `QueueState` is the single source of truth for state, while the binder only registers how to read it. Make sure the `queued()` and `started()` update logic accurately reflects the queue lifecycle, including when tasks are canceled or rejected.

## When Using a Standalone Registry

If not using Spring Boot, the application creates the registry itself and calls `bindTo(...)`. Keep the binder or state object in a long-lived component:

```java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
AtomicInteger queueDepth = new AtomicInteger();
QueueMetrics queueMetrics = new QueueMetrics(queueDepth);

queueMetrics.bindTo(registry);

queueDepth.set(4);
double currentDepth = registry.get("worker.queue.depth")
        .gauge()
        .value();
```

In this example, `queueMetrics` and `queueDepth` remain within the application's active scope. If the binder owns the state field, you must keep the binder itself alive. If the binder only holds a reference to an object owned by another service, that service must keep the source object alive for the entire time the gauge needs to be read.

When the application closes the registry or stops a component, manage lifecycles in the proper order. Do not discard or replace the state source while the registry is still scraping that gauge.

## Keeping the State Source Safe Under Concurrent Updates

Keeping a strong reference solves object lifetime, but does not by itself guarantee thread-safe value reads when multiple threads update it. The state source must have appropriate synchronization:

- Use `AtomicInteger` or `AtomicLong` for simple counts that require concurrent reads/updates.
- Use concurrent data structures when a gauge reads the state of a collection updated by multiple threads.
- Avoid getters that perform heavy computations, hold locks for long durations, or perform I/O on every scrape.
- Ensure updates accurately reflect business semantics; for instance, queue depth must not become negative when a task is canceled or never enqueued.

A Gauge reads a single value at sampling time. It does not guarantee a consistent snapshot across multiple fields. If you need to observe a group of values that must change atomically together, provide an immutable snapshot or a state object with explicit synchronization.

## Testing the Binder and Reference Lifetime

Unit tests should verify that the binder registers a gauge pointing to the right state object and that changes at the source are reflected when reading the gauge:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class QueueMetricsTest {
    @Test
    void gaugeReadsTheStateOwnedByBinder() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        AtomicInteger state = new AtomicInteger(2);
        QueueMetrics binder = new QueueMetrics(state);

        binder.bindTo(registry);

        Gauge gauge = registry.find("worker.queue.depth").gauge();
        assertThat(gauge).isNotNull();
        assertThat(gauge.value()).isEqualTo(2.0);

        state.set(5);
        assertThat(gauge.value()).isEqualTo(5.0);

        registry.close();
    }
}
```

The test keeps both the binder and the state source within the method scope. It verifies that the gauge reads the current value from the actual source rather than capturing a fixed value at bind time. You can add multi-threaded update tests if the state is accessed concurrently.

Do not write tests that rely on calling `System.gc()` and asserting that an object is definitely collected. The garbage collector does not guarantee immediate execution or collection of a specific object on demand. Instead, verify the ownership structure: a long-lived binder or component must hold a field referencing the source, with no single local variable inside `bindTo(...)` acting as the sole owner.

## Common Pitfalls

| Symptom | Common cause | Resolution |
|---|---|---|
| Gauge turns into `NaN` after some time | Source object was only created inside `bindTo(...)` and reclaimed by GC | Hold the source in a field on the binder or owning bean |
| Kept a `Gauge` field but still seeing `NaN` | Retaining the meter does not mean retaining the source object | Retain the exact object passed to `Gauge.builder(...)` |
| Gauge is always 0 | Source is alive but code never updates the state | Check enqueue/dequeue or state-change call sites |
| Gauge value never changes | Reading the wrong object, using a fixed snapshot, or updating a different instance | Verify the binder and business code share the same source object |
| Negative or nonsensical values | Unbalanced state-update logic or missing cancel/failure handling | Audit the entire state-transition lifecycle |
| Unstable reads under concurrency | Source lacks proper concurrent access mechanisms | Use atomic/concurrent state or a synchronized snapshot |

## Implementation Checklist

- [ ] Clearly identify the source object that `Gauge.builder(...)` will read.
- [ ] Keep a strong reference to the source object in a long-lived bean or component.
- [ ] Ensure the binder does not merely create a local object and discard it after `bindTo(...)`.
- [ ] Do not confuse retaining a reference to `Gauge` with retaining a reference to the state source.
- [ ] Ensure the binder and business logic use the exact same source object.
- [ ] Keep the gauge getter fast, side-effect-free, and safe under concurrent calls.
- [ ] Handle all state update, cancellation, and failure branches completely.
- [ ] Unit tests confirm the gauge reflects changes in the source after binding.
- [ ] Distinguish between `0`, `NaN`, and missing metrics during diagnostics.

A Gauge can only reflect state if its source object still exists when the registry reads it. Have a long-lived bean or binder own a strong reference to the source, while the gauge serves strictly to read the current value. This design prevents `NaN` caused by garbage collection and keeps instrumentation tied to the exact state managed by the application.
