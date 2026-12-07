# Callback Costs, Synchronization, and Accessing Measurement Sources

Metric instrumentation can impose load on the very application being observed. With synchronous instruments, every `add()` or `record()` call sits directly on the business execution path. With asynchronous instruments, the SDK invokes a callback when a reader collects metrics; the callback can read current state, yet it can also slow down an entire collection cycle if accessing measurement sources takes too long. Lock contention, synchronous I/O, and continuous attribute creation can turn telemetry into a major source of overhead.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications must collect traces, metrics, and logs with unified context. This article focuses on the cost of metric callbacks, synchronization between business threads and collection threads, reading JVM/connection pool/OS or external sources, and designing cached snapshots so callbacks stay fast and stable. Examples use the OpenTelemetry Java API; verify APIs and SDK versions in your application before applying.

## 1. Two Ways to Record Metrics Have Different Costs

The OpenTelemetry Metrics API has two main instrument categories:

| Category | How recorded | Execution timing | Examples |
|---|---|---|---|
| Synchronous | Application calls `add()` or `record()` | Directly on the business processing thread | Request counter, duration histogram |
| Asynchronous / observable | SDK invokes callback and callback reports current value | When the reader performs collection | Live thread count, active connections |

Synchronous instruments fit events occurring per request or operation. Asynchronous instruments fit state readable at collection time, such as thread count, memory in use, or current active connections.

Do not pick callbacks just to avoid calling `record()` inside requests. If the measurement is an accumulated event like processed orders, a synchronous counter expresses the semantics more accurately. If the measurement is a point-in-time state like open connections, an observable gauge fits better.

## 2. Synchronous Recording Costs on the Hot Path

A single call to `counter.add()` or `histogram.record()` has a small but non-zero cost. It may involve:

- Retrieving current aggregation state and updating numbers in a thread-safe manner.
- Processing attributes and looking up the matching aggregation for that attribute set.
- Allocating objects if code creates new `Attributes` or strings on every call.
- Contention when multiple threads update the same aggregation simultaneously.
- Indirect cost if instrumentation runs extra code to compute attribute values.

Example recording a request counter:

```java
private static final Attributes SUCCESS_ATTRIBUTES = Attributes.of(
    AttributeKey.stringKey("http.request.method"), "POST",
    AttributeKey.stringKey("http.route"), "/orders/{orderId}",
    AttributeKey.stringKey("http.response.status_class"), "2xx"
);

private final LongCounter requests;

public CheckoutMetrics(Meter meter) {
    this.requests = meter.counterBuilder("checkout.requests")
        .setDescription("Processed checkout requests")
        .build();
}

public void recordSuccess() {
    requests.add(1, SUCCESS_ATTRIBUTES);
}
```

The instrument is created once and reused. `Attributes` uses a stable value set, avoiding creating new label combinations per request. Do not create new instruments inside handlers or business loops.

### 2.1. Do Not Let Instrumentation Do Expensive Work

Avoid the following patterns on the hot path:

```java
// Avoid: querying the database just to update a metric.
long activeOrders = repository.countActiveOrders();
orderGauge.record(activeOrders);

// Avoid: creating high-cardinality attributes per request.
requests.add(1, Attributes.of(
    AttributeKey.stringKey("request.id"), requestId
));
```

Measuring active orders is state that can be updated in the background and cached. Request ID is a per-request identifier unsuitable as a metric dimension.

## 3. When Are Asynchronous Callbacks Invoked?

Observable instruments are not updated by calling `record` from business code. Instead, the application registers a callback; the SDK invokes the callback when a reader collects metric data.

Common collection triggers:

- `PeriodicMetricReader` collects on the export interval.
- Pull readers collect when a backend or scraper calls the metrics endpoint.
- Test readers collect when tests explicitly trigger collection.

Callbacks do not run once per request. They run on the reader's collection cadence and may execute during export or scraping. If reader collection slows down, metric export/scraping can slow down as well.

### 3.1. Callbacks Should Do Minimal Work

Callbacks should read readily available state, record a few measurements, and finish quickly. Avoid using callbacks to:

- Call databases or REST/gRPC services.
- Read large files or scan filesystems.
- Call the Kubernetes API.
- Wait on locks held by business threads.
- Run aggregation queries over millions of records.
- Create new instruments, schedulers, or threads.

If a callback blocks, the reader must wait for it to finish or handle errors per implementation. That can delay collection for many other metrics on the same reader, introduce gaps, or cause scrape timeouts.

## 4. Example ObservableLongGauge Reading JVM State

A value such as live thread count can be read directly from the JVM Management API. The example below registers an observable gauge once and reads the value during SDK collection:

```java
ThreadMXBean threadMXBean = ManagementFactory.getThreadMXBean();

ObservableLongGauge liveThreads = meter.gaugeBuilder("jvm.threads.live")
    .ofLongs()
    .setDescription("Current live JVM threads")
    .setUnit("{thread}")
    .buildWithCallback(measurement -> {
        int count = threadMXBean.getThreadCount();
        measurement.record(count);
    });
```

`getThreadCount()` returns a snapshot of the current thread count provided by the JVM. The callback does not need to iterate over all thread IDs or capture stack traces. Those operations consume CPU and can noticeably prolong collection.

Observable instruments should be retained for the application lifecycle and closed when callback registration is no longer needed. In Spring beans, lifecycle can be managed with `@PreDestroy` if the API version returns a handle with `close()`.

## 5. Callbacks Should Not Access Remote Measurement Sources

A callback that looks simple can hide unstable latency:

```java
// Anti-pattern: collection depends on database latency.
meter.gaugeBuilder("orders.active")
    .ofLongs()
    .buildWithCallback(measurement -> {
        long count = jdbcTemplate.queryForObject(
            "select count(*) from orders where status = 'ACTIVE'",
            Long.class
        );
        measurement.record(count);
    });
```

If the database takes 2 seconds or the connection pool is exhausted, the callback can stall the entire collection cycle. With a 10-second scrape interval, a slow callback can eat a large share of the scrape budget; multiple callbacks querying simultaneously can add load to the database and trigger a feedback loop.

A better design updates a snapshot on a background thread on a schedule or event, and the callback simply reads the in-memory snapshot.

## 6. Using Background Polling and Immutable Snapshots

The example below polls active connections on a schedule, stores a snapshot in an `AtomicReference`, and lets the callback read the snapshot without hitting the database:

```java
public final class PoolMetrics implements AutoCloseable {
    private final AtomicReference<PoolSnapshot> snapshot =
        new AtomicReference<>(new PoolSnapshot(0, 0));
    private final ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();
    private final ObservableLongGauge activeConnections;

    public PoolMetrics(Meter meter, DataSource dataSource) {
        HikariDataSource hikari = dataSource.unwrap(HikariDataSource.class);

        scheduler.scheduleWithFixedDelay(() -> {
            try {
                HikariPoolMXBean pool = hikari.getHikariPoolMXBean();
                if (pool != null) {
                    snapshot.set(new PoolSnapshot(
                        pool.getActiveConnections(),
                        pool.getIdleConnections()
                    ));
                }
            } catch (RuntimeException error) {
                // Log safely or increment a separate health/error counter.
                // Do not log credentials or connection strings.
            }
        }, 0, 5, TimeUnit.SECONDS);

        activeConnections = meter.gaugeBuilder("db.client.connections.active")
            .ofLongs()
            .setDescription("Active database connections")
            .setUnit("{connection}")
            .buildWithCallback(measurement ->
                measurement.record(snapshot.get().active())
            );
    }

    @Override
    public void close() {
        activeConnections.close();
        scheduler.shutdown();
    }

    private record PoolSnapshot(int active, int idle) {}
}
```

This illustrates HikariCP and modern Java; adjust `DataSource` unwrapping, MXBean APIs, and lifecycle to your library versions. Key design points:

- Polling happens outside the collection callback.
- Immutable snapshots are published atomically.
- The callback only reads one reference and records one number.
- The polling interval is independent of the metric export interval.
- The scheduler and observable instrument have explicit lifecycles.

If polling fails, the example retains the last snapshot. In production systems, record snapshot age or source health so operators know when data is stale rather than silently treating old values as current.

## 7. Choosing Synchronization by State Type

No single synchronization primitive fits every metric source. Choose the simplest option satisfying consistency requirements:

| Mechanism | Best for | Cost/considerations |
|---|---|---|
| `AtomicLong` | Single independently updated numeric value | Atomic operations; separate values may not reflect the same instant |
| `LongAdder` | High-contention multi-threaded counters | Good throughput under contention; `sum()` is an approximate snapshot during concurrent updates |
| `AtomicReference` with immutable object | Multiple fields that must be published together | Readers see one consistent object; writers allocate a new snapshot |
| `ConcurrentHashMap` | Bounded key map updated concurrently | Must cap key count; snapshotting the entire map has cost |
| `synchronized`/Lock | Invariants spanning multiple fields | Callback may wait on lock; long critical sections raise latency |

For gauges reading approximate states like thread count or connection count, a point snapshot is usually accurate enough. When consistency across multiple fields is required, publishing an immutable snapshot via `AtomicReference` is generally easier to reason about than reading individual fields separately.

## 8. Lock Contention Between Request Threads and Callbacks

A common anti-pattern is having the callback acquire the same lock that request handlers use to update state:

```java
private final Object lock = new Object();
private long activeJobs;

void jobStarted() {
    synchronized (lock) {
        activeJobs++;
    }
}

void jobFinished() {
    synchronized (lock) {
        activeJobs--;
    }
}

void collect() {
    synchronized (lock) {
        // Avoid holding the lock while performing additional work.
        gauge.record(activeJobs);
    }
}
```

If the callback is delayed by other work holding the lock, collection waits. If the request path also waits on the lock frequently, telemetry can increase business latency.

If a lock is needed to read state, copy the minimum data into a local variable and release the lock immediately:

```java
long current;
synchronized (lock) {
    current = activeJobs;
}
measurement.record(current);
```

Do not perform I/O, construct attributes, or call services while holding a lock. If state can be published via an atomic snapshot, locking on the callback side can be avoided altogether.

## 9. Thread Safety and Callback Concurrency

Do not assume callbacks run on only a single thread. An SDK can have multiple readers, collection requests may arrive from multiple sources, or concurrency behavior may change across versions. Shared state must be thread-safe.

Principles:

- Do not mutate a shared object while callbacks read it without a proper publish/snapshot mechanism.
- Use `AtomicReference` to swap complete snapshots.
- If using maps, bound cardinality and define a safe snapshotting method.
- Do not share a mutable `AttributesBuilder` across threads.
- Do not store request-specific Context in global fields.
- Do not spawn new threads inside callbacks.

Callbacks should only read state and record measurements. Avoid side effects inside callbacks such as updating databases, resetting business counters, or calling control APIs.

## 10. Reading JVM Metrics: Pick Cheap and Appropriate APIs

Several JVM sources provide relatively cheap snapshots:

| Measurement | Common source | Considerations |
|---|---|---|
| Live thread count | `ThreadMXBean.getThreadCount()` | Lighter than fetching thread lists and stack traces |
| Heap used/committed | `MemoryMXBean` or `MemoryUsage` | Reads snapshot; never trigger full GC for metrics |
| GC count/time | `GarbageCollectorMXBean` | Read cumulative counters, compute deltas where appropriate |
| Loaded class count | `ClassLoadingMXBean.getLoadedClassCount()` | Simple snapshot |
| Thread CPU time | `ThreadMXBean` with supported features | May require JVM flags/permissions; do not scan all threads every collection |

Never call `System.gc()` to update a metric. Avoid `dumpAllThreads`, `getAllThreadIds`, or stack trace collection in periodic callbacks unless there is a specific reason and dedicated budget.

In many applications, the Java Agent or runtime instrumentation already provides JVM metrics. Before writing custom callbacks, check whether the same metric is already emitted to avoid duplicate series and unnecessary overhead.

## 11. Reading Connection Pool State

Connection pools typically expose active, idle, pending, and max connections. Sources like HikariCP MXBean can read in-process snapshots, though cost and thread-safety should be verified per version.

Avoid callbacks that:

- Call `DataSource.getConnection()` just to count connections.
- Run `SELECT COUNT(*)` on the database every scrape.
- Retrieve all connection objects or iterate over waiting request lists.
- Wait on internal pool locks when a snapshot API exists.

Prefer metrics/MXBean APIs provided by the pool or official Micrometer/OpenTelemetry instrumentations. If aggregating multiple pools, poll in the background and publish snapshots with stable labels such as pool name or service role.

## 12. Reading OS, Container, and Kubernetes Metrics

Several host/container measurements can be gathered by Collector receivers rather than application callbacks:

| Source | Common suitable approach | Why |
|---|---|---|
| Host CPU/memory/filesystem | Collector `hostmetrics` receiver | Centralized collection without forcing apps to read OS stats |
| Container CPU/memory | Receiver or runtime/orchestrator integration | May require dedicated permissions and mounts |
| Kubernetes pod/node metadata | `k8sattributes` processor or Kubernetes integration | Uses Kubernetes API/cache in the Collector |
| Process/JVM metrics | Java runtime metrics or Java Agent | Available in-process, attached to service Resource |

Do not call the Kubernetes API from individual application callbacks just to read pod labels or node status. An application can have many metric callbacks and many replicas; polling from every pod multiplies API server load.

## 13. External Sources Need Caching and Dedicated Timeouts

If a metric depends on a remote service such as a quota service, inventory service, or control plane, do not call it directly inside the callback. Instead:

1. Create a polling task decoupled from the metric reader.
2. Configure short connect/read timeouts and cap retries.
3. Update the snapshot only when a valid result returns.
4. Store the timestamp of the latest update.
5. On source failure, keep the previous value within a staleness limit or mark it stale.
6. Emit separate metrics for polling success/failure and snapshot age.

The callback only reads the snapshot. This isolates external source latency from metric collection and prevents continuous scrapes from flooding dependencies with queries.

## 14. Avoiding Stale Data and Misleading Sentinel Values

Caching speeds up callbacks but introduces another issue: data can become stale. Never turn a source read failure into `0` if zero is a valid value. For example, a database pool having 0 active connections can be a genuine state; it does not mean polling the pool failed.

Provide separate metrics:

- Latest measured value, e.g., `db.client.connections.active`.
- Last update time or snapshot age, e.g., `app.metric.source.snapshot_age`.
- Refresh success/failure status, e.g., counter `app.metric.source.refresh_errors`.

Keep labels low-cardinality such as `source=connection_pool`. Do not attach raw error messages or exact timestamps as labels. When a snapshot is too old, define an explicit policy: continue exporting the last value alongside age, or omit recording measurements if API/aggregation semantics fit.

## 15. Callback Lifecycle and Resource Cleanup

Observable instruments register callbacks with a `Meter`. Callbacks should be created once during application startup, not re-registered on every request or every collection.

With APIs returning a handle with `close()`, close the handle when the component stops so callbacks do not outlive the bean lifecycle. Schedulers/background pollers must also be shut down. Without cleanup:

- Callbacks can retain references to beans, pools, or classloaders.
- Test context reloads can register duplicate callbacks.
- Scheduled tasks can keep running after the datasource has closed.
- Metric series may be emitted twice or cause thread leaks.

In Spring Boot, manage lifecycle with constructor/init methods and `@PreDestroy`, `DisposableBean`, or `AutoCloseable` depending on application structure. Avoid creating static schedulers with no lifecycle management.

## 16. Callback Errors and Collection Failures

Callbacks can fail when a measurement source closes, a snapshot is uninitialized, or data conversion code throws. Do not let exceptions break the application lifecycle or leak sensitive data into Collector/SDK logs.

Practices:

- Initialize a meaningful default snapshot before the first collection.
- Catch expected errors in polling tasks and record them via counters/health state.
- Do not swallow every `Throwable`; serious JVM errors should not be hidden.
- Do not log raw credentials, queries, or payloads in error logs.
- Monitor collection errors and callback durations if the SDK/reader exposes corresponding metrics.

If a callback cannot provide a value, decide explicitly whether to omit the measurement, use the latest snapshot, or emit a separate error state. Never silently replace errors with zero.

## 17. Collection Interval and Cost Impact

Periodic readers collect on an interval. Shorter intervals yield fresher metrics but increase callback frequency, aggregation collection, encoding, and export work. Longer intervals reduce overhead but make dashboards update more slowly and widen gaps between snapshots.

Example:

| Interval | Runs per minute | Consequence |
|---|---:|---|
| 5 seconds | 12 times | Fresher data, more frequent callbacks/exports |
| 15 seconds | 4 times | Common balance for many workloads |
| 60 seconds | 1 time | Lower overhead but slower reflection of changes |

This compares frequency, not default recommendations. If a callback takes 100 ms and 20 callbacks run per collection, total callback time can be substantial. Measure total collection duration, not just a single callback's time.

With Prometheus pull, the scraper dictates scrape frequency; do not assume `PeriodicMetricReader` interval also controls the pull endpoint. Check your application's actual reader/exporter.

## 18. Attributes and Allocations Inside Callbacks

Allocating new `Attributes`, concatenating strings, or building large maps on every callback run can raise allocation rates and GC activity. Use immutable attributes, reuse them when values are stable, and only build new attributes when dimensions genuinely change.

For example:

```java
private static final Attributes POOL_ATTRIBUTES = Attributes.of(
    AttributeKey.stringKey("pool.name"), "primary"
);

private final AtomicLong activeConnections = new AtomicLong();

ObservableLongGauge gauge = meter.gaugeBuilder("db.client.connections.active")
    .ofLongs()
    .buildWithCallback(measurement ->
        measurement.record(activeConnections.get(), POOL_ATTRIBUTES)
    );
```

Do not rebuild `pool.name` by reading config and formatting strings on every collection if the value never changes. However, never share a mutable builder across threads; use immutable `Attributes` or create a local builder when needed.

## 19. Cardinality and Aggregation Cost

The number of attribute combinations can matter more than callback frequency. A metric with `pool.name` having 3 stable values is far easier to manage than a metric with `request.id` having millions of values.

High cardinality increases:

- Aggregation state the SDK must retain.
- CPU spent updating/collecting.
- RAM in the SDK and Collector.
- Backend time series, indexes, and storage.
- Query times and operational costs.

In observable instruments, do not iterate over an unbounded map and record a data point for every key. Cap the number of reported pools/queues/sources or group rare values into a summary bucket.

## 20. Synchronization for Self-Managed Counters and Gauges

If the application maintains internal state for callbacks to read, choose primitives by semantics:

### 20.1. AtomicLong for a Single Value

```java
private final AtomicLong pendingTasks = new AtomicLong();

void taskQueued() {
    pendingTasks.incrementAndGet();
}

void taskCompleted() {
    pendingTasks.decrementAndGet();
}

void collect(ObservableLongMeasurement measurement) {
    measurement.record(pendingTasks.get());
}
```

Atomic reads avoid application locks. Ensure increment/decrement logic stays balanced; atomicity does not fix business bugs that drive pending counts negative.

### 20.2. LongAdder for Multi-Threaded Updates

`LongAdder` suits counters with many writers and one reader fetching an approximate total:

```java
private final LongAdder completedJobs = new LongAdder();

void jobCompleted() {
    completedJobs.increment();
}

void collect(ObservableLongMeasurement measurement) {
    measurement.record(completedJobs.sum());
}
```

`sum()` during concurrent updates is not a strictly linearizable snapshot. That is usually acceptable for observability metrics. If you need a consistent snapshot across multiple fields, use an immutable snapshot or appropriate synchronization.

### 20.3. Immutable Snapshot for Multiple Related Values

```java
record RuntimeSnapshot(long active, long idle, long pending) {}

private final AtomicReference<RuntimeSnapshot> state =
    new AtomicReference<>(new RuntimeSnapshot(0, 0, 0));

void refreshFromPool(PoolMXBean pool) {
    state.set(new RuntimeSnapshot(
        pool.getActiveConnections(),
        pool.getIdleConnections(),
        pool.getThreadsAwaitingConnection()
    ));
}

void collect(ObservableLongMeasurement active,
             ObservableLongMeasurement idle,
             ObservableLongMeasurement pending) {
    RuntimeSnapshot current = state.get();
    active.record(current.active());
    idle.record(current.idle());
    pending.record(current.pending());
}
```

The callback reads a single reference, so all three values belong to the same snapshot. Refreshing must still happen in a place with proper timeouts/error handling.

## 21. Avoiding Deadlocks and Lock Inversion

Deadlocks can occur if a callback acquires lock A and calls code waiting on lock B, while a request thread holds B and waits for A. Callbacks should avoid calling code with complex lock graphs.

Avoid:

- Calling service/container APIs inside `synchronized` blocks.
- Acquiring a connection pool lock and then calling the database.
- Holding locks while building many attributes or serializing objects.
- Invoking nested callbacks/collections from inside a callback.
- Waiting on `Future.get()` or `CompletableFuture.join()` without a timeout.

Designing callbacks to read atomic snapshots reduces lock inversion risk. If locking is unavoidable, keep critical sections short, avoid external calls, and test under contention.

## 22. Avoiding Duplicate Callbacks and Instruments

A common lifecycle bug is registering an observable instrument every time a request-scoped object is created or configuration refreshes. That can create multiple callbacks emitting the same metric name, raising CPU and producing confusing data.

Do:

- Create `Meter` and instruments at singleton/application lifecycle scope.
- Register callbacks once per source/instrument.
- Reuse instruments from shared beans.
- Close handles on bean shutdown if required by the API.
- Verify test contexts do not spin up extra unexpected SDKs/providers.
- Do not initialize a separate SDK provider in every service class.

If using the Spring Boot starter or Java Agent that configures `MeterProvider`, inject OpenTelemetry/`Meter` from that provider instead of creating another provider lacking the same exporters/readers.

## 23. When to Use Collector Receivers Instead of App Callbacks

Not every measurement needs to originate inside the Java process:

| Measurement source | Usually sensible choice |
|---|---|
| Request count, operation duration | Synchronous Counter/Histogram in app |
| JVM live threads, heap usage | Java runtime metrics/agent or lightweight observable callback |
| HikariCP active/idle connections | Pool instrumentation/MXBean or cached observable gauge |
| Host CPU, filesystem, network | Collector `hostmetrics` receiver |
| Kubernetes pod/node metadata | Collector `k8sattributes` or Kubernetes metrics integration |
| Remote database health/quotas | Background poller/cache or dedicated exporter |
| Dependency Prometheus endpoint | Prometheus receiver if pull model fits |

Collect close to the source with clear ownership. Do not place callbacks in every application to re-read the same host or cluster metrics that can be collected centrally.

## 24. Measuring Callback and Synchronization Costs

Evaluate overhead with representative benchmarks and load tests. Useful metrics:

- Callback duration p50/p95/p99 and max.
- Total collection duration and export time.
- Callback error/failure counts.
- Delayed collections or scrape timeouts.
- CPU usage and CPU throttling.
- Allocation rate, GC frequency, and pause times.
- Lock wait time/contended monitors if present.
- Request latency p50/p95/p99 before and after enabling instrumentation.
- SDK export queue/drops and Collector receiver/exporter errors.

### 24.1. Comparing Approaches

Design benchmarks across variants:

1. No metric callbacks.
2. Callback reading an atomic value.
3. Callback reading a JVM MXBean.
4. Callback taking a short lock.
5. Callback calling an external source with simulated latency.
6. Background polling + immutable snapshot.

Keep request load, collection interval, instrument count, and attributes constant. Include warm-up and multiple runs. Do not compare results from two environments with different CPU quotas or JVM settings.

JMH can microbenchmark atomic/attribute operations, while application load testing reveals overall impacts on latency, GC, and the export pipeline. Do not rely on a standalone microbenchmark to conclude production systems will see the same overhead.

## 25. Callback Review Checklist

Before merging instrumentation, review these questions:

1. Is the measurement an event counter/histogram or current state? Was the right synchronous/observable instrument chosen?
2. Is the callback fast and bounded?
3. Does the callback perform database/network/file/Kubernetes I/O?
4. Does it wait on locks, futures, or semaphores?
5. Is the state thread-safe and is the snapshot consistent enough?
6. Does the callback allocate large objects/attributes/strings on every collection?
7. Do attribute dimensions have bounded cardinality?
8. Does the collection interval match needed freshness?
9. Do polling tasks have timeouts, error handling, and snapshot age?
10. Are callbacks and schedulers cleaned up when the Spring context stops?
11. Does a metric/runtime agent already supply the same measurement?
12. Have impacts on request latency, CPU, memory, GC, and export been measured?

## 26. Troubleshooting

| Symptom | Possible cause | Remediation |
|---|---|---|
| Slow scrapes/metric exports | Callback blocks or accesses remote sources | Move I/O to background poller and have callback read snapshot |
| Request latency rises when metrics enabled | Synchronous recording builds attributes or lock contention | Reuse instruments/attributes, shorten critical sections |
| CPU/GC rises with collection | High callback allocations or interval too short | Reduce allocations, lengthen interval, and re-measure |
| Gauge metric stops updating | Callback unregistered or reader not collecting instrument | Check `MeterProvider`, reader, and lifecycle |
| Metric values are stale | Poller failing while last snapshot keeps exporting | Add snapshot age and refresh error metrics |
| Gauge suddenly drops to zero | Source error turned into sentinel 0 | Distinguish true zero from unavailable/stale state |
| Deadlock or blocked threads | Callback and request threads acquire locks in opposite orders | Use snapshots/atomics and move external calls out of locks |
| Duplicate data | Callback/instrument registered repeatedly or duplicate provider | Manage singleton lifecycle and close handles |
| Cardinality increases | Callback records per dynamic ID | Limit dimensions and group values |
| DB overloaded during scrapes | Every callback executes queries | Use pool snapshots/background polling or a dedicated exporter |

## 27. Implementation Process

1. Determine the semantics of each measurement: event or state.
2. Use synchronous counters/histograms for request-path events with stable attributes.
3. Use observable instruments for state that can be read quickly at collection time.
4. Keep callbacks short, non-blocking, and free of remote calls.
5. For expensive sources, poll in the background with timeouts and publish immutable snapshots.
6. Choose `AtomicLong`, `LongAdder`, `AtomicReference`, or locks according to consistency/concurrency requirements.
7. Limit cardinality and allocations inside callbacks.
8. Pick collection intervals balancing freshness and overhead.
9. Manage callback, scheduler, and `MeterProvider` lifecycles.
10. Measure callback/collection duration, CPU, allocations, GC, lock contention, and request latency.
11. Check for duplicate metrics and whether agent/runtime receivers already emit them.
12. Test under normal load, peak load, and when measurement sources are slow/failing.

## 28. Key Takeaways

- Synchronous instruments record directly on the business path; asynchronous callbacks run during reader collection.
- Callbacks do not run per request, yet blocking inside them can stall an entire collection/export cycle.
- Never execute database, network, filesystem, or Kubernetes API calls inside a callback.
- Reading JVM snapshots is cheap; avoid thread scans, stack traces, or full GCs on the collection path.
- For expensive sources, use background polling and publish snapshots via `AtomicReference`.
- `AtomicLong` suits single values; `LongAdder` optimizes multi-writer approximate sums; immutable snapshots provide consistent multi-field reads.
- Never hold locks for long or call external code inside critical sections.
- Create instruments/callbacks once and clean them up with the application lifecycle.
- Attributes must be stable, low-cardinality, and minimize allocations.
- Short collection intervals improve freshness while increasing callback, encoding, and export work.
- Track snapshot age to avoid mistaking stale data for current state.
- Measure callback duration, collection delay, CPU, GC, lock contention, and request latency before drawing overhead conclusions.
