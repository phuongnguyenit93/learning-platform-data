# Testing Gauges with Lifecycle-Controlled Objects

A Gauge represents the current value of an object or mutable state: the number of items waiting in a queue, open connections, cache size, or active workers. Unlike a Counter, a Gauge does not accumulate the total number of event occurrences; the registry reads the current value through a function when the backend collects metrics or when a test queries the meter.

An important point when testing Gauges is **the lifecycle of the observed object**. Micrometer typically holds a weak reference to the object the Gauge reads from. Therefore, registering a Gauge does not guarantee that object lives long enough. If the object is collected by the garbage collector, the Gauge can return `NaN`. Tests need to hold a strong reference to the state object throughout the test, mutate state in a controlled manner, and re-read the Gauge value after each change.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, this article covers testing Gauges with `SimpleMeterRegistry`, managing object lifetimes, observing mutable state, measuring collection and queue sizes, verifying registry isolation, and avoiding tests that depend on garbage collection timing.

## 1. Gauge Measures the Current Value

Gauge is suitable for data that can increase or decrease over time:

- Tasks waiting in an executor queue.
- Connections currently in use by a pool.
- Entries currently in a cache.
- Requests currently being processed concurrently.
- Current occupancy of a buffer.

For example, a queue can grow when tasks are submitted and shrink when a worker pulls tasks:

~~~text
Queue size
   ^
  8|              ┌───┐
  6|          ┌───┘   └──┐
  4|      ┌───┘          └──┐
  2|  ┌───┘                 └─
  0|──┴────────────────────────> time
~~~

A Gauge answers the question "how many items are there right now?". If you need the total number of tasks submitted over the application's lifetime, use a Counter. If you need how long a task waited or took to process, use a Timer.

Do not use a Gauge to describe a monotonically increasing quantity. Counter and FunctionCounter are better suited for total event counts; Gauge is for state that can change in both directions.

## 2. Gauge References the Observed Object

You can register a Gauge with an object and a value-extraction function:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public class QueueMetrics {

    private final AtomicInteger queueDepth = new AtomicInteger();

    public QueueMetrics(MeterRegistry registry) {
        Gauge.builder(
                "worker.queue.depth",
                queueDepth,
                AtomicInteger::get
        ).register(registry);
    }

    public void taskQueued() {
        queueDepth.incrementAndGet();
    }

    public void taskStarted() {
        queueDepth.updateAndGet(value -> Math.max(0, value - 1));
    }
}
~~~

The Gauge does not take a copy of `queueDepth` upon registration. It holds a reference to the object and invokes `AtomicInteger::get` when reading the value. Because `queueDepth` is a mutable object, each read can receive the latest value.

Micrometer generally holds a weak reference to the observed object. In the example, the `queueDepth` field of `QueueMetrics` holds a strong reference so the object stays alive with the component. If you only create the object in a local variable and drop the reference after registration, the object may be collected by the garbage collector.

## 3. Why Must Tests Hold a Strong Reference?

The following example easily produces an unstable Gauge:

~~~java
void registerGauge(MeterRegistry registry) {
    AtomicInteger depth = new AtomicInteger(3);

    Gauge.builder("worker.queue.depth", depth, AtomicInteger::get)
            .register(registry);
}
~~~

When the method exits, the local variable `depth` is no longer held by any outer scope. Because the Gauge typically holds a weak reference, the object may be collected. Reading the Gauge can then return `NaN`.

A proper test must keep the object in a variable or field that lives until assertions finish:

~~~java
AtomicInteger depth = new AtomicInteger(3);

Gauge.builder("worker.queue.depth", depth, AtomicInteger::get)
        .register(registry);

assertThat(registry.get("worker.queue.depth")
        .gauge()
        .value()).isEqualTo(3.0);
~~~

The `depth` variable remains strongly referenced by the test. This gives the test a clear lifecycle and avoids dependence on GC timing.

Do not call `System.gc()` to force the object to disappear and assert that the Gauge returns `NaN` in normal unit tests. The JVM does not guarantee when GC runs; such tests are prone to flakiness across environments.

## 4. Using SimpleMeterRegistry to Test Without a Backend

`SimpleMeterRegistry` stores meters in memory and allows direct reading of values, making it well suited for instrumentation unit tests. Tests do not need Prometheus, an OTLP Collector, or a monitoring server.

Example verifying that the Gauge reflects state after mutations:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class QueueGaugeTest {

    @Test
    void gaugeReadsCurrentMutableValue() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        AtomicInteger depth = new AtomicInteger(2);

        try {
            Gauge.builder("worker.queue.depth", depth, AtomicInteger::get)
                    .register(registry);

            assertThat(registry.get("worker.queue.depth")
                    .gauge()
                    .value()).isEqualTo(2.0);

            depth.set(7);

            assertThat(registry.get("worker.queue.depth")
                    .gauge()
                    .value()).isEqualTo(7.0);

            depth.set(0);

            assertThat(registry.get("worker.queue.depth")
                    .gauge()
                    .value()).isZero();
        }
        finally {
            registry.close();
        }
    }
}
~~~

The test verifies three states:

1. Initial value is 2.
2. After state changes to 7, the Gauge reads 7.
3. After state returns to 0, the Gauge reads 0.

The Gauge value is a `double`, so assertions can compare against `2.0` or `7.0`. `SimpleMeterRegistry` does not need to wait for a periodic scrape cycle; the test reads the meter directly.

## 5. Do Not Use Boxed Immutable Values as Mutable State

A common mistake is registering a Gauge with an `Integer` or `Long` value and expecting the Gauge to automatically pick up a reassigned local variable:

~~~java
Integer size = 5;

Gauge.builder("cache.size", size, Number::doubleValue)
        .register(registry);

size = 10;
~~~

The assignment `size = 10` only points the local variable to a new `Integer` object. The Gauge still references the old object with value 5. Moreover, the old object can be garbage collected because the Gauge does not hold a strong reference.

Use a mutable object with a stable lifecycle:

~~~java
AtomicInteger size = new AtomicInteger(5);

Gauge.builder("cache.size", size, AtomicInteger::get)
        .register(registry);

size.set(10);
~~~

For data updated concurrently from multiple threads, prefer `AtomicInteger`, `AtomicLong`, `LongAdder`, or an appropriate concurrent structure. Avoid reading a mutable field without synchronization if the application updates it concurrently.

## 6. Testing Collection and Queue Size

Gauges often measure a collection or queue directly:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public class PendingTasksMetrics {

    private final BlockingQueue<Runnable> pendingTasks =
            new LinkedBlockingQueue<>();

    public PendingTasksMetrics(MeterRegistry registry) {
        Gauge.builder(
                "worker.pending.tasks",
                pendingTasks,
                BlockingQueue::size
        ).register(registry);
    }

    public void submit(Runnable task) {
        pendingTasks.add(task);
    }

    public Runnable poll() {
        return pendingTasks.poll();
    }

    public BlockingQueue<Runnable> queue() {
        return pendingTasks;
    }
}
~~~

The test can add and poll tasks from the queue and then read the Gauge:

~~~java
@Test
void gaugeTracksQueueSize() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    PendingTasksMetrics metrics = new PendingTasksMetrics(registry);

    try {
        metrics.submit(() -> { });
        metrics.submit(() -> { });

        assertThat(registry.get("worker.pending.tasks")
                .gauge()
                .value()).isEqualTo(2.0);

        metrics.poll();

        assertThat(registry.get("worker.pending.tasks")
                .gauge()
                .value()).isEqualTo(1.0);
    }
    finally {
        registry.close();
    }
}
~~~

`PendingTasksMetrics` retains the queue via a field, so the queue object stays alive as long as the component stays alive. The test keeps `metrics` in a local variable until verification completes.

For concurrently mutated collections, `size()` is generally an approximate snapshot at the time of the call. Do not use a Gauge to assert a strict business invariant while multiple threads are adding/removing elements.

## 7. Gauge Reads Values When Polled

A Gauge does not receive a callback every time the object changes. Instead, the registry invokes the value function when the meter is read or when the registry exports metrics.

For example:

~~~java
AtomicInteger activeRequests = new AtomicInteger();

Gauge.builder(
        "http.server.active.requests",
        activeRequests,
        AtomicInteger::get
).register(registry);
~~~

When a request begins, the application increments `activeRequests`; when the request ends, the application decrements it. The Gauge will reflect the state at the next read.

Therefore:

- Changing state does not immediately produce a sample.
- Without a scrape or meter read, the backend does not yet see the new value.
- If state changes multiple times between two scrapes, the backend only receives the value at the next observation; intermediate values are not stored.
- A scrape may read state at a slightly different time from when the test updated it.
- In unit tests using SimpleMeterRegistry, read `gauge().value()` directly to verify synchronously.

Do not write tests like "wait 1 second and hope a scrape ran" when testing Gauge logic. Read the meter directly in unit tests; use a separate integration test when you need to verify the export endpoint.

## 8. Registering the Gauge Once and Keeping the Object Stable

A Gauge should be registered when the component or meter owner is initialized, and then the state object is updated over the component's lifetime.

Do not create a Gauge on every request:

~~~java
public void handleRequest(MeterRegistry registry) {
    AtomicInteger active = new AtomicInteger(1);

    Gauge.builder("request.active", active, AtomicInteger::get)
            .register(registry);
}
~~~

Each method call may create a new object with the same name and tags. The registry does not create an independent Gauge per request as the code might assume; meter identity remains name + tags, and duplicate registration can return the already existing meter. The function from the first registration continues to be used, while the new object is not the object the Gauge is observing.

The right approach is to use one stable state object for an aggregate quantity:

~~~java
public class RequestMetrics {
    private final AtomicInteger active = new AtomicInteger();

    public RequestMetrics(MeterRegistry registry) {
        Gauge.builder("request.active", active, AtomicInteger::get)
                .register(registry);
    }

    public void requestStarted() {
        active.incrementAndGet();
    }

    public void requestFinished() {
        active.decrementAndGet();
    }
}
~~~

One Gauge represents the component's active request count, not a new Gauge per request.

## 9. If the Object Is Replaced, the Gauge Still Points to the Old Object

Suppose a component replaces one queue with a new queue:

~~~java
private BlockingQueue<Runnable> queue = new LinkedBlockingQueue<>();

public void replaceQueue() {
    queue = new LinkedBlockingQueue<>();
}
~~~

If the Gauge was registered directly against the initial queue object, assigning `queue = ...` does not automatically switch the object the Gauge observes. The Gauge continues holding a weak reference to the original queue.

If the state object needs to be replaceable, use a stable holder such as `AtomicReference`:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.atomic.AtomicReference;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public class ReplaceableQueueMetrics {

    private final AtomicReference<BlockingQueue<Runnable>> currentQueue =
            new AtomicReference<>(new LinkedBlockingQueue<>());

    public ReplaceableQueueMetrics(MeterRegistry registry) {
        Gauge.builder(
                "worker.queue.size",
                currentQueue,
                reference -> reference.get().size()
        ).register(registry);
    }

    public void replaceQueue() {
        currentQueue.set(new LinkedBlockingQueue<>());
    }

    public BlockingQueue<Runnable> currentQueue() {
        return currentQueue.get();
    }
}
~~~

The Gauge holds a weak reference to the stable `AtomicReference`; the component holds a strong reference to the holder. On each read, the function obtains the current queue from the holder. When the queue is replaced, the Gauge automatically reads the new object without re-registering the meter.

Tests should keep `ReplaceableQueueMetrics` alive and verify before/after replacing the queue.

## 10. Testing Object Lifetime Without Depending on GC

Unit tests should verify the contract controlled by the application:

- The component retains the state object via a field.
- The Gauge is registered once.
- State is updated.
- The Gauge reads back the correct value.
- When replacing state, the stable holder points to the new state.
- The registry is closed or meters are cleaned up when the fixture ends.

Do not rely on `System.gc()`, `Thread.sleep()`, or checking when an object gets collected. GC is controlled by the JVM; calling `System.gc()` is only a hint and does not guarantee immediate collection.

If you need to test behavior when the owner shuts down, test at the component lifecycle level or in an integration test opening/closing the context. Do not write an assertion expecting `NaN` immediately after dropping a local variable because compiler/JIT optimizations and GC can alter collection timing.

## 11. Testing Registry Isolation and Meter Identity

MeterRegistry retains registered meters. If one registry is shared across multiple tests, meters from an earlier test can cause later tests to read stale state or hit an existing meter identity.

Create a fresh registry for each test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CacheGaugeTest {

    private SimpleMeterRegistry registry;

    @BeforeEach
    void setUp() {
        registry = new SimpleMeterRegistry();
    }

    @AfterEach
    void tearDown() {
        registry.close();
    }

    @Test
    void readsCacheEntryCount() {
        Map<String, String> cache = new ConcurrentHashMap<>();

        Gauge.builder("cache.entries", cache, Map::size)
                .register(registry);

        cache.put("a", "one");
        cache.put("b", "two");

        assertThat(registry.get("cache.entries")
                .gauge()
                .value()).isEqualTo(2.0);
    }
}
~~~

Each test has its own registry and is unaffected by meters of the same name from other tests. If you need to test multiple meters with the same name but different tags, declare tags explicitly and query the exact tag set.

If two Gauges have the same name and tags in the same registry, the registry treats them as the same meter identity. Do not expect a second registration to replace the function or object observed by the first Gauge.

## 12. Testing Function Gauges for Caches or Pools

A function gauge works well when the object already exposes a state-reading API:

~~~java
Map<String, Object> cache = new ConcurrentHashMap<>();

Gauge.builder("cache.entries", cache, Map::size)
        .description("Current number of entries in cache")
        .register(registry);
~~~

Test:

~~~java
cache.put("customer-1", new Object());
cache.put("customer-2", new Object());

assertThat(registry.get("cache.entries")
        .gauge()
        .value()).isEqualTo(2.0);

cache.remove("customer-1");

assertThat(registry.get("cache.entries")
        .gauge()
        .value()).isEqualTo(1.0);
~~~

The Gauge reader function should be lightweight and fast. Do not run database queries, make HTTP calls, or scan a very large data structure on every scrape. If a value is expensive to compute, update a state snapshot from a separate task and have the Gauge read that snapshot.

For caches with `estimatedSize()` or pools with `getActiveCount()`, you can use them directly if the reader function is safe and lightweight enough. Check the API's semantics; some values are estimates or transient snapshots.

## 13. Testing Multiple Queue States with a Repeatable Scenario

A good test does not only check an initial value. Create clear state transitions:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class QueueGaugeLifecycleTest {

    @Test
    void gaugeTracksQueueLifecycle() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        BlockingQueue<String> queue = new LinkedBlockingQueue<>();

        try {
            Gauge.builder("worker.queue.size", queue, BlockingQueue::size)
                    .register(registry);

            assertQueueSize(registry, 0);

            queue.add("task-1");
            assertQueueSize(registry, 1);

            queue.add("task-2");
            assertQueueSize(registry, 2);

            queue.poll();
            assertQueueSize(registry, 1);

            queue.clear();
            assertQueueSize(registry, 0);
        }
        finally {
            registry.close();
        }
    }

    private void assertQueueSize(
            MeterRegistry registry,
            double expected) {
        assertThat(registry.get("worker.queue.size")
                .gauge()
                .value()).isEqualTo(expected);
    }
}
~~~

This test uses neither threads nor sleep, so its result is repeatable. If you need to test queue state in a real executor, use a `CountDownLatch` to hold a running task while enqueueing others; avoid relying on random timing.

## 14. Testing Concurrent Updates

In real applications, multiple threads may update state simultaneously. Use thread-safe structures:

~~~java
LongAdder completedInWindow = new LongAdder();

Gauge.builder(
        "worker.completed.in.window",
        completedInWindow,
        LongAdder::sum
).register(registry);
~~~

However, if `completedInWindow` only increases and represents total completed work, a Counter is usually more appropriate. Gauge should only be used when the value can be reset or changes across a meaningful state window.

In concurrent tests, do not assert an intermediate value while workers are still mutating state. Use `CountDownLatch` or `Future.get()` to wait for all tasks to complete before reading the Gauge. That ensures the test verifies a stable state.

## 15. When a Gauge Returns NaN or Unexpected Values

| Symptom | Possible cause | How to check |
|---|---|---|
| Gauge returns NaN | Observed object was garbage collected | Check strong references in component/test |
| Gauge always keeps old value | Using boxed immutable value or registered against old object | Use AtomicInteger/stable holder |
| Gauge does not change when collection changes | Function reads wrong object or meter identity was registered earlier | Check object passed to builder |
| Gauge does not appear | Meter denied by MeterFilter or registry has not received meter | Check registry and filters |
| Test reads wrong state | Shared registry across tests or duplicate meter name/tags | Create a new registry for each test |
| Gauge returns fluctuating values | State mutated concurrently without sync or API returns approximate snapshot | Use atomic/concurrent state and understand semantics |
| Duplicate Gauge behavior | Registered multiple times with same name/tags | Bind once in component lifecycle |

If a Gauge returns NaN in production, do not immediately switch to a strong reference blindly. First identify which object is being observed and which component should own that object. Holding a strong reference in the right place keeps the lifecycle clear; holding too many objects unnecessarily can cause memory retention.

## 16. Checking a Gauge via an Export Endpoint

Unit tests with SimpleMeterRegistry verify state-reading logic. To verify a Prometheus endpoint or another registry, write a separate integration test:

1. Create an application context with the corresponding registry/exporter.
2. Register the Gauge with a state object held by a component.
3. Mutate state via API or test fixture.
4. Call the metrics endpoint.
5. Verify the sample has the expected name and tags, along with the new value.
6. Close the context after the test to clean up executors, registries, and related resources.

Do not use a SimpleMeterRegistry unit test to conclude that Prometheus exposition is correct. Specific registries may normalize names, add suffixes, or represent Gauges according to their own conventions.

## 17. Gauge Testing Checklist

Before accepting a Gauge in production, confirm:

- The Gauge represents a state that can both rise and fall.
- An owner holds a strong reference to the observed object for as long as needed.
- The Gauge is registered once with a stable name and tags.
- Mutable state uses appropriate atomic or concurrent structures.
- Tests keep the object in scope and verify multiple values after mutations.
- Boxed immutable values are not used in hopes the Gauge will track reassignments.
- `System.gc()` or `Thread.sleep()` is not used for test synchronization.
- Tests create an isolated registry and close it after running.
- If the object can be replaced, the Gauge reads through a stable holder.
- The Gauge reader function is lightweight, making no I/O or expensive calls.
- Snapshot Gauge metrics are distinguished from total event Counts of Counters.
- A separate integration test exists if export endpoint verification is needed.

Gauge testing is reliable when the test controls both state and object lifecycle. Holding a strong reference to the observed object, using synchronized mutable state, registering the meter once, and re-reading values after each change will confirm the Gauge reflects the true state. Avoid depending on GC or arbitrary timing; use `SimpleMeterRegistry` for unit tests and dedicated integration tests for export endpoints.

## References

- [Micrometer - Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html)
- [Micrometer - MeterRegistry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html)
- [Micrometer - Installing and using the in-memory registry](https://docs.micrometer.io/micrometer/reference/installing.html)
- [Micrometer - Gauge API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/Gauge.html)
