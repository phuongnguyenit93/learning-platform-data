# SpanExporter, MetricExporter, and LogRecordExporter

The OpenTelemetry SDK separates telemetry generation from telemetry transmission. Instrumentation creates spans, metric measurements, or log records; SDK processors and readers collect, aggregate, or prepare data; exporters convert that data into the receiving system's format and transport. In Java, the three primary exporter interfaces corresponding to the three signals are `SpanExporter`, `MetricExporter`, and `LogRecordExporter`.

For Java/Spring Boot applications, exporters are typically configured to send OTLP to the OpenTelemetry Collector. Each signal has its own lifecycle and collection mechanism: spans are passed to the exporter via a `SpanProcessor`, metrics are collected by a `MetricReader`, and log records are forwarded via a `LogRecordProcessor`. Understanding these layers avoids confusing exporters with processors, prevents duplicate exports, and ensures telemetry is flushed before the application stops.

## 1. Where do exporters sit in the pipeline?

An exporter is responsible for shipping SDK-prepared data out of the process. It does not decide what operations the application instruments, does not create business spans, and does not replace aggregation.

```mermaid
flowchart TD
    A[Application instrumentation] --> B[OpenTelemetry API]
    B --> C1[Span]
    B --> C2[Metric measurements]
    B --> C3[Log records]
    C1 --> D[SpanProcessor]
    C2 --> E[MetricReader and aggregation]
    C3 --> F[LogRecordProcessor]
    D --> G[SpanExporter]
    E --> H[MetricExporter]
    F --> I[LogRecordExporter]
    G --> J[OTLP transport]
    H --> J
    I --> J
    J --> K[OpenTelemetry Collector]
```

The three exporter interfaces have distinct responsibilities:

| Interface | Input data | SDK wiring component | Role |
|---|---|---|---|
| `SpanExporter` | `SpanData` | `SpanProcessor` | Exports ended spans |
| `MetricExporter` | `MetricData` | `MetricReader` | Exports aggregated metric data points |
| `LogRecordExporter` | `LogRecordData` | `LogRecordProcessor` | Exports prepared log records |

Applications normally do not invoke `export()` directly in business code. Instead, the exporter is attached to a processor or reader; the SDK manages when export, batching, flushing, and shutdown are called.

## 2. SpanExporter

`SpanExporter` is the SDK interface for exporting ended spans. The data passed to the exporter is `SpanData`, containing recorded details such as trace ID, span ID, parent span ID, span name, kind, timestamps, attributes, events, links, status, and associated Resource/instrumentation scope.

In the Java SDK, the exporter is typically attached to a `SpanProcessor`. The processor receives spans when they end and determines how to pass them to the exporter. Two common processors:

- `BatchSpanProcessor`: queues spans and sends them in batches or periodically. This is usually the appropriate choice for production.
- `SimpleSpanProcessor`: passes each ended span directly to the exporter. This is useful for tests or simple diagnostics; it should not be used by default for production traffic as it can add overhead on request paths.

Example creating an OTLP gRPC span exporter and batch processor:

```java
OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .setTimeout(10, TimeUnit.SECONDS)
    .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(
        BatchSpanProcessor.builder(spanExporter).build())
    .build();
```

The exporter encodes and sends spans to the Collector's OTLP receiver. `BatchSpanProcessor` manages queueing and batching; the exporter manages converting data to OTLP and executing requests to the endpoint.

### When does the exporter receive a span?

A span is normally exported only after `Span.end()` is called. Creating a span without properly ending it prevents the processor from forwarding the data. If the sampler drops the span upfront, the span may not be recorded for export at all. Thus, missing spans in the backend can stem from instrumentation, sampling, lifecycle, or export—not always from the exporter endpoint.

## 3. MetricExporter

`MetricExporter` exports `MetricData` already aggregated by the SDK. Unlike spans, metrics are typically collected periodically or on demand by a `MetricReader`. The reader triggers aggregation and passes collected data to the exporter.

In the Java SDK, `PeriodicMetricReader` is the standard way to export metrics on a schedule. The reader calls the exporter with data aggregated according to instruments and Views:

```java
OtlpGrpcMetricExporter metricExporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .setTimeout(10, TimeUnit.SECONDS)
    .build();

PeriodicMetricReader metricReader = PeriodicMetricReader.builder(metricExporter)
    .setInterval(30, TimeUnit.SECONDS)
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerMetricReader(metricReader)
    .build();
```

In this example, 30 seconds is the reader interval. It does not mean every `counter.add(1)` sends a separate request. Measurements are aggregated first; when the reader collects, the exporter receives the aggregated metric data.

### MetricExporter and temporality

The metric exporter/reader participates in selecting the aggregation temporality used by the pipeline. For `Sum`, data can be expressed with cumulative or delta temporality. Ensure backends and transformation steps interpret the emitted form properly.

| Mode | Meaning |
|---|---|
| Cumulative | Data point represents the running total from the series start time to the current time |
| Delta | Data point represents the change over a time interval |

Do not sum cumulative points across collection intervals as if they were delta values. If a backend expects cumulative but receives delta, inspect the reader/exporter or conversion step in the Collector. Likewise, do not switch a `Counter` to a `Gauge` merely to fit a query.

### Histograms and aggregation

A metric exporter receives aggregation results, not each individual `histogram.record()` call as a separate record. With explicit histograms, data can include count, sum, boundaries, and bucket counts; with exponential histograms, data includes scale, zero region, and positive/negative buckets. Confirm that the exporter, Collector, and backend support the exact histogram type in use.

## 4. LogRecordExporter

`LogRecordExporter` exports log records prepared by the SDK. An OpenTelemetry log record can contain timestamp, observed timestamp, severity, body, attributes, Resource, and trace context if logged within an active span.

Log records are passed to the exporter via a `LogRecordProcessor`. A processor can forward records one by one or batch them before export. In production, a batch processor generally reduces request counts and keeps network I/O off the application's logging path.

```java
OtlpGrpcLogRecordExporter logExporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setTimeout(10, TimeUnit.SECONDS)
        .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .addLogRecordProcessor(
        BatchLogRecordProcessor.builder(logExporter).build())
    .build();
```

This example focuses on the SDK log pipeline. For an application to emit logs via the OpenTelemetry Logs API, you need an appropriate logging instrumentation/bridge configured or direct Logs API calls. Creating a `LogRecordExporter` alone does not automatically capture every Logback, Log4j, or `System.out` line.

### Correlation and export are two separate things

Logs containing `trace_id` and `span_id` are not necessarily exported via `LogRecordExporter`. The Java Agent or a logging bridge can inject trace context into MDC so log files/stdout carry correlation fields. To send log records through the OpenTelemetry Logs pipeline, you need an appender/bridge or instrumentation capable of converting log events into OTel log records.

If an application both exports logs directly via an OTLP appender and has the Collector tail the same logs from stdout/files, the backend can receive duplicate records. Choose one export path per log source or design intentional fan-out.

## 5. OTLP gRPC and OTLP HTTP Protobuf

Java SDK OTLP exporters generally offer two transport options: gRPC and HTTP Protobuf. Both send OTLP but use different endpoints and network settings.

| Signal | gRPC exporter | HTTP Protobuf exporter |
|---|---|---|
| Traces | `OtlpGrpcSpanExporter` | `OtlpHttpSpanExporter` |
| Metrics | `OtlpGrpcMetricExporter` | `OtlpHttpMetricExporter` |
| Logs | `OtlpGrpcLogRecordExporter` | `OtlpHttpLogRecordExporter` |
| Common Collector port | `4317` | `4318` |
| Endpoint | gRPC base endpoint | Base URL or per-signal endpoint |

HTTP Protobuf example for traces:

```java
OtlpHttpSpanExporter spanExporter = OtlpHttpSpanExporter.builder()
    .setEndpoint("http://otel-collector:4318/v1/traces")
    .setTimeout(10, TimeUnit.SECONDS)
    .build();
```

With directly configured HTTP builders, per-signal endpoints typically include `/v1/traces`, `/v1/metrics`, or `/v1/logs`. When using shared endpoint settings via auto-configuration, the exporter may append the signal path automatically. Do not append the path twice.

gRPC endpoint example:

```java
OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();
```

Do not put the HTTP path `/v1/traces` on a gRPC endpoint. The Collector must enable the matching protocol and port. In Docker/Kubernetes, the hostname must be an address reachable by the application; `localhost` usually points only to the current container or pod.

## 6. Configuring exporters with Java builders

When configuring the SDK manually, exporters can be constructed explicitly in code. Example creating all three OTLP gRPC exporters:

```java
OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .setTimeout(10, TimeUnit.SECONDS)
    .build();

OtlpGrpcMetricExporter metricExporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .setTimeout(10, TimeUnit.SECONDS)
    .build();

OtlpGrpcLogRecordExporter logExporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .setTimeout(10, TimeUnit.SECONDS)
        .build();
```

Then wire each exporter into the matching component type:

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(BatchSpanProcessor.builder(spanExporter).build())
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerMetricReader(
        PeriodicMetricReader.builder(metricExporter).build())
    .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .addLogRecordProcessor(
        BatchLogRecordProcessor.builder(logExporter).build())
    .build();
```

Each exporter connects only to its matching pipeline. Do not use `SpanExporter` for metrics or logs; the data types and lifecycles of the three signals differ.

## 7. Configuring with OpenTelemetry environment variables

When the Java Agent or a Spring Boot starter/autoconfiguration owns the SDK, OTLP exporters can be configured via environment variables instead of manually creating exporter builders in code:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

Or HTTP Protobuf:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

Dedicated per-signal endpoints can also be set:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://trace-gateway:4318/v1/traces
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://metrics-gateway:4318/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://logs-gateway:4318/v1/logs
```

Per-signal endpoints for HTTP Protobuf require the signal path. For gRPC, per-signal endpoints remain gRPC endpoints, not URLs with `/v1/...`. Check configuration docs for your exact agent/starter version since signal enablement and default exporters can differ.

Important point: environment variables automatically configure exporters only if the SDK is initialized via an autoconfigure mechanism that reads those properties. If the application calls `OtlpGrpcSpanExporter.builder()` directly and builds providers manually, pass endpoint, headers, timeout, and TLS into the builder from application configuration; do not assume builders automatically read every `OTEL_EXPORTER_OTLP_*` variable.

## 8. Headers, TLS, and authentication

A Collector or gateway may require an API key or bearer token. OTLP exporters support header configuration via builders or autoconfiguration. Illustrative builder example:

```java
OtlpGrpcSpanExporter spanExporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint("https://otel-gateway.example.internal:4317")
    .addHeader("Authorization", "Bearer " + token)
    .setTimeout(10, TimeUnit.SECONDS)
    .build();
```

Tokens must come from a secret store or the platform's secret provisioning mechanism. Never hard-code tokens in source code, Dockerfiles, or logs. With HTTP, authentication headers are sent in HTTP requests; with gRPC, headers are transmitted as metadata.

In production, use TLS when telemetry traverses untrusted networks. With a private CA or mutual TLS, configure trust material and client certificates per your exporter/version capabilities. Never disable certificate verification just to bypass handshake errors; fix the CA chain, hostname, or certificate.

## 9. Batch processors, metric readers, and queue configuration

Exporters do not determine the entire sending schedule alone. The wiring SDK component decides how data is grouped and when the exporter is invoked.

| Signal | Coordinating component | Behavior |
|---|---|---|
| Traces | `BatchSpanProcessor` | Queues spans and exports in batches/periodically |
| Metrics | `PeriodicMetricReader` | Collects aggregations on an interval and exports |
| Logs | `BatchLogRecordProcessor` | Queues log records and exports in batches/periodically |

Batch processors typically provide settings for queue size, batch size, schedule delay, and export timeout. Balance export latency, memory, and load tolerance. Too small a queue can drop telemetry during slowdowns; too large a queue holds more data in heap and increases memory pressure.

Example span batch configuration:

```java
BatchSpanProcessor spanProcessor = BatchSpanProcessor.builder(spanExporter)
    .setScheduleDelay(5, TimeUnit.SECONDS)
    .setMaxQueueSize(2048)
    .setMaxExportBatchSize(512)
    .setExporterTimeout(10, TimeUnit.SECONDS)
    .build();
```

These values are initial examples only. Check API names for your SDK version, measure spans/sec, span sizes, Collector response times, and dropped telemetry rates before tuning production.

Do not use a batch processor to mask an unreachable endpoint. Queues only absorb brief disruptions; when the Collector stays down or the exporter fails repeatedly, queues fill and telemetry can be lost.

## 10. Retries, timeouts, and backpressure

OTLP exporters send data over the network and can encounter DNS failures, connection refused errors, timeouts, HTTP/gRPC error statuses, authentication errors, or payload limits. Distinguish transient failures from configuration errors:

- Transient connectivity failures can be handled by retries per exporter/transport policy and OTLP retry semantics.
- Endpoint, protocol, TLS, or credential errors require fixing configuration; repeated retries will not fix the cause.
- Overloaded Collectors/backends can increase export duration and fill processor queues.
- Oversized batches can exceed receiver payload or ingest limits.
- When a queue fills, the SDK may drop data rather than blocking application threads indefinitely.

Monitor exporter/processor logs, dropped span or log record counts, failed export counts, export durations, and Collector health. Do not assume all export failures are retried forever or that data is durably held in an in-memory queue.

## 11. Force flush and shutdown

An application may stop while batch processors still hold data in queues. On shutdown, give providers an opportunity to flush and close pipelines in a controlled manner.

Example with an application-owned SDK:

```java
tracerProvider.forceFlush().join(10, TimeUnit.SECONDS);
meterProvider.forceFlush().join(10, TimeUnit.SECONDS);
loggerProvider.forceFlush().join(10, TimeUnit.SECONDS);

tracerProvider.shutdown().join(10, TimeUnit.SECONDS);
meterProvider.shutdown().join(10, TimeUnit.SECONDS);
loggerProvider.shutdown().join(10, TimeUnit.SECONDS);
```

This snippet illustrates flushing first and then shutting down each provider. In a Spring Boot application, tie lifecycle management to a bean/container shutdown hook or a single owning manager; do not call shutdown from every service. If the agent or starter owns the SDK, let it manage the lifecycle and do not close providers the application does not own.

When a provider shuts down, its processor or reader manages the attached exporter and closes it per SDK lifecycle. Never call `shutdown()` on an exporter from multiple places or close the exporter before the provider finishes flushing; doing so can lose pending data or fail the final export.

`forceFlush()` does not guarantee the backend persisted the data; it requests the pipeline to finish exporting within the timeout. If the Collector or backend is unavailable, flushing can fail or time out. Check the result and pick shutdown timeouts compatible with your platform.

## 12. One SDK pipeline for three signals

When configuring the SDK manually, you can create providers sharing a common `Resource` and assemble them into one `OpenTelemetrySdk`:

```java
Resource resource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "order-service")));

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .addSpanProcessor(BatchSpanProcessor.builder(spanExporter).build())
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(
        PeriodicMetricReader.builder(metricExporter).build())
    .build();

SdkLoggerProvider loggerProvider = SdkLoggerProvider.builder()
    .setResource(resource)
    .addLogRecordProcessor(
        BatchLogRecordProcessor.builder(logExporter).build())
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setLoggerProvider(loggerProvider)
    .build();
```

This example shows the three providers sharing one `Resource` identity while using separate exporters and processors/readers. The application must manage the created providers and close them per lifecycle. When using the Java Agent or a Spring Boot starter, do not copy this initialization to create a second SDK; configure exporters via the mechanism used by the SDK owner.

## 13. Collector receiving three signals over OTLP

The Collector needs an enabled OTLP receiver and matching pipelines. Minimal configuration example for all three signals:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

This is a test pipeline to confirm the Collector receives data; the `debug` exporter is not a production storage backend. In real deployments, replace exporters with appropriate components and configure receiver/exporter TLS and authentication per topology.

Not every Collector distribution includes the same components. Confirm the receiver, processor, and exporter exist in your running distribution. If the Collector receives traces but misses metrics/logs, inspect that signal's pipeline rather than checking only the shared receiver.

## 14. Verifying exporters work

A per-signal verification workflow:

1. Confirm the provider/SDK is active and not instantiated twice.
2. Create a test span, end it, and confirm `SpanProcessor` forwards it to the exporter.
3. Record a `Counter` and a `Histogram`, wait for reader collection, and verify metric data points.
4. Emit a log record through the OpenTelemetry Logs API or configured logging bridge.
5. Check the OTLP endpoint, protocol, port, and HTTP path.
6. Inspect Collector logs or `debug` exporter output for each pipeline.
7. Verify `Resource`, instrumentation scope, unit, timestamps, attributes, and trace context.
8. Temporarily stop the Collector in a test environment to observe retry, queue, and drop behavior.
9. Invoke `forceFlush()` and shutdown in tests to verify final buffered data is sent.
10. Restart the application and verify lifecycle handling does not create duplicate exporters/providers.

When testing metrics, remember the reader runs periodically. Wait for a collection cycle or trigger collection/flush via test APIs instead of expecting immediate export after `counter.add(1)`. For spans, ensure spans have ended; for logs, confirm the bridge/appender actually produces OTel log records.

## 15. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Span not exported | Span not ended, sampler dropped it, or processor lacks exporter | Check span lifecycle, sampler, and `SpanProcessor` |
| Metrics only appear periodically | `PeriodicMetricReader` interval not yet reached | Check interval or trigger collection in tests |
| Log correlation present but logs missing in backend | MDC populated but no `LogRecordProcessor`/appender export | Check logging bridge and log pipeline |
| Collector returns 404 | Wrong HTTP path or path appended twice | Check shared endpoint and per-signal endpoints |
| gRPC cannot connect | Wrong port, receiver not enabled, or HTTP/2 blocked by proxy | Check endpoint 4317, receiver, and network |
| Export timeout | Collector/backend slow or batch/payload too large | Measure export latency, shrink batches, or scale capacity carefully |
| Queue full and spans/logs dropped | Exporter cannot keep up with telemetry generation rate | Tune queue/batch, trim unnecessary telemetry, or increase ingest capacity |
| Wrong metric rates | Delta/cumulative temporality misinterpreted | Check reader/exporter and Collector/backend conversion |
| Logs/traces/metrics have different Resources | Providers configured with different Resources | Share one Resource or align detectors/configuration |
| Duplicate data | Two SDKs/exporters or two collection paths for the same data | Identify SDK owner and export path per signal |
| Final data lost on shutdown | No flush or timeout too short | Flush providers and configure an adequate shutdown grace period |

## 16. Choosing exporters by signal and environment

| Need | Commonly suitable setup |
|---|---|
| Traces from Java apps | OTLP `SpanExporter` wired to `BatchSpanProcessor` |
| Periodic metrics | OTLP `MetricExporter` wired to `PeriodicMetricReader` |
| Logs via OpenTelemetry Logs pipeline | OTLP `LogRecordExporter` wired to `BatchLogRecordProcessor` |
| Local testing | Console/debug exporter or Collector `debug` exporter per test goal |
| Production | OTLP exporter, batch/periodic collection, TLS/authentication, clear timeouts and lifecycle |

Do not pick an exporter solely because it uses the same protocol. Each signal has its own data model and pipeline. A single Collector can receive all three over OTLP, yet the application still needs the appropriate provider/processor/reader for each signal.

## 17. Pre-production checklist

- [ ] Each signal has the proper exporter interface and pipeline.
- [ ] `SpanExporter` is attached to a `SpanProcessor`.
- [ ] `MetricExporter` is attached to a `MetricReader` with proper aggregation.
- [ ] `LogRecordExporter` is attached to a `LogRecordProcessor` and an appropriate log bridge/appender.
- [ ] OTLP protocol, endpoint, port, and HTTP signal paths match the receiver.
- [ ] `Resource` and instrumentation scope are consistent across all three signals.
- [ ] TLS, headers, and secrets are managed securely.
- [ ] Batch queues, export timeouts, and metric collection intervals fit the load.
- [ ] Export failures, dropped data, and queue pressure are monitored.
- [ ] `forceFlush()` and shutdown are managed by the proper SDK owner.
- [ ] No second exporter or SDK sends duplicate data.
- [ ] Collector receiver, processors, exporters, and final backend have been tested end-to-end.

## 18. Design principles

`SpanExporter`, `MetricExporter`, and `LogRecordExporter` are three separate export interfaces for traces, metrics, and logs. The span exporter receives span data via a `SpanProcessor`; the metric exporter receives aggregations via a `MetricReader`; the log exporter receives log records via a `LogRecordProcessor`. OTLP provides a shared transport, but it does not collapse the three pipelines into a single data type.

For Java/Spring Boot, use batch span/log processors and a periodic metric reader for the corresponding pipelines, configure OTLP gRPC or HTTP Protobuf to match the Collector endpoint, protect headers/TLS, and manage flush/shutdown through the SDK owner. Verify data at the Collector and backend for each signal to catch protocol, temporality, log bridge, queue, or export duplication bugs. When the responsibilities of exporters and processors/readers are clearly separated, applications can emit traces, metrics, and logs with unified context while keeping load and telemetry lifecycles under control.
