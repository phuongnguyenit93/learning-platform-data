# MetricReader, PeriodicMetricReader, and Collection Interval

In a Java/Spring Boot application, business code records measurements into Counter, Histogram, UpDownCounter, or observable instruments. Those recording calls do not mean the data has already been sent to the Collector. The OpenTelemetry SDK needs a mechanism to read and collect measurements, aggregate them into metric data, and pass them to an exporter. That mechanism is **MetricReader**.

`PeriodicMetricReader` is a common implementation: it periodically asks the SDK to collect metrics and then invokes `MetricExporter` to export the data. The collection interval determines the delay before the backend sees new data points, the data volume per export, and pipeline overhead. Configuring the reader appropriately balances dashboard freshness against collection, serialization, and transport costs.

## 1. Metrics Data Flow in the SDK

Each layer participating in the pipeline has its own responsibility:

| Component | Responsibility |
|---|---|
| Metric API instruments | Receive measurements from application code or observable callbacks |
| SDK aggregation | Combine measurements by instrument, attributes, and matching aggregation |
| `MetricReader` | Request SDK collection, define how data is read, and coordinate delivering metric data to the exporter |
| `PeriodicMetricReader` | Trigger periodic collection and call the exporter on each export cycle |
| `MetricExporter` | Convert metric data into the target protocol/format, such as OTLP |
| OpenTelemetry Collector | Receive telemetry, process through pipelines, and route to backends |
| Backend | Storage, querying, dashboards, and alerting |

```mermaid
flowchart LR
    A[Counter / Histogram / Observable instruments] --> B[SDK aggregation]
    B --> C[PeriodicMetricReader: MetricReader]
    C --> D[MetricExporter: OTLP]
    D --> E[OpenTelemetry Collector]
    E --> F[Metrics backend]
```

`MetricReader` belongs to the pipeline inside the application process. It is not the Collector and does not provide metric storage itself. `MetricExporter` is responsible for transmitting data outward; the Collector is a separate service that can receive, filter, batch, and forward metrics.

## 2. What Does MetricReader Do?

MetricReader is the boundary between recording measurements and reading SDK-aggregated metric data. When collection occurs, the SDK pulls data from instruments and observable callbacks, applies aggregations and related configuration, and the reader supplies the result to the exporter or corresponding read mechanism.

With synchronous instruments such as Counter and Histogram, application code records measurements when events occur. The SDK accumulates them in aggregation structures until the reader collects. With asynchronous instruments such as ObservableGauge, callbacks are invoked during collection to read a snapshot at that moment.

This means:

- Calling `counter.add(1)` does not immediately send a request to the Collector.
- Calling `histogram.record(duration)` records a measurement for the SDK to aggregate.
- An ObservableGauge callback is typically invoked when the reader collects, not every time the underlying state changes.
- The reader determines when data is read and handed to the exporter.
- The exporter may succeed or fail to send; successful collection does not guarantee the backend stored the data.

## 3. PeriodicMetricReader: Periodic Collection and Export

`PeriodicMetricReader` pairs a `MetricExporter` with a periodic collection schedule. On each interval, the reader asks the SDK to collect metric data and then calls the exporter. The interval is configured via `Duration`.

Example creating a reader that exports OTLP/gRPC to the Collector:

```java
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.export.MetricExporter;
import io.opentelemetry.sdk.metrics.export.MetricReader;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

import java.time.Duration;

MetricExporter exporter = OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

MetricReader reader = PeriodicMetricReader.builder(exporter)
        .setInterval(Duration.ofSeconds(30))
        .setTimeout(Duration.ofSeconds(10))
        .build();
```

In this example, the reader triggers collection every 30 seconds and sets a 10-second timeout for export operations as configured on `PeriodicMetricReader`. These are illustrative values; choose them based on traffic, Collector capacity, metric batch size, and data freshness requirements.

`setInterval(...)` controls collection/export frequency. `setTimeout(...)` bounds the time for reader-initiated export operations; it is not an HTTP business request timeout and does not cancel active business operations in the application.

Do not rely on defaults remembered from another version. Explicitly configure interval and timeout if the system has specific operational requirements, and check the API for the exact OpenTelemetry Java version in use.

## 4. What Does the Collection Interval Affect?

A short interval surfaces data faster, but increases the number of collections and exports. A long interval reduces exporter call frequency and transport overhead, but dashboards and alerts receive data more slowly.

| Interval | Advantages | Trade-offs |
|---|---|---|
| Short | Detects changes quickly, fresher near-real-time data | More frequent collection/export, higher overhead and network request volume |
| Long | Lower export frequency, suited when prioritizing resource savings | Higher observability latency; short fluctuations may not appear in snapshots |

For example, with a 30-second interval, a change that just occurred may wait nearly an entire interval before being collected, in addition to export and Collector/backend processing time. This is observability latency, not request processing latency.

Do not set an ultra-short interval just to make dashboards look "real-time." If the system has thousands of metric series and many instances, each export can produce substantial payloads. Measure collection/export duration, batch size, data point count, and backend latency before tuning.

## 5. Combining MetricReader with SdkMeterProvider

The application registers the reader with `SdkMeterProvider`. The provider manages meters, instruments, aggregations, and readers. Then `OpenTelemetrySdk` uses that provider to supply the Metrics API to application components.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.MetricExporter;
import io.opentelemetry.sdk.metrics.export.MetricReader;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;
import io.opentelemetry.sdk.resources.Resource;

import java.time.Duration;

MetricExporter exporter = OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

MetricReader reader = PeriodicMetricReader.builder(exporter)
        .setInterval(Duration.ofSeconds(30))
        .setTimeout(Duration.ofSeconds(10))
        .build();

Resource resource = Resource.getDefault().merge(
        Resource.create(Attributes.of(
                AttributeKey.stringKey("service.name"), "checkout-api",
                AttributeKey.stringKey("service.version"), "1.4.2")));

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
        .setResource(resource)
        .registerMetricReader(reader)
        .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
        .setMeterProvider(meterProvider)
        .build();
```

This example configures only the metrics portion. Production applications also need lifecycle management for the provider and configuration for other signals if using traces or logs. If a Java agent or Spring Boot starter already initializes the SDK, use that integration's configuration mechanism instead of creating a competing global `SdkMeterProvider`.

## 6. How Synchronous and Asynchronous Instruments Are Collected

The reader collects data from both synchronous and asynchronous instruments, though how measurements are produced differs.

**Synchronous instruments** such as Counter, UpDownCounter, and Histogram receive direct calls from application code:

```java
LongCounter requests = meter.counterBuilder("http.server.requests")
        .setUnit("{request}")
        .build();

requests.add(1, Attributes.of(
        AttributeKey.stringKey("http.request.method"), "POST"));
```

Calling `add` updates the aggregation inside the SDK. At the collection interval, the reader reads the aggregated result.

**Asynchronous instruments** such as ObservableGauge register a callback:

```java
meter.gaugeBuilder("worker.queue.depth")
        .ofLongs()
        .setUnit("{task}")
        .buildWithCallback(measurement ->
                measurement.record(queue.size()));
```

The callback is invoked when collection happens and reads the current snapshot. Because the callback runs on the collection path, it must be fast, non-blocking, and avoid calling network services or databases.

If the reader collects too frequently, callbacks run more often and can add overhead. If too infrequently, state changes between two collections may go unobserved. Choosing an interval requires weighing both synchronous measurement volume and asynchronous callback cost.

## 7. Temporality and Aggregation Coordinated by Reader/Exporter

MetricReader and exporter collaborate to determine how exported data is represented. One key distinction is **temporality**:

- **Cumulative:** data points represent the cumulative total from the series start time up to the current collection.
- **Delta:** data points represent the new amount generated since the previous collection.

Example Counter receiving 4, 3, and 5 across three intervals:

| Collection | New amount | Cumulative | Delta |
|---|---:|---:|---:|
| 1 | 4 | 4 | 4 |
| 2 | 3 | 7 | 3 |
| 3 | 5 | 12 | 5 |

The application still calls `counter.add(...)` with the same semantics; how it is represented depends on SDK reader/exporter settings and backend capabilities. Never assume every exporter or backend supports the same temporality. Check configuration and version documentation so downstream understands the data type properly.

Aggregation also governs whether measurements are combined into Sum, Histogram, or another appropriate form. Views and SDK configuration can adjust aggregation, retained attributes, or cardinality limits. The reader collects aggregation outputs; it does not turn a Counter into a Gauge semantically.

## 8. Can Multiple MetricReaders Be Registered?

A single `SdkMeterProvider` can register multiple readers. This is useful when exporting the same metrics to multiple destinations or using readers with different collection mechanisms. Each reader can have its own exporter, interval, and aggregation/temporality requirements.

However, multiple readers carry costs:

- Each reader may trigger its own collection.
- Each exporter adds network traffic and serialization work.
- Readers can produce data with different temporalities or aggregations.
- Duplicate configuration can cause a backend to receive duplicated metrics if two pipelines unintentionally write to the same destination.

Only register multiple readers when clearly justified. If one Collector can route metrics to multiple backends, it is often better to keep one reader/exporter in the application and centralize routing in the Collector.

## 9. Reader, Exporter, and Collector Do Not Replace Each Other

These three components are often confused because all sit along the data path:

| Component | Where does it run? | Primary job | Configuration example |
|---|---|---|---|
| MetricReader | Inside the application process | Collects data from the SDK per the reader's mechanism | `PeriodicMetricReader` |
| MetricExporter | Inside the application process | Serializes and transmits metric data outward | `OtlpGrpcMetricExporter` |
| Collector | Separate process/service | Receives, processes, filters, batches, and routes telemetry | OTLP receiver + processors + exporters |

The address in `OtlpGrpcMetricExporter.setEndpoint(...)` is the endpoint of the Collector or OTLP-capable backend, not the address of MetricReader. The reader does not need to know which storage backend is used; the exporter handles the transport protocol.

## 10. Timeouts, Export Failures, and Data Loss

PeriodicMetricReader can set a timeout for export operations. If the Collector does not respond in time or the connection fails, that export attempt can fail. That does not stop business code from recording metrics; the application can continue updating aggregations in the SDK.

Do not assume every exporter retries indefinitely or buffers every batch until the Collector recovers. Retry policies, queueing, timeouts, and data loss behavior depend on the exporter, reader, and downstream layers. For OTLP pipelines, monitor exporter logs/diagnostics, Collector receiver/exporter health, and internal pipeline metrics.

Items to verify:

- Endpoint, port, and OTLP protocol match (gRPC typically uses 4317, HTTP typically uses 4318 in common Collector setups).
- DNS, network policy, TLS, and authentication allow connections.
- Export timeout is not too short for actual batch sizes and load.
- Whether the Collector receives requests but drops them due to memory limits, full queues, or processors/filters.
- Whether the backend receives data, but queries use the wrong Resource, metric name, or temporality.

## 11. Flush and Shutdown Aligned with Application Lifecycle

Metrics may sit in aggregations or wait for reader/exporter processing when the application stops. The application must give the SDK time to flush/shut down according to its lifecycle. `SdkMeterProvider` provides `forceFlush()` and `close()`/`shutdown()` to request processing pending data and terminate readers.

In Spring Boot, if the application owns the SDK, register the provider as a bean with a destroy method or use an appropriate lifecycle hook so the provider closes when `ApplicationContext` stops. Do not close the provider right after initialization or after every request.

Example bean declaration managing the provider:

```java
@Configuration
public class MetricsConfiguration {
    @Bean(destroyMethod = "close")
    public SdkMeterProvider sdkMeterProvider() {
        MetricExporter exporter = OtlpGrpcMetricExporter.builder()
                .setEndpoint("http://otel-collector:4317")
                .build();

        MetricReader reader = PeriodicMetricReader.builder(exporter)
                .setInterval(Duration.ofSeconds(30))
                .setTimeout(Duration.ofSeconds(10))
                .build();

        return SdkMeterProvider.builder()
                .registerMetricReader(reader)
                .build();
    }

    @Bean
    public OpenTelemetry openTelemetry(SdkMeterProvider meterProvider) {
        return OpenTelemetrySdk.builder()
                .setMeterProvider(meterProvider)
                .build();
    }
}
```

This pattern is for applications configuring the SDK manually. If a Spring Boot starter or Java agent manages the provider, do not create a second bean like this example. `close()` cannot guarantee data was stored by the backend if the network or Collector is down; configure an appropriate shutdown grace period and monitor export status.

## 12. Choosing the Interval Based on Operational Needs

There is no single optimal interval for all metrics. Start with these questions:

1. How quickly do dashboards or alerts need fresh data?
2. How rapidly do metrics change? Are there short spikes that must be observed?
3. How many instances and how many metric series are exported?
4. Do asynchronous callbacks take noticeable time to read snapshots?
5. How many requests and data points per second can the Collector/backend handle?
6. How much data loss is acceptable during application restarts or export timeouts?

After selecting an initial interval, measure collection duration, export duration, batch size, export errors, and backend latency. Tune using observed measurements rather than merely shrinking the interval to make dashboards look faster.

## 13. Troubleshooting MetricReader and PeriodicMetricReader

| Symptom | Possible cause | How to check |
|---|---|---|
| `counter.add` is called, but backend shows no metrics | Reader not registered, SDK not wired to API, or exporter inactive | Check MeterProvider, reader registration, and exporter |
| Metrics appear only after a long delay | Long collection interval or slow export/backend | Compare interval, export duration, and backend ingestion delay |
| ObservableGauge has no data points | Callback not running, reader not collecting, or callback does not record | Check reader and callback execution |
| Duplicate metrics | Multiple readers/exporters or two SDKs exporting | Check provider count, readers, and endpoints |
| Export timeout | Slow Collector/network, large batches, or timeout too short | Check Collector load, payload size, and timeout |
| Counter resets to a low value after restart | Cumulative stream has a new start time/reset | Check process restarts and backend reset handling |
| Dashboard computes wrong totals | Backend misinterprets temporality or aggregation | Check Sum temporality, aggregation, and query |
| Final data points lost on shutdown | Provider not flushed/closed in lifecycle or shutdown grace period too short | Check Spring bean destruction and shutdown logs |

When diagnosing, check in order: does the instrument record; does the SDK receive measurements; does the reader collect; does the exporter send; does the Collector receive and process; does the backend store and query properly. Checking boundary by boundary separates instrument bugs from collection or transport failures.

## Implementation Checklist

- [ ] `SdkMeterProvider` registers at least one appropriate MetricReader.
- [ ] `PeriodicMetricReader` is used when periodic collection/export is needed.
- [ ] Interval and timeout are explicitly configured for observability needs and system load.
- [ ] Understand that synchronous measurements are aggregated by the SDK and asynchronous callbacks run during collection.
- [ ] MetricExporter points to the right OTLP endpoint; Collector has a matching receiver/pipeline.
- [ ] Temporality and aggregation are compatible with the backend.
- [ ] No unintended duplicate readers/exporters are registered.
- [ ] Observable callbacks are fast, non-blocking, and do not call remote services.
- [ ] SDK provider is flushed/closed following application lifecycle.
- [ ] Monitor collection duration, export timeouts, exporter errors, and ingestion latency.

MetricReader governs how the SDK collects metric data; PeriodicMetricReader adds a periodic collect/export schedule; MetricExporter transmits data to the Collector or backend. When interval, timeout, temporality, and lifecycle are clearly configured, Java/Spring Boot applications export metrics steadily while keeping observability latency, overhead, and shutdown data-loss risks under control.
