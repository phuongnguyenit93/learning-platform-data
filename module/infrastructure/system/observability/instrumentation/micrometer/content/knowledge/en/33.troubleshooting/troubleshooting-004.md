# Gauge returns NaN due to lost source object or reader function error

A Micrometer Gauge is a measurement of an instantaneous value. When the registry samples it, the Gauge calls a value function on a source object and outputs the value at that point in time. If a Gauge returns `NaN`, check two common causes first: the source object only had a weak reference and was collected by the garbage collector, or the value function threw an exception. Several other cases also produce `NaN`, such as the value function explicitly returning `Double.NaN`, the data source being null, or a calculation producing a non-finite value.

Micrometer holds a weak reference to the measured object so the meter does not inadvertently extend the lifetime of a state object. Therefore, application code must keep a strong reference to that object for as long as the Gauge needs to operate. For the value function, ensure it is fast, thread-safe, non-blocking, and able to read current state without side effects.

## 1. When is a Gauge sampled?

A Gauge does not accumulate changes between two reads. It holds a reference to a data source and invokes the value function when the registry observes or publishes metrics.

For example, a Gauge tracking the number of items in a queue:

~~~java
Gauge.builder("worker.queue.size", queue, Queue::size)
    .register(registry);
~~~

On each scrape or publish, Micrometer calls `Queue.size()` to fetch the current value. If the queue grows from 2 to 10 and drops back to 4 between two scrapes, the backend only sees the value sampled at read time. A Gauge does not record intermediate values.

The sampling lifecycle can be visualized as follows:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Gauge as Micrometer Gauge
    participant Registry as MeterRegistry
    participant Backend as Backend

    App->>Gauge: Register source object + value function
    Note over Gauge: Holds weak reference to source
    Registry->>Gauge: Read value on scrape/publish
    Gauge->>Gauge: Get source from WeakReference
    alt Source is still alive
        Gauge->>App: Call value function
        App-->>Gauge: Current value
        Gauge-->>Registry: VALUE
        Registry-->>Backend: Publish sample
    else Source was GC'd
        Gauge-->>Registry: NaN or no sample
        Registry-->>Backend: Depends on registry/exporter
    end
~~~

Registries can represent a Gauge whose source is lost differently. Some export `NaN`; others emit no sample or the series may disappear. Therefore, check both the Gauge inside the application and the exporter payload.

## 2. Cause 1: the source object only has a weak reference

Standard Micrometer Gauge registration methods do not hold a strong reference to the state object. This design prevents a meter from accidentally retaining collections, caches, pools, or business objects whose lifecycles have ended.

The value function is retained by the Gauge. Therefore, avoid creating a callback that captures the source object itself outside the function parameter. For example, `queue::size` is a bound method reference that retains the receiver `queue`; `Queue::size` is an unbound method reference receiving the queue via parameter. Using a callback that does not capture the state object lets weak-reference semantics work as intended.

The following code has a lifecycle bug:

~~~java
void registerQueueGauge(MeterRegistry registry) {
    Queue<Job> queue = new ConcurrentLinkedQueue<>();

    Gauge.builder("worker.queue.size", queue, Queue::size)
        .register(registry);
}
~~~

When the method exits, the local variable `queue` no longer has any strong reference from application code. The Gauge holds only a weak reference, so the queue becomes eligible for garbage collection. When Micrometer samples it later, the source no longer exists and the Gauge returns `NaN` or exports no value.

A typical symptom is that the metric has values right after application startup, then turns into `NaN` or disappears after some time. The exact timing depends on GC scheduling and does not necessarily happen immediately when the method returns.

## 3. Keeping a strong reference in the bean or component that owns state

Usually the best fix is to keep the measured object in a field whose lifetime exceeds that of the Gauge. For example, a Spring singleton bean owns the queue and registers the Gauge from that queue itself:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;

@Component
public class JobQueueMetrics {

    private final Queue<Job> queue = new ConcurrentLinkedQueue<>();

    public JobQueueMetrics(MeterRegistry registry) {
        Gauge.builder("worker.queue.size", queue, Queue::size)
            .description("Number of jobs waiting to be processed")
            .register(registry);
    }

    public void enqueue(Job job) {
        queue.add(job);
    }

    public Job poll() {
        return queue.poll();
    }
}
~~~

The `queue` field holds a strong reference throughout the bean's lifecycle. The Gauge can read the queue during scrapes without preventing the queue from being freed once the component's lifecycle ends.

You can use the same pattern for:

- Collections tracking item counts.
- Maps tracking entry counts.
- Connection pools or executors with stable lifecycles.
- State objects storing active task counts.
- Caches or buffers managed by a service.

The object must be held where lifecycle ownership is clear. Do not create a static variable just to keep a Gauge source alive if the actual state belongs to a shorter-lived component.

## 4. Using AtomicInteger or AtomicLong for mutable numbers

If you only need to track a number that can increase or decrease, keep an atomic number as the state object:

~~~java
@Component
public class ActiveRequestMetrics {

    private final AtomicInteger activeRequests = new AtomicInteger();

    public ActiveRequestMetrics(MeterRegistry registry) {
        Gauge.builder(
                "http.server.active.requests",
                activeRequests,
                AtomicInteger::doubleValue
            )
            .description("Number of requests currently being processed")
            .register(registry);
    }

    public void requestStarted() {
        activeRequests.incrementAndGet();
    }

    public void requestFinished() {
        activeRequests.decrementAndGet();
    }
}
~~~

`AtomicInteger` serves as both the data source and a thread-safe update mechanism. The `final` field keeps the object alive with the bean. The Gauge reads the current value when sampled.

If counts can exceed `Integer` limits, use `AtomicLong`. Do not create a new `AtomicInteger` on each update and re-register the Gauge; the registry identifies meters by name and tags, so subsequent registrations may simply return the existing meter.

## 5. When the source object needs to be replaced at runtime

Some components can be reinitialized, such as a connection pool changing configuration or a cache being swapped. If a Gauge is registered directly on the old object, creating a new Gauge with the same name and tags does not automatically swap the source of the existing meter.

You can use a stable holder such as `AtomicReference`:

~~~java
@Component
public class PoolMetrics {

    private final AtomicReference<PoolStats> currentPool =
        new AtomicReference<>();

    public PoolMetrics(MeterRegistry registry) {
        Gauge.builder(
                "database.pool.active",
                currentPool,
                reference -> {
                    PoolStats stats = reference.get();
                    return stats == null ? Double.NaN : stats.active();
                }
            )
            .description("Number of connections currently in use")
            .register(registry);
    }

    public void replacePool(PoolStats poolStats) {
        currentPool.set(poolStats);
    }

    public void clearPool() {
        currentPool.set(null);
    }
}
~~~

The Gauge holds a weak reference to the `currentPool` holder. The bean keeps the holder via a `final` field. When the pool is replaced, simply update the reference inside the holder; the Gauge still reads the current source through the same meter ID.

Returning `NaN` when the pool is not ready is a choice expressing "no data yet." If the system needs to distinguish this state, emit an availability Gauge such as `database.pool.available` with value `0` or `1`. Do not turn an unknown state into `0` if `0` carries the business meaning "no active connections."

## 6. Using strongReference(true) only when truly needed

Micrometer provides a fluent builder option to hold a strong reference directly:

~~~java
Gauge.builder("worker.queue.size", queue, Queue::size)
    .strongReference(true)
    .register(registry);
~~~

With this option, the Gauge keeps the source object alive alongside the meter. The `strongReference(boolean)` API is marked incubating in current Javadoc; check the Micrometer version managed by your project's BOM before using it.

Strong reference can be appropriate when:

- The source object was created solely to serve the Gauge.
- The Gauge and object lifecycles are intentionally managed together.
- No other component is suitable to own the object.
- Keeping the object alive until the registry or meter closes is the desired behavior.

Do not mechanically enable strong reference for large objects or objects with changing lifecycles. The registry can retain meters for a long time, preventing the source object from being collected as well. In many applications, a bean field or a stable holder expresses ownership more clearly.

## 7. Cause 2: the value function throws an exception

Even when the source object is alive, the value function can still fail. Example:

~~~java
Gauge.builder(
        "database.pool.active",
        pool,
        value -> value.getPoolStats().active()
    )
    .register(registry);
~~~

If `getPoolStats()` returns null or throws an exception before the pool is initialized, reading the Gauge will fail.

In the current `DefaultGauge` implementation, Micrometer catches errors thrown while invoking the value function, logs them, and returns `Double.NaN`. The logger uses a warn-once/rate-reduced logging policy for repeated occurrences. Thus, errors can surface as `NaN` without failing the scrape request completely.

The log message to look for typically looks like:

~~~text
Failed to apply the value function for the gauge 'database.pool.active'.
~~~

Inspect the accompanying stack trace to locate the failing method or dependency. Logging behavior and how exporters represent values can vary by version or registry; check the implementation and logs of your running project version.

## 8. Testing the value function independently before registering a Gauge

A quick diagnostic approach is to invoke the same reader function directly in a unit test or via an internal check method:

~~~java
double readActiveConnections(PoolStats pool) {
    return pool.active();
}
~~~

If the value function throws an exception when called directly, the issue lies in state or access logic, not in the scraper.

For a multi-step getter:

~~~java
double readQueueSize(WorkerManager manager) {
    WorkerPool pool = manager.currentPool();

    if (pool == null) {
        return Double.NaN;
    }

    return pool.queueSize();
}
~~~

Clearly define whether null is a valid state. If the pool is not ready yet, you can:

- Return `NaN` to indicate no measurement yet.
- Defer registering the Gauge until the pool exists.
- Use a stable holder and expose an availability metric.
- Return a fallback value only when that value has clear business meaning.

Do not return 0 just to stop dashboards from showing NaN. A value of 0 can be misinterpreted as a genuinely empty queue or a pool with zero active connections.

## 9. Value functions must be fast, thread-safe, and non-blocking

Gauges are sampled by the registry on scrape or publish. The value function may execute on an exporter thread, scheduler thread, or metrics endpoint request thread. Therefore, avoid I/O or heavy computation inside the callback.

Avoid:

~~~java
Gauge.builder(
        "remote.inventory.available",
        inventoryClient,
        client -> client.fetchInventoryFromRemoteSystem()
    )
    .register(registry);
~~~

Calling an external system on every scrape can make the metrics endpoint slow, cause timeouts, or place extra load on dependencies. A single network error can also turn the Gauge into NaN.

Instead, update a snapshot on a separate refresh thread and let the Gauge read the in-memory snapshot:

~~~java
public final class InventorySnapshot {

    private final AtomicLong available = new AtomicLong();

    public long available() {
        return available.get();
    }

    public void refresh(long newValue) {
        available.set(newValue);
    }
}
~~~

~~~java
Gauge.builder(
        "inventory.available",
        snapshot,
        state -> state.available()
    )
    .register(registry);
~~~

The value function should:

- Only read existing state in memory.
- Have short, predictable execution time.
- Be thread-safe across multiple registries or concurrent scrapes.
- Not mutate objects or invoke APIs with side effects.
- Have an explicit policy for null and not-ready states.
- Return a finite number when data is valid.

If state is updated from multiple threads, use `AtomicInteger`, `AtomicLong`, `AtomicReference`, `volatile`, or suitable synchronization. Do not assume Gauge synchronizes the source object for you.

## 10. Distinguishing NaN, Infinity, null, and 0

These states have distinct meanings:

| Value | Possible meaning | How to handle |
|---|---|---|
| `NaN` | No valid measurement, lost source, callback error, or undefined calculation | Inspect source, callback, and data state |
| `+Infinity` / `-Infinity` | Out-of-range calculation or division by 0 | Inspect formula and denominator |
| `null` | State or data not yet created | Define null policy explicitly before reading |
| `0` | Actual value is zero | Return 0 only when it is a valid state |
| Missing series | Meter not registered, filtered, exporter dropped sample, or source not emitted | Check registry, filters, and scrape output |

With builders taking `ToDoubleFunction<T>`, the function must return primitive `double`. If it dereferences null or throws an exception, the default implementation can return NaN. Some overloads accepting `Supplier` in current APIs also convert null results to NaN; do not rely on this behavior without verifying your application's Micrometer version.

## 11. Do not re-register a Gauge to change its value or source

MeterRegistry retains only one meter per combination of name and tags. Calling builder and registering again with the same ID returns the already-registered meter; the new source object does not replace the old source.

~~~java
AtomicInteger firstSource = new AtomicInteger(10);
AtomicInteger secondSource = new AtomicInteger(99);

Gauge first = Gauge.builder(
        "cache.entries",
        firstSource,
        AtomicInteger::doubleValue
    )
    .register(registry);

Gauge second = Gauge.builder(
        "cache.entries",
        secondSource,
        AtomicInteger::doubleValue
    )
    .register(registry);
~~~

Both `first` and `second` can refer to the same registered Gauge. Registering a second time does not make the Gauge start reading `secondSource`. If `firstSource` is collected, the Gauge can still return NaN even though `secondSource` is alive.

The right approach is to keep one stable source and update the value inside it, or use a holder such as `AtomicReference` pointing to the current source. If an independent meter is needed, use a distinct name or meaningful tags.

## 12. Testing that a Gauge reads values and state updates

Use `SimpleMeterRegistry` to test a Gauge without depending on a backend:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GaugeValueTest {

    @Test
    void gaugeReadsCurrentValueFromStronglyOwnedState() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        AtomicInteger queueSize = new AtomicInteger(3);

        Gauge gauge = Gauge.builder(
                "worker.queue.size",
                queueSize,
                AtomicInteger::doubleValue
            )
            .register(registry);

        assertEquals(3.0, gauge.value());

        queueSize.set(8);

        assertEquals(8.0, gauge.value());
    }
}
~~~

The test keeps `queueSize` in scope and confirms the Gauge reads live state rather than a registration-time snapshot. In a real application, a bean field plays the same role of holding a strong reference.

## 13. Testing a value function that throws an exception

You can use a flag to simulate a transient error:

~~~java
@Test
void gaugeReturnsNaNWhenValueFunctionThrows() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    AtomicInteger state = new AtomicInteger(7);
    AtomicBoolean fail = new AtomicBoolean(false);

    Gauge gauge = Gauge.builder(
            "worker.queue.size",
            state,
            value -> {
                if (fail.get()) {
                    throw new IllegalStateException("source unavailable");
                }
                return value.doubleValue();
            }
        )
        .register(registry);

    assertEquals(7.0, gauge.value());

    fail.set(true);

    assertTrue(Double.isNaN(gauge.value()));

    fail.set(false);
    state.set(9);

    assertEquals(9.0, gauge.value());
}
~~~

This test confirms that a callback error yields NaN in the default implementation, and that the Gauge can read successfully again when the source recovers. Warning logs may be emitted during the test; test logging configuration should allow errors to be visible when needed for diagnosis.

Avoid writing tests that rely on `System.gc()` to prove a weak reference was collected. GC is not guaranteed to run immediately or on a deterministic schedule, making tests flaky. Verify ownership via code review and explicit strong references; if GC behavior truly must be tested, use a `ReferenceQueue` and controlled timeout in a dedicated test.

## 14. Testing a holder when the source may not be ready

~~~java
@Test
void stableHolderCanRepresentUnavailableSource() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    record PoolStats(double active) { }
    AtomicReference<PoolStats> current = new AtomicReference<>();

    Gauge gauge = Gauge.builder(
            "database.pool.active",
            current,
            reference -> {
                PoolStats pool = reference.get();
                return pool == null ? Double.NaN : pool.active();
            }
        )
        .register(registry);

    assertTrue(Double.isNaN(gauge.value()));

    current.set(new PoolStats(4));

    assertEquals(4.0, gauge.value());
}
~~~

In the example, the holder remains alive; only its inner content can be null. Once the pool is created, updating the holder gives the Gauge a value without re-registering the meter.

In production, add an availability metric if dashboards or alerts need to distinguish "pool not ready" from "pool has 0 active connections."

## 15. Inspecting Gauges via Actuator and exporter

If the application uses Spring Boot Actuator and the metrics endpoint is exposed, you can read a specific meter:

~~~text
GET /actuator/metrics/worker.queue.size
~~~

The Prometheus endpoint can be used to inspect the normalized payload:

~~~text
GET /actuator/prometheus
~~~

When investigating, compare three layers:

1. Call `Gauge.value()` directly in a test or debugger.
2. Read `/actuator/metrics/{name}` to see which measurement Micrometer provides.
3. Read the exporter payload to determine which sample the registry emitted.

If `Gauge.value()` is valid but Actuator or the exporter lacks the series, check whether the meter is actually registered, endpoint exposure, MeterFilter, naming conventions, and how the registry handles NaN. If `Gauge.value()` is already NaN, focus on the source object and callback before investigating dashboards.

## 16. Step-by-step diagnostic workflow

When receiving an alert that a Gauge returns NaN, proceed in order:

1. **Confirm meter identity**: check the exact name, tags, and registry; avoid confusing two meters with the same name and different tags.
2. **Read the value directly**: invoke `Gauge.value()` in a test or debugger to separate instrumentation errors from the exporter.
3. **Check source ownership**: find where a strong reference to the measured object is held; if it is only a local variable or temporary object, fix its lifecycle.
4. **Check the callback**: look for the log `"Failed to apply the value function"`, then inspect the exception, null dereference, or unready dependency.
5. **Check the return value**: verify the formula does not produce NaN or Infinity and does not turn unknown into 0.
6. **Check duplicate registration**: ensure one meter ID is not being re-registered with a new source object under the assumption that the source changed.
7. **Check the exporter**: compare the Actuator metrics endpoint and scrape payload; see whether the registry drops NaN samples.
8. **Check load and concurrency**: ensure the callback is non-blocking, free of data races, and does not read an object that is closing.

Do not simply edit a dashboard or Prometheus query to filter out NaN. If the source object was GC'd or the callback fails, backend adjustments only mask the issue.

## 17. Common mistakes

| Mistake | Symptom | Resolution |
|---|---|---|
| Passing a temporary object to Gauge | NaN after GC | Keep the object in a field or holder |
| Thinking MeterRegistry keeps source objects alive | Object still gets GC'd | Remember sources are weakly referenced by default |
| Enabling strongReference on every Gauge | Large objects live longer than expected | Enable only when lifecycle is explicitly managed |
| Callback dereferences null | NaN and logged exception | Handle not-ready state |
| Callback calls a remote API | Slow scrapes, timeouts, or NaN | Read an in-memory snapshot |
| Non-thread-safe callback | Wrong values or race conditions | Use appropriate atomic/volatile/synchronization |
| Returning 0 when data is unknown | Dashboard misreads it as an actual 0 | Represent unknown separately |
| Re-registering same name and tags with a new source | Gauge still reads old source | Use a stable holder or a different meter ID |
| Looking only at Prometheus without reading Gauge.value() | Hard to tell source error from exporter error | Check each registry layer |
| Tests relying on System.gc() | Flaky tests | Check ownership; use ReferenceQueue only for dedicated GC tests |

## 18. Checklist for preventing Gauges from returning NaN

- [ ] Source object is held via a strong reference for the entire Gauge lifecycle.
- [ ] Do not register a Gauge with a temporary object or a method-local collection.
- [ ] Source has a lifecycle matching the bean or component that owns it.
- [ ] Use AtomicInteger/AtomicLong or a stable holder for mutable state.
- [ ] Use `strongReference(true)` only when intentionally accepting keeping the object alive with the meter.
- [ ] Callback is non-blocking, performs no I/O, and has stable execution time.
- [ ] Callback is thread-safe and free of side effects.
- [ ] Null and not-ready states are handled deliberately.
- [ ] Distinguish NaN, Infinity, null, 0, and non-existent series.
- [ ] Do not re-register the same name/tags expecting to swap the source object.
- [ ] Have unit tests for normal values, exceptions, and recovery.
- [ ] Check logs for `"Failed to apply the value function"`.
- [ ] Verify Actuator and the exporter after fixing.

A Gauge returning NaN usually signals that Micrometer could not read a valid value at sampling time. Keep the source object alive via an application-managed strong reference, check for exceptions inside the value function, and ensure the callback only reads state quickly and thread-safely. When the source can be replaced or is not yet ready, use a stable holder and represent unknown state separately; do not re-register the same meter ID expecting the registry to swap the source.

## References

- [Micrometer Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html)
- [Gauge API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/Gauge.html)
- [Gauge.Builder API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/Gauge.Builder.html)
- [DefaultGauge implementation](https://github.com/micrometer-metrics/micrometer/blob/main/micrometer-core/src/main/java/io/micrometer/core/instrument/internal/DefaultGauge.java)
