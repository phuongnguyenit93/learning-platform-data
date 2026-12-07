# Verifying Values When State Changes and When the Object Is Reclaimed

A Gauge in Micrometer represents the current value of an object or state. The registry reads the value through an accessor function when metrics are collected or exported. Consequently, a Gauge value can change alongside application state without re-registering the meter after every update.

This behavior depends on the lifecycle of the observed object. By default, a Gauge holds a weak reference to the source object to avoid metrics accidentally keeping an object alive when the application no longer uses it. When the object is reclaimed by the garbage collector, the Gauge may still remain in the registry yet can no longer read a value; Micrometer represents this case with `NaN`. If the application does not keep a strong reference to the source object, the Gauge can lose its value even when code registered it successfully.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module. This module teaches how to use Micrometer to instrument Java applications with counters, gauges, timers, distribution summaries, and controlled labels; integrate Spring Boot, export metrics to monitoring systems, control cardinality, test instrumentation, and interpret operational measurements.

## Learning Objectives

After this lesson, you will be able to:

- Explain how a Gauge reads current state through an accessor function.
- Verify that a Gauge value changes when the source object changes.
- Distinguish weak references from strong references in a Gauge's lifecycle.
- Recognize `NaN` values when the observed object has been reclaimed.
- Keep the source object alive matching the lifecycle of the business component.
- Remove meters when the measured resource or object no longer exists.
- Write reliable tests for state updates and garbage collection behavior.

## 1. A Gauge Reads Current State

A Gauge is a meter used to observe a value that can rise or fall, for example:

- Number of items currently in a queue.
- Number of running tasks.
- Number of currently open connections.
- Number of entries currently in a cache.
- Utilization of a resource at collection time.

Unlike a Counter, a Gauge does not accumulate events. It reads a value from the source object via an accessor function. For example, a Gauge observes queue depth by calling `Queue::size`.

```java
Gauge.builder("queue.depth", queue, Queue::size)
        .description("Number of items currently in the queue")
        .register(registry);
```

In the example:

- `queue.depth` is the meter name.
- `queue` is the observed object.
- `Queue::size` is the function that reads the current value.
- `registry` manages the Gauge and supplies measurements to exporters.

When the queue changes size, `size()` returns the new value on the next read. The application does not need to call `register()` again after each item is added or removed.

### When Is a Gauge Sampled?

A Gauge does not emit an event every time state changes. The registry calls the accessor function when reading or collecting the meter, typically during a Prometheus scrape cycle or the export cycle of the respective registry.

For example:

1. The queue has 2 items when the first scrape occurs.
2. The application adds 3 items; the queue has 5 items.
3. The next scrape reads 5.
4. If the queue spikes to 8 and drops back to 5 between two scrapes, the backend may never see the value 8.

Therefore, a Gauge fits current state. If you need to count every event that occurred, use a Counter. If you need to record the duration of individual executions, use a Timer.

## 2. Verifying a Gauge When State Changes

To test a Gauge, use a mutable object with a method returning the current state. The object must be stored in a variable or field with a sufficiently long lifecycle.

For example, `QueueState` uses `AtomicInteger` to manage the element count:

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class QueueState {

    private final AtomicInteger depth = new AtomicInteger();

    public int size() {
        return depth.get();
    }

    public void enqueue() {
        depth.incrementAndGet();
    }

    public void dequeue() {
        depth.updateAndGet(current -> Math.max(0, current - 1));
    }
}
```

Register the Gauge once:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public final class QueueMetrics {

    private final QueueState queueState;
    private final Gauge queueDepth;

    public QueueMetrics(
            QueueState queueState,
            MeterRegistry registry
    ) {
        this.queueState = queueState;

        this.queueDepth = Gauge.builder(
                        "queue.depth",
                        queueState,
                        QueueState::size
                )
                .description("Number of items currently in the queue")
                .baseUnit("tasks")
                .register(registry);
    }

    public double currentDepth() {
        return queueDepth.value();
    }
}
```

The `queueState` field holds a strong reference to the source object throughout the lifecycle of `QueueMetrics`. The Gauge can read that object's state whenever the value is accessed.

### Testing State Changes

You can use `SimpleMeterRegistry` to test the Gauge value directly:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class QueueGaugeTest {

    @Test
    void reflectsCurrentQueueDepth() {
        var registry = new SimpleMeterRegistry();
        var queueState = new QueueState();

        Gauge gauge = Gauge.builder(
                        "queue.depth",
                        queueState,
                        QueueState::size
                )
                .register(registry);

        assertThat(gauge.value()).isEqualTo(0.0);

        queueState.enqueue();
        queueState.enqueue();

        assertThat(gauge.value()).isEqualTo(2.0);

        queueState.dequeue();

        assertThat(gauge.value()).isEqualTo(1.0);
    }
}
```

The test proves the Gauge reads the latest state instead of retaining the value at registration time. Call `gauge.value()` after each update to observe the result.

In a real application, the state object might be a queue, cache, or resource-managing bean. Test through the business object to confirm proper update behavior while verifying the meter is registered exactly once.

## 3. Lifecycle of the Object Observed by a Gauge

Micrometer uses a weak reference to the Gauge's source object by default. A weak reference allows the garbage collector to reclaim the object when no other strong references keep it alive.

This has an important implication: registering a Gauge does not mean the registry owns the lifecycle of the source object.

```mermaid
flowchart TD
    A["Application creates source object"] --> B["Register Gauge"]
    B --> C["Registry holds Gauge"]
    C --> D["Gauge holds weak reference to object"]
    D --> E{"Application retains strong reference?"}
    E -->|"Yes"| F["Gauge reads current value"]
    E -->|"No"| G["Object may be reclaimed by GC"]
    G --> H["Gauge.value() returns NaN"]
```

The following example easily produces a Gauge that loses its value:

```java
public void registerQueueGauge(MeterRegistry registry) {
    QueueState temporaryQueue = new QueueState();

    Gauge.builder(
            "queue.depth.temporary",
            temporaryQueue,
            QueueState::size
    ).register(registry);
}
```

When the method returns, if nothing else retains `temporaryQueue`, the object can be reclaimed by the garbage collector. The registry may still contain the `queue.depth.temporary` meter, yet the Gauge has no object left to read.

Do not rely on a local variable merely appearing in source code to conclude the object is kept alive. The JIT may consider a variable no longer used unnecessary before the scope ends. Manage references via fields or components with clear lifecycles.

## 4. Gauge Value After the Object Is Reclaimed

When the source object is reclaimed, Micrometer cannot invoke the accessor function on that object. The Gauge value in this situation becomes `NaN` (Not a Number).

`NaN` carries a different meaning from zero:

| Value | Meaning |
| --- | --- |
| `0.0` | The object still exists and the current state has a value of 0 |
| Positive number | The object still exists and the accessor function read a positive value |
| `NaN` | The source object is no longer available for the Gauge to read |

Do not interpret `NaN` as an empty queue, zero tasks, or a successfully freed resource. It is a sign that the Gauge has lost its observed object.

### Example Checking Weak References

You can use `WeakReference` to check whether the source object is still strongly referenced elsewhere:

```java
import java.lang.ref.WeakReference;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

static WeakReference<QueueState> registerTemporaryGauge(
        SimpleMeterRegistry registry
) {
    QueueState state = new QueueState();

    Gauge.builder("queue.depth.temporary", state, QueueState::size)
            .register(registry);

    return new WeakReference<>(state);
}
```

After the method returns, the local variable no longer retains the object. The registry holds only a weak reference by default, so the object can be reclaimed if no other strong reference exists.

You can observe this with diagnostic code:

```java
WeakReference<QueueState> reference =
        registerTemporaryGauge(registry);

System.gc(); // Only a GC request, does not guarantee immediate reclamation.

// After confirming reference.get() == null:
double value = registry.get("queue.depth.temporary")
        .gauge()
        .value();

assert Double.isNaN(value);
```

`System.gc()` is only a hint to the JVM. There is no guarantee the object will be collected immediately after the call. If a test needs to wait for garbage collection, use a finite timeout, check the `WeakReference`, and avoid assuming exact GC timing. Do not create unit tests that hard-depend on a specific number of `System.gc()` calls or fixed sleep durations, as results can vary across JVMs and load conditions.

In regular testing, prefer verifying state updates using an explicitly retained object. Object reclamation behavior can be tested separately in a dedicated test or an integration test running in a controlled JVM.

## 5. Keeping the Source Object Alive for the Proper Lifecycle

The standard approach is to let the component owning the state hold a strong reference to the object the Gauge observes.

In Spring Boot, you can inject `QueueState` into a singleton bean:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.stereotype.Component;

@Component
public class QueueMetrics implements MeterBinder {

    private final QueueState queueState;

    public QueueMetrics(QueueState queueState) {
        this.queueState = queueState;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder(
                        "queue.depth",
                        queueState,
                        QueueState::size
                )
                .description("Number of items currently in the queue")
                .baseUnit("tasks")
                .register(registry);
    }
}
```

The `QueueMetrics` bean holds the `queueState` field; therefore, the source object stays alive for the lifecycle of the bean. The Gauge can read the state when the registry collects metrics.

Principles to remember:

- Place the observed object in a bean field or an owner with an appropriate lifecycle.
- Do not merely pass a temporary object into the Gauge builder and drop the reference.
- If state is managed by a queue or cache, let the managing component hold that object.
- The accessor function should be fast, safe under concurrent calls, and free of side effects.
- Do not create a new Gauge for each request or short-lived business object.

### When to Use strongReference(true)

Some cases may configure the Gauge to hold a strong reference:

```java
Gauge.builder("queue.depth", queueState, QueueState::size)
        .description("Number of items currently in the queue")
        .strongReference(true)
        .register(registry);
```

When `strongReference(true)` is enabled, the Gauge keeps the source object alive alongside the meter. This is useful when the registry genuinely needs to own the reference lifecycle, though it can prevent the object from being freed even when the application no longer needs it.

Only use a strong reference when the meter lifecycle is explicitly managed. If you register Gauges for many short-lived objects and hold strong references, the registry may inadvertently retain all of those objects. When a resource ends its lifecycle, remove the corresponding meter or release the registry as designed.

With long-lived application beans already stored in fields, enabling `strongReference(true)` is usually unnecessary.

## 6. Distinguishing Object Reclamation from Meter Removal

There are two separate lifecycles:

1. The lifecycle of the source object observed by the Gauge.
2. The lifecycle of the `Meter` registered in `MeterRegistry`.

When the source object is reclaimed by the garbage collector, the Gauge can become `NaN`, yet the meter remains in the registry. Reclaiming the object does not automatically delete `Meter.Id` from the registry.

If the application manages dynamic resources and no longer needs to observe a meter, remove the meter when the resource ends:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public final class DynamicQueueGauge {

    private final MeterRegistry registry;
    private final Gauge gauge;

    public DynamicQueueGauge(
            MeterRegistry registry,
            QueueState queueState
    ) {
        this.registry = registry;
        this.gauge = Gauge.builder(
                        "queue.depth",
                        queueState,
                        QueueState::size
                )
                .tag("queue", "temporary")
                .register(registry);
    }

    public void close() {
        registry.remove(gauge.getId());
    }
}
```

In the example, `close()` removes the meter from the registry. The resource-managing component should call this method when the queue no longer exists or is no longer observed. If using a strong reference, removing the meter also releases the strong reference held by the Gauge.

Do not create separate names or tags per random ID and leave meters sitting in the registry. Even after the source object has been reclaimed, the number of `Meter.Id` entries can still grow over time. Use names and tags with bounded value sets, and manage meter registration and removal according to resource lifecycle.

## 7. Testing NaN Values and Lifecycle

Two distinct behaviors can be tested:

- The Gauge value reflects state while the object is alive.
- The Gauge value becomes `NaN` after the source object is reclaimed.

The first test should be a normal unit test because the object's lifecycle can be controlled:

```java
@Test
void readsUpdatedValueWhileSourceIsAlive() {
    var registry = new SimpleMeterRegistry();
    var state = new QueueState();

    Gauge gauge = Gauge.builder("queue.depth", state, QueueState::size)
            .register(registry);

    state.enqueue();
    state.enqueue();

    assertThat(gauge.value()).isEqualTo(2.0);
}
```

Garbage collection tests require care because the JVM decides when reclamation occurs. You can create a `WeakReference` in a helper method, then wait within a bounded time until the reference becomes null. Only after confirming the object was reclaimed should you assert `Double.isNaN(gauge.value())`.

Example test skeleton:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import java.lang.ref.WeakReference;
import java.time.Duration;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

@Test
void gaugeBecomesNaNWhenObservedObjectIsCollected()
        throws InterruptedException {

    var registry = new SimpleMeterRegistry();
    WeakReference<QueueState> reference =
            registerTemporaryGauge(registry);

    long deadline = System.nanoTime() + Duration.ofSeconds(5).toNanos();

    while (reference.get() != null
            && System.nanoTime() < deadline) {
        System.gc();
        Thread.sleep(50);
    }

    assumeTrue(reference.get() == null,
            "GC did not reclaim the object within the test deadline");

    double value = registry.get("queue.depth.temporary")
            .gauge()
            .value();

    assertThat(Double.isNaN(value)).isTrue();
}
```

The skeleton above illustrates bounded waiting and weak reference verification. In a real test suite, use assumptions or isolate tests separately if GC does not happen within the deadline. Do not treat a timeout as proof that the Gauge is malfunctioning.

To check a production application, observe three signals:

- Are Gauge values sensible while the source object is alive?
- Does the value turn into `NaN` when the owner frees the object?
- Is the meter removed from the registry when the resource ends its lifecycle?

## 8. Common Mistakes

| Mistake | Symptom | Resolution |
| --- | --- | --- |
| Registering a Gauge with a local object and dropping the reference | Value may turn into `NaN` after GC | Keep the object in a field or an owner with a clear lifecycle |
| Assuming the registry keeps the source object alive | Gauge loses its value even though the meter still exists | Understand the default is weak reference |
| Using 0 to represent a reclaimed object | Dashboards misinterpret it as an empty state | Distinguish `NaN` from 0 |
| Enabling `strongReference(true)` for many short-lived objects | Registry retains objects longer than intended | Manage lifecycle and remove meters |
| Creating a new Gauge after every state change | Duplicate `Meter.Id` or creating unnecessary meters | Register once, update the state object |
| Passing an immutable snapshot value into a Gauge | Gauge does not reflect subsequent changes | Pass a mutable object and a state-reading function |
| Using a Gauge to count events | Changes between two scrapes are lost | Use a Counter |
| Only testing the value right after `register` | Misses reference or update bugs | Test multiple states and lifecycles |
| Treating `System.gc()` as a guarantee | Flaky tests across environments | Wait with a timeout and check `WeakReference` |

## 9. Gauge Design and Testing Checklist

Before deploying a Gauge into an application, check:

1. Is the quantity truly a current state that can increase or decrease?
2. Is the source object held by a strong reference for the entire measurement period?
3. Is the accessor function fast, safe under concurrent calls, and free of side effects?
4. Is the Gauge registered once per `Meter.Id`?
5. Do tests verify the value after state changes?
6. If the source object is reclaimed, does the system recognize `NaN` values?
7. When a resource ends its lifecycle, is the meter removed from the registry?
8. Is enabling strong references avoided for short-lived objects?
9. Do dashboards distinguish `NaN`, missing series, and zero values?

## Conclusion

A Gauge always represents the current value that the accessor function reads from the source object. When state changes, the next collection reads the new value. When the source object is reclaimed by the garbage collector, the Gauge by default does not keep the object alive on behalf of the application and the value can become `NaN`.

Let the state-owning component hold a strong reference for the exact lifecycle requiring observation. Only enable `strongReference(true)` when there is a clear release plan. When a resource ends, remove the meter from the registry to avoid retaining `Meter.Id` entries that are no longer useful. Testing both state updates and object lifecycles helps ensure Gauges accurately reflect the real behavior of a Java application.
