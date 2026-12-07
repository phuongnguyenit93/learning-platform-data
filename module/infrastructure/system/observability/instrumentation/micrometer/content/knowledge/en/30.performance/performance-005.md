# Gauge Sampling Cost and the Risk of Slow Value Functions

A Micrometer `Gauge` represents a current value such as queue depth, active workers, or used capacity. Unlike `Counter` and `Timer`, a `Gauge` does not accumulate every change that happens between two collections. The registry invokes the value function when the meter is observed or exported; the value returned at read time becomes the sample sent to the backend.

Because of this behavior, the `Gauge` value function becomes part of the telemetry collection path. If the function simply reads an atomic variable, overhead is usually tiny. If it traverses thousands of elements, waits on locks, queries a database, or calls another service, the scrape/export itself can slow down. This lesson focuses on sampling costs, common pitfalls, and replacing expensive read functions with pre-updated state.

## Objectives

After this lesson, you will be able to:

- Explain when Micrometer invokes a `Gauge` value function.
- Estimate sampling cost based on `Gauge` count, scrape frequency, and instance count.
- Recognize read functions with high complexity, blocking I/O, or lock contention.
- Understand the impact of slow `Gauge`s on Prometheus endpoints and export cycles.
- Replace expensive computations with `AtomicInteger`, `AtomicLong`, or snapshots.
- Track snapshot age and refresh failures so stale data is not hidden.
- Distinguish current `Gauge` values from event counts or interval peaks.
- Measure and benchmark instrumentation overhead before deployment.

## When Does a Gauge Sample?

A `Gauge` is a handle to read a current value. When a registry or meter reader measures the `Gauge`, the registered function runs to obtain a sample. With Prometheus, this typically happens during a scrape of the metrics endpoint. With push-based periodic registries, reads typically occur when the registry collects and exports a metrics batch.

This leads to three consequences:

1. The `Gauge` value function runs on the collection schedule or whenever the value is requested—not on every business state change.
2. If there are multiple registries, readers, or collection passes, the value function may be invoked multiple times. Never design the function assuming it will be called only once.
3. Values occurring between two samples are not retained by the `Gauge`. A brief spike that appears and vanishes between two scrapes may never show up in the backend.

Micrometer describes a `Gauge` as a meter sampled when observed. If a value changes repeatedly between two collections, the backend only receives the sample at read time; intermediate values are not summed or retained.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant State as State
    participant Registry as MeterRegistry
    participant Backend as Backend
    App->>State: Update state
    App->>State: Update state
    App->>State: Update state
    Backend->>Registry: Scrape or export
    Registry->>State: Call Gauge read function
    State-->>Registry: Current value
    Registry-->>Backend: Send sample
~~~

For example, a queue reaches depths of 10, 30, 5, and then returns to 12 before the next scrape. The `Gauge` may only report 12. If you need to know the queue peaked at 30, you must track extrema or distributions using a separate accumulating mechanism; a current `Gauge` alone is not enough.

## Cost of a Single Sampling Pass

A `Gauge` typically performs one read when collected. The total cost of a collection pass depends on the number of `Gauge`s and the cost of each `Gauge`'s read function:

| Factor | Impact |
|---|---|
| Number of `Gauge`s | More read functions are invoked per collection pass |
| Read function complexity | O(1) is usually cheaper than O(n) collection traversal |
| Scrape/export frequency | Shorter intervals run the same read function more often |
| Instance count | System-wide work scales with replica count |
| Registry/reader count | A single state object may be read across multiple collection paths |
| Resource contention | Locks, CPU, I/O, or connection pools are shared with workload |

A rough model can be used for budgeting:

\[
C_{total} \approx N \times F \times \sum_{i=1}^{M} C_i
\]

Where:

- \(N\) is the number of instances.
- \(F\) is the number of collections per second per instance.
- \(M\) is the number of collected `Gauge`s.
- \(C_i\) is the average cost of the \(i\)-th `Gauge` read function.

This is a workload estimation model, not an exact latency prediction formula. A blocking read function can inflate collection duration by its wait time, while concurrent read functions can contend on CPU, locks, or connection pools.

For example, a service has 20 replicas, each exposing 100 `Gauge`s, and Prometheus scrapes every 15 seconds. Each instance performs roughly \(100 / 15 = 6.7\) `Gauge` reads per second; the whole cluster performs roughly \(20 \times 100 / 15 = 133.3\) reads per second if each scrape reads each `Gauge` once. If one `Gauge` runs a 40 ms database query, it can consume roughly 40 ms during every scrape of every replica while adding periodic load to the database.

Do not judge cost solely by the microseconds of a single read. Consider call counts, replica counts, collector counts, contention, and the effect on scrape duration.

## What Problems Do Slow Gauge Read Functions Cause?

The read function executes on the telemetry collection path. Depending on the registry and collection mode, a slow function can cause:

- **Slow scrape endpoint responses:** Prometheus must wait for the application to construct the entire exposition response.
- **Scrape timeouts:** if the endpoint fails to return before the scrape timeout, the scrape can fail and all metrics in that pass are lost.
- **Delayed export cycles:** push registries may complete batches later than scheduled.
- **Thread starvation:** overlapping scrapes can tie up threads serving the metrics endpoint.
- **Lock contention:** the read function waits on locks held by business threads, or holds locks too long itself.
- **Extra load on dependencies:** periodic metrics scrapes hitting databases or APIs generate non-business traffic.
- **Amplification effect:** higher replica counts and scrape frequencies multiply the cost of expensive read functions.

One key takeaway: scraping is a monitoring activity. If the scrape endpoint has to wait on a database query just to report queue depth, monitoring itself can overload the database right when the application is already stressed.

## Anti-Pattern: Traversing a Queue Inside the Read Function

A common example is using `ConcurrentLinkedQueue.size()` as a `Gauge`:

~~~java
import java.util.concurrent.ConcurrentLinkedQueue;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public final class QueueMetrics {

    private final ConcurrentLinkedQueue<Runnable> queue =
        new ConcurrentLinkedQueue<>();

    public QueueMetrics(MeterRegistry registry) {
        Gauge.builder("worker.queue.depth", queue, ConcurrentLinkedQueue::size)
            .description("Current number of items in the worker queue")
            .register(registry);
    }
}
~~~

This snippet is concise yet hides a cost. The Java API explicitly documents that `ConcurrentLinkedQueue.size()` is not a constant-time operation; it traverses elements in O(n) and may return an inaccurate result when the queue is modified concurrently. For a large queue, every scrape may iterate over thousands or millions of nodes.

Worse still, queues grow precisely when the system is under heavy load. Scrapes then slow down even further, metrics requests consume more resources, and diagnostics become harder.

Not all `collection.size()` methods share the same complexity. Check the specific implementation. For example, some structures maintain a pre-computed size counter and return in O(1), whereas other concurrent collections must traverse elements. Never infer cost from the method name `size()` alone.

## Work That Should Not Live Inside a Gauge Read Function

A `Gauge` read function should be cheap, non-blocking, and free of side effects. Avoid the following operations:

| Operation in Read Function | Risk |
|---|---|
| Calling `repository.count()` or SQL queries | Consumes connection pools and loads the database on scrape intervals |
| Making HTTP/gRPC dependency calls | Scrapes depend on latency or availability of external services |
| Traversing large collections | O(n) cost scaling with data size |
| Serializing objects or building large snapshots | CPU and allocations spike during scrapes |
| Waiting on `synchronized` locks | Scrapes get blocked by business threads holding the lock |
| Recomputing the same quantity repeatedly | Repeats work the application could maintain incrementally |
| Writing logs or mutating state | Read function is no longer pure; multiple scrapes repeat side effects |
| Lazy-loading data | First scrape may trigger unexpected initialization or I/O |

Example to avoid:

~~~java
Gauge.builder(
    "orders.pending",
    orderRepository,
    repository -> repository.countByStatus("PENDING")
).register(registry);
~~~

This function turns every sampling pass into a database query. If many instances are scraped concurrently, queries can run across the whole cluster simultaneously. When the database slows down, the metrics endpoint slows down with it.

## Good Pattern: Update an AtomicInteger on Events

If you need the number of pending tasks, maintain a counter updated upon enqueue and dequeue. The `Gauge` simply reads the atomic value:

~~~java
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.Objects;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public final class WorkerQueue {

    private final ConcurrentLinkedQueue<Runnable> queue =
        new ConcurrentLinkedQueue<>();

    private final AtomicInteger pendingTasks = new AtomicInteger();

    public WorkerQueue(MeterRegistry registry) {
        Gauge.builder(
                "worker.queue.depth",
                pendingTasks,
                AtomicInteger::get
            )
            .description("Pending tasks count, updated on enqueue/dequeue")
            .baseUnit("tasks")
            .register(registry);
    }

    public void submit(Runnable task) {
        Objects.requireNonNull(task, "task");
        pendingTasks.incrementAndGet();
        queue.offer(task);
    }

    public Runnable poll() {
        Runnable task = queue.poll();
        if (task != null) {
            pendingTasks.decrementAndGet();
        }
        return task;
    }
}
~~~

The `Gauge` merely calls `AtomicInteger.get()`, which is O(1) and avoids traversing the queue. The counter is maintained on business events rather than recomputing state during scrapes.

This example uses an unbounded `ConcurrentLinkedQueue`, so `offer` returns `true` once `task` is verified non-null. If you replace it with a bounded queue, increment the counter only when enqueue succeeds and roll back if the operation is rejected or interrupted. Every enqueue and dequeue path must go through this wrapper; if other code modifies the queue directly, `pendingTasks` will drift from the true queue state.

Under concurrent operations, the counter may reflect a very brief snapshot slightly before or after the queue update. If strict consistency between queue and counter is required, synchronize both operations and measure lock overhead. For operational dashboards, a cheap approximate gauge with clearly documented semantics is usually far more valuable than an expensive traversal on every scrape.

## Good Pattern: Snapshots for Expensive Computations or Queries

Some quantities cannot be maintained via simple increment/decrement operations, such as pending records across multiple partitions or statistics aggregated from multiple sources. In such cases, decouple computation from the `Gauge` read function.

The pattern has three parts:

1. A separate task refreshes the snapshot on a controlled schedule.
2. The new snapshot is published via an `AtomicReference`.
3. The `Gauge` only reads pre-computed fields from the snapshot.

~~~java
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

public final class QueueSnapshotMetrics {

    private static final class Snapshot {
        private final long pending;
        private final long capturedAtNanos;

        private Snapshot(long pending, long capturedAtNanos) {
            this.pending = pending;
            this.capturedAtNanos = capturedAtNanos;
        }
    }

    private final AtomicReference<Snapshot> snapshot =
        new AtomicReference<>(new Snapshot(0, System.nanoTime()));

    public QueueSnapshotMetrics(MeterRegistry registry) {
        Gauge.builder(
                "worker.queue.depth",
                snapshot,
                ref -> ref.get().pending
            )
            .description("Pending tasks according to the latest snapshot")
            .baseUnit("tasks")
            .register(registry);

        Gauge.builder(
                "worker.queue.snapshot.age",
                snapshot,
                ref -> TimeUnit.NANOSECONDS.toSeconds(
                    System.nanoTime() - ref.get().capturedAtNanos
                )
            )
            .description("Age of the latest queue snapshot")
            .baseUnit("seconds")
            .register(registry);
    }

    public void refresh(long pendingCount) {
        snapshot.set(new Snapshot(pendingCount, System.nanoTime()));
    }
}
~~~

A scheduler or background thread can call `refresh` after reading the source data. The `Gauge` never touches a repository or database; it only reads an `AtomicReference` and an immutable object.

The snapshot carries its creation timestamp so operators know how stale the metric is. If the refresh task fails, keep the last successful snapshot and increment a separate refresh-failure `Counter`. Never replace failures with `0`, as `0` could be misinterpreted as an empty queue.

### Controlled Refresh Scheduling

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class QueueSnapshotRefresher implements AutoCloseable {

    private final ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

    private final QueueSnapshotMetrics metrics;
    private final QueueRepository repository;
    private final Counter refreshFailures;

    public QueueSnapshotRefresher(
        QueueSnapshotMetrics metrics,
        QueueRepository repository,
        MeterRegistry registry
    ) {
        this.metrics = metrics;
        this.repository = repository;
        this.refreshFailures = Counter.builder(
                "worker.queue.snapshot.refresh.failures"
            )
            .description("Number of failed queue snapshot refreshes")
            .register(registry);
    }

    public void start() {
        scheduler.scheduleWithFixedDelay(
            () -> {
                try {
                    long pending = repository.countPending();
                    metrics.refresh(pending);
                } catch (RuntimeException exception) {
                    refreshFailures.increment();
                }
            },
            0,
            5,
            TimeUnit.SECONDS
        );
    }

    @Override
    public void close() {
        scheduler.shutdown();
    }
}
~~~

The refresh task runs on a dedicated executor using `scheduleWithFixedDelay`, ensuring one execution finishes before the next starts. Still, the repository needs proper timeouts. If a query hangs indefinitely, the snapshot goes stale and the scheduler cannot refresh again. Monitor snapshot age, refresh failures, and executor health.

Do not increase refresh frequency merely to make dashboards look smoother. Pick an interval matching the data freshness operational decisions actually require. If a snapshot delayed by 5 seconds remains useful, there is no need to query the source every 100 ms.

## Keep a Strong Reference to the Observed Object

Micrometer `Gauge`s typically hold a weak reference to the observed object so they do not prevent garbage collection. If the application does not keep a strong reference, the object may be garbage-collected; the `Gauge` may then report `NaN` or disappear depending on the registry.

Example keeping the state object in a field tied to the component lifecycle:

~~~java
public final class PoolMetrics {

    private final AtomicInteger activeConnections = new AtomicInteger();

    public PoolMetrics(MeterRegistry registry) {
        Gauge.builder(
                "db.pool.connections.active",
                activeConnections,
                AtomicInteger::get
            )
            .register(registry);
    }
}
~~~

In this example, `PoolMetrics` holds a strong reference to `activeConnections`. If you create a temporary object just to register a `Gauge` without storing it elsewhere, the object may be collected right after the constructor completes.

Avoid keeping a strong reference to an oversized or unnecessarily long-lived object solely to keep a `Gauge` alive. Choose a small, dedicated state object with a clear lifecycle. You can use the `strongReference` builder option when supported by your Micrometer version, though keeping the object as a component field generally makes ownership clearer.

## Thread Safety of the Read Function

A `Gauge` read function can be called while business threads are mutating state. Thus, the read function and state object require clear concurrency semantics:

- Use `AtomicInteger`, `AtomicLong`, or `AtomicReference` for scalars or snapshots.
- Use an immutable snapshot object and swap the reference atomically once a refresh completes.
- Avoid reading multiple separate mutable fields when they must remain mutually consistent.
- Never hold locks for long inside the read function.
- Never use a shared temporary field to store intermediate calculation results.
- Explicitly accept minor point-in-time skew when values are operational approximations.

When multiple values must be consistent with each other, a single immutable snapshot is easier to reason about than multiple independent atomics. For instance, a snapshot can hold `queueDepth`, `activeWorkers`, and `timestamp` captured together; each `Gauge` reads its field from the same snapshot object.

## Choosing a Gauge vs. an Accumulating Meter

`Gauge`s fit current state. Do not use a `Gauge` to track monotonically increasing event counts over time.

| Need | Meter to Use | Reason |
|---|---|---|
| Number of pending tasks | `Gauge` | Current state that can rise or fall |
| Number of open connections | `Gauge` | Current pool state |
| Total requests processed | `Counter` | Must accumulate every occurrence |
| Total errors by type | `Counter` | Must count every error event |
| Request processing duration | `Timer` | Needs count, total time, and duration distribution |
| Payload size per request | `DistributionSummary` | Must accumulate sample distribution |
| Peak queue depth between scrapes | Extrema accumulator or `DistributionSummary` | Current `Gauge` can miss brief spikes |

If the question is "how many times did it happen?", use a `Counter`. If the question is "how many exist right now?", use a `Gauge`. If the question is "what was the maximum in a window?", maintain a windowed extremum or record observations into an appropriate distribution meter.

## Sampling Frequency and Freshness

Increasing scrape frequency makes data fresher, yet calls read functions more frequently. For an O(1) read of an `AtomicLong`, a higher frequency may fit within budget. For an O(n) or I/O read function, higher frequency amplifies the problem.

When designing intervals, consider:

- Maximum data staleness acceptable for dashboards and alerts.
- Number of instances and registries reading the same meter.
- p95/p99 response time of the metrics endpoint.
- Scrape timeout and scrape interval.
- Export step and batch transmission time for push registries.
- Impact on CPU, allocations, GC, and dependencies.
- Snapshot age if using a separate refresh loop.

Do not confuse scrape interval with source data refresh interval. A `Gauge` might be read every 15 seconds while its snapshot only refreshes every 60 seconds; the backend receives fresh samples, yet the underlying value may still be stale. Export snapshot age as well to distinguish fresh samples from fresh source data.

## Measuring and Benchmarking Read Function Cost

To evaluate a read function, measure both its execution time and its effect on the collection thread.

A simple test with `SimpleMeterRegistry` confirms the function is invoked when the `Gauge` is read:

~~~java
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import static org.junit.jupiter.api.Assertions.assertEquals;

class GaugeSamplingTest {

    @Test
    void samplesStateWhenValueIsRead() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        AtomicLong state = new AtomicLong(42);
        AtomicInteger reads = new AtomicInteger();

        Gauge gauge = Gauge.builder(
                "test.gauge",
                state,
                value -> {
                    reads.incrementAndGet();
                    return value.get();
                }
            )
            .register(registry);

        assertEquals(0, reads.get());

        double first = gauge.value();
        assertEquals(42.0, first, 0.0);
        assertEquals(1, reads.get());

        state.set(99);
        double second = gauge.value();
        assertEquals(99.0, second, 0.0);
        assertEquals(2, reads.get());

        registry.close();
    }
}
~~~

This test shows the read function is invoked when `value()` is queried, not when `state` is updated. In real tests, verify values, read counts, and that the state object stays alive.

### What Should You Benchmark?

Use JMH or an appropriate benchmarking tool to compare:

- O(1) atomic read function.
- Collection `size()` read function.
- O(n) collection traversal read function.
- Pre-computed snapshot read function.
- Source query function when evaluating an existing anti-pattern.

Measure at collection sizes and concurrency levels representative of production. Collect:

| Metric | Purpose |
|---|---|
| Average and p50 | Typical cost |
| p95/p99 | Tail latency of the read function |
| Throughput | Sampling operations handled per second |
| CPU | Computation cost |
| Allocation rate | Objects allocated per sample |
| GC pauses | Application impact of allocations |
| Scrape duration | Aggregate impact on the metrics endpoint |
| Scrape failures/timeouts | Severity of impact on the monitoring pipeline |
| Dependency load | Queries or requests triggered by sampling |

Do not benchmark solely against an empty queue. O(n) overhead may look negligible when \(n\) is small yet surge dramatically when the queue fills up. Likewise, never run benchmarks against production traffic without strict impact controls.

## Inspecting in Production

Monitor the metrics endpoint and scrape durations to spot slow read functions. With Prometheus, inspect target health and scrape metrics such as `scrape_duration_seconds`, sample count, scrape timeouts, or scrape failures. If the application endpoint responds slowly, analyze thread dumps or a profiler to determine whether threads are inside a `Gauge` read function, waiting on a lock, or waiting on a dependency.

Signs worth investigating:

- Metrics endpoint response time grows with queue size.
- Scrape timeouts appear whenever the database slows down.
- CPU scales with scrape frequency even though business traffic is flat.
- Thread dumps show scrape handler threads waiting on connection pools or locks.
- Snapshot age increases alongside rising refresh failures.
- Multiple instances execute identical periodic queries concurrently.

With Prometheus, start with queries like these to find targets with slow or failing scrapes:

~~~promql
scrape_duration_seconds{job="checkout"}
up{job="checkout"}
scrape_samples_scraped{job="checkout"}
~~~

`scrape_duration_seconds` indicates how long scraping the target took; `up` equal to `0` indicates the last scrape failed. If scrape duration rises alongside queue size or database slowdowns, audit `Gauge` functions reading queues or databases. These metrics show symptoms on the Prometheus side; application profilers or thread dumps pinpoint the exact offending read function.

Do not simply increase scrape timeouts to mask the issue. Larger timeouts hold scrape threads longer and can cause overlapping scrapes if concurrency is unbounded. Make the read function cheaper or decouple computation from the scrape path.

## Safe Gauge Design Checklist

- [ ] Read function only returns a current value and has no side effects.
- [ ] Read function time complexity has been verified.
- [ ] No database queries, HTTP calls, or blocking I/O inside the read function.
- [ ] No large collection traversals when a count or snapshot can be maintained instead.
- [ ] Does not wait on locks that business threads may hold for long periods.
- [ ] State object has a strong reference and a clear lifecycle.
- [ ] State uses appropriate thread-safe semantics.
- [ ] Minor point-in-time approximation at read time is understood and acceptable.
- [ ] If using snapshots, snapshot age and refresh failures are exposed as metrics.
- [ ] Scrape/export frequency fits within the cost budget.
- [ ] Benchmarked at production-like sizes and concurrency.
- [ ] Monitored scrape duration, timeouts, CPU, and allocations after deployment.

## Common Pitfalls

| Symptom | Possible Cause | Fix |
|---|---|---|
| Scrape endpoint slows down when queue is large | Read function calls `queue.size()` with O(n) complexity | Maintain an atomic count or snapshot |
| Scraping adds database load | `Gauge` calls repository or SQL in callback | Refresh data separately and publish a snapshot |
| `Gauge` values jump or look inconsistent | Reading multiple mutable fields at different times | Use an immutable snapshot |
| `Gauge` reports `NaN` or disappears | Observed object was only weakly referenced and got GC'd | Keep a strong reference in the component |
| Brief queue spikes are missed | Sparse sampling and `Gauge` only reports value at read time | Use an extrema accumulator or distribution meter |
| Increasing scrape frequency spikes CPU | Expensive read function is invoked more often | Reduce read function cost before increasing frequency |
| Snapshot keeps emitting samples yet data is stale | Refresh task failed or hung | Export snapshot age and refresh failure counter |
| Queue depth count turns negative or drifts | Some enqueue/dequeue paths bypass counter updates | Encapsulate operations in an abstraction and test concurrency |
| Read function blocks on a lock | Lock is shared with business processing | Read an atomic/snapshot and shrink critical sections |
| Tests miss slow read functions | Tests assert values only without checking duration or complexity | Benchmark with large datasets and realistic concurrency |

## Takeaways

- A `Gauge` samples its value when collected by a registry or reader; it does not accumulate intermediate values.
- Total cost depends on `Gauge` count, read function cost, scrape/export frequency, instance count, and reader count.
- `Gauge` read functions must be fast, non-blocking, side-effect-free, and safe under concurrent calls.
- Avoid database queries, HTTP calls, large collection traversals, or lock waits inside read functions.
- `ConcurrentLinkedQueue.size()` is O(n) and may return inaccurate results under concurrent modifications.
- Maintain `AtomicInteger`/`AtomicLong` on events or publish immutable snapshots so `Gauge` reads stay O(1).
- Keep strong references to state objects because `Gauge`s typically hold weak references.
- Export snapshot age and refresh failures to detect stale data or broken refresh sources.
- Use `Counter` for cumulative events, `Timer` for durations, and `Gauge` for current state.
- Benchmark p95/p99, CPU, allocations, scrape duration, and timeouts at near-production scale.

A well-designed `Gauge` never tries to recompute the entire system whenever the backend asks for metrics. It reads a small, clearly owned state updated in the right place. When read functions are cheap and snapshot freshness is monitored, metrics reflect operational state without becoming a new workload of their own.

## References

- [Micrometer: Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html) — sampling semantics, dropped intermediate values, weak references, and `Gauge` registration.
- [Micrometer: Meters](https://docs.micrometer.io/micrometer/reference/concepts/meters.html) — choosing meter types for the quantity being measured.
- [Java API: ConcurrentLinkedQueue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html) — `size()` requires O(n) traversal and may be inaccurate under concurrent modification.
- [Prometheus: Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/) — scrape targets, instances, and relation to jobs.
- [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `scrape_interval` and `scrape_timeout`.
