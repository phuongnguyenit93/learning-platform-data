# Ensuring Callbacks Are Fast, Safe, and Do Not Cause Application Errors

## Learning Objectives

After this lesson, learners will be able to:

- Explain how asynchronous instrument callbacks are invoked during metrics collection.
- Distinguish metric callbacks from business processing, background jobs, and application listeners.
- Design short, non-blocking callbacks that safely access shared state.
- Choose `ObservableGauge`, `ObservableCounter`, or `ObservableUpDownCounter` according to data semantics.
- Avoid I/O, network queries, long locks, heavy computation, and high cardinality inside callbacks.
- Handle errors when reading snapshots without disrupting requests or the metrics pipeline.
- Manage callback registration lifecycles in Java/Spring Boot applications.
- Test callbacks, measurement data, and behavior when the state source is unavailable.

## 1. What Is a Callback in the Metrics API?

The OpenTelemetry Metrics API has two main groups of instruments:

- **Synchronous instruments:** the application records measurements right where an event or operation happens, such as incrementing request counts, adding byte counts, or recording processing duration.
- **Asynchronous instruments:** the application registers a callback so the SDK can read a value at metrics collection time, such as queue depth, current connections, or memory in use.

A callback is a function registered alongside an asynchronous instrument. When a `MetricReader` requests data collection, the SDK invokes the callback so the instrument can record one or more measurements into the provided measurement object.

For example, an application needs to observe how many messages are waiting in a queue. Instead of recording the value every time the queue changes, the application can maintain a thread-safe snapshot in memory. The callback reads that snapshot and records the current value when the SDK collects metrics.

~~~text
Application events
  |
  | update state in memory
  v
Thread-safe snapshot
  |
  | callback reads snapshot
  v
Observable instrument
  |
  | MetricReader collects
  v
Metric pipeline -> Exporter -> Collector
~~~

Callbacks exist to observe state. They are not places to execute business work, not task-scheduling mechanisms, and should never become dependencies of request flows.

## 2. When Do Callbacks Run?

Callbacks are invoked by the SDK during metrics collection. Collection can be triggered on a schedule by `PeriodicMetricReader`, or by other readers in testing and integrations. Thus, callbacks generally run on the metrics collection cadence, not whenever the application updates state.

Do not assume:

- Callbacks are called strictly every second or on an exact fixed period.
- Callbacks always execute on a specific fixed thread.
- Callbacks execute on request-handling threads.
- Callbacks are invoked immediately after every state change.
- Two callback invocations are always separated by a fixed interval.

Treat callbacks as part of the collection process. They must finish quickly so they do not prolong collection or affect other instruments.

If you need to reflect every occurring event, such as processed requests or total bytes sent, use synchronous Counter or Histogram at the event site. Callbacks fit reading current state or an already-maintained cumulative value.

## 3. Why Must Callbacks Be Fast and Non-Blocking?

Callbacks run on the metrics collection path. A slow callback can stall collection, delay export, and impact data from other instruments in the same pipeline. If a callback waits on an external service or holds a lock for long, the observability system can become a source of load on the application itself.

Operations to avoid:

- Calling HTTP, gRPC, or querying remote services.
- Querying databases or calling repositories to fetch metrics.
- Waiting on `Future`, `CompletableFuture`, or semaphores.
- Using `Thread.sleep` or condition waits.
- Holding `synchronized` locks for long or waiting on contended locks.
- Traversing large data structures to compute totals on every collection.
- Reading files or making filesystem calls.
- Performing serialization or heavy data processing.
- Initializing new connections, clients, or threads.

Example of what to avoid:

~~~java
meter.gaugeBuilder("app.queue.depth")
    .ofLongs()
    .buildWithCallback(measurement -> {
        // Avoid querying a database inside a callback.
        long depth = queueRepository.countPendingMessages();
        measurement.record(depth);
    });
~~~

Database queries can be slow, time out, or contend for connection pools. A slow callback stretches out collection; if the database runs into trouble, telemetry may also degrade right when operators need visibility most.

Instead, update a snapshot when business state changes and let the callback read only the existing value:

~~~java
private final AtomicLong pendingMessages = new AtomicLong();

public void onMessageEnqueued() {
    pendingMessages.incrementAndGet();
}

public void onMessageDequeued() {
    pendingMessages.decrementAndGet();
}

private void recordQueueDepth(ObservableLongMeasurement measurement) {
    measurement.record(pendingMessages.get());
}
~~~

This is a simplified example. In real applications, ensure increment/decrement points match actual queue changes and do not drive the counter negative when operations are retried or canceled.

## 4. Choosing the Right Asynchronous Instrument Type

Callbacks can be attached to different observable instrument types. Choose the instrument by data semantics, not just how the value is fetched.

| Instrument | Meaning | Examples |
|---|---|---|
| ObservableGauge | Value that can rise or fall, observed at collection time | Queue depth, heap in use |
| ObservableCounter | Monotonically increasing cumulative value, never decreases | Total completions from a cumulative counter |
| ObservableUpDownCounter | Cumulative value that can increase and decrease | Open connections if maintained as a counter |

Selection guidelines:

- Use `ObservableGauge` when capturing a current value, such as pending jobs.
- Use synchronous `Counter` when counting events directly where they happen.
- Use `ObservableCounter` when the application already has a monotonically increasing cumulative counter and wants to read snapshots of it.
- Use `ObservableUpDownCounter` when an already-maintained cumulative counter can rise and fall.

Do not use `ObservableCounter` for queue depth because queue depth can decrease. Do not use a callback to count individual events if a synchronous Counter can be recorded at the event site.

## 5. Callbacks Must Read Snapshots Safely

Callbacks can be invoked while the application concurrently updates state. Therefore, the data source must use appropriate synchronization.

Common options:

- `AtomicLong` or `AtomicInteger` for a single value.
- `LongAdder` for counters updated by many threads when high throughput is needed; note that `sum()` is an aggregated snapshot and not an atomic transaction across multiple variables.
- Immutable snapshots swapped atomically on new updates.
- Concurrent structures when multiple data keys are needed and cardinality is bounded.

Do not read several mutable fields separately and assume they form a consistent snapshot. When reading a group of related values, create an immutable snapshot and replace it with an atomic operation.

Example using an immutable snapshot:

~~~java
import java.util.concurrent.atomic.AtomicReference;

public record QueueSnapshot(long depth, long capacity) {}

public final class QueueState {
    private final AtomicReference<QueueSnapshot> snapshot =
        new AtomicReference<>(new QueueSnapshot(0, 1000));

    public void update(long depth, long capacity) {
        snapshot.set(new QueueSnapshot(depth, capacity));
    }

    public QueueSnapshot currentSnapshot() {
        return snapshot.get();
    }
}
~~~

The callback only reads a single reference:

~~~java
QueueSnapshot current = queueState.currentSnapshot();
measurement.record(
    current.depth(),
    Attributes.of(
        AttributeKey.stringKey("queue.name"), "orders"
    )
);
~~~

Because the snapshot is immutable, the callback never observes half old state and half new state. `AtomicReference` allows swapping snapshots quickly without holding locks inside the callback.

## 6. Example of ObservableGauge in Java

The following example registers a gauge to read queue depth. The application updates `AtomicLong` on enqueue/dequeue; the callback simply reads the current value and records a measurement.

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.metrics.ObservableLongGauge;
import io.opentelemetry.api.metrics.ObservableLongMeasurement;

import java.util.concurrent.atomic.AtomicLong;

public final class QueueMetrics implements AutoCloseable {
    private static final AttributeKey<String> QUEUE_NAME =
        AttributeKey.stringKey("queue.name");

    private static final Attributes QUEUE_ATTRIBUTES =
        Attributes.of(QUEUE_NAME, "orders");

    private final AtomicLong queueDepth = new AtomicLong();
    private final ObservableLongGauge queueDepthGauge;

    public QueueMetrics(Meter meter) {
        this.queueDepthGauge = meter
            .gaugeBuilder("app.queue.depth")
            .ofLongs()
            .setDescription("Current number of messages waiting in the queue")
            .setUnit("{item}")
            .buildWithCallback(this::recordQueueDepth);
    }

    public void onEnqueued() {
        queueDepth.incrementAndGet();
    }

    public void onDequeued() {
        queueDepth.updateAndGet(current -> Math.max(0, current - 1));
    }

    private void recordQueueDepth(ObservableLongMeasurement measurement) {
        measurement.record(queueDepth.get(), QUEUE_ATTRIBUTES);
    }

    @Override
    public void close() {
        queueDepthGauge.close();
    }
}
~~~

The callback does not query a queue or database; it only reads an `AtomicLong` and records a measurement with prebuilt `Attributes`. The attributes have stable values and contain no message ID or request ID.

In real applications, `onEnqueued` and `onDequeued` must be invoked at actual queue update sites. If a queue has multiple consumers or requeue operations, define exact increment/decrement points to avoid double counting.

`ObservableGauge` fits because queue depth is a current value that can rise or fall. If you need to count total received messages, use a separate Counter at the message ingestion point.

## 7. Keep Callbacks Simple and Avoid Repeated Allocations/Computations

A callback should execute a small number of operations at nearly constant cost. Precompute everything that does not change:

- `AttributeKey` and `Attributes` with fixed values.
- Instrument name, description, and unit.
- References to snapshots or counters.
- Low-cost state-reading functions.

Do not construct a new `Attributes` object with many dynamic fields on every callback run when immutable `Attributes` can be reused. Do not allocate large lists, temporary maps, or diagnostic strings just to record a single value.

Good example:

~~~java
private static final Attributes ATTRIBUTES =
    Attributes.of(
        AttributeKey.stringKey("pool.name"), "primary"
    );

private void recordActiveConnections(
        ObservableLongMeasurement measurement) {
    measurement.record(activeConnections.get(), ATTRIBUTES);
}
~~~

If there are multiple fixed pools, you can record one measurement per pool with a stable `Attributes` set. If pools or tenants are created dynamically without bound, do not put every ID into an attribute; select a controlled set of labels.

## 8. Cardinality and Data That Should Not Go into Attributes

Every attribute combination can create a separate time series. If a callback records attributes that vary by request, user, or message, time-series counts can surge rapidly.

Do not use the following values as metric attributes:

- request ID, trace ID, or span ID.
- user ID, email, or phone number.
- order ID, payment ID, or message ID.
- Full URLs with query strings.
- Exception messages or stack traces.
- Free-form user-submitted data.

Prefer values with finite and stable sets such as:

- `queue.name` = `orders` or `notifications`.
- `pool.name` = `primary` or `reporting`.
- `operation.type` = `read` or `write`.
- `result` = `success` or `failure`, when consistent with the metric's semantics.

Do not create a separate callback per request or per message. Callbacks belong to the instrument's lifecycle, not to a single business operation's lifecycle.

## 9. Callbacks Must Not Alter Application Behavior

Callbacks only collect observability data. If a callback fails, in-flight requests, message consumers, or payment logic must not depend on that outcome.

Principles:

- Do not invoke callbacks directly from business flows as a mandatory step before returning a response.
- Do not use metric results to make access control decisions or determine transaction validity.
- Do not let snapshot-read errors fail a request.
- Do not hold business locks while recording measurements.
- Do not call exporters or send OTLP manually from inside callbacks.
- Do not spawn new background tasks every time a callback runs.

The SDK executes callbacks during collection and may log callback errors according to its implementation. However, do not rely on a specific SDK version's error-handling details to protect business logic. Design callbacks so predictable errors are handled locally and never escape to disrupt the collection path.

## 10. Handling Errors When Reading Data Sources

Snapshot sources can occasionally be unavailable. For example, an adapter reading an external library's state may throw a `RuntimeException`. Define a proper handling strategy:

- If a latest valid snapshot exists, you may continue recording it and expose a separate data-age metric if the design allows.
- If no reliable value is available, skip recording the measurement for that collection rather than recording a fake `0`.
- Emit controlled diagnostic logs or rely on SDK/Collector internal telemetry to detect callback errors.
- Avoid logging the exact same error on every collection cycle; use rate limiting or deduplication.
- Do not catch `Error` or all `Throwable` indiscriminately to mask serious JVM failures.

Example callback whose snapshot source can fail:

~~~java
private void recordDepth(ObservableLongMeasurement measurement) {
    try {
        long depth = queueSnapshotReader.readDepth();
        measurement.record(depth, QUEUE_ATTRIBUTES);
    } catch (RuntimeException exception) {
        logger.warn("Unable to read queue depth for metrics", exception);
        // Skip measurement for this collection cycle.
    }
}
~~~

This example is appropriate only when `queueSnapshotReader` is a local, fast, non-blocking read. If the reader can call a database or network, move that read out of the callback, update a snapshot in a separate component, and let the callback read the in-memory snapshot.

Do not record `0` on read failure if `0` means the queue is genuinely empty. Fake values can lead dashboards and alerts to wrong conclusions.

## 11. Do Not Call the Metrics API Nested Inside Callbacks

A callback receives a measurement object to record data for its corresponding asynchronous instrument. Do not use a callback to increment another Counter, invoke other callbacks, or trigger nested collection.

Example of what to avoid:

~~~java
meter.gaugeBuilder("app.queue.depth")
    .ofLongs()
    .buildWithCallback(measurement -> {
        long depth = queueDepth.get();
        measurement.record(depth);

        // Avoid creating side-effect metrics here.
        callbackInvocations.add(1);
    });
~~~

If you need to know whether a callback failed or lost snapshot visibility, record that in the snapshot-updating component, bounded diagnostic logging, or a separate monitoring mechanism that creates no metric re-entrancy loop. Avoid forming cycles between callbacks and the collection pipeline itself.

## 12. Callbacks Must Be Safe Under Concurrent Access

The SDK may collect metrics while multiple application threads update state. Callback design must be safe for concurrent access and must not assume a specific thread.

Do:

- Use `AtomicLong`, `AtomicReference`, or suitable concurrent structures.
- Read only immutable snapshots when multiple related fields are involved.
- Never mutate business data structures from callbacks.
- Never return a reference to a mutable collection and iterate over it inside a callback.
- Do not assume callbacks are always called sequentially unless the implementation or reader guarantees it.
- Do not share a mutable temporary variable across callback invocations.

If a callback must read multiple sources, build an aggregated snapshot in a dedicated updater thread. The callback simply fetches the latest snapshot and records the required values.

## 13. Managing Callback Registration Lifecycles

Callbacks are typically registered once when the metrics component is initialized. Do not re-register on every request, message handling, or queue update.

Notes:

- Keep a reference to the Observable instrument returned by `buildWithCallback`.
- Close the instrument when its owning component stops to unregister the callback.
- Do not create callbacks inside loops or on every controller call.
- Do not retain references to request-scoped objects inside long-lived callbacks.
- If a component has a short lifecycle, ensure the callback is unregistered when the component finishes.

### 13.1. Lifecycle in Spring Boot

In Spring Boot, you can register the callback in the constructor or one-time initialization step of a singleton bean. When the application context closes, the bean owning the observable instrument should call `close()`.

Example:

~~~java
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.metrics.ObservableLongGauge;
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
public final class QueueMetricsLifecycle {
    private final ObservableLongGauge gauge;

    public QueueMetricsLifecycle(Meter meter, QueueState queueState) {
        this.gauge = meter.gaugeBuilder("app.queue.depth")
            .ofLongs()
            .buildWithCallback(measurement ->
                measurement.record(queueState.depth())
            );
    }

    @PreDestroy
    public void close() {
        gauge.close();
    }
}
~~~

This example uses Jakarta `@PreDestroy` found in modern Spring Boot versions. For applications using the legacy Java EE namespace, the annotation package may differ. You can alternatively use a Spring bean destroy method or implement `AutoCloseable` depending on bean configuration.

Never let a callback access a bean that has already been destroyed. Shutdown order must unregister callbacks before snapshot sources and dependent resources are released.

## 14. Choosing Callbacks vs. Synchronous Instruments?

Not all data requires callbacks. Choose according to data semantics:

| Need | Suitable Approach | Reason |
|---|---|---|
| Count completed requests | Synchronous Counter | Measurements occur directly at events |
| Measure request processing duration | Synchronous Histogram | Record duration at operation completion |
| Pending message count | `ObservableGauge` or suitable gauge | Reads current state |
| Cumulative total bytes sent | Synchronous Counter or `ObservableCounter` from existing counter | Monotonic value |
| Open connection count | `ObservableGauge` or `ObservableUpDownCounter` per semantics | Current state or active count |
| Heap in use | `ObservableGauge` | Value snapshot at collection |
| Count callback executions | Do not record via nested metric callback | Avoid collection loops; use other diagnostics if truly needed |

If the application directly controls increment/decrement sites, synchronous `UpDownCounter` can reflect active operations with `add(+1)` at start and `add(-1)` at end. If the system already maintains a current-state snapshot, `ObservableGauge` may fit better.

## 15. Testing Callbacks

Tests should verify values, attributes, lifecycles, and fault tolerance—not merely that the callback was registered.

Recommended test cases:

1. Normal snapshot read verifying accurate measurements.
2. State updates concurrent with collection verifying no race conditions or invalid values.
3. Snapshot source errors verifying the callback skips the measurement or uses the latest snapshot per policy.
4. Callback performs no I/O, Future waits, or long locks.
5. Instrument is registered once even when the bean is used across many requests.
6. When the bean stops, the callback is unregistered via `close()`.
7. Attributes have bounded value sets and contain no dynamic identifiers.
8. Callback failures do not alter business processing results.

With the OpenTelemetry Java SDK, you can use a test metric reader such as `InMemoryMetricReader` or `ManualReader` compatible with your SDK version to trigger collection and inspect `MetricData`. Exact API names and reader initialization depend on the artifact version in use; follow your project's dependencies and version docs.

An integration test should update queue state, trigger collection, and verify the gauge has the expected value and `Attributes`. Then close the observable instrument and confirm subsequent collections no longer receive measurements from that callback.

## 16. Diagnosing Common Callback Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Collection takes unusually long | Callback queries network/database or does heavy computation | Move work outside and read a snapshot |
| Queue depth metric occasionally negative | Unbalanced increments/decrements or retries double-updating | Audit state change sites and invariants |
| Metric does not appear | Callback unregistered, instrument closed, or reader not collecting | Check bean lifecycle and reader |
| Many nearly identical series | Attributes contain dynamic IDs or callback emits unstable values | Restrict attributes via allowlist |
| Dashboard reports 0 on source failure | Callback uses 0 as default for read errors | Skip measurement or use latest valid snapshot |
| Callback causes repeated continuous logs | Logging every cycle when source fails | Rate-limit or log only on error state transitions |
| Requests impacted when metrics fail | Callback or metric logic invoked directly on business flow | Decouple callbacks from the request path |
| Values inconsistent across fields | Reading multiple mutable variables individually | Use immutable snapshots with `AtomicReference` |
| Callback continues running after shutdown | Failed to unregister observable instrument | Call `close()` per lifecycle |

## 17. Callback Design Principles in Java/Spring Boot

A good callback does only one thing: read safely prepared state and record a measurement. It does not query external systems, wait on other tasks, hold long locks, or control business flows.

Update snapshots at points where the application mutates state. Use atomics or immutable snapshots so callbacks read fast and consistently. Prepare fixed `Attributes`, control cardinality, and choose the right asynchronous instrument kind. If a data source can fail, skip the measurement or fall back to the latest snapshot per policy; never turn observation errors into fake business values.

In Spring Boot, register callbacks once inside beans with clear lifecycles and close observable instruments when the context shuts down. Test collection, concurrency, data-source errors, and shutdown. Doing so lets metrics reflect application state without slowing down requests or causing failures in core functionality.

## References

- [OpenTelemetry Metrics API](https://opentelemetry.io/docs/specs/otel/metrics/api/)
- [OpenTelemetry Metrics SDK](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)
- [OpenTelemetry Java — Metrics](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry Metrics concepts](https://opentelemetry.io/docs/concepts/signals/metrics/)

## Conclusion

Asynchronous instrument callbacks are invoked by the SDK during metrics collection to read current state or existing cumulative totals. Callbacks must be short, non-blocking, thread-safe, and independent of requests or external services. Maintain in-memory snapshots so callbacks simply read and record measurements, handle errors without fabricating fake values, bound cardinality, and manage unregistration alongside bean lifecycles. When counting events or measuring durations, use synchronous instruments at the source instead of turning callbacks into a second business processing path.
