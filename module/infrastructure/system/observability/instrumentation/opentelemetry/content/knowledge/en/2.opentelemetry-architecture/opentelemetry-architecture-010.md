# Distinguishing Application Config, SDK, Metric Instruments, and the Collector

When integrating OpenTelemetry into a Java/Spring Boot application, several components collaborate in generating and transporting telemetry. Application configuration declares how observability is enabled and identifies the service. Instrumentation places recording points in application code or libraries. Metric instruments record metric values. The OpenTelemetry SDK implements the API contract and processes data in-process. The OpenTelemetry Collector receives, processes, and forwards data to backends.

Properly distinguishing these roles helps pinpoint where changes belong when telemetry is missing, sampling is off, metrics have high cardinality, or data fails to reach the backend. It also prevents duplicate configuration across the Java agent, Spring Boot starter, manually initialized SDK, and Collector.

## Component Map

A common flow from an application to an observability system can be described as follows:

```mermaid
flowchart LR
    A[Spring Boot application config] -. configures .-> D[OpenTelemetry SDK]
    B[Instrumentation] --> C[OpenTelemetry API]
    C --> D[OpenTelemetry SDK]
    D --> E[OTLP exporter]
    E --> F[OpenTelemetry Collector]
    F --> G[Observability backend]
    H[Metric instruments] --> C
```

| Component | Question Answered | Primary Responsibility |
|---|---|---|
| Application configuration | With what identity and policies does this service run? | Supplies service name, environment, endpoints, protocol, and telemetry options to the active integration. |
| Instrumentation | Which operations should be observed? | Creates spans, records metrics, or emits logs at meaningful points in applications and libraries. |
| Metric instrument | Which values should be measured and aggregated? | Defines measurements like counter, histogram, or gauge; records values along with attributes. |
| OpenTelemetry API | Which contract does code call? | Provides `Tracer`, `Meter`, Logs API, `Context`, and shared data types. |
| OpenTelemetry SDK | How is data processed inside the process? | Implements the API, samplers, processors, readers, resource, exporters, and lifecycle. |
| OpenTelemetry Collector | Where is data received and routed? | Receives telemetry, applies processing pipelines, and exports to one or more destinations. |

Instrumentation and metric instruments are related but not synonymous. *Instrumentation* is the code or library placing telemetry recording points, whether automatic or manual. A *metric instrument* is a Metrics API object used to record a specific type of measurement, such as `LongCounter` or `DoubleHistogram`. Both call into the API; the SDK provides the implementation that processes the generated data.

## 1. Application Configuration: Declaring How the Service Uses Telemetry

Application configuration describes values that vary by service or deployment environment. In Java/Spring Boot, configuration can be supplied via container environment variables, JVM flags, Java agent properties, SDK autoconfigure properties, or starter-provided properties. Exact property names depend on the chosen integration; the `OTEL_*` variables below are standard configuration names commonly used with the OpenTelemetry Java agent and SDK autoconfigure.

Example environment configuration for a checkout service:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.2,deployment.environment.name=production
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
```

These values carry the following meanings:

- `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES` identify the service, version, and environment generating telemetry.
- `OTEL_EXPORTER_OTLP_ENDPOINT` and `OTEL_EXPORTER_OTLP_PROTOCOL` specify the OTLP export destination and protocol. The example above uses gRPC; the Collector commonly opens port 4317 for OTLP/gRPC and 4318 for OTLP/HTTP.
- `OTEL_PROPAGATORS` selects formats for transmitting trace context and baggage across service boundaries.
- `OTEL_TRACES_SAMPLER` and `OTEL_TRACES_SAMPLER_ARG` configure the tracing sampler. The 0.10 ratio is illustrative; choose policies based on traffic volume, investigation requirements, and storage budget.
- The exporter variables enable OTLP export paths for metrics and logs in integrations supporting those signals.

Application configuration serves as input to integrations and the SDK. Setting `OTEL_EXPORTER_OTLP_ENDPOINT` by itself does not create spans, measure durations, or start a Collector. If an application lacks instrumentation or a matching SDK/exporter, merely declaring an endpoint will not make telemetry appear.

Never place passwords, tokens, or authentication headers directly into committed configuration files. Use a secret store or the deployment platform's secret management mechanism. Also clearly establish which settings are managed by the Java agent versus the starter or SDK autoconfigure to avoid having multiple places initialize providers or override policies.

## 2. Instrumentation: Defining Where Telemetry Is Generated

Instrumentation attaches observability meaning to program execution. There are two main approaches:

- **Automatic instrumentation** uses a Java agent or instrumentation libraries to automatically observe supported frameworks and libraries, such as HTTP servers/clients, JDBC, messaging, and certain runtime components. This creates foundational traces and metrics without extensive business code edits.
- **Manual instrumentation** uses the OpenTelemetry API inside application code to describe steps the agent cannot understand, such as validating an order, calculating shipping fees, or applying promotional discounts.

An HTTP request can automatically receive a server span at the Spring MVC boundary, client spans when calling external services, and database spans during JDBC queries. Business code can add an `orders.validate` span to clarify the validation step. When combining both approaches, choose appropriate boundaries to avoid duplicate spans or overly deep trace trees.

Instrumentation typically retrieves a `Tracer`, `Meter`, or logger by instrumentation scope. Scope identifies the component producing telemetry, whereas `service.name` in the Resource identifies the running service. A library can use scope `com.acme.pricing`, while multiple services using that library have distinct `service.name` values.

Instrumentation code should describe operations and meaningful attributes without deciding the storage backend. For instance, a span might record `order.channel=web`; the SDK and Collector process, filter, and transport spans per configuration. When no SDK is installed, the OpenTelemetry API can run with a no-op implementation so instrumented libraries still operate without emitting real telemetry.

## 3. Metric Instruments: Defining Measurements

A metric instrument is the tool for recording values via the Metrics API. Each type fits a different measurement question:

| Instrument | Meaning | Service Example |
|---|---|---|
| Counter | Accumulates events or quantities | Total orders created, retry counts |
| UpDownCounter | Values that increase and decrease | Active in-flight requests, pending tasks |
| Histogram | Distribution of multiple measurements | Order processing latency, response size |
| Observable Gauge | Observes a value at collection time | Current open connections, queue capacity |

Example business code recording order counts and processing duration:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

public final class CheckoutMetrics {
    private static final Meter METER = GlobalOpenTelemetry.get()
            .getMeter("com.acme.checkout", "1.0.0");

    private static final LongCounter ORDERS_CREATED =
            METER.counterBuilder("orders.created")
                    .setUnit("{order}")
                    .build();

    private static final DoubleHistogram PROCESSING_SECONDS =
            METER.histogramBuilder("orders.processing.duration")
                    .setUnit("s")
                    .build();

    public static void record(String channel, double elapsedSeconds) {
        Attributes attributes = Attributes.of(
                AttributeKey.stringKey("order.channel"), channel);
        ORDERS_CREATED.add(1, attributes);
        PROCESSING_SECONDS.record(elapsedSeconds, attributes);
    }
}
```

The instrument defines the measurement and accepts recordings. It does not open connections to the Collector, pick a backend, or decide how data is stored. The SDK uses `MeterProvider`, metric readers, and exporters to collect, aggregate, and export data.

Metric attributes require controlled cardinality. `order.channel` works well if limited to a few values like `web`, `mobile`, and `store`. `order.id`, email addresses, URLs with dynamic queries, or trace IDs are generally unsuitable because each value can spawn a separate time series. Use traces or logs to investigate individual transactions; use metrics to track trends, rates, and distributions over large datasets.

## 4. OpenTelemetry SDK: Executing the In-Process Pipeline

The SDK is the implementation of the OpenTelemetry API inside the application. It receives calls from instrumentation, applies policies, and prepares data for export. In Java, corresponding providers manage each signal:

- `SdkTracerProvider` manages tracing, including samplers and span processors.
- `SdkMeterProvider` manages metrics, including metric readers, aggregations, and view configurations.
- `SdkLoggerProvider` manages log record processors and the log export path.

The SDK also manages the Resource attached to telemetry, such as `service.name`, service version, and environment. Exporters convert data from the SDK into protocols like OTLP. In common setups, span processors batch spans before export; metric readers collect metrics periodically; log processors process log records before export.

| Mechanism in SDK | Role | Example Decision |
|---|---|---|
| Resource | Describes the telemetry-emitting source | Service `checkout-api`, version `1.4.2` |
| Sampler | Decides which spans are recorded per tracing policy | Parent-based sampling with a trace-ID ratio |
| Span processor | Processes spans when spans end | Batching spans prior to export |
| Metric reader | Collects and reads metric data | Periodic collection and invoking metric exporter |
| Log record processor | Processes log records | Batching log records and forwarding to exporter |
| Exporter | Sends data out of the process | OTLP/gRPC to Collector |

The SDK runs inside the application process. It can export directly to a backend or send to the Collector. When using a Collector, the SDK typically only needs to know the Collector's OTLP endpoint; routing configurations to multiple backends live on the Collector side.

The SDK must be initialized and lifecycle-managed properly. In Java applications, ensure providers are ready before instrumented components emit telemetry and close the SDK on application shutdown to flush pending data. If using a Java agent or Spring Boot starter that auto-configures the SDK, do not initialize a second global SDK that competes with that integration. With a manual SDK, the application owns the providers and must shut them down at the right time.

Sampling is a clear example of responsibility boundaries: instrumentation code still describes spans; the SDK sampler decides which spans are recorded per policy. Head sampling in the SDK decides early when a span is created. Tail sampling in the Collector needs all relevant spans of a trace before deciding whether to keep or drop the trace; therefore, prevent the SDK from dropping spans prematurely and route spans of the same trace to the same tail-sampling processor. Both sampling styles have different demands on throughput, latency, and resources.

## 5. OpenTelemetry Collector: Ingesting, Processing, and Routing

The Collector is a process or service independent from the application. It receives telemetry from one or more sources, passes data through pipelines, and sends it to destinations. A pipeline typically consists of three component groups:

1. **Receiver** ingests data over a protocol or format, such as OTLP/gRPC and OTLP/HTTP.
2. **Processor** processes data before export, such as batching, memory limiting, attribute filtering, or enriching Resource attributes. Tail sampling can be implemented in the Collector if pipelines and deployment topology meet its requirements.
3. **Exporter** sends data to a backend or downstream system, such as trace, metrics, or logs storage systems.

Minimal illustrative Collector configuration to receive all three signals over OTLP and output to a `debug` exporter to inspect the data path:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    timeout: 5s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
```

This is an illustrative configuration to inspect data received by the Collector. In real environments, replace the debug exporter with backend-appropriate exporters, add authentication and TLS per deployment requirements, and configure memory limits according to actual resources. A Collector distribution can only run receivers, processors, and exporters present in its build; verify packaged components before applying configurations.

The Collector can be deployed as a local agent near applications, a sidecar, or a shared gateway. Agents/sidecars shorten the network distance from applications to the receiving point; gateways centralize processing and routing from multiple applications. A system can combine both models. The Collector does not replace in-app instrumentation: if no spans, metrics, or logs are emitted, the Collector cannot infer full business events on its own.

The Collector is also not mandatory in every deployment. Applications can export directly to backends if backends support suitable protocols and the architecture accepts having each application manage endpoints, authentication, and export configurations. The Collector shines when needing an intermediate layer to standardize, filter, batch, route to multiple backends, or centrally manage connections.

## 6. End-to-End Processing Flow in Spring Boot

Suppose a user sends a request to create an order to `checkout-api`:

1. Deployment configuration supplies `service.name`, environment, OTLP endpoint, and sampling policy to the Java agent or SDK autoconfigure.
2. The Java agent or Spring instrumentation creates a server span when the request arrives; JDBC instrumentation can create spans for database queries.
3. Business code uses the OpenTelemetry API to create a span for pricing calculation and records counters/histograms for order counts and processing time.
4. The SDK ingests records, attaches Resource, applies sampling for traces, aggregates metrics, processes logs, and batches data per configuration.
5. The OTLP exporter sends data to the Collector's receiver.
6. The Collector applies processors and routes traces, metrics, and logs to their respective backends.

The key point is that each step handles only one part of the flow. Application config declares values; instrumentation creates data; metric instruments record measurements; the SDK processes in-process; the Collector processes and routes at the ingestion tier. Backends handle storage, querying, dashboards, and alerting.

## 7. Diagnosing by Responsibility Boundary

When data fails to appear or behaves unexpectedly, check in order from emitter to receiver:

| Symptom | Where to Check First | Questions to Answer |
|---|---|---|
| No span for request | Instrumentation | Is the Java agent/starter loaded? Are the framework and version supported? Is manual instrumentation present if logic is custom? |
| Span exists but lacks a parent | Context and propagation | Is context preserved across executors/callbacks? Are trace context headers injected and extracted across both services? |
| Metric has no data points | Metric instrument and SDK | Are `add`/`record` called? Was the instrument created from a meter wired to the SDK? Are metric reader and exporter configured? |
| Metric time series count grows abnormally | Instrument attributes | Are identifying attributes like order ID, user ID, or dynamic URLs present? |
| Only partial traces are exported | Sampler and span processor | What is the sampling policy? Are spans dropped before reaching the exporter? Are buffers flushed on app shutdown? |
| App records data but Collector receives nothing | Endpoint and receiver | Do host, port, protocol, TLS, and OTLP receiver match SDK config? Are ports open between both components? |
| Collector receives data but backend shows nothing | Collector pipeline | Does the signal pipeline declare receiver, processor, and exporter? Is the exporter connecting and authenticating successfully? |
| Backend has logs but lacks trace correlation | Logs integration and Context | Do log records carry trace ID/span ID from the active context? Does the bridge/appender preserve these fields? |

Avoid starting by modifying application config, SDK, and Collector simultaneously. Identify the last point where data was confirmed present, then inspect the next component. This narrows down the root cause and avoids introducing additional configuration errors.

## 8. Common Architectural Mistakes

- **Confusing endpoints with instrumentation**: declaring a Collector endpoint without an agent, starter, or API calls leaves no telemetry to send.
- **Confusing metric instruments with exporters**: counters and histograms only record measurements; the SDK's metric reader and exporter collect and send data.
- **Initializing multiple SDKs**: Java agent, starter, and manual setup all creating providers lead to duplicate data or API calls bound to an unexpected provider.
- **Putting business logic in the Collector**: the Collector can process and route telemetry, but cannot replace instrumentation code that understands business semantics.
- **Letting every app manage too many export destinations**: changing backends forces updates across many services; the Collector can centralize routing when the architecture calls for it.
- **Neglecting SDK lifecycle management**: applications stopping before buffered data flushes lose part of their telemetry.
- **Ignoring transport security**: internal endpoints still require proper network controls, authentication, and TLS; telemetry can carry sensitive data.
- **Missing a signal pipeline in the Collector**: a receiver may accept OTLP, but if the matching `traces`, `metrics`, or `logs` pipeline is not declared, that signal will not be processed as expected.

## Responsibility Boundary Checklist

- [ ] Application configuration declares service identity, environment, endpoints, and policies fitting the chosen integration.
- [ ] Instrumentation covers technical and business boundaries needed for diagnostics.
- [ ] Metric instruments reflect accurate measurements, units, and cardinality-controlled attributes.
- [ ] The OpenTelemetry API is the contract used by application code and libraries.
- [ ] The SDK is initialized once per the chosen model, with appropriate samplers, processors, readers, and exporters.
- [ ] Application lifecycle flushes and closes the SDK cleanly.
- [ ] The Collector has receivers, processors, and exporters for each signal requiring processing.
- [ ] Endpoints, protocols, TLS, and authentication match between the SDK and Collector.
- [ ] Paths for traces, metrics, and logs from application to backend have been verified separately.

When every component stays within its role, changing sampling policies, endpoints, or backends can be done in the corresponding configuration and pipeline layers. Business code continues describing observed operations, metric instruments continue recording measurements, and the SDK and Collector handle delivering data through the telemetry system to where it can be queried and diagnosed.
