# ObservableCounter, ObservableUpDownCounter, and ObservableGauge

## Learning Objectives

After this lesson, learners will be able to:

- Explain the asynchronous measurement mechanism and when callbacks are invoked.
- Distinguish `ObservableCounter`, `ObservableUpDownCounter`, and `ObservableGauge` by semantics and aggregation.
- Choose the appropriate observable instrument when reading cumulative figures or current state from an application/library.
- Declare observable instruments using the OpenTelemetry Java API and attach attributes with appropriate cardinality.
- Write fast, thread-safe callbacks that do not mutate business state.
- Integrate observable metrics into Spring Boot, test during collection, and manage instrument lifecycle.
- Diagnose issues such as unexpected measurement decreases, slow callbacks, wrong aggregation, and duplicate metrics.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context. Metrics can be recorded synchronously right when an event occurs, or observed periodically when the SDK collects data.

With synchronous instruments, application code calls `add()` or `record()` at the time of an event. With observable instruments, the application registers a callback; the callback provides measurements when the SDK performs collection. This fits when a value is already maintained by another library or component, such as total processed jobs, active requests, or current memory usage.

The three observable instruments in this lesson have distinct semantics: `ObservableCounter` represents a monotonic sum, `ObservableUpDownCounter` represents a sum that can increase or decrease, and `ObservableGauge` represents a value observed at collection time. Choosing the right instrument helps the backend aggregate and display data accurately.

## 1. What Is an Observable Instrument?

An observable instrument is an asynchronous metric instrument. Instead of recording a measurement at each business event, the application registers a callback to read one or more values when the SDK collects metrics.

Execution flow:

1. The application obtains a `Meter` from OpenTelemetry.
2. The application creates an observable instrument and registers a callback.
3. The metric reader requests the SDK to collect metrics periodically or on demand.
4. The SDK invokes the registered callback.
5. The callback reads a snapshot from the data source and calls `measurement.record(...)`.
6. The SDK aggregates measurements, applies Views/aggregations, and forwards data through the exporter.

The callback is registered once during the instrument's lifecycle; there is no need to recreate the instrument on every collection. The callback is not a business scheduler and should not be used to perform background work.

### 1.1. When to Use an Observable Instrument?

Use an observable instrument when:

- A library or runtime already maintains the current value and the application only needs to read a snapshot.
- The value is updated elsewhere, with no single suitable event at which to call `add()`/`record()`.
- You need to capture metrics at collection time, such as heap usage or queue depth.
- You want to avoid maintaining a separate metrics update path for a value that already exists.

If the application directly controls each event, a synchronous instrument is usually simpler. For instance, when an order is created, calling `Counter.add(1)` directly at the business site is clearer than maintaining a total variable just for a callback to read later.

### 1.2. Callbacks Are Invoked During Collection

Callbacks are typically executed while the metric reader collects data. With `PeriodicMetricReader`, collection runs on the configured interval; with other readers, timing depends on the reader's collection mechanism.

Do not assume the callback runs strictly every second or on a request thread. Nor is the callback tied to a specific request. Therefore, do not rely on `Span.current()` to attach a trace ID or request ID to an observable measurement.

## 2. Comparing the Three Observable Instruments

| Instrument | Aggregated Data Type | Characteristics | Suitable Examples |
|---|---|---|---|
| `ObservableCounter` | Monotonic Sum | Cumulative value only increases or stays the same within the same series. | Total completed jobs, total bytes sent. |
| `ObservableUpDownCounter` | Non-monotonic Sum | Cumulative value can increase or decrease. | Active requests, current sessions. |
| `ObservableGauge` | Last value | Value observed at collection time; carries no additive semantics. | Heap in use, queue depth at a measurement point, temperature. |

The key difference lies in aggregation, not merely whether the measurement can rise or fall. `ObservableUpDownCounter` is still a form of Sum; `ObservableGauge` uses last-value aggregation. This affects how the backend aggregates data across attribute sets or resources.

In the Java API, numeric types are expressed via specific interfaces such as `ObservableLongCounter`, `ObservableDoubleCounter`, `ObservableLongUpDownCounter`, `ObservableDoubleUpDownCounter`, `ObservableLongGauge`, and `ObservableDoubleGauge`. Choose `Long` for integer counts and `Double` for quantities requiring floating-point precision.

## 3. ObservableCounter

`ObservableCounter` is used to report a monotonically increasing cumulative sum. The callback reads the current total from the data source and records that value as a measurement.

### 3.1. Semantics

- The reported value does not decrease within the same metric series and the same attribute set.
- Measurements must be non-negative and non-decreasing over time within the same series.
- The SDK treats the instrument as a monotonic sum.
- The callback reports the current cumulative total, not the delta for a time interval.
- Export temporality (cumulative or delta) is determined by the metric reader/exporter and SDK configuration; it does not alter the semantics of the callback value.

A fitting example is the total number of completed jobs since process startup. Each completed job increments the source counter; the callback simply reads that total during collection.

### 3.2. Declaring with the Java API

```java
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.metrics.ObservableLongCounter;
import java.util.concurrent.atomic.LongAdder;

public final class JobMetrics {
    private final ObservableLongCounter completedJobs;

    public JobMetrics(Meter meter, LongAdder completedTotal) {
        this.completedJobs = meter.counterBuilder("app.jobs.completed")
            .ofLongs()
            .setDescription("Total number of completed jobs")
            .setUnit("{job}")
            .buildWithCallback(measurement ->
                measurement.record(completedTotal.sum()));
    }
}
```

`LongAdder` is the counting source updated where jobs actually finish. The callback reads `sum()` to report the current total. Business code increments `completedTotal` on the completion event; the callback does not increment the counter itself.

### 3.3. Do Not Report a Delta as If It Were a Total

An incorrect pattern is having the callback report only the jobs completed since the last collection while declaring the instrument as an ObservableCounter. The value could drop back to 0 after each read and violate monotonic semantics.

If the source only provides deltas, accumulate those deltas into a monotonic total before the callback reads it. If the business domain genuinely needs a value that rises and falls, choose `ObservableUpDownCounter` or `ObservableGauge` according to the desired semantics.

### 3.4. Resets and Restarts

A total may start over when a process restarts. Process/service Resource attributes and backends typically use resource info alongside timestamps to recognize a new lifecycle or cumulative stream reset. Do not manually reset the counter while the same process/resource continues reporting on the same metric stream.

## 4. ObservableUpDownCounter

`ObservableUpDownCounter` is for sums that can increase or decrease. The callback reads the current value from the data source; that value may change in either direction.

### 4.1. Semantics

- Data is aggregated as a non-monotonic Sum.
- The value can increase or decrease between collections.
- The callback reports the current total value, not the net change since the previous collection.
- Suitable when partial values can be meaningfully summed together.
- If you only need to display an isolated observed value and do not want additive aggregation, `ObservableGauge` is usually more appropriate.

For instance, active requests increase when a request begins and decrease when it ends. If the application already maintains a safely updated active-request counter, the callback can read a snapshot of that variable.

### 4.2. Declaring with the Java API

```java
import io.opentelemetry.api.metrics.ObservableLongUpDownCounter;
import java.util.concurrent.atomic.AtomicLong;

public final class RequestMetrics {
    private final ObservableLongUpDownCounter activeRequests;

    public RequestMetrics(Meter meter, AtomicLong activeRequestCount) {
        this.activeRequests = meter.upDownCounterBuilder("app.requests.active")
            .ofLongs()
            .setDescription("Number of requests currently active")
            .setUnit("{request}")
            .buildWithCallback(measurement ->
                measurement.record(activeRequestCount.get()));
    }
}
```

The `activeRequestCount` variable must be incremented when a request starts and decremented in `finally` when the request finishes. The callback only reads the current value. If multiple threads update it, use atomics or appropriate synchronization.

### 4.3. When Should You Avoid ObservableUpDownCounter?

If the figure is a standalone value such as CPU temperature, heap usage, or the depth of a queue where the backend only needs to display the latest value, `ObservableGauge` usually expresses it more accurately. Choose UpDownCounter only when non-monotonic Sum aggregation makes sense for how the data will be grouped and summed.

## 5. ObservableGauge

`ObservableGauge` is used to observe a value at collection time. It does not represent a cumulative sum and does not require values to rise or fall under Counter rules.

### 5.1. Semantics

- The callback reports the current value.
- Aggregation keeps the last value for each attribute set.
- Values are not summed over time like Counter or Sum.
- Suitable for state, utilization, or instantaneous measurements.

Examples: heap bytes in use at collection time, sensor temperature, or cache entry count.

### 5.2. Declaring with the Java API

```java
import io.opentelemetry.api.metrics.ObservableLongGauge;

public final class CacheMetrics {
    private final ObservableLongGauge cacheEntries;

    public CacheMetrics(Meter meter, Cache cache) {
        this.cacheEntries = meter.gaugeBuilder("app.cache.entries")
            .ofLongs()
            .setDescription("Current number of entries in the cache")
            .setUnit("{entry}")
            .buildWithCallback(measurement ->
                measurement.record(cache.estimatedSize()));
    }
}
```

The example assumes `Cache.estimatedSize()` returns a fast snapshot without making network queries or expensive full-cache scans. If reading the value requires holding a long lock or calling an external system, maintain a snapshot in another component and have the callback only read that snapshot.

### 5.3. Multiple Measurements with Attributes

A callback can report multiple measurements, each attached to a different set of attributes.

```java
private static final AttributeKey<String> REGION =
    AttributeKey.stringKey("app.cache.region");

ObservableLongGauge regionalEntries = meter.gaugeBuilder("app.cache.entries")
    .ofLongs()
    .setUnit("{entry}")
    .buildWithCallback(measurement -> {
        Map<String, Long> snapshot = cache.snapshotEntriesByRegion();
        snapshot.forEach((region, count) ->
            measurement.record(count, Attributes.of(REGION, region)));
    });
```

The value set of `region` should be bounded and stable. Do not create attributes by cache key, user ID, or session ID, as that causes cardinality to surge.

## 6. Choosing the Right Instrument by Question

Start from the meaning of the data and how the backend needs to aggregate it:

| Question | Instrument to Consider | Reason |
|---|---|---|
| Total messages processed since process startup? | `ObservableCounter` | Monotonically increasing cumulative total read from an existing source. |
| How many requests are running right now? | `ObservableUpDownCounter` or `ObservableGauge` | UpDownCounter if you want a summable non-monotonic sum; Gauge if you need the last value of a state. |
| How many bytes of heap are in use at collection time? | `ObservableGauge` | Current state, not a cumulative total. |
| Total bytes sent up to the present time? | `ObservableCounter` | Strictly increasing cumulative value. |
| Total open sessions across multiple workers needing to be summed? | `ObservableUpDownCounter` | Non-monotonic Sum can add partial values together. |
| Temperature of each node? | `ObservableGauge` | Last value per node; summing temperatures makes no sense. |

If the application directly sees every individual event, consider synchronous `Counter` or `UpDownCounter`. Observable instruments fit when a callback reads state or totals already maintained elsewhere.

## 7. Observable Callbacks: Implementation Principles

Callbacks run on the metrics collection path, so callback quality directly affects pipeline latency and stability.

### 7.1. Callbacks Must Be Fast and Non-Blocking

Do:

- Read `AtomicLong`, `LongAdder`, immutable snapshots, or cached values.
- Perform small, bounded, predictable computations.
- Return quickly so collection of other instruments is not delayed.
- Use thread-safe APIs when multiple threads update the data source.

Avoid:

- Calling databases, HTTP APIs, or brokers inside callbacks.
- Waiting on long locks or scanning a very large collection.
- Performing retries/backoff inside callbacks.
- Logging every measurement on each collection cycle.
- Creating new instruments or registering new callbacks inside the current callback.

If metrics must be fetched from an external system, collect them in a separate task and update a thread-safe snapshot; the callback only reads the latest snapshot.

### 7.2. Callbacks Should Not Mutate Business State

Collection can be triggered multiple times and its timing is unrelated to business events. Callbacks must not increment counters, drain queues, reset caches, or execute business actions. Callbacks only observe and record measurements.

Incorrect example:

```java
meter.counterBuilder("app.jobs.completed")
    .ofLongs()
    .buildWithCallback(measurement -> {
        long delta = completedSinceLastRead.getAndSet(0);
        measurement.record(delta);
    });
```

This snippet both mutates the data source and reports a delta via ObservableCounter; it can cause values to decrease on subsequent collections. Maintain a monotonically increasing cumulative total and read that total in the callback, or use an instrument suited to deltas.

### 7.3. Handling Thread Safety

Metric collection and business updates can occur concurrently. Use `AtomicLong`, `LongAdder`, immutable snapshots, or suitable synchronization. Do not read a `HashMap` being concurrently modified without thread-safety guarantees.

With multiple attribute sets, build a consistent snapshot before iterating over the data. Avoid holding application locks throughout a callback if collection could be prolonged.

### 7.4. Handling Callback Errors

Do not let callbacks throw unhandled exceptions. A data-source read failure can cause the instrument's measurements to be missing in that collection and produce SDK diagnostic logs. Handle errors at the source, provide the latest valid snapshot if policy allows, and monitor callback failures. Do not report a fake value such as `0` if `0` has a different business meaning from "unreadable".

## 8. Attributes, Cardinality, and Resource

Observable instruments can report multiple measurements by attributes. Each attribute combination can create a distinct time series in the backend.

Use attributes with small, stable value sets:

- `app.cache.region`: `north`, `south`, `central`.
- `app.queue.name`: a preconfigured list of queues.
- `app.worker.pool`: fixed pool names.
- `app.result`: `success`, `failure`, `timeout`.

Avoid:

- User ID, email, session ID, or request ID.
- Cache keys, message IDs, or URLs with dynamic values.
- Timestamps or continuous numeric values as attributes.
- Generating new attribute values for every request.

Resource describes the service/process such as `service.name`, `service.version`, and `deployment.environment.name`. Instrument attributes describe classification dimensions of the metric such as region or queue. Do not repeat service identity in each measurement when Resource already carries it.

## 9. Metric Name, Description, and Unit

Metric names should be stable, describe the quantity, and avoid embedding per-request varying information. Description explains the meaning, while unit describes the unit of measure.

| Metric | Suggested Unit | Meaning |
|---|---|---|
| `app.jobs.completed` | `{job}` | Total number of completed jobs. |
| `app.requests.active` | `{request}` | Number of currently active requests. |
| `app.cache.entries` | `{entry}` | Number of cache entries at collection time. |
| `process.runtime.jvm.memory.used` | `By` | Amount of memory currently in use. |
| `app.queue.depth` | `{item}` | Number of items currently sitting in the queue. |

Names and units should be consistent across services. Do not switch the same metric from Counter to Gauge simply by changing code in one service while other services still emit the same name with the old semantics.

## 10. Integrating into Spring Boot

In Spring Boot, observable instruments can be registered inside a metrics-management bean. The bean retains a reference to the instrument to manage its lifecycle; the callback reads from a business component or thread-safe snapshot.

```java
@Component
public final class QueueMetrics {
    private final ObservableLongGauge queueDepth;

    public QueueMetrics(OpenTelemetry openTelemetry, QueueState queueState) {
        Meter meter = openTelemetry.getMeter("com.example.orders");

        this.queueDepth = meter.gaugeBuilder("app.queue.depth")
            .ofLongs()
            .setDescription("Current number of items waiting in the order queue")
            .setUnit("{item}")
            .buildWithCallback(measurement ->
                measurement.record(queueState.depthSnapshot()));
    }
}
```

The example assumes `OpenTelemetry` is configured by the Java agent, Spring Boot starter, or an SDK bean; `QueueState.depthSnapshot()` returns a fast, thread-safe snapshot. Do not create a new `OpenTelemetrySdk` inside each bean when the application already has a shared provider.

### 10.1. Managing Instrument Lifecycle

An observable instrument binds a callback to the Meter/SDK. Keep a reference to the instrument in the owning bean and manage its lifecycle alongside the application. When the owning bean or component is destroyed, close the observable instrument if the API/version in use provides a `close()` operation to unregister the callback.

Do not re-register the same callback every time a request arrives. Instrument creation should happen once during component initialization, not inside controllers or business methods.

### 10.2. Combining with Java Agent and Micrometer

The Java agent may automatically collect supported runtime or framework metrics. Spring Boot Actuator/Micrometer may also provide its own meters. Before adding a manual observable instrument, check whether the metric is already exported by the agent or registry to avoid duplicate names or duplicate meanings.

If the application uses Micrometer as its primary metrics API, clearly identify which registry/bridge exports the data. OpenTelemetry Observable instruments belong to the OpenTelemetry Metrics API; do not assume every Micrometer registry automatically invokes OTel SDK callbacks or vice versa.

## 11. Collection Interval and Metric Reader

Callbacks are invoked when the reader collects metrics. With `PeriodicMetricReader`, the interval controls collection and export frequency. Short intervals observe changes faster but increase callback invocations, data point volume, and exporter/backend load.

When choosing an interval:

- Consider how fast the quantity changes.
- Ensure callbacks complete significantly faster than the collection interval.
- Avoid overly short intervals for expensive data sources.
- Align the interval with dashboard and alerting requirements.
- Monitor collection duration and export failures.

Do not use observable instruments as millisecond-accurate event counters. If an event can occur and vanish between two collections, the callback only sees the snapshot at collection time. Use synchronous Counter/UpDownCounter if every event must be recorded.

## 12. Testing Observable Instruments

Tests must actively trigger collection and inspect the `MetricData` produced by the callback.

### 12.1. In-Memory Metric Reader

You can use `InMemoryMetricReader` from the `opentelemetry-sdk-testing` artifact to verify data without needing a Collector/backend.

Workflow:

1. Create an `InMemoryMetricReader` and register it with `SdkMeterProvider`.
2. Create a Meter and observable instrument with a callback reading a test source.
3. Update the data source before collection.
4. Trigger the reader's collect operation.
5. Assert metric name, type, unit, attributes, and value.
6. Update the data source and collect again to verify increasing/decreasing/last-value semantics.

Specific `MetricData` reading APIs and method names must match the SDK testing version in use. Do not rely on a real OTLP exporter for callback unit tests.

### 12.2. Testing ObservableCounter

- The first collection reports the initial cumulative total.
- After incrementing the source total, the next collection reports a non-decreasing value.
- The callback does not reset or consume deltas from the source.
- For the same attribute set, values never decrease over the stream's lifetime.

### 12.3. Testing ObservableUpDownCounter

- The value can increase after more requests/sessions open.
- The value can decrease after requests/sessions finish.
- The source does not go negative if the business quantity cannot be negative.
- Aggregation is handled by the backend as a non-monotonic Sum.

### 12.4. Testing ObservableGauge

- Collection reflects the latest snapshot.
- Value changes are not misinterpreted as deltas or cumulative sums.
- Multiple attribute sets are recorded with the right keys/values.
- The callback performs no I/O or long lock holds.

### 12.5. Testing Concurrency and Lifecycle

Run source updates concurrently with collection to test thread safety. Initialize and destroy the bean in tests to verify callbacks are not registered repeatedly or continuing to access closed components. If the instrument supports `close()`, verify the callback is no longer invoked after unregistration.

## 13. Common Mistakes and How to Fix Them

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| ObservableCounter drops to 0 after each collection | Callback reports a delta or resets the source. | Maintain and read the monotonically increasing cumulative total. |
| Active request count is summed incorrectly | Wrong Gauge/UpDownCounter choice or source misses increment/decrement pairs. | Determine desired aggregation and update source in `finally`. |
| Gauge shows illogical totals | Using last-value Gauge for data that should be summed across sources. | Choose ObservableUpDownCounter if non-monotonic Sum is meaningful. |
| Slow collection | Callback performs I/O, holds long locks, or scans large data. | Read a thread-safe snapshot and optimize the callback. |
| Metric has too many time series | Attributes contain IDs or dynamic values. | Restrict attribute values and cardinality. |
| Metric appears twice | Agent, Micrometer, and OTel SDK instrument the same quantity. | Identify the instrumentation owner and remove duplicate registrations. |
| No measurements visible | Reader has not collected, callback threw, or instrument was not properly registered. | Inspect reader, callback lifecycle, and SDK logs. |
| Wrong values under multi-threading | Non-thread-safe source or inconsistent snapshot. | Use AtomicLong/LongAdder or synchronized snapshots. |
| Callback keeps running after component stops | Callback was not deregistered or lifecycle is unmanaged. | Retain the instrument handle and close it when the owner stops if the API supports it. |

## 14. Observable Metric Design Workflow

1. **Identify the quantity.** Is it a cumulative total, a rising/falling total, or a current value?
2. **Choose the instrument.** `ObservableCounter` for monotonic sum; `ObservableUpDownCounter` for non-monotonic sum; `ObservableGauge` for last value.
3. **Identify the data source.** Find a cheap variable, snapshot, or API to read the value.
4. **Define name, unit, and description.** Keep the schema stable across services.
5. **Select low-cardinality attributes.** Do not use unique IDs or sensitive data.
6. **Register the callback once.** Keep the handle and manage the instrument lifecycle.
7. **Keep the callback fast and thread-safe.** No I/O, no blocking, and no business state mutations.
8. **Choose the collection interval.** Balance data freshness against load.
9. **Test collection.** Verify semantics across multiple collections and under concurrency.
10. **Monitor operations.** Watch collection duration, callback failures, cardinality, and the export pipeline.

## 15. Common Misconceptions

- **Observable callbacks run when business events happen.** Callbacks run during SDK collection; they read a snapshot at that time.
- **ObservableCounter callbacks report deltas.** ObservableCounter requires the monotonically increasing cumulative total.
- **ObservableUpDownCounter and ObservableGauge are identical because both can decrease.** UpDownCounter is a non-monotonic Sum; Gauge is last value.
- **You can use Gauge for every current value.** Use Gauge only when last-value semantics fit; if summing values across multiple sources is needed, consider UpDownCounter.
- **Callbacks can query a database to fetch metrics.** Callbacks should read fast snapshots without blocking collection.
- **Callbacks are invoked on the request thread.** There is no such guarantee; do not rely on request context or current span.
- **Instruments must be recreated on every collection.** Instruments and callbacks are registered for the component's lifecycle.
- **Observable instruments record every event between two collections.** They only observe snapshots; use synchronous instruments if every event must be recorded.
- **Reducing trace sampling also reduces observable metrics.** Trace samplers do not control the metrics pipeline.

## 16. Self-Assessment Checklist

- [ ] I can explain asynchronous measurement and when callbacks execute.
- [ ] I can distinguish `ObservableCounter`, `ObservableUpDownCounter`, and `ObservableGauge`.
- [ ] I understand monotonic Sum, non-monotonic Sum, and last-value aggregation.
- [ ] I know `ObservableCounter` callbacks must report the cumulative total.
- [ ] I choose `ObservableUpDownCounter` when a non-monotonic Sum is needed.
- [ ] I choose `ObservableGauge` when last value is needed.
- [ ] Callbacks are fast, non-blocking, perform no I/O, and do not mutate business state.
- [ ] Data sources are thread-safe and snapshots are consistent.
- [ ] Attributes have low cardinality and contain no sensitive data.
- [ ] Instruments are registered once and have a clear lifecycle.
- [ ] I test with a metric reader and across multiple collections.

## Conclusion

Observable instruments allow the OpenTelemetry SDK to read metrics from callbacks when the metric reader performs collection. `ObservableCounter` reports a monotonic cumulative sum; `ObservableUpDownCounter` reports a sum that can rise or fall; `ObservableGauge` reports the latest value at collection time. Choose the instrument based on the semantics and aggregation the backend requires, not merely whether the measurement can change. Callbacks must be fast, thread-safe, I/O-free, and read-only snapshots; updating state remains the responsibility of the business flow. When instruments are properly named, attributed, lifecycle-managed, and tested, metrics can reflect the state of Java/Spring Boot applications without slowing down request processing.
