# Gauge: Recording Instantaneous Values When Aggregation Is Inappropriate

In Java/Spring Boot applications, many operational quantities represent state at a point in time: tasks currently sitting in a queue, open database connections, memory currently in use, or active workers. These values can rise or fall. Summing all observations over time would not produce a meaningful total.

OpenTelemetry uses **Gauge** for non-additive measurements representing a value observed at a point in time. In OpenTelemetry Java, the common usage is `ObservableGauge`: the application registers a callback, the SDK invokes the callback when collecting metrics, and the callback records the current snapshot. This differs from Counter, where application code calls `add` when an event occurs, and from UpDownCounter, where application code records increasing or decreasing changes.

## 1. Gauge Represents Instantaneous State

Gauge answers the question "what is the current observed value?" Examples:

- The email queue currently has 42 waiting tasks.
- The connection pool currently has 8 active connections.
- The JVM is currently using roughly 640 MiB of heap.
- 12 workers are currently busy processing.

If the queue rises from 20 to 42 and then drops to 11, the measurement points are 20, 42, and 11 respectively. You do not sum them into 73; that sum does not describe the queue's state at any moment.

```mermaid
flowchart LR
    A[State at t1: 20] --> G[ObservableGauge]
    B[State at t2: 42] --> G
    C[State at t3: 11] --> G
    G --> D[Snapshots over time]
```

A Gauge can rise, fall, or stay the same. What matters is that each recording is an observation of a value, not an amount to be accumulated onto previous recordings.

## 2. When to Choose Gauge?

Choose an instrument based on the quantity's meaning and how the application can observe it.

| Instrument | How It Records | Use When | Examples |
|---|---|---|---|
| Counter | Adds non-negative amounts via `add` | Counting total events or incurred volume | Completed requests, newly created orders |
| UpDownCounter | Records increases/decreases via `add` | Tracking an additive quantity that can rise and fall | Active requests incremented on start and decremented on finish |
| Gauge | Records non-additive snapshots at collection | Reading state values at collection time | Queue depth, heap in use, current connections |
| Histogram | Records individual samples to aggregate a distribution | Measuring a quantity's distribution across executions | Request duration, payload size |

### Gauge vs. UpDownCounter?

Both instruments can represent values that go up and down, but the way they produce data differs:

- Use **UpDownCounter** when the application knows every change: request starts -> `add(1)`, request ends -> `add(-1)`. The SDK aggregates changes to yield the active count.
- Use **Gauge** when the application reads current state from an existing source: a connection pool reports current connections, a queue reports current items, or the runtime exposes a memory snapshot.

For example, active requests can be measured with UpDownCounter if every start/end path is accurately instrumented. If reading the current count directly from an executor or server runtime at each collection, ObservableGauge is typically a better fit.

Do not pick Gauge merely because a quantity can decrease. Ask whether the application is recording changes or reading a snapshot. That is the most important distinction.

## 3. ObservableGauge in OpenTelemetry Java

OpenTelemetry Java exposes Gauge through the asynchronous/observable observation API. Instead of calling `record` everywhere in business code, the application registers a callback via `buildWithCallback`. The SDK's metric reader invokes the callback when it is time to collect data.

Example of a queue with a `size()` method:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Meter;

public final class QueueMetrics {
    public QueueMetrics(Meter meter, TaskQueue queue) {
        meter.gaugeBuilder("worker.queue.depth")
                .ofLongs()
                .setDescription("Number of tasks currently waiting in the queue")
                .setUnit("{task}")
                .buildWithCallback(measurement ->
                        measurement.record(
                                queue.size(),
                                Attributes.of(
                                        AttributeKey.stringKey("queue.name"),
                                        "email")));
    }
}
```

The callback reads `queue.size()` when the SDK collects and records a data point. Business code does not need to call `record` every time the queue changes. The SDK observes snapshots on the collection interval configured by the metric reader.

### Floating-Point Gauge

When the value has fractional parts, use the double form:

```java
meter.gaugeBuilder("jvm.memory.utilization")
        .setDescription("Ratio of heap memory currently in use")
        .setUnit("1")
        .buildWithCallback(measurement -> {
            double used = runtime.totalMemory() - runtime.freeMemory();
            double max = runtime.maxMemory();
            double ratio = max > 0 ? (double) used / max : 0.0;
            measurement.record(ratio);
        });
```

The unit `1` denotes a dimensionless ratio; a value of `0.75` corresponds to 75%. Do not record `75` if the metric name and convention specify a ratio between 0 and 1. For standard runtime metrics, prefer names and meanings from OpenTelemetry Semantic Conventions when suitable definitions exist.

## 4. Callbacks Are Invoked at Collection Time, Not When State Changes

`buildWithCallback` registers a callback with the instrument. The callback is invoked by the SDK when the reader collects metrics, such as on the schedule of `PeriodicMetricReader` or when a reader triggers collection. Consequently:

- The callback does not run immediately when the constructor creates the Gauge.
- When the callback runs is managed by the SDK/reader, not by each queue change.
- Gauge reflects a snapshot at the moment the callback reads the data source.
- If the source changes between two collections, dashboards only see the collected points; intermediate states may not appear.
- If the callback records no observation for a collection, the backend may receive no new point for that series in that cycle.

The collection interval should match the rate of change and alerting requirements. Collecting too infrequently can miss brief spikes; collecting too frequently increases overhead and data volume. Gauge cannot be treated as a complete event stream of every state transition.

## 5. One Callback Can Record Multiple Data Series

A callback can record multiple observations with different attributes, such as connection counts by state or depths across multiple queues:

```java
meter.gaugeBuilder("db.pool.connections")
        .ofLongs()
        .setDescription("Database connection count by state")
        .setUnit("{connection}")
        .buildWithCallback(measurement -> {
            measurement.record(pool.activeConnections(),
                    Attributes.of(
                            AttributeKey.stringKey("pool.state"), "active"));
            measurement.record(pool.idleConnections(),
                    Attributes.of(
                            AttributeKey.stringKey("pool.state"), "idle"));
        });
```

Each observation carries an attribute set to distinguish the data series. Values like `active` and `idle` have a small value domain, suitable for grouping. Do not place connection ID, request ID, or username into Gauge attributes if they create high cardinality.

When running multiple application instances, each instance emits snapshots for itself. Dashboards can display per-instance values, compute max/avg, or aggregate according to business meaning. Do not sum Gauges across multiple instances by default: summing queue depths makes sense only if the queues are independent partitions of a single quantity; ratio metrics like heap utilization usually need to be viewed per instance or aggregated using a deliberately designed formula.

## 6. Callbacks Must Be Fast, Safe, and Side-Effect-Free

Callbacks run during collection. If a callback is slow or blocks, metrics collection can be delayed and affect other instruments. Therefore:

- Read from local data sources, caches, or thread-safe snapshots whenever possible.
- Avoid making HTTP, database, or message broker calls solely to fetch a Gauge value.
- Do not perform heavy work, wait on long locks, or block on futures inside a callback.
- Do not mutate business state or increment/decrement counters simply because the callback ran.
- Handle source-read errors in a controlled manner; do not let an arbitrary error break the entire collection.
- Keep callbacks short with predictable execution times.

Example of what to avoid:

```java
meter.gaugeBuilder("remote.inventory.available")
        .buildWithCallback(measurement -> {
            // Bad: collection callback depends on the network.
            long available = inventoryClient.fetchAvailableStock();
            measurement.record(available);
        });
```

Instead, update a snapshot on a separate data-synchronization thread and let the callback read the existing value:

```java
AtomicLong availableStock = new AtomicLong();

// Sync thread updates the snapshot when new data arrives.
// Metrics callback only reads the current value.
meter.gaugeBuilder("inventory.available")
        .ofLongs()
        .buildWithCallback(measurement ->
                measurement.record(availableStock.get()));
```

`AtomicLong` keeps reads and writes thread-safe. If a snapshot consists of multiple fields that must remain mutually consistent, use an immutable snapshot swapped atomically instead of reading separate mutable fields individually.

## 7. Choosing Numeric Type, Unit, and Gauge Name

Gauges typically use `Long` for integer counts like queue depth, connection count, or worker count; use `Double` for ratios, percentages, temperatures, or quantities with fractional parts.

| Metric | Type | Suggested Unit | Meaning |
|---|---|---|---|
| `worker.queue.depth` | Long | `{task}` | Tasks currently in the queue |
| `db.pool.connections` | Long | `{connection}` | Connections by state |
| `jvm.memory.used` | Long | `By` | Memory currently in use |
| `jvm.memory.utilization` | Double | `1` | Memory utilization ratio from 0 to 1 |
| `worker.threads.active` | Long | `{thread}` | Active worker threads |

Metric names should describe the quantity, using lowercase and stable namespaces. Use Resource attributes such as `service.name`, `service.version`, and `deployment.environment.name` to identify services and environments rather than embedding them in the metric name.

The unit must match the value recorded by the callback. For memory, use bytes (`By`); for counts, use units like `{task}` or `{connection}`; for ratios, use `1`. Names, descriptions, and units should remain stable so dashboards and alerts do not change meaning across versions.

## 8. Gauge Is Not a Counter and Has No Additive Semantics

Counter and UpDownCounter are additive measurements. Gauge is a non-additive measurement. This affects how backends process multiple points and multiple instances:

- Do not sum Gauge snapshots over time to derive total events.
- Do not take differences between Gauge values as if they were generated event counts, unless the domain explicitly defines that calculation.
- Do not expect Gauge to carry delta/cumulative temporality like Counter's Sum aggregation.
- With multiple instances, choose an aggregation matching the meaning: max queue depth, average utilization, or per-instance display.

For example, heap used at 10:00 is 600 MiB and at 10:01 is 650 MiB. Do not sum them to 1,250 MiB; 650 MiB is the newer snapshot. If you need total allocated bytes or total bytes processed, you need a different cumulative measurement with appropriate semantics.

## 9. Instrument Lifecycle and Spring Boot Applications

A Gauge instrument should be registered once when initializing the metrics component and live for the application's lifecycle. Do not create a new Gauge on every request or every callback invocation. In Spring Boot, you can register it inside a metrics-management bean:

```java
@Component
public final class WorkerQueueMetrics {
    public WorkerQueueMetrics(OpenTelemetry openTelemetry, TaskQueue queue) {
        Meter meter = openTelemetry.getMeter("com.acme.worker", "1.0.0");

        meter.gaugeBuilder("worker.queue.depth")
                .ofLongs()
                .setDescription("Number of waiting tasks")
                .setUnit("{task}")
                .buildWithCallback(measurement ->
                        measurement.record(queue.size(),
                                Attributes.of(
                                        AttributeKey.stringKey("queue.name"),
                                        "default")));
    }
}
```

The example assumes the application provides a configured `OpenTelemetry` bean and `TaskQueue` has a thread-safe size-reading method. The SDK and metric reader are owned by the application or Spring Boot integration. When the application shuts down, close the SDK/provider per the integration's lifecycle so the reader stops collecting and the exporter flushes pending data.

If the data source ceases to exist, the callback should be unregistered or return an appropriate state according to lifecycle design. Avoid letting callbacks retain references to closed objects or freed resources.

## 10. Common Mistakes When Using Gauge

| Mistake | Consequence | Fix |
|---|---|---|
| Using Gauge to count total requests | Snapshot does not represent cumulative event count | Use Counter |
| Using Gauge for counts that can be added/subtracted per event | Loses additive semantics and complicates cross-instance aggregation | Use UpDownCounter when recording changes |
| Summing Gauge values across collections | Produces a meaningless total | Use latest point or domain-appropriate aggregation |
| Callback calls network APIs or databases | Slow collection, prone to timeouts and external dependencies | Read a locally maintained snapshot |
| Callback creates a new instrument every run | Duplicate registration and extra overhead | Create instrument once at bootstrap |
| Attributes contain dynamic IDs | High cardinality | Use labels with small value sets |
| Callback reads multiple mutable fields inconsistently | Snapshot may reflect out-of-sync state | Use an immutable snapshot or thread-safe read mechanism |
| Assuming every change is observed | Fluctuations between collections can be missed | Adjust interval or use events/logs if full history is required |
| Mechanically summing Gauges across instances | Aggregated result is semantically wrong | Choose max/avg/sum based on the data model |

## 11. Testing Gauge

You can test `ObservableGauge` with a test SDK and metric reader:

1. Create an `SdkMeterProvider` with a suitable reader.
2. Register the Gauge callback reading a controllable test value.
3. Trigger collection/force flush via the reader's API.
4. Assert metric name, numeric type, unit, attributes, and snapshot value.
5. Change the source value and collect again; confirm Gauge reflects the new snapshot rather than summing onto the old value.
6. Verify the callback is not assumed to run immediately upon instrument creation.
7. Test lifecycle behavior when SDK/provider closes so the callback does not continue accessing freed resources.

At the integration layer, verify the metric reader, OTLP exporter, Collector, and backend receive Gauge points at the expected cadence. If dashboards show wrong values, also check per-instance aggregation in the backend; Gauge data should not be summed like a Counter.

## Gauge Usage Checklist

- [ ] The quantity is a state snapshot, not an event total.
- [ ] Considered UpDownCounter if the application can record individual increments/decrements.
- [ ] In Java, use `ObservableGauge` callbacks to record snapshots at collection time.
- [ ] Callback is short, non-blocking, makes no network calls, and has no business side effects.
- [ ] Data source read by the callback is thread-safe.
- [ ] Name, numeric type, unit, and attributes have stable meaning.
- [ ] Attributes have low cardinality and contain no sensitive data.
- [ ] Do not sum snapshots across time or instances without a clear business reason.
- [ ] Collection interval fits volatility and alerting needs.
- [ ] Callbacks and instruments are managed alongside the SDK/application lifecycle.
- [ ] Tested snapshot values across multiple collections and verified the export path.

Gauge fits when you need to know the current level of a quantity at collection time, such as queue depth, open connections, or memory in use. In OpenTelemetry Java, `ObservableGauge` reads snapshots via a callback invoked by the SDK during collection. Using Gauge for state, UpDownCounter for additive changes, and Counter for event totals ensures metrics reflect the true nature of the data and support more reliable dashboards and alerts.
