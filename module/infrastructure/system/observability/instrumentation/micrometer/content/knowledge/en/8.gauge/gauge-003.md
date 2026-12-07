# Tracking Values via a Reader Function, Collection Size, or Map Size

A Gauge is a meter used to observe a value that can increase or decrease over time. Instead of accumulating events, a Gauge reads the current state of an object when the registry samples or when the backend scrapes metrics. This is the right choice for tracking the number of elements in a queue, the number of entries in a cache, the number of active workers, or another state value.

Micrometer allows creating a Gauge from an object and a value-reading function. The reader function is invoked when the Gauge's value is retrieved. For a collection or map, the reader function is typically `size()`. This approach lets instrumentation code observe the data structure the application actually uses directly, though you must pay attention to object lifecycle, the cost of the reader function, and the concurrency characteristics of the collection.

## 1. When Should You Use a Gauge?

A Gauge answers the question "what is the current value?". The value can increase, decrease, or stay the same:

- Number of requests currently being processed.
- Number of open connections.
- Number of jobs waiting in a queue.
- Number of entries currently in a cache.
- Number of active workers.
- Memory usage or a state indicator read from a library.

A Gauge fits current state, whereas a Counter fits counting cumulative events. Examples:

| Question | Appropriate meter | Reason |
| --- | --- | --- |
| How many jobs are currently waiting? | Gauge | The queue can grow and shrink as producers/consumers operate. |
| How many jobs have been processed since the process started? | Counter | Processing events accumulate and only increase. |
| How many connections are currently open? | Gauge | Connections can be opened and closed. |
| Total number of connections created? | Counter | Each connection creation is an event. |
| How many entries does the cache currently have? | Gauge | Entry count changes when data is added or removed. |
| How many bytes have been sent? | Counter | This is a cumulative total. |

Do not use a Gauge to simulate an event counter by holding a number and only incrementing it. Doing so loses Counter semantics and makes time-based queries difficult to interpret.

## 2. Gauge Reads Values Through a Function

The `Gauge.builder` API accepts a meter name, an object to observe, and a function that converts the object into a numeric value. The function can be a method reference or a lambda:

~~~java
Gauge.builder("workers.active", activeWorkers, AtomicInteger::get)
        .description("Current number of active workers")
        .register(registry);
~~~

In the example, `activeWorkers` is an `AtomicInteger` updated by worker management logic. When the registry reads the Gauge, Micrometer calls `get()` to retrieve the current value.

You can use a lambda when you need to read a property:

~~~java
Gauge.builder("pool.connections.active", connectionPool,
                pool -> pool.getActiveConnections())
        .description("Current number of active pool connections")
        .register(registry);
~~~

The reader function should be fast, free of side effects, and perform no I/O. Do not call a database, HTTP service, or long-waiting operation inside the Gauge reader function, as metric scraping can become slow or put pressure on the application.

### Updating the State Observed by the Gauge

A Gauge does not have `increment()` or `decrement()` operations like a Counter. The application updates the state object; the Gauge only reads that object:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public class WorkerState {

    private final AtomicInteger activeWorkers = new AtomicInteger();

    public void workerStarted() {
        activeWorkers.incrementAndGet();
    }

    public void workerStopped() {
        activeWorkers.decrementAndGet();
    }

    public int activeCount() {
        return activeWorkers.get();
    }
}
~~~

Register the Gauge with the same `activeWorkers` object or with a `WorkerState` object that has a corresponding reader function. Ensure the increment/decrement logic accurately reflects the worker lifecycle, including when initialization fails or a task terminates with an exception.

## 3. Tracking Collection Size

For a collection, the current size is typically the number of elements currently held. You can use `Collection::size` as the reader function:

~~~java
Gauge.builder("worker.queue.depth", pendingJobs, Collection::size)
        .description("Current number of jobs waiting in the worker queue")
        .register(registry);
~~~

Here `pendingJobs` is the collection or queue used by producers and consumers. When a job is added, the Gauge value can increase; when a consumer takes a job, the value can decrease.

With `BlockingQueue`, for example:

~~~java
BlockingQueue<Job> pendingJobs = new ArrayBlockingQueue<>(500);

Gauge.builder("worker.queue.depth", pendingJobs, BlockingQueue::size)
        .description("Current number of jobs waiting for processing")
        .register(registry);
~~~

Queue depth helps detect situations where producers create work faster than consumers process it. However, a Gauge sample only tells you the number of elements at scrape time. If the queue spikes and drops between two scrapes, Prometheus may miss that brief peak.

### Watch Out for the Cost of `size()`

Not every collection computes `size()` with the same cost or consistency guarantees:

- With structures such as `ArrayBlockingQueue`, retrieving the size is typically low-cost.
- With `ConcurrentLinkedQueue`, `size()` must traverse nodes and can take O(n); calling it frequently on a large queue can incur significant overhead.
- With concurrent collections, the result may reflect an approximate point-in-time state while threads continue adding or removing elements.

Read the documentation of the data structure you use before putting `size()` into a scrape function. If computing size is expensive, consider maintaining an atomic state counter updated alongside enqueue/dequeue operations, or use a lightweight statistics API provided by the library. That state counter is still read by the Gauge as a current value.

Do not maintain an extra manual counter if it can easily drift out of sync with the collection. If you choose that approach, every add, remove, cancel, and error-handling path must update the state variable exactly once.

## 4. Tracking Map Size

For a Map, `Map::size` provides the current number of entries:

~~~java
Gauge.builder("cache.entries", cache, Map::size)
        .description("Current number of entries stored in the application cache")
        .register(registry);
~~~

Example when the cache is implemented with `ConcurrentHashMap`:

~~~java
ConcurrentMap<String, CachedValue> cache = new ConcurrentHashMap<>();

Gauge.builder("cache.entries", cache, Map::size)
        .description("Current number of entries in the cache")
        .register(registry);
~~~

As the cache adds or evicts entries, the Gauge reflects the current entry count when read. This metric is useful for detecting abnormal cache growth, failure to release data, or failure to adhere to capacity limits.

Entry count does not indicate actual memory consumption. An entry may be very small or very large. If you need to measure bytes in use, use the size metrics provided by the cache or management library, or measure separately with a meter whose unit is bytes. Do not infer memory usage from `Map.size()` alone.

For concurrent Maps, the number of entries can change right during a scrape. Treat this as an observed state measurement at read time, not a transactionally consistent snapshot across all business operations.

## 5. Object Lifecycle and Weak References

Micrometer's Gauge typically holds a weak reference to the observed object. This keeps the registry from keeping application objects alive forever merely because a meter was registered. In return, the application must ensure the observed object retains a strong reference for as long as the Gauge needs to operate.

Unsafe example:

~~~java
void registerGauge(MeterRegistry registry) {
    AtomicInteger active = new AtomicInteger();
    Gauge.builder("workers.active", active, AtomicInteger::get)
            .register(registry);
}
~~~

After the method returns, if no other strong reference points to `active`, the garbage collector can reclaim the object. When that happens, the Gauge can no longer read state and may output `NaN` or an unhelpful value depending on the registry.

A safer approach is to keep the object in a bean or state holder with a long lifecycle:

~~~java
@Component
public class WorkerMetrics {

    private final AtomicInteger activeWorkers = new AtomicInteger();

    public WorkerMetrics(MeterRegistry registry) {
        Gauge.builder("workers.active", activeWorkers, AtomicInteger::get)
                .description("Current number of active workers")
                .register(registry);
    }

    public void workerStarted() {
        activeWorkers.incrementAndGet();
    }

    public void workerStopped() {
        activeWorkers.decrementAndGet();
    }
}
~~~

In the example, the bean holds a strong reference to `activeWorkers`. The object lives as long as the bean, so the Gauge can continue reading the value. For collections and maps, keep the data structure in the service, cache, or component managing it; do not register a Gauge with a temporary collection created just to take its size.

Do not use a lambda that merely closes over a local variable and assume the registry will keep that object alive. Pass the object to be observed explicitly into `Gauge.builder` and store it in a place with an appropriate lifecycle.

## 6. Thread Safety and Consistency

A Gauge is often read from a scrape thread or metrics collection thread while business threads are still updating state. Therefore, the observed object and reader function need appropriate synchronization.

- Use `AtomicInteger`, `AtomicLong`, `LongAdder`, or concurrent data structures when state is updated by multiple threads.
- Use thread-safe collections/maps if multiple threads mutate the data structure concurrently.
- Avoid reading a plain primitive variable across multiple threads without proper visibility mechanisms such as `volatile`, atomics, or locks.
- Keep the reader function short and avoid waiting on long locks.
- Accept that a Gauge value is an observation at read time; do not assume it produces a consistent snapshot across multiple data structures.

If you need a snapshot spanning multiple fields that must be consistent with one another, create a snapshot object updated atomically or use a snapshot API provided by the source library. Do not combine multiple independent Gauges and assume they were all read at the exact same instant.

## 7. Registering a Gauge Once and Naming Meaningfully

A Gauge should be registered once in a constructor or during component initialization, not recreated on every request. The registry manages meters by name and tags; repeatedly registering the same meter does not create a new measurement, while continuously creating new tag values can inflate cardinality.

Gauge names should describe the state and unit:

| Micrometer name | Meaning | Suggested unit |
| --- | --- | --- |
| worker.queue.depth | Number of jobs currently waiting | jobs |
| cache.entries | Number of entries currently in cache | entries |
| workers.active | Number of currently active workers | workers |
| pool.connections.active | Number of connections currently in use | connections |
| upload.bytes.pending | Number of bytes currently waiting to be sent | bytes |

Descriptions should explain precisely what state is read. Avoid vague names like `current`, `size`, or `value` without context.

Tags should only contain dimensions needed for analysis and with a bounded value domain. For example, queues can have tags `queue=emails` or `queue=images` if the two queues are statically configured. Avoid using request IDs, user IDs, filenames, or dynamic URLs as tags.

## 8. Reading and Interpreting Gauges in Prometheus

With Prometheus, a Gauge is typically scraped as the value at collection time. For example, the metric `worker.queue.depth` may be normalized to `worker_queue_depth`.

Reading the current value:

~~~promql
worker_queue_depth
~~~

If each instance has its own queue and you want to see the total number of waiting jobs across all instances:

~~~promql
sum by (service) (worker_queue_depth)
~~~

Only use addition when the queues are independent partitions and their sum is meaningful. If you want to see the deepest queue for a service:

~~~promql
max by (service) (worker_queue_depth)
~~~

To see the highest level over 10 minutes:

~~~promql
max_over_time(worker_queue_depth[10m])
~~~

To see the average value over a 10-minute window:

~~~promql
avg_over_time(worker_queue_depth[10m])
~~~

Do not apply `rate()` to a Gauge as you would to a Counter. A Gauge can go up or down depending on state; `rate()` is designed for monotonically increasing counters and handles resets. For a Gauge, use the current value or window aggregation functions appropriate to the question.

If the scrape interval is 15 seconds, a queue spike lasting only 2 seconds may not be sampled. When short overloads must be detected, you can add a Counter for threshold-breach counts, a histogram/summary for wait times, or a separate event-recording mechanism.

## 9. Testing a Gauge with SimpleMeterRegistry

You can test a Gauge using `SimpleMeterRegistry` and a mutable collection:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.HashMap;
import java.util.Map;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class GaugeTest {

    @Test
    void gaugeReadsTheCurrentMapSize() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        Map<String, String> cache = new HashMap<>();

        Gauge.builder("cache.entries", cache, Map::size)
                .register(registry);

        assertThat(registry.get("cache.entries").gauge().value()).isEqualTo(0.0);

        cache.put("first", "value");
        cache.put("second", "value");

        assertThat(registry.get("cache.entries").gauge().value()).isEqualTo(2.0);
    }
}
~~~

The `cache` variable remains in test scope, so the object is not reclaimed before the Gauge is read. The test confirms that the Gauge reads the current state of the Map rather than storing a fixed size value at registration time.

For collections or maps used concurrently, add tests on the state-managing component to verify that add/remove operations and metric updates do not break semantics. You do not need to assert an exact value mid-way between concurrent operations if the data structure only guarantees weak consistency.

## 10. Common Mistakes When Using Gauge

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Registering a Gauge with a local object and dropping the reference | The object may be reclaimed by the garbage collector; Gauge loses useful values. | Keep the object in a bean field or long-lived state holder. |
| Using a Gauge to count total events | Loses cumulative semantics and is easily misinterpreted. | Use a Counter for monotonically increasing events. |
| Calling an expensive or I/O-performing reader function | Slows down scrapes and adds load to the application. | Use a fast, side-effect-free reader function; maintain lightweight state if needed. |
| Calling `size()` on a large collection without checking cost | Sampling can consume CPU or traverse many elements. | Check data structure characteristics or use a safely updated state counter. |
| Reading a variable unsafely across multiple threads | Values may be stale or inconsistent. | Use atomics, volatile, locks, or appropriate concurrent collections. |
| Expecting to see every short spike | Scrapes may miss fluctuations between two samples. | Add event metrics or adjust the sampling strategy. |
| Applying `rate()` to a Gauge | Query does not reflect state semantics accurately. | Use the current value or window aggregation functions. |
| Putting dynamic IDs into tags | Uncontrolled cardinality growth. | Only use tags with bounded value domains. |

## 11. Pre-Release Gauge Checklist

- [ ] The measured value is a current state that can increase or decrease.
- [ ] Name and description accurately describe the state.
- [ ] The observed object has a sufficiently long lifecycle and is held by a strong reference in an appropriate place.
- [ ] The reader function is fast, performs no I/O, and has no side effects.
- [ ] The cost of `size()` or the getter is understood for the actual data structure.
- [ ] Reading and updating state is safe under multiple threads.
- [ ] Tags have a bounded value set and clear analytical questions.
- [ ] Dashboards do not use `rate()` on the Gauge.
- [ ] Scrape interval matches the duration of fluctuations needing observation.
- [ ] Tests verify the Gauge reflects changes to the object.

A Gauge is useful when it reads a real state with a clear lifecycle and reasonable sampling cost. With a collection or map, `size()` observes the current element count; with a business value or custom state, a reader function lets Micrometer take measurements directly from the object managed by the application.
