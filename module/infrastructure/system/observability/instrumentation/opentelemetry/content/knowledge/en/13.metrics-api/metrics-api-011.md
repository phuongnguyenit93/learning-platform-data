# Callback Lifecycle and Releasing Observation Instruments

The OpenTelemetry Metrics API offers two ways to record measurements. With synchronous instruments, application code proactively calls `add()` or `record()` at the moment an event occurs. With asynchronous instruments (observable instruments), the application registers a callback for the SDK to read values when performing metrics collection. A callback remains active for a period of time and must be released properly so it does not continue holding references to stopped services, caches, or resources.

In Java/Spring Boot, three separate lifecycles must be managed: the lifecycle of the **callback registration**, the lifecycle of the **data source the callback reads**, and the lifecycle of the **MeterProvider/SDK together with the reader-exporter**. Closing the wrong object or closing in the wrong order can cause callbacks to run after dependencies have stopped, create duplicate registrations after restarts, or drop final metrics during shutdown.

## Synchronous Instruments vs. Asynchronous Callbacks

Synchronous instruments are updated directly in the business flow:

```java
LongCounter ordersCreated = meter.counterBuilder("orders.created")
        .setDescription("Number of created orders")
        .setUnit("{order}")
        .build();

ordersCreated.add(1, Attributes.of(
        AttributeKey.stringKey("order.channel"), "web"));
```

Every time an order is created successfully, the application calls `add(1)`. Histograms are also updated directly via `record(duration)`. These instruments require no collection callback.

With observable instruments, the application registers a callback:

```java
ObservableLongGauge queueDepth = meter.gaugeBuilder("queue.depth")
        .ofLongs()
        .setDescription("Current number of queued messages")
        .setUnit("{message}")
        .buildWithCallback(measurement -> {
            measurement.record(queueService.currentDepth());
        });
```

The callback supplies the current value when the SDK collects metrics. This is the meaning of "asynchronous" in the Metrics API: values are observed via callback at collection time rather than recorded synchronously at each business event. It does not mean the callback necessarily runs on an application-managed background thread, nor that the callback runs on a schedule independent of the `MetricReader`.

## When Are Callbacks Invoked?

The SDK invokes callbacks when a reader collects metrics. With `PeriodicMetricReader`, collection and export generally run on a configured interval. With pull-based readers or test readers, callbacks run when the reader requests data collection.

Therefore:

- Callbacks do not necessarily run every time an HTTP request arrives at the application.
- A single callback can be invoked many times over the lifetime of its registration.
- When a callback runs depends on the reader and the collection process.
- Callbacks should read current state rather than assuming the previous call occurred exactly one interval ago.
- Do not use callbacks to execute business actions or mutate application state.

For example, `queue.depth` fits an observable gauge because it describes the number of waiting messages at collection time. If you need to count total processed messages, a synchronous counter incremented on each processing step is usually better. If you need to record the distribution of processing times, use a histogram and call `record()` right when an execution finishes.

## Choosing the Right Observable Instrument

Common observable instruments have distinct semantics:

| Instrument | Use When | Examples |
| --- | --- | --- |
| `ObservableGauge` | Reading a current value that can rise or fall. | Queue depth, open connections, memory usage. |
| `ObservableCounter` | Reading a strictly increasing cumulative total from an external source or aggregated state. | Total retry count maintained by another library. |
| `ObservableUpDownCounter` | Reading a total that can increase or decrease. | Active tasks managed by another component. |

Do not use an observable gauge to represent a monotonically increasing cumulative total when a counter expresses the semantics more clearly. Do not use an observable counter for a current value that can decrease, such as queue depth. Choosing the right instrument helps the backend understand how to aggregate and display measurements.

## Callbacks Must Be Short, Safe, and Side-Effect-Free

Callbacks run while the SDK collects metrics. Hence, a callback should perform a fast read and record one or a few measurements. Do not turn a callback into a general-purpose background job.

Key principles:

- **Do not block for long:** avoid HTTP calls, slow database queries, waiting on long locks, or awaiting futures inside callbacks.
- **Do not alter business state:** callbacks only read measurements; they do not send messages, update databases, or increment business counters.
- **Do not create new instruments:** register instruments once during bean initialization, not inside every callback execution.
- **Do not create unbounded cardinality:** use a stable attribute set; avoid user ID, request ID, or message ID as metric attributes.
- **Be safe under concurrent access:** read snapshots or thread-safe data structures; do not assume the callback runs on a single thread.
- **Handle short-lived dependencies:** callbacks must not keep accessing services or clients that have already closed.

If an external system must be called to obtain a measurement, update a snapshot via a separate mechanism with controlled timeouts and scheduling. Have the callback read only the latest snapshot. This separates potentially slow data fetching from the SDK's collection path.

## Callback Registration Has Its Own Lifecycle

Calling `buildWithCallback()` both creates the observable instrument and registers the callback with the meter. The registration persists until the instrument is closed or the MeterProvider shuts down. In the OpenTelemetry Java API, observable instruments provide `close()` to unregister the callback.

Example of a bean managing a queue gauge:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.metrics.ObservableLongGauge;

public final class QueueMetrics implements AutoCloseable {
    private final ObservableLongGauge queueDepth;

    public QueueMetrics(Meter meter, QueueService queueService) {
        this.queueDepth = meter.gaugeBuilder("queue.depth")
                .ofLongs()
                .setDescription("Current number of queued messages")
                .setUnit("{message}")
                .buildWithCallback(measurement -> measurement.record(
                        queueService.currentDepth(),
                        Attributes.of(AttributeKey.stringKey("queue.name"),
                                "notifications")));
    }

    @Override
    public void close() {
        queueDepth.close();
    }
}
```

`QueueMetrics` owns the observable instrument and closes it in `close()`. Once the registration is closed, the callback is no longer registered for subsequent collections. Closing the instrument does not close the `Meter` or `MeterProvider`; each object has its own responsibility and lifecycle.

In Spring, you can declare the bean with an explicit destroy method:

```java
@Bean(destroyMethod = "close")
QueueMetrics queueMetrics(Meter meter, QueueService queueService) {
    return new QueueMetrics(meter, queueService);
}
```

Spring invokes `close()` when the bean is destroyed during application context shutdown. If using `@PreDestroy` instead of `AutoCloseable`, choose the package matching your Spring Boot version (`jakarta.annotation` in newer versions or `javax.annotation` in older applications).

## Ensure Callbacks Do Not Outlive Their Data Sources

Callbacks often retain references to the service or object they read. If that service has already closed its connection pool, cache, or client while the callback remains registered, the next collection may throw exceptions or access invalid resources.

Shutdown order should reflect dependency relationships:

1. Stop accepting new work and stop tasks that can mutate the metric source.
2. Close observable instrument registrations to unregister callbacks.
3. Release data sources used by callbacks, such as clients or dedicated caches.
4. Flush and shut down MeterProvider/SDK and reader-exporter per the application lifecycle.

Exact ordering depends on bean dependencies and application architecture. What matters is preventing the reader from continuing to invoke callbacks after data sources have closed. With Spring, declare bean dependencies clearly and configure destroy methods so the framework manages destruction order properly.

If a callback only reads an `AtomicLong` or an in-memory snapshot, the lifecycle can be simpler. If a callback invokes a closeable client or a service with background workers, explicitly define when the registration closes relative to those dependencies.

## Meter, MeterProvider, and SDK Are Not the Same Object

Objects in the Metrics API have distinct responsibilities:

| Object | Responsibility | Should It Be Closed Directly? |
| --- | --- | --- |
| `ObservableLongGauge` or other observable instrument | Represents the instrument's registration and callback. | Yes, call `close()` when the callback is no longer needed. |
| `Meter` | Creates instruments within an instrumentation scope. | Usually no; lifecycle is managed by the provider. |
| `SdkMeterProvider` | Manages meters, metric readers, views, and metrics SDK aggregation configs. | Yes, shut down/close when the application terminates. |
| `MetricReader` and exporter | Collects and exports metrics to a destination. | Managed via provider/reader lifecycle per SDK configuration. |

Do not create a new `MeterProvider` per request or per callback. Within an application, the provider is typically initialized once and used across the process lifetime. Business beans receive the `Meter` or required instruments via dependency injection.

## Flushing and Shutting Down MeterProvider

When the application stops, the SDK needs an opportunity to finish pending exports. `SdkMeterProvider` provides `forceFlush()` to ask readers to flush data and `shutdown()` to terminate the provider lifecycle. These operations return asynchronous SDK results; the application should wait within an appropriate timeout before the process exits.

Example configuring the provider as a Spring bean:

```java
@Bean(destroyMethod = "close")
SdkMeterProvider sdkMeterProvider(MetricReader metricReader) {
    return SdkMeterProvider.builder()
            .registerMetricReader(metricReader)
            .build();
}
```

`close()` is the release point for the provider when the Spring context closes. If you need to proactively flush before a specific shutdown point, call `forceFlush()` and wait within a bounded timeout, then shut down the provider. Do not call `forceFlush()` inside callbacks or after every request because that negates batching benefits and can increase latency.

Closing `SdkMeterProvider` does not replace managing registrations on business beans whose lifecycle is shorter than the provider's. If a module can be created/destroyed while the application keeps running, that module must close its own observable instruments.

## Avoiding Duplicate Callback Registrations

A common mistake is creating an observable instrument inside a request handler or inside a method invoked on every configuration refresh. Each call can register an additional callback, causing the same value to be recorded multiple times or old callbacks to keep holding references.

Create the instrument once in a constructor or bean initialization step. If configuration must change, close the old registration before creating a new one. Do not create new callbacks on every collection.

Example of what not to do:

```java
public void handleRequest() {
    meter.gaugeBuilder("queue.depth")
            .ofLongs()
            .buildWithCallback(measurement ->
                    measurement.record(queueService.currentDepth()));
}
```

The right approach is holding the `ObservableLongGauge` in a bean field like `QueueMetrics` above and closing that field in the bean's lifecycle callback.

## Testing Callback Lifecycles

Tests should verify both measured values and when callbacks remain registered:

1. Create a MeterProvider and a test reader capable of collecting metrics.
2. Register the observable instrument and supply a data source with deterministic values.
3. Trigger the reader to collect; verify the callback runs and the metric has the expected value.
4. Change the source snapshot and collect again; verify the callback returns the new value.
5. Call `close()` on the observable instrument.
6. Collect again; verify the callback is unregistered and the instrument stops reporting values.
7. Shut down MeterProvider; verify reader/exporter resources are released and no further collections occur.

With Spring integration tests, you can close the application context and verify bean registrations have been released. Avoid relying on long `Thread.sleep()` calls to guess callback timing; use a test reader or explicit synchronization to trigger collection.

## Common Mistakes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Callback keeps running after service stops | Observable instrument was not closed. | Keep the handle and call `close()` before closing dependencies. |
| Metric appears multiple times | Callback registered repeatedly per request or refresh. | Register once in bean lifecycle; close old registration when replacing. |
| Slow collection | Callback performs I/O or waits on long locks. | Move data fetching to a timeout-bounded snapshot; keep callback read-only and fast. |
| Callback throws exception during shutdown | Data source closed before registration. | Adjust destroy order and close callback earlier. |
| Metric stops updating | Registration closed too early or provider already shut down. | Inspect bean lifecycle and provider shutdown timing. |
| Final data not exported | Application exits before reader/provider finishes flushing. | Use graceful shutdown, bounded force flush, and provider shutdown. |

## Design Principles for Java/Spring Boot

- Use synchronous counters/histograms for events happening directly in the business flow.
- Use observable instruments for state that should be read at collection time.
- Register callbacks once in the bean lifecycle; do not create registrations per request.
- Keep callbacks short, thread-safe, side-effect-free, and free of slow I/O.
- Retain the observable instrument handle and call `close()` when the bean or module ends.
- Close callbacks before releasing data sources accessed by those callbacks.
- Manage `SdkMeterProvider`, readers, and exporters at the application level; flush/shut down when the application context stops.
- Test collection before and after `close()` to catch leaked callbacks or duplicate registrations.

A Metrics API callback should exist only while the data source it observes remains valid. Separating registration, dependency, and MeterProvider lifecycles allows Java/Spring Boot applications to collect current state without retaining orphaned callbacks, accessing closed resources, or losing metrics during shutdown.
