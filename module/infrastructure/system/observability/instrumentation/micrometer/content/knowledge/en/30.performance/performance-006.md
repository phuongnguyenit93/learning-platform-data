# Thread Safety of Meters and Source State Objects

In multithreaded Java applications, many requests or workers can update the same Micrometer meter at the same time. Standard Micrometer meter implementations are designed to accept concurrent recordings; however, that does not automatically make the underlying source object read by a `Gauge` or function-tracking meter thread-safe.

Two responsibilities must be distinguished: the **meter** is responsible for recording or publishing measurements; the **source state** is the object holding the actual state read by the meter. `Counter.increment()` or `Timer.record()` can be called concurrently and safely, yet if a `Gauge` reads an `int` updated via `++` across multiple threads, the value can still lose updates or lack proper visibility. Design source state using appropriate concurrency primitives such as `AtomicInteger`, `AtomicLong`, `LongAdder`, `volatile` when publishing a single value, or an immutable snapshot swapped atomically.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, the goal is to instrument Java applications with Micrometer using counters, gauges, timers, distribution summaries, and controlled tags; integrate Spring Boot; export metrics to monitoring systems; control cardinality; test instrumentation; and interpret operational metrics. Thread safety determines whether those measurements remain accurate when multiple requests or workers run concurrently; in particular, the source object backing `Gauge`s and function meters must expose state that is safe for concurrent reads.

## 1. Two Layers of Thread Safety to Verify

A meter can be thread-safe while its data source is not thread-safe. For example, a `Gauge` may invoke its value function from multiple scrape threads simultaneously; if that function reads an `ArrayList` that is being mutated concurrently without synchronization, the application can still hit a race condition.

| Layer | Object | Responsibility |
| --- | --- | --- |
| Meter | `Counter`, `Timer`, `DistributionSummary`, `Gauge`, and their implementations | Accept concurrent recordings or read values according to the meter contract. |
| Registry | `MeterRegistry` and registered meters | Manage meter identities and meter access in multithreaded applications. |
| Source state | `AtomicInteger`, queues, pools, business objects, or state holders read by `Gauge`s | Guarantee updates, visibility, and state reads consistent with business semantics. |
| Callback | `Gauge`, `FunctionCounter`, or `FunctionTimer` read functions | Safe for concurrent invocation, fast, non-blocking, and free of side effects. |

Do not infer that because a `Gauge` is thread-safe, every object it observes is also thread-safe. The meter merely invokes the read function; synchronizing source state is the responsibility of the application or the source implementation.

## 2. Standard Meters Support Concurrent Recording

In standard Micrometer implementations, recording operations such as `Counter.increment()`, `Timer.record(...)`, and `DistributionSummary.record(...)` are designed to be updated by multiple threads concurrently. Therefore, a single registered meter can be shared across many requests or workers instead of creating a separate meter per thread.

Example:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;

public final class RequestMetrics {
    private final Counter requests;
    private final Timer duration;

    public RequestMetrics(MeterRegistry registry) {
        this.requests = Counter.builder("app.requests.completed")
                .register(registry);
        this.duration = Timer.builder("app.request.duration")
                .register(registry);
    }

    public void record(long elapsedNanos) {
        requests.increment();
        duration.record(elapsedNanos, TimeUnit.NANOSECONDS);
    }
}
```

A single `RequestMetrics` instance can be injected into multiple services or workers. Every thread calls `record()` on the same meters. There is no need to wrap every `increment()` or `record()` call in `synchronized` just to protect standard meters.

### 2.1. Individual Operation Safety Does Not Form a Multi-Meter Transaction

Two separate calls such as `requests.increment()` and `duration.record(...)` are individually thread-safe, yet they do not form a single atomic transaction. A scrape may occur between the two updates and observe the new count before the timer count updates, or vice versa depending on ordering.

If a strict invariant must be maintained across multiple state fields, manage that invariant in source state with atomic operations or an appropriate lock. Metrics are typically near-real-time observational data; never use metrics snapshots as the source of truth for business logic or transactional decisions.

## 3. Share Meters Rather Than Creating Meters per Request

Meters are identified by name and tag set. When multiple threads register the same meter identity on the same registry, the registry returns the meter matching that identity; call sites can all record to the same meter. Therefore, register meters once in constructors/configuration beans and reuse them.

```java
@Component
public class PaymentMetrics {
    private final Counter authorized;

    public PaymentMetrics(MeterRegistry registry) {
        this.authorized = Counter.builder("shop.payment.authorized")
                .tag("channel", "web")
                .register(registry);
    }

    public void recordAuthorized() {
        authorized.increment();
    }
}
```

Do not create a new meter per request, per thread, or per task. Doing so increases registration overhead, allocates extra objects, and easily causes high cardinality if tags contain dynamic data. When classification is needed, use a finite, stable set of tag values.

## 4. Gauges Read Source State Rather Than Storing State for the Application

A `Gauge` fetches its value from an object or read function when the registry or backend samples it. It does not manage updates to the source object itself, nor does it store a history of individual changes.

Example registering a `Gauge` to read the number of active tasks:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.atomic.AtomicInteger;

public final class WorkerState {
    private final AtomicInteger active = new AtomicInteger();

    public WorkerState(MeterRegistry registry) {
        Gauge.builder("app.worker.active", active, AtomicInteger::get)
                .description("Number of tasks currently executing")
                .register(registry);
    }

    public void started() {
        active.incrementAndGet();
    }

    public void finished() {
        active.decrementAndGet();
    }
}
```

`AtomicInteger` guarantees atomic increments and decrements. The `Gauge` simply reads the value via `get()`. When multiple workers start and finish tasks concurrently, there are no unsafe `++` or `--` operations on plain variables.

## 5. Why Can Plain `int` or `long` Lose Updates?

The expression `count++` is not an atomic operation. It consists of reading the value, adding one, and writing it back. Two threads can read the same value and write back the same result, causing one increment to be lost.

```java
// Unsafe if called by multiple threads concurrently.
private int active;

public void started() {
    active++;
}
```

Adding `volatile` does not solve this problem:

```java
// Better visibility, yet active++ is still not atomic.
private volatile int active;
```

`volatile` guarantees visibility and specific ordering rules for reads and writes of that field; it does not turn a read-modify-write sequence into an atomic operation. For concurrently incremented/decremented counters, use `AtomicInteger`, `AtomicLong`, `LongAdder`, or locks depending on semantics.

## 6. Choosing Between AtomicInteger, AtomicLong, LongAdder, and volatile

No single primitive fits every type of state. Choose based on operation type and required consistency level.

| Mechanism | Best When | Notes |
| --- | --- | --- |
| `AtomicInteger` / `AtomicLong` | Need atomic increment/decrement or single-numeric updates | CAS operations are thread-safe; high contention can cause CAS retries. |
| `LongAdder` | Many threads accumulate a count under high contention | `sum()` is an approximate snapshot while concurrent updates are ongoing; do not use for strict invariant checks. |
| `volatile` | One thread writes a value, many threads read; no atomic read-modify-write needed | Do not use for `++`, `--`, or multi-field invariants. |
| `synchronized` / `Lock` | Need to update multiple fields as one consistent operation | Keep critical sections short; `Gauge` callbacks should not wait on long locks. |
| `AtomicReference` | Need to swap a state or immutable snapshot as a single unit | Use `getAndSet`/`updateAndGet` to publish snapshots atomically. |

For active task counts, `AtomicInteger` is usually clear and straightforward. For an internal event counter updated at very high frequency where only an approximately consistent total is needed, `LongAdder` can reduce contention. If you already have a Micrometer `Counter` for events, use `Counter` to measure events rather than building an accumulating `Gauge` with mismatched semantics.

## 7. LongAdder Fits High-Contention Accumulation

`LongAdder` stripes updates across multiple cells to reduce thread contention. When reading the total, call `sum()`:

```java
import java.util.concurrent.atomic.LongAdder;

public final class EventState {
    private final LongAdder accepted = new LongAdder();

    public void accepted() {
        accepted.increment();
    }

    public long acceptedCount() {
        return accepted.sum();
    }
}
```

You can register a `FunctionCounter` reading the cumulative total from this state if you need to observe an application-managed counter:

```java
FunctionCounter.builder(
        "app.events.accepted",
        eventState,
        state -> state.acceptedCount()
).register(registry);
```

`FunctionCounter` reads a value from the source object; it does not increment the value on the application's behalf. The source must be a non-decreasing cumulative total matching counter semantics. If `LongAdder.sum()` is read while threads are still updating, the result may not represent an exact point-in-time atomic snapshot. This is generally acceptable for observability metrics, but never use that value for synchronization decisions or exact business control.

## 8. Using AtomicReference to Publish Multiple Consistent Fields

If a `Gauge` needs to read multiple interrelated fields, use an immutable snapshot and swap snapshots via `AtomicReference`. This ensures readers see a consistent version of state rather than reading fields changing independently.

```java
import java.util.concurrent.atomic.AtomicReference;

public final class PoolSnapshot {
    private final int active;
    private final int queued;
    private final long completed;

    public PoolSnapshot(int active, int queued, long completed) {
        this.active = active;
        this.queued = queued;
        this.completed = completed;
    }

    public int active() { return active; }
    public int queued() { return queued; }
    public long completed() { return completed; }
}

public final class PoolState {
    private final AtomicReference<PoolSnapshot> current =
            new AtomicReference<>(new PoolSnapshot(0, 0, 0));

    public PoolSnapshot snapshot() {
        return current.get();
    }

    public void publish(PoolSnapshot next) {
        current.set(next);
    }
}
```

A `Gauge` can read a field from the snapshot:

```java
Gauge.builder("app.pool.active", poolState,
        state -> state.snapshot().active())
        .register(registry);
```

Producers must compute the new snapshot from a consistent data source and then publish it. `AtomicReference.set()` publishes an immutable object; readers never observe an object mutated field-by-field after publication. If multiple producers compute snapshots concurrently, ensure calculations and updates do not overwrite each other's changes; use `updateAndGet(...)` or a lock around aggregation.

## 9. Keep Source Objects Alive Across the Gauge Lifecycle

Micrometer `Gauge`s typically hold a weak reference to the source object so the meter does not prevent the object from being garbage-collected. This means if an application passes a temporary object into `Gauge.builder(...)` without retaining a strong reference elsewhere, the object may be collected and the `Gauge` can no longer read useful values.

Lifecycle-unsafe example:

```java
Gauge.builder("app.queue.depth",
        new QueueState(),
        QueueState::depth)
    .register(registry);
```

Without another strong reference holding `QueueState`, the object may be garbage-collected. Keep the state object in a bean field or in a component owning the corresponding lifecycle:

```java
@Component
public class QueueMetrics {
    private final QueueState queueState = new QueueState();

    public QueueMetrics(MeterRegistry registry) {
        Gauge.builder("app.queue.depth", queueState, QueueState::depth)
                .register(registry);
    }

    public QueueState state() {
        return queueState;
    }
}
```

A strong reference ensures the object stays alive; it does not automatically make it thread-safe. `QueueState.depth()` and internal update operations must still be designed for concurrent execution.

## 10. Gauge Callbacks Must Be Fast and Safe Under Concurrent Calls

A `Gauge` callback can be invoked from scrape threads or registry reader threads. Never assume the callback runs only once or executes on a business thread. The callback should read an already-available value without mutating state.

An appropriate callback:

```java
Gauge.builder("app.worker.active", activeTasks, AtomicInteger::get)
        .register(registry);
```

An inappropriate callback:

```java
// Do not call a database or external service during scrapes.
Gauge.builder("app.inventory.remote", inventoryClient,
        client -> client.fetchCurrentStock())
        .register(registry);
```

A slow or blocking callback can stall scrapes, cause overlapping scrapes, and degrade operational threads. If data must be fetched from an external source, refresh a background cache/state on a separate schedule and have the `Gauge` read the in-memory snapshot.

Never increment counters, mutate queues, or emit events inside a `Gauge` callback. Backends may read a `Gauge` multiple times; side effects would make results depend on scrape count rather than actual business events.

## 11. Source State Can Use Concurrent Collections

If a `Gauge` reads collection state, choose a collection suited to the concurrency access pattern:

- `ConcurrentLinkedQueue` for unbounded concurrent queues.
- `BlockingQueue` such as `ArrayBlockingQueue` or `LinkedBlockingQueue` when producer/consumer coordination and capacity bounds are required.
- `ConcurrentHashMap` for concurrently accessed maps.
- `CopyOnWriteArrayList` when reads vastly outnumber writes.

However, concurrent collections only protect operations within their own contracts. A multi-step sequence such as checking `size()` and then inserting an element can still race unless combined via an appropriate atomic API or lock.

Some `size()` calls on concurrent collections may return transient snapshots under concurrent updates. That is usually fine for operational `Gauge`s, yet never use a `Gauge` value as an exact check to decide whether to admit more work. Admission decisions must rely on queue/executor APIs with clear synchronization semantics.

## 12. Do Not Use a Gauge Instead of a Counter or Timer

Select the meter matching the semantics of the quantity:

| Need | Appropriate Meter | Why |
| --- | --- | --- |
| Total completed requests | `Counter` | Cumulative value increasing with events. |
| Tasks running at read time | `Gauge` | State that can rise and fall. |
| Task execution duration | `Timer` | Records count, total time, and duration distributions if configured. |
| Payload size | `DistributionSummary` | Records distribution of a numeric quantity. |
| Cumulative total from another object | `FunctionCounter` | Reads an external counter source. |

Do not use a `Gauge` to increment an event counter expecting the backend to handle resets like a `Counter`. Do not use a `Counter` for active counts since the value must increase on start and decrease on finish; that is `Gauge` state.

## 13. Combining Gauge, Counter, and Timer in One State Holder

The example below tracks currently executing tasks, succeeded/failed task counts, and execution duration. Meters are registered once; `AtomicInteger` protects active state; all tasks update through a shared method.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.stereotype.Component;

@Component
public class WorkerMetrics {
    private final AtomicInteger active = new AtomicInteger();
    private final Counter succeeded;
    private final Counter failed;
    private final Timer execution;

    public WorkerMetrics(MeterRegistry registry) {
        Gauge.builder("app.worker.active", active, AtomicInteger::get)
                .description("Tasks currently executing")
                .register(registry);

        this.succeeded = Counter.builder("app.worker.completed")
                .tag("result", "success")
                .register(registry);
        this.failed = Counter.builder("app.worker.completed")
                .tag("result", "error")
                .register(registry);
        this.execution = Timer.builder("app.worker.execution")
                .description("Task execution duration")
                .register(registry);
    }

    public void execute(Runnable task) {
        active.incrementAndGet();
        long started = System.nanoTime();
        try {
            task.run();
            succeeded.increment();
        } catch (RuntimeException | Error error) {
            failed.increment();
            throw error;
        } finally {
            execution.record(System.nanoTime() - started,
                    TimeUnit.NANOSECONDS);
            active.decrementAndGet();
        }
    }
}
```

`active` is always decremented in `finally`, even if the task throws an exception. The `Timer` also records durations for both succeeded and failed tasks. The two `Counter`s share the same name with distinct `result` tags, forming two meter identities with fixed cardinality.

This code assumes `execute()` is invoked when the task actually begins running. If you want to measure queue wait time, instrument at submission and worker-start points separately. If `task` can be rejected before `execute()` is called, count rejections in the submitter layer.

## 14. Function Meters Also Depend on Source Thread Safety

`FunctionCounter`, `FunctionTimer`, and other function-tracking meters read values from an application-managed object. They do not copy or lock the entire source state on the application's behalf.

`FunctionCounter` example:

```java
FunctionCounter.builder(
        "app.cache.evictions",
        cacheStats,
        stats -> stats.evictionCount())
    .register(registry);
```

`cacheStats.evictionCount()` must have concurrent read-safe semantics according to the cache implementation. If the cache library publishes statistics via atomic/volatile fields or a thread-safe snapshot, it can be used directly. If statistics come from a separate mutable structure, synchronize or publish a snapshot before the function meter reads it.

Function callbacks must return cumulative values matching the intended semantics and avoid heavy work. Never allow callbacks to access objects that have been closed or passed their lifecycle.

## 15. Common Thread-Safety Pitfalls

- **Assuming all state is safe because `Counter`/`Timer` are thread-safe:** business objects or `Gauge` sources can still race.
- **Using `int++` or `long++` from multiple threads:** updates can be lost.
- **Assuming `volatile` makes increments atomic:** `volatile` only guarantees visibility and appropriate ordering, not read-modify-write atomicity.
- **Using `LongAdder` when exact snapshots are required:** `sum()` during concurrent updates may not be an atomic snapshot.
- **Using a `Gauge` to count events:** semantics should be `Counter` or `FunctionCounter`.
- **Not retaining a strong reference to a `Gauge` source:** the object may be garbage-collected.
- **Calling a database/HTTP endpoint in a `Gauge` callback:** slows scrapes and can add extra system load.
- **Mutating state inside a callback:** results depend on scrape frequency.
- **Using non-concurrent collections:** concurrent reads and writes can fail or yield undefined results.
- **Reading multiple individual fields when an invariant is needed:** a snapshot may combine values from different points in time.
- **Creating meters per request/thread:** increases overhead and cardinality.
- **Using metrics as a source for exact business decisions:** samples can be approximate snapshots and are not atomic across meters.

## 16. Testing Concurrent Updates

Verify that multiple workers recording to meters concurrently do not lose events, and that `Gauge`s read source state safely. Example using `SimpleMeterRegistry`, `ExecutorService`, and `CountDownLatch`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class WorkerMetricsConcurrencyTest {
    @Test
    void recordsConcurrentTasksAndReturnsActiveGaugeToZero() throws Exception {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            WorkerMetrics metrics = new WorkerMetrics(registry);
            ExecutorService pool = Executors.newFixedThreadPool(8);
            int taskCount = 1_000;
            CountDownLatch done = new CountDownLatch(taskCount);

            try {
                for (int i = 0; i < taskCount; i++) {
                    pool.execute(() -> {
                        try {
                            metrics.execute(() -> { /* work */ });
                        } finally {
                            done.countDown();
                        }
                    });
                }

                assertThat(done.await(10, TimeUnit.SECONDS)).isTrue();
                assertThat(registry.get("app.worker.completed")
                        .tag("result", "success")
                        .counter().count()).isEqualTo(taskCount);
                assertThat(registry.get("app.worker.active")
                        .gauge().value()).isEqualTo(0.0);
                assertThat(registry.get("app.worker.execution")
                        .timer().count()).isEqualTo(taskCount);
            } finally {
                pool.shutdownNow();
                pool.awaitTermination(5, TimeUnit.SECONDS);
            }
        }
    }
}
```

The test verifies recording counts after all tasks finish. If tasks in the test can throw exceptions, assert the `result=error` counter as well. In production, also verify pool shutdown and task cancellation according to application semantics.

### 16.1. Testing Source State Race Conditions

To catch unsafe plain variables, compare the expected increment count against the value after multiple threads update concurrently. Race-condition tests may not reproduce bugs on every run, so do not rely solely on a single test; use proper synchronization primitives by design and add stress tests when state experiences high contention.

## 17. Performance and Choosing Synchronization Primitives

Thread safety has a cost. Atomic operations are generally cheaper than coarse locks, yet can suffer CAS contention when many threads update the same variable. `LongAdder` reduces contention for accumulation at the expense of non-atomic sum reads. Locks keep multi-field updates consistent, yet can cause workers to wait on each other.

Choose according to your needs:

- An exact active count at read time: `AtomicInteger` is usually appropriate.
- An event counter with high write contention where an observed total suffices: `LongAdder` or `Counter` fits the semantics.
- Multi-field state requiring consistency: an immutable snapshot via `AtomicReference` or a short lock.
- A value updated rarely and read frequently: `volatile` may suffice if there are no read-modify-write updates.
- A standard executor pool: prefer Micrometer's built-in binders instead of manually reading and synchronizing internal fields.

Do not add locks around a `Gauge` callback just to make the callback look safe. Make source state thread-safe first, then have the callback read state via an appropriate synchronized API.

## 18. Thread-Safe Meter and Source State Checklist

- [ ] Register meters once and share standard meters across threads.
- [ ] Do not create new meters per request, thread, or task.
- [ ] Distinguish meter thread safety from source object thread safety.
- [ ] Use `AtomicInteger`/`AtomicLong` for atomic increments and decrements.
- [ ] Use `LongAdder` for high-contention accumulation when approximate snapshots suffice.
- [ ] Use `volatile` only for single-value visibility, never as a replacement for atomic increments.
- [ ] Use `AtomicReference`/immutable snapshots or locks when multiple fields require consistency.
- [ ] Keep strong references to objects observed by `Gauge`s.
- [ ] Ensure `Gauge`/function callbacks are fast, thread-safe, non-blocking, and side-effect-free.
- [ ] Use concurrent collections when state is accessed by multiple threads.
- [ ] Choose `Counter`, `Gauge`, `Timer`, and `DistributionSummary` according to their semantics.
- [ ] Never use metrics as the source for exact business decisions.
- [ ] Test with multiple threads, verifying counts, timers, and `Gauge` states after completion.
- [ ] Measure contention and overhead in a production-like environment before optimizing primitives.

Standard Micrometer meters support concurrent recording, yet data read by a `Gauge` or function meter depends entirely on source state. Register meters once, share them across workers, protect state with appropriate primitives, and keep callbacks fast and read-only. When multiple fields require consistency, publish an atomic snapshot or use a short-scoped lock; when counting events, choose `Counter` instead of an accumulating `Gauge`. Clearly separating meters from source objects keeps instrumentation safe in multithreaded environments without turning metrics into an application bottleneck.
