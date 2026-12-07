# A Gauge Reads the Current Value of the Monitored Object

## A Gauge Measures State at Observation Time

Micrometer provides **Gauge** to observe the current value of an object or a state in a Java application. A Gauge is suited for quantities that can increase, decrease, or change over time, such as the number of requests currently being processed, the number of messages in a queue, the number of open connections, the number of running tasks, or the number of entries currently in a cache.

The core characteristic of a Gauge is that **it reads the current state when observed**. A Gauge does not record every change to the object. If the number of active requests goes from 2 to 5, then 3, then 4 between two scrapes, the backend may only see the value 2 on the first scrape and 4 on the next. Intermediate values do not automatically become a historical series.

This distinguishes a Gauge from a Counter and a Timer. A Counter records cumulative events; a Timer records the duration of operations; a Gauge reflects a state existing at the time of reading. Choosing the right meter type helps queries and alerts preserve operational meaning.

## When Should You Use a Gauge?

A Gauge is appropriate when the operational question takes the form: "How many are there right now?", "What is the current usage?", or "What state is the value in?".

Common examples:

| State to observe | Gauge quantity | Meaning |
|---|---|---|
| Requests being processed | Number of active requests | Concurrency level at scrape time |
| Work queue | Number of waiting items | Current backlog level |
| Open connections | Number of existing connections | Pool utilization at observation time |
| Cache | Number of existing entries | Current cache size |
| Running tasks | Number of incomplete tasks | Work currently occupying resources |
| Memory currently in use | Number of bytes in use | Memory state at sampling time |

Some quantities look like counts but have different semantics. The total number of requests received is a cumulative counter and should use a Counter. The number of requests currently being processed is a current state and fits a Gauge. Total request processing time is duration data and fits a Timer.

Do not choose a Gauge simply because the value is numeric. Determine upfront whether the measurement represents events that occurred, completed durations, or a currently existing state.

## How a Gauge Reads Values from an Object

### Registering a Gauge with a Mutable Object

A Gauge is typically created with a source object and a function that reads a value from that object. The reader function returns a number that can be converted to a double.

Example tracking the number of active requests:

~~~java
AtomicInteger activeRequests = new AtomicInteger();

Gauge.builder(
        "http.server.active.requests",
        activeRequests,
        AtomicInteger::get
    )
    .description("Number of requests currently being processed")
    .register(registry);
~~~

Whenever a request starts, the application increments the value; when the request finishes, the application decrements the value:

~~~java
activeRequests.incrementAndGet();
try {
    handleRequest();
} finally {
    activeRequests.decrementAndGet();
}
~~~

When the registry or backend reads the Gauge, Micrometer invokes the value-reading function on the source object. If the current value is 7, the Gauge provides 7 for that observation. After a request completes, the value may drop to 6 on the next read.

In a real application, the source object should be the state that the component manages and updates consistently. You can use `AtomicInteger` or `AtomicLong` for simple state counters, or use a collection/thread-safe object when you need to observe the size or a property of an object.

### Tracking the Size of a Collection or Queue

A Gauge does not have to track an integer variable. It can observe a property of an object:

~~~java
BlockingQueue<Job> pendingJobs = new LinkedBlockingQueue<>();

Gauge.builder(
        "worker.queue.depth",
        pendingJobs,
        BlockingQueue::size
    )
    .description("Number of jobs waiting in the queue")
    .register(registry);
~~~

When the backend samples, Micrometer calls the `size` method on the queue and reads the number of elements at that moment. The application does not need to increment or decrement a separate Gauge variable on every enqueue or dequeue, provided the observed object itself is the source of state to be measured.

If the queue is replaced at runtime, you must ensure the Gauge still observes the current active object. A Gauge registered with an old queue object does not automatically switch to a new queue just because an application variable is reassigned. When the source needs to change, design a stable state holder or re-register the meter under a controlled mechanism.

## Keeping a Strong Reference to the Source Object

### Why Can a Gauge Return NaN?

Micrometer typically holds a weak reference to the Gauge's source object. This prevents a meter from inadvertently keeping application objects alive merely because they are being instrumented.

Consequently, the application must hold a strong reference to the source object for as long as the Gauge needs to observe it. If the source object has no remaining strong references elsewhere, the garbage collector can reclaim the object. When that happens, the Gauge can no longer read a value and may return `NaN`. The backend may display an invalid value, drop the sample, or handle it according to its own rules.

The following example is error-prone:

~~~java
Gauge.builder(
        "worker.active",
        new AtomicInteger(0),
        AtomicInteger::get
    )
    .register(registry);
~~~

The `AtomicInteger` object is created inline in the call, and no variable or field holds a strong reference to it. After registration, you must not assume that the Gauge will keep the object alive indefinitely.

A safer approach is to store the object in a component field:

~~~java
@Component
public class WorkerMetrics {

    private final AtomicInteger activeWorkers = new AtomicInteger();

    public WorkerMetrics(MeterRegistry registry) {
        Gauge.builder(
                "worker.active",
                activeWorkers,
                AtomicInteger::get
            )
            .description("Number of active workers")
            .register(registry);
    }

    public void workerStarted() {
        activeWorkers.incrementAndGet();
    }

    public void workerFinished() {
        activeWorkers.decrementAndGet();
    }
}
~~~

The `activeWorkers` field holds a strong reference throughout the lifecycle of `WorkerMetrics`. The Gauge can continue reading the current value as long as the component and source object exist.

The rule to remember is to **keep the source object alive long enough**, not just keep the returned `Gauge` object. Storing the `Gauge` handle in a field can be useful for meter management, but by itself it does not replace a strong reference to the source object.

### The Source Object Must Reflect Actual State

If a Gauge observes a collection, that collection must be the accurate data source for the state being observed. If the application maintains a separate counter variable, that variable must be updated across all success, failure, timeout, and cancellation paths.

A state counter that misses a decrement operation can grow indefinitely even after the actual number of requests has dropped. Conversely, decrementing twice can make the Gauge negative. State updates must be designed inside `try`/`finally` blocks or an equivalent lifecycle mechanism to ensure all exit paths remain balanced.

When multiple threads update concurrently, use appropriate synchronization or thread-safe structures. Do not use a plain `long` or `int` variable read/written by multiple threads without synchronization, as the result may be inconsistent or suffer from data races.

## A Gauge Only Observes When Read

### Scrape Frequency Affects Resolution

A Gauge does not emit an event every time its value changes. The registry reads the value when the backend scrapes or when an exporter samples to send data. Therefore, collection frequency affects the ability to observe fluctuations.

For example, a queue spikes to 100 elements and drops back to 0 between two scrapes. If no read occurs while the backlog is at 100, the dashboard may never show that peak.

This does not mean the Gauge is reading incorrectly. A Gauge answers the question about the state at observation time. If you need to record every enqueue/dequeue event, the total number of tasks, or the number of times the queue exceeds a threshold, add a Counter or an appropriate event mechanism. If you need the distribution of wait times for individual tasks, measure with a Timer.

You can adjust the scrape or push interval to observe more frequently, but collecting too densely increases ingestion, storage, and query costs. Choose the frequency based on the rate of change and operational goals.

### A Gauge Does Not Store History of Intermediate States

Suppose the number of open connections changes as follows:

~~~text
Time:    10:00:00  10:00:01  10:00:02  10:00:03
Value:          2         8         5         3
Scrape:         *                             *
~~~

The backend only observes values at scrape times. If scrapes only occur at 10:00:00 and 10:00:03, the data may record 2 and then 3; the values 8 and 5 do not appear in the data series.

If the requirement is to detect peak connection counts or backlog within a period, choose an appropriate collection interval or supplement with another statistical meter. You cannot accurately infer the maximum value that occurred between two scrapes solely from the remaining Gauge samples.

## Gauge and Other Meter Types

| Need | Meter to use | Reason |
|---|---|---|
| Total requests received | Counter | Cumulative event count |
| Requests currently being processed | Gauge | Current concurrency state |
| Processing time per request | Timer | Records duration and distribution |
| Payload size per request | DistributionSummary | Records value distribution |
| Number of times items were added to queue | Counter | Cumulative enqueue events |
| Number of items currently in queue | Gauge | Current size |
| Number of times queue exceeded threshold | Counter | Threshold-breach events |
| Time a task spends in queue | Timer | Wait duration per task |

A system can use multiple meters for the same component because each meter answers a different question. For instance, for a worker pool, a Gauge measures the number of busy workers, a Counter measures total completed jobs, and a Timer measures processing time per job. You should not force all measurements into a single Gauge.

A Gauge usually does not make sense when applying a `rate` function as with a Counter. If you want to know the rate of change of a state, you can analyze the Gauge series over time, but the result is the rate of state change and must be interpreted differently from an event rate. For event counts, use a Counter and an appropriate rate function.

## Integrating Gauge in Spring Boot

In Spring Boot, register a Gauge once when the component is initialized and inject `MeterRegistry` via constructor. The source object is held in a field to prevent it from being reclaimed by the garbage collector.

Example tracking the number of active tasks:

~~~java
@Component
public class TaskMetrics {

    private final AtomicInteger activeTasks = new AtomicInteger();

    public TaskMetrics(MeterRegistry registry) {
        Gauge.builder(
                "task.active",
                activeTasks,
                AtomicInteger::get
            )
            .description("Number of active tasks")
            .tag("component", "worker")
            .register(registry);
    }

    public void execute(Task task) {
        activeTasks.incrementAndGet();
        try {
            task.run();
        } finally {
            activeTasks.decrementAndGet();
        }
    }
}
~~~

When the component is created, the Gauge is registered on the registry provided by Spring. Each time a task starts, the state increases; regardless of how it finishes, `finally` decreases the state. When the registry samples, it reads the current value of `activeTasks`.

If the application has multiple workers or task types, you can use tags with a bounded set of values such as `component` or `task_type`. Do not create a new tag for each task ID, request ID, or user ID, because the number of time series will grow with the number of objects processed.

For a queue managed by Spring or another library, you can register a Gauge on the queue itself if you have access to that object and an appropriate size-reading API. Keep the queue reference stable in the managing component.

## Synchronization and Performance of the Gauge Reader Function

The Gauge reader function is invoked when the registry samples. This function should be lightweight, fast, non-blocking, and free of side effects.

Prefer:

- Reading an `AtomicInteger` or `AtomicLong`.
- Reading `size` or a low-cost state property.
- Using thread-safe APIs if the object is updated by multiple threads.
- Returning a meaningful value even while the system is starting up or shutting down.

Avoid executing database queries, making HTTP calls, waiting on long locks, or traversing very large data structures inside the Gauge reader function. Those operations can slow down the scrape cycle, block metrics collection threads, or add extra load to the monitored system.

Do not update state inside the Gauge reader function. The supplier should only observe, not increment/decrement counters or perform business logic. If every read alters the value, the measurement will depend on scrape frequency and no longer reflect true state.

If complex computation is needed, update a separate aggregated value in a business thread or background task, then let the Gauge read the prepared value. Consider the freshness of the aggregated value and ensure synchronization when multiple threads update it.

## Aggregating Gauges Across Multiple Instances

When running multiple instances, each instance typically exports a Gauge for its local state. Aggregating these values must be based on the meaning of the quantity.

For example, the total number of waiting items across all queues can be computed by summing each instance's Gauge if each queue is a distinct partition. However, CPU utilization or average queue length may require a different aggregation. For the number of active workers per instance, the sum can be useful to know system-wide busy workers; the `max` value can be useful to find the most heavily loaded instance.

Do not assume every Gauge can be summed. If each instance reports pool utilization percentage, summing percentages across instances is meaningless. You may need a weighted average by pool capacity or to display each instance separately.

Tags such as `service`, `region`, `instance`, or `pool` help distinguish measurement sources. Tags must have cardinality appropriate to the lifecycle and deployment scale. With dynamic instances, understand how the backend removes stale series when an instance stops to avoid old data being mistaken for current state.

## Testing a Gauge

You can use `SimpleMeterRegistry` to verify that a Gauge reads the current value from the source object:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
AtomicInteger activeTasks = new AtomicInteger(3);

Gauge.builder("task.active", activeTasks, AtomicInteger::get)
    .register(registry);

assertThat(registry.get("task.active")
    .gauge()
    .value()).isEqualTo(3.0);

activeTasks.set(5);

assertThat(registry.get("task.active")
    .gauge()
    .value()).isEqualTo(5.0);
~~~

This test confirms that the Gauge reads the new value from the same source object rather than retaining a copy of the value at registration time.

For a real component, you should verify:

1. The Gauge is registered with the right name and tags.
2. The initial value reflects the initial state.
3. Increment, decrement, or collection-modification operations cause the Gauge to reflect the new value.
4. Success, exception, timeout, and cancellation paths all update state in a balanced way.
5. The source object remains kept alive for the required observation lifecycle.
6. The reader function does not perform I/O or blocking operations.
7. The actual exporter exports the value and dashboards interpret the unit correctly.

`SimpleMeterRegistry` tests behavior at the Micrometer layer. It does not prove that the backend scrapes at the right interval, retains stale series, or handles `NaN` values in a specific way. Those details must be verified at the exporter and backend layers.

## Cardinality and Lifecycle of a Gauge

A Gauge is usually created for an object or a group of states. If the application creates a Gauge per user, per request, or per job and attaches a unique ID to a tag, the number of time series grows rapidly and puts pressure on memory, ingestion, storage, and queries.

Prefer groups with bounded value sets, such as `queue_name`, `pool`, `component`, or `outcome`. If you need to track the state of millions of individual objects, metrics are usually not the right tool; logs, traces, or a dedicated state storage system can serve better.

You also need to determine when the source object ends its lifecycle. If the object is reclaimed, the Gauge can no longer read a value. If a new object replaces an old object, update the registration mechanism or use a stable state holder so the Gauge continues observing the right source.

Do not re-register a Gauge on every request or every state update. Register once per stable meter identity and update the source object. Micrometer manages meters by name, tags, and type; repeatedly registering with the same identity does not create an independent series for each call.

## Common Mistakes

**Using a Gauge to count total events.** A Gauge reflects current state. Total requests or completed jobs should use a Counter.

**Not keeping a reference to the source object.** A Gauge can lose its ability to read when the object is reclaimed by the garbage collector and return `NaN`. Keep the object in a field or an appropriate lifecycle-managed structure.

**Assuming a Gauge records every change.** A Gauge is only read during scrape or sampling. Intermediate states between two reads may not appear.

**Creating a counter variable but forgetting to decrement on error paths.** State will drift over time. Use `try`/`finally` or an equivalent lifecycle mechanism to keep it balanced.

**Using a slow supplier or one with side effects.** A Gauge reader function should be lightweight and purely observational. Avoid I/O, long locks, or business state updates inside the supplier.

**Summing every Gauge across instances.** Aggregate only when the quantity is meaningfully additive. Percentages or relative utilization usually require a different aggregation.

**Creating tags with unique values per object.** Cardinality surges and makes monitoring costs hard to control. Use bounded groups or other observability tools for fine-grained identifiers.

## Gauge Design Checklist

Before putting a Gauge into production, verify:

1. Does the value truly represent a current state?
2. If you need to count events or measure duration, have you chosen an appropriate Counter or Timer?
3. Is the source object held by a strong reference throughout the required measurement lifecycle?
4. Is the reader function fast, safe under concurrent execution, and free of side effects?
5. Do all task start/end paths update state in a balanced manner?
6. Is the scrape frequency sufficient to observe important fluctuations?
7. Is it acceptable to miss peak values between two scrapes?
8. Does aggregation across instances match the semantics of the quantity?
9. Do tags have a bounded value set and controlled cardinality?
10. Do tests confirm the Gauge reads new values and the exporter actually exports the measurement?

## Conclusion

Micrometer's Gauge provides an observation of an object's current state at the moment the registry samples. It fits active request counts, queue sizes, open connection counts, and quantities that can rise and fall while the application runs.

To make a Gauge reliable, keep a strong reference to the source object, use thread-safe data, keep the reader function lightweight and observational only, and distinguish current state from cumulative events and durations. Scrape frequency, cardinality, and cross-instance aggregation must also align with the meaning of the measurement.
