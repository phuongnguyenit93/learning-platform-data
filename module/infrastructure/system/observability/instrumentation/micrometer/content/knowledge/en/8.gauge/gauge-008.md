# Thread Safety and Cost of the Gauge Reader Function

`Gauge` in Micrometer represents a state value at the moment the monitoring system collects metrics. Unlike a counter incremented on each event, a gauge holds a reference to a state object and invokes a reader function to get the current value when the registry or exporter reads the meter.

Because the reader function can run on the metrics collection thread while business threads are still updating state, this function must be safe under concurrent reads and have low overhead. A slow callback, one performing I/O, or lock contention can slow down metric scraping and affect the entire monitoring system. A callback reading unsynchronized data can return inconsistent values or fail while state is changing.

Within the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, this article focuses on two key properties of a gauge: **thread-safe reading across multiple threads** and **fast reading without creating significant overhead**. The examples use Java and `MeterRegistry`, suited for Spring Boot components.

## 1. A Gauge Is Read During Metrics Collection

A gauge does not record every state change. It provides the current value through a reader function. For example, if a gauge measures the number of requests being processed, the value might change from 2 to 5 and back to 3 between two scrapes. The backend only sees values at collection moments; it may not observe intermediate values.

```java
AtomicInteger inFlight = new AtomicInteger();

Gauge.builder("app.requests.inflight", inFlight, AtomicInteger::get)
        .description("Number of requests currently being processed")
        .register(registry);
```

Here, `AtomicInteger::get` is the reader function. Micrometer calls this function when it needs the gauge value. Calling `inFlight.incrementAndGet()` or `decrementAndGet()` on a business thread only updates state; it does not immediately send a new sample to the backend.

This leads to two consequences:

- A gauge fits current state such as running task count, queue length, or open connection count.
- A gauge is not suited for counting events that must all be recorded. If an event increments and decrements between two scrapes, the backend may miss that event. Use `Counter` or an appropriate meter to record cumulative events.

## 2. The Reader Function Must Be Safe When Accessed by Multiple Threads

In a server application, multiple requests or workers may update the same state. Meanwhile, the scrape thread can read the gauge at any time. Never assume the callback always runs on the same thread as the code updating the data.

Use an object or synchronization mechanism appropriate for the data being measured:

- `AtomicInteger` or `AtomicLong` for a single numeric value needing concurrent reads and updates.
- `AtomicReference` for an immutable snapshot spanning multiple related fields.
- Concurrent data structures when reading shared state directly.
- A short, bounded locking mechanism when snapshots or atomics cannot be used, while evaluating the impact if the scrape thread waits on the lock.

Do not read plain mutable fields directly if other threads write to those fields without visibility or synchronization rules. Reading and writing a single `int` variable may not tear on the JVM, but that does not guarantee the reading thread sees the latest update or that multiple related fields are observed as a consistent state.

### 2.1. Using AtomicInteger for Running Task Counts

The following example tracks the number of tasks being processed. The value is incremented before starting and decremented in `finally` so it does not stay skewed if the operation throws an exception:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;
import org.springframework.stereotype.Component;

@Component
public class RequestConcurrencyMetrics {
    private final AtomicInteger inFlight = new AtomicInteger();

    public RequestConcurrencyMetrics(MeterRegistry registry) {
        Gauge.builder("app.requests.inflight", inFlight, AtomicInteger::get)
                .description("Number of requests currently being processed")
                .register(registry);
    }

    public <T> T measure(Supplier<T> operation) {
        inFlight.incrementAndGet();
        try {
            return operation.get();
        } finally {
            inFlight.decrementAndGet();
        }
    }
}
```

`AtomicInteger` allows multiple threads to update the value using atomic operations. The `get()` reader function is fast, requires no application-managed lock, and returns a numeric value usable as a sample.

If the count can exceed the `int` limit, use `AtomicLong`. If only an approximate measurement is needed under very heavy update contention, `LongAdder.sum()` can reduce write contention; understand that reading during concurrent updates produces an approximate snapshot rather than an atomic read across all internal cells. For running task counts where exact increment/decrement balance is needed, usually prefer `AtomicInteger` or `AtomicLong`.

### 2.2. Using AtomicReference for Multi-Field Snapshots

When a gauge needs to read data spanning multiple related fields—such as queue length and oldest wait time—reading each field separately can combine values belonging to two different points in time. You can create an immutable snapshot and swap the entire snapshot using `AtomicReference`:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.stereotype.Component;

@Component
public class QueueSnapshotMetrics {
    private record QueueSnapshot(long depth, long oldestWaitMillis) {}

    private final AtomicReference<QueueSnapshot> snapshot =
            new AtomicReference<>(new QueueSnapshot(0, 0));

    public QueueSnapshotMetrics(MeterRegistry registry) {
        Gauge.builder("app.queue.depth", snapshot,
                        ref -> ref.get().depth())
                .description("Current number of queued items")
                .register(registry);

        Gauge.builder("app.queue.oldest.wait", snapshot,
                        ref -> ref.get().oldestWaitMillis())
                .description("Age of the oldest queued item in milliseconds")
                .register(registry);
    }

    public void update(long depth, long oldestWaitMillis) {
        snapshot.set(new QueueSnapshot(depth, oldestWaitMillis));
    }
}
```

The updating thread creates a new immutable record and swaps the reference in a single atomic operation. Each callback retrieves a consistent snapshot for the field it reads. The two gauges are still scraped at separate moments, yet each individual read never sees a partially mutated snapshot object.

The example uses `record`, which requires Java 16 or later. On older Java versions, use an immutable class with an equivalent constructor and getters.

### 2.3. Reading Concurrent Data Structures

If state is already stored in a thread-safe data structure, the callback can call an API that provides a snapshot or the current count of that structure. However, consider the cost of the exact method called.

For example, `ConcurrentLinkedQueue.size()` must traverse nodes and costs O(n), so calling it on every scrape can impose significant load when the queue is large. A structure like `LinkedBlockingQueue` maintains an internal size counter, yet the value is still a point-in-time state and can change immediately after reading. Check the contract and complexity of the method on the structure you use.

If computing the count requires traversing a large set, maintain a counter or snapshot on the updating thread instead of recomputing everything inside the gauge callback. Counter updates must be tied to successful operation outcomes to avoid over-counting or under-counting during concurrent enqueue/dequeue.

## 3. The Gauge Reader Function Must Be Fast and Free of Side Effects

A gauge callback is invoked on the metrics collection path. Therefore, treat it as a short reader function that only fetches an already prepared value. A good callback typically just reads an atomic, a snapshot, or a constant-time property.

Do:

- Read an atomic field or a precomputed snapshot.
- Immediately return a numeric value without altering business state.
- Use reads with stable, predictable cost.
- Ensure the callback handles unready or missing-data states according to a clear convention.
- Run heavy computation logic on a business thread or dedicated updater thread, then store the result in a snapshot.

Avoid:

- Calling a database, HTTP client, filesystem, or message broker from the callback.
- Traversing an entire large collection or aggregating data across many partitions on every scrape.
- Waiting on `Future.get()`, `join()`, or semaphores/latches.
- Acquiring a lock held during a long business section.
- Allocating large objects, streams, or temporary lists on every read.
- Logging every time the callback is called or mutating state inside the callback.

Example to avoid:

```java
Gauge.builder("app.orders.pending", orderRepository,
        repository -> repository.countByStatus("PENDING"))
    .register(registry);
```

The reader function above executes a database query every time the gauge is collected. With many gauges or frequent scrapes, it adds load to the database and can cause slow scrapes or timeouts. Update a snapshot or counter on the state-changing thread and let the callback only read that value.

## 4. Do Not Hold Locks for Long in the Callback

If state can only be read safely while holding a lock, the callback may make the scrape thread wait on a busy business thread. When locks are held for long periods, metrics collection can be delayed; if many callbacks contend for locks, the metrics endpoint can respond slowly.

Prefer immutable snapshots and `AtomicReference` for state that needs fast reads. If using a lock is unavoidable, keep the critical section very short, never perform I/O or call external code while holding the lock, and never use locks that can wait unboundedly inside the callback.

Example of reading a snapshot instead of locking a large structure:

```java
private final AtomicReference<QueueSnapshot> current =
        new AtomicReference<>(new QueueSnapshot(0, 0));

public double queueDepthForGauge() {
    return current.get().depth();
}
```

The reader method only fetches the current reference and a primitive field. The updating thread is responsible for creating a new snapshot when data changes.

## 5. Managing the Lifecycle of the Object Referenced by the Gauge

A Micrometer gauge typically holds a weak reference to the measured object. This prevents the registry from accidentally keeping alive every object the application ever registered. If no strong references remain to the object, the garbage collector can reclaim it; the gauge may then return `NaN`.

Therefore, the measured object should be held by a bean or component with an appropriate lifecycle:

```java
@Component
public class WorkerPoolMetrics {
    private final AtomicInteger activeWorkers = new AtomicInteger();

    public WorkerPoolMetrics(MeterRegistry registry) {
        Gauge.builder("app.worker.active", activeWorkers,
                        AtomicInteger::get)
                .description("Number of active workers")
                .register(registry);
    }
}
```

The `activeWorkers` field holds a strong reference throughout the bean's lifecycle. If the object is only created as a local variable inside the constructor and not stored, do not assume the registry will keep it alive.

Some Micrometer versions provide a `strongReference(true)` option on the gauge builder. This option makes the registry hold a strong reference to the measured object. Use it only after weighing the lifecycle and the risk of retaining objects longer than intended; the easiest approach to control is usually letting the component own the state field explicitly.

When the bean or measured object is replaced, ensure the gauge is re-registered according to the proper lifecycle or update the same retained object. Do not create a new object on every read and expect the gauge to automatically switch to tracking that object.

## 6. Handling Invalid Values and Unready States

The callback should always have a clear convention for initialization, missing data, or stopped states. For example, a queue that has not received items yet can return `0`; an uninitialized counter can also start at `0` if that matches the metric's meaning.

Do not use `null` as a numeric value or return a special sentinel like `-1` if dashboards and alerts do not understand its meaning. If state cannot be measured, consider representing measurement status with a separate metric or letting the sample be invalid per backend conventions, rather than mixing sentinels into business numbers.

Avoid letting the callback throw exceptions by dereferencing a potentially null object. If state might not exist yet, keep an initialized state object with default values or read a snapshot with explicit null handling.

## 7. Testing Thread Safety and Read Behavior

Unit tests with `SimpleMeterRegistry` can verify that the callback reads the current value and reflects subsequent updates:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class GaugeReadTest {
    @Test
    void readsLatestAtomicValue() {
        try (var registry = new SimpleMeterRegistry()) {
            AtomicInteger inFlight = new AtomicInteger(2);

            Gauge.builder("app.requests.inflight", inFlight,
                            AtomicInteger::get)
                    .register(registry);

            assertThat(registry.get("app.requests.inflight")
                    .gauge().value()).isEqualTo(2.0);

            inFlight.set(5);

            assertThat(registry.get("app.requests.inflight")
                    .gauge().value()).isEqualTo(5.0);
        }
    }
}
```

The test calls `value()` to sample at the check point. It confirms the gauge reads the current state rather than storing an old value at registration time.

For a concurrent request-handling component, you can write a test where multiple workers call `measure()` simultaneously and verify the counter returns to 0 after all tasks finish. Tests should use latches or futures with finite timeouts, always release workers in `finally`, and avoid asserting a specific gauge value at an arbitrary moment while workers are still running.

Beyond unit tests, verify:

- The callback performs no I/O and does not call repositories/clients.
- The object measured by the gauge retains a strong reference throughout the measurement period.
- Concurrent updates from multiple threads do not cause negative counts or unintended lost updates.
- A callback reading a snapshot never observes a partially mutated structure.
- The scrape endpoint still responds within time limits as the number of gauges grows.

## 8. Estimating Callback Cost

The cost of a callback is not just the time of a single invocation. It repeats across the number of collected gauges and the collection frequency of the registry or backend.

For example, if an endpoint collects 500 gauges every 15 seconds, the system averages roughly 33 gauge reads per second across the endpoint. If each callback takes 20 ms and callbacks execute sequentially, read time alone can reach around 10 seconds for a single scrape. A 1 ms callback has much smaller overhead, yet as gauge counts and target counts grow, total cost still needs observation.

A simple approximation:

\[
T_{scrape} \approx \sum_{i=1}^{G} T_i + T_{export}
\]

Where `G` is the number of read gauges, `T_i` is the time of the `i`-th callback, and `T_export` is formatting/writing time. This is an approximate model; exporters may collect and process differently. The point is to emphasize that callbacks incur recurring cost on the scrape path.

Measure actual scrape duration in a production-like environment, watch for timeouts and CPU usage, and identify the most expensive callbacks if the endpoint slows down. Do not add heavy computation logic to a gauge simply because a single call looks fast in a unit test.

## 9. Common Mistakes

- **Using an unsynchronized mutable field:** the scrape thread may read stale values or inconsistent state.
- **Calling a database inside the callback:** scraping puts extra load on the database and can time out.
- **Traversing a large collection:** an O(n) callback makes scrape time grow with data size.
- **Holding long locks:** the scrape thread may block on business logic or cause lock contention.
- **Not retaining the measured object:** weak references can cause the gauge to turn into `NaN` after garbage collection.
- **Using a Gauge to count events:** fluctuations between two scrapes can be missed; use a counter for cumulative events.
- **Allocating objects in the reader function:** causes memory allocations and increases garbage collection pressure on every scrape.
- **Not handling initialization state:** the callback dereferences null or returns meaningless values.
- **Assuming the callback runs single-threaded:** the reader function must be safe when running concurrently with updates and collection passes.

## 10. Checklist for a Safe and Lightweight Gauge

- [ ] Clearly confirmed this is current state, not an event total.
- [ ] Used `AtomicInteger`, `AtomicLong`, `AtomicReference`, or an appropriate thread-safe structure.
- [ ] Kept the measured object in a field or an owner with a clear lifecycle.
- [ ] Callback only reads a value with low, stable cost.
- [ ] Does not perform I/O, wait on futures, traverse large collections, or hold long locks.
- [ ] Does not mutate business state inside the callback.
- [ ] Defined values for unready or no-data states.
- [ ] Tested that the callback reads updated values using `SimpleMeterRegistry`.
- [ ] Tested concurrent update paths and ensured counters stay balanced.
- [ ] Observed scrape duration and overhead as gauge count increases.

A gauge is useful when its callback reads a current state using a short operation that is safe across multiple threads and creates no extra load. Let business threads update thread-safe state, while the metrics collection thread only reads a prepared value. This organization keeps metrics reliable and prevents turning the metrics endpoint into a new load source for the application.
