# Choosing Gauge for Queue Depth, Connection Counts, or Running Tasks

A Gauge is suitable when you need to observe a state value that can increase or decrease over time. In Java applications, common examples are the number of items waiting in a queue, the number of connections currently in use in a connection pool, or the number of concurrently running tasks.

A Gauge shows the current value at the time the registry collects or exports metrics. It does not record every time the value changes. Therefore, you need to choose a state object with an appropriate lifecycle, ensure the object remains referenced, and provide a safe way to read the value. A Gauge is useful for seeing instantaneous load; Counter and Timer are better suited when you need to count events or measure elapsed time.

## 1. A Gauge Measures Current State

A Gauge is a meter used to observe a value that can rise or fall. Examples:

- Queue depth: the number of items waiting to be processed.
- Active connections: the number of connections currently borrowed or in use.
- Running tasks: the number of jobs that have started but not yet finished.
- Memory currently in use or open session counts, if the data source provides an appropriate state value.

~~~mermaid
flowchart LR
    A["State in application"] --> B["Gauge"]
    B --> C["MeterRegistry"]
    C --> D["Collection / export"]
    D --> E["Metrics backend"]
    E --> F["Dashboards and alerts"]
~~~

Suppose a queue has 12 items on the first collection, 7 items on the second, and 20 items on the third. The Gauge exports the current values corresponding to those moments. It does not automatically record the entire history of how the queue grew from 7 to 20 across individual enqueue/dequeue operations.

| Operational question | Appropriate meter |
| --- | --- |
| How many items are currently waiting? | Gauge |
| How many connections are currently in use? | Gauge |
| How many tasks are currently incomplete? | Gauge |
| How many tasks have completed since the process started? | Counter |
| How long does each task take? | Timer |
| How are task payload sizes distributed? | DistributionSummary |

Do not use a Gauge to replace a Counter for cumulative event counts. A monotonically increasing value like total orders created is typically represented with a Counter; orders currently in the queue or orders currently being processed represent state appropriate for a Gauge.

## 2. Registering a Gauge with Gauge.builder

The common API is `Gauge.builder(name, stateObject, valueFunction)`. The `valueFunction` reads a value from `stateObject` when the registry needs to collect measurements.

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.concurrent.BlockingQueue;

@Component
public class QueueMetrics {

    private final BlockingQueue<Job> queue;

    public QueueMetrics(
        BlockingQueue<Job> queue,
        MeterRegistry registry
    ) {
        this.queue = queue;

        Gauge.builder("jobs.queue.depth", queue, BlockingQueue::size)
            .description("Number of jobs currently waiting in the queue")
            .tag("queue", "default")
            .register(registry);
    }
}
~~~

In the example:

- `queue` is the object holding the actual state.
- `BlockingQueue::size` is the function that reads the element count at collection time.
- `jobs.queue.depth` is the meter name representing queue depth.
- The tag `queue=default` helps identify the queue in the application.

The Gauge does not copy the `size` value into a separate counter. It keeps a link to the observed object and invokes the reader function when a value is needed. Therefore, the measured object must have a sufficiently long lifecycle so the Gauge can continue accessing it.

If `queue` is a Spring-managed bean and stored in a component field, this lifecycle usually aligns with the application lifecycle. Do not register a Gauge with a temporary queue that only exists in a local variable and goes out of scope after initialization.

## 3. Choosing Gauge for Queue Depth

Queue depth shows the amount of pending work, helping detect slow workers or an ingestion rate higher than the consumption rate. An example with a bounded queue:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

@Component
public class JobQueue {

    private final BlockingQueue<Job> queue =
        new ArrayBlockingQueue<>(500);

    public JobQueue(MeterRegistry registry) {
        Gauge.builder("jobs.queue.depth", queue, BlockingQueue::size)
            .description("Number of jobs waiting")
            .tag("queue", "email")
            .register(registry);
    }

    public boolean submit(Job job) {
        return queue.offer(job);
    }

    public Job poll() {
        return queue.poll();
    }
}
~~~

When a worker retrieves an item with `poll()`, queue depth decreases. When `submit` successfully adds an item, depth increases. The Gauge reads that state at collection time without needing to call increment or decrement in each operation.

### Interpreting Queue Depth

Queue depth should be read alongside queue capacity and processing rate:

- A small, steady queue can be normal state.
- A continuously growing queue may indicate insufficient worker capacity or slow downstream dependencies.
- A queue frequently near its limit can lead to job rejections or backpressure.
- A queue at 0 does not necessarily mean the system is healthy; there may be no load or workers may not be receiving work.

View queue depth alongside counters of accepted/rejected jobs, timers for wait or processing duration, and error metrics. A Gauge provides a snapshot of state, while those other meters explain causes and trends.

Performance note: the cost of calling `size()` depends on the queue type. Some data structures provide fast `size`, while some implementations may have to traverse elements. Choose a state-reading source whose cost fits the scrape/export frequency; avoid heavy computation inside the Gauge reader function.

## 4. Choosing Gauge for Connection Counts

Connection pools typically expose states such as:

- `active`: number of connections currently in use.
- `idle`: number of connections currently idle in the pool.
- `pending`: number of requests waiting for a connection.
- `maximum`: maximum connection limit.

If the pool library already integrates with Micrometer or Spring Boot Actuator provides metrics, prefer the built-in binder/integration. This ensures you use the exact state source managed by the library and avoid registering duplicate metric names.

When you need to instrument a pool yourself, you can use Gauges reading the pool object's getters directly:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public class ConnectionPoolMetrics {

    private final ConnectionPool pool;

    public ConnectionPoolMetrics(
        ConnectionPool pool,
        MeterRegistry registry
    ) {
        this.pool = pool;

        Gauge.builder(
            "app.db.connections.active",
            pool,
            ConnectionPool::activeConnections
        ).description("Number of database connections currently in use")
         .tag("pool", "primary")
         .register(registry);

        Gauge.builder(
            "app.db.connections.idle",
            pool,
            ConnectionPool::idleConnections
        ).description("Number of database connections currently idle")
         .tag("pool", "primary")
         .register(registry);

        Gauge.builder(
            "app.db.connections.pending",
            pool,
            ConnectionPool::pendingRequests
        ).description("Number of requests waiting for a database connection")
         .tag("pool", "primary")
         .register(registry);
    }
}
~~~

`ConnectionPool` here represents the application's pool library type; actual getter names depend on the library. Only register states that the pool provides reliably. If the library already has equivalent meters, use the existing ones instead of creating a duplicate set of measurements.

### Reading Pool Metrics Together

Active connections staying near maximum for a long time can signal pool saturation. Rising pending requests indicate threads needing connections are having to wait. Idle connections equal to 0 is not always an error; check it alongside load, wait times, and pool limits.

Do not rely solely on active connections to conclude the database is slow. Connections might be held too long by application code, long-running transactions, or sudden load spikes. Combine Gauges with Timers measuring connection acquisition time and query duration to find the root cause.

## 5. Choosing Gauge for Running Tasks

Running task count is a state that can increase when starting and decrease upon completion. You can use `AtomicInteger` as the state source:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.concurrent.Callable;
import java.util.concurrent.atomic.AtomicInteger;

@Component
public class TaskMetrics {

    private final AtomicInteger runningTasks = new AtomicInteger();

    public TaskMetrics(MeterRegistry registry) {
        Gauge.builder(
            "jobs.running",
            runningTasks,
            AtomicInteger::get
        ).description("Number of tasks currently executing")
         .register(registry);
    }

    public <T> T track(Callable<T> task) throws Exception {
        runningTasks.incrementAndGet();
        try {
            return task.call();
        } finally {
            runningTasks.decrementAndGet();
        }
    }
}
~~~

`AtomicInteger` provides safe updates and reads when multiple threads change the task count concurrently. The `finally` block ensures the count is decremented both when the task returns normally and when it throws an exception.

Do not use a plain `int` variable and increment/decrement it from multiple threads without synchronization. Concurrent updates can lose changes and cause the Gauge to display an inaccurate count.

### With Asynchronous Tasks

If work is submitted and completed on different threads, keep the counter incremented until the completion callback runs. Also handle cases where the executor rejects the work:

~~~java
public CompletableFuture<Result> submit(Callable<Result> task) {
    runningTasks.incrementAndGet();

    try {
        return CompletableFuture.supplyAsync(() -> {
            try {
                return task.call();
            } catch (Exception ex) {
                throw new CompletionException(ex);
            } finally {
                runningTasks.decrementAndGet();
            }
        }, executor);
    } catch (RejectedExecutionException ex) {
        // Work did not run, so revert the incremented count.
        runningTasks.decrementAndGet();
        throw ex;
    }
}
~~~

The example requires the `executor` and `runningTasks` fields to be managed in the same component. In real flows, ensure each task increments once and decrements once. If there are multiple timeout, cancellation, or retry branches, clearly define which branch is responsible for finishing so the counter is not decremented twice.

## 6. Lifecycle of the Object Observed by a Gauge

A Gauge typically holds a weak reference to the observed object. This prevents Micrometer from retaining an object no longer used by the application merely because a Gauge was registered. However, if no strong reference to the state object remains, the garbage collector can reclaim that object.

Once the object is reclaimed, the Gauge may return `NaN` because it can no longer read a value. The backend may display gaps or invalid values depending on formatting and handling rules.

Example to avoid:

~~~java
// Do not drop the AtomicInteger after registering.
Gauge.builder(
    "jobs.running",
    new AtomicInteger(),
    AtomicInteger::get
).register(registry);
~~~

The `AtomicInteger` object is created inline. With no remaining strong reference, it can be reclaimed by the garbage collector. Instead, store the state object in a bean field or an object with a sufficiently long lifecycle:

~~~java
private final AtomicInteger runningTasks = new AtomicInteger();

public TaskMetrics(MeterRegistry registry) {
    Gauge.builder(
        "jobs.running",
        runningTasks,
        AtomicInteger::get
    ).register(registry);
}
~~~

For a queue or connection pool, the component holding the queue/pool in a field usually already provides the necessary strong reference. Do not create a Gauge on a temporary object if no owner retains that object.

## 7. Gauges and Consistency When Reading Concurrent State

The Gauge reader function can be invoked while the application is mutating state. The data source should provide a safe read mechanism suited to its concurrency model:

- Use `AtomicInteger` or `AtomicLong` for a count updated from multiple threads.
- Use concurrent collections or an appropriate queue when observing queue size.
- Use official getters of the connection pool rather than maintaining a parallel counter that can easily drift from the real pool.
- Keep the reader function simple, fast, and free of side effects.

A Gauge does not guarantee an atomic snapshot across multiple independent state fields. For example, `active`, `idle`, and `pending` are read very close together in time, yet do not necessarily form a strictly synchronized snapshot. Do not assume that summing individual Gauges always equals an exact total at the same instant.

For a state computed from multiple fields, use a consistent snapshot API if the library provides one. Otherwise, accept minor discrepancies due to concurrency and clearly document how to interpret the metrics.

## 8. Tags and Gauge Cardinality

A Gauge is subject to cardinality just like any other meter. Each combination of name and tags can create a distinct meter/time series. Choose tags with small, stable value sets:

| Recommended | Avoid |
| --- | --- |
| `queue=email`, `queue=report` | Unique `queue_id` per request |
| `pool=primary`, `pool=replica` | `connection_id` |
| `worker_group=thumbnail`, `worker_group=export` | `task_id` or `user_id` |
| `region=ap-southeast-1` | `request_id` or `session_id` |

If the application has thousands of dynamic queues created per customer, do not register a separate Gauge for each queue without an explicit bound. You can measure the total element count, group by queue type, or only instrument critical pools/queues.

## 9. Do Not Use Gauge for Every Quantity

A Gauge fits current state, but some questions require other meters:

| Need | Choice | Reason |
| --- | --- | --- |
| Number of tasks currently running | Gauge | Value can rise/fall with task lifecycle |
| Total number of tasks run | Counter | Cumulative quantity |
| Task completion rate | Counter combined with backend rate calculation | Need to track events over time |
| Queue wait time | Timer | Measures duration each task waits |
| Processed payload size | DistributionSummary | Observes value distribution |
| Number of active connections | Gauge | Current pool state |
| Total connections created | Counter | Cumulative connection creation events |

Do not create a Gauge by holding a total-events-occurred variable when a Counter expresses the semantics better. A Counter can be handled properly by the backend for resets and rate calculations; a Gauge is understood as a value that can go up and down.

## 10. Testing Gauges with SimpleMeterRegistry

You can use `SimpleMeterRegistry` to verify a Gauge reads the right current state:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;

import static org.assertj.core.api.Assertions.assertThat;

class GaugeMetricsTest {

    @Test
    void gaugeReadsCurrentValueFromStateObject() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        AtomicInteger runningTasks = new AtomicInteger(2);

        Gauge gauge = Gauge.builder(
            "jobs.running",
            runningTasks,
            AtomicInteger::get
        ).register(registry);

        assertThat(gauge.value()).isEqualTo(2.0);

        runningTasks.incrementAndGet();

        assertThat(gauge.value()).isEqualTo(3.0);

        registry.close();
    }
}
~~~

The test proves the Gauge reads the new value from the same state object instead of retaining a copy at registration time. Additional scenarios can be covered:

- Queue grows after `submit` and shrinks after `poll`.
- Task counter returns to 0 after a task finishes or throws an exception.
- When an executor rejects a task, the counter does not stay inflated.
- Connection pool Gauges reflect current getters.
- State objects retain strong references throughout the meter's lifecycle.
- Tags do not contain high-cardinality identifiers.

Unit tests with `SimpleMeterRegistry` confirm the reader function and state update logic. To verify metrics are actually exported, test the endpoint or target registry in an integration test.

## 11. How to Choose a Gauge Data Source

Before registering a Gauge, determine:

1. Is the quantity genuinely a current state that can increase or decrease?
2. Which object is the most reliable data source?
3. Does that object live longer than the Gauge and have a strong reference?
4. Is the reader function safe when multiple threads update concurrently?
5. Is reading the value fast and free of side effects?
6. Do tags have a bounded value set and are they useful for queries?
7. Are there complementary Counter or Timer metrics to explain trends?

For queue depth, observe the actual queue. For connection counts, prefer the connection pool's getters or binder. For running task counts, use a thread-safe state counter and ensure increments/decrements occur exactly once. When the data source and lifecycle are chosen properly, a Gauge provides a reliable state snapshot to detect bottlenecks, saturation, and load fluctuations in Java applications.
