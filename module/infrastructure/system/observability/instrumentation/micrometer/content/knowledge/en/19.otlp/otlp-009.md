# Distinguishing Exporting Metrics via the OTLP Registry from Trace Export Configuration

## OTLP Is a Common Protocol, but Metrics and Traces Are Two Separate Signals

Micrometer provides an instrumentation API for Java applications through Counter, Gauge, Timer, DistributionSummary, and other meters. When metrics need to be sent to the OpenTelemetry Collector or a system supporting the OpenTelemetry Protocol (OTLP), the application can use the **Micrometer OTLP registry**. This registry converts meters into metrics data according to the OTLP model and sends them to a metrics receiving endpoint.

Traces have a different lifecycle and structure. A trace consists of spans describing the path of a request or unit of work across multiple components. In a Spring Boot application using Micrometer Tracing with OpenTelemetry, spans are created via Tracer or Observation instrumentation and sent by an **OTLP trace exporter**.

Both signals can flow through the same OpenTelemetry Collector and both use the OTLP protocol, yet they do not share a single registry or a single exporter configuration:

- **Metrics:** Micrometer creates meters; **OtlpMeterRegistry** collects and exports metric data.
- **Traces:** Micrometer Tracing/OpenTelemetry creates spans; an OTLP span exporter sends trace data.
- **Collector:** receives each signal type and routes it through separate metrics or traces pipelines.

Simply adding the **micrometer-registry-otlp** dependency does not automatically enable trace export. Conversely, configuring only an OTLP trace exporter does not cause Micrometer Counters or Timers to be sent. Both must be configured separately if the application wants to export metrics and traces simultaneously.

## Two Pipelines with Different Responsibilities

### The Metrics Pipeline

Metrics are measurements aggregated by metric name and attributes. For example:

- Counter counts completed requests.
- Gauge observes open connections.
- Timer records request duration.
- DistributionSummary records payload size distribution.

Micrometer manages meters in a **MeterRegistry**. With OTLP, the registry converts measurements into metric data structures and sends them on an export schedule. A metric data point typically has a name, description, unit, attributes, timestamp, and corresponding value or aggregation.

Metrics are suited to answering questions such as:

- What is the request rate per second?
- Is the error rate rising or falling?
- What was the service's p95 latency over the last few minutes?
- How many connections are currently in use?
- Within what range do payload sizes typically fall?

### The Traces Pipeline

A trace describes a single specific execution. A trace can contain many spans; each span has a trace ID, span ID, parent span ID, start time, duration, attributes, events, and status.

Traces are suited to answering:

- Which services did a specific request pass through?
- Was time spent in a database call or an HTTP call?
- Which span threw an exception?
- What path and parent-child relationships did a slow request have?

Trace exporters typically batch completed spans and send them to a collector or backend. Batch, queue, timeout, and sampling settings belong to the trace pipeline. These are distinct concepts from the step interval and aggregation temporality of a metrics registry.

### Comparison Table

| Aspect | Metrics via OTLP registry | Traces via OTLP exporter |
|---|---|---|
| Common instrumentation API | MeterRegistry, Counter, Gauge, Timer, DistributionSummary | ObservationRegistry, Tracer, Span, and tracing instrumentation |
| Exporting component | OtlpMeterRegistry | OpenTelemetry SDK span exporter or Spring Boot-managed tracing config |
| Sent data | Metric, data point, attributes, aggregation | ResourceSpans, Span, trace/span ID, parent, events, status |
| Collection mechanism | Registry reads meters and exports per step/interval | Spans are sent after completion, usually via batch processor |
| Timing settings | Step, temporality, histograms, and metrics send timeout | Sampling, batch delay, queue, batch size, and span export timeout |
| OTLP/HTTP endpoint | /v1/metrics | /v1/traces |
| Effect of trace sampling | Not governed by trace sampling | Can be kept or dropped by sampling |
| Primary question | At what level is the system operating? | How did a single specific execution unfold? |

## Configuring Metrics Export with Micrometer OTLP Registry

### Dependency for Metrics

In a Spring Boot project using Gradle, the dependency typically looks like:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-otlp")
}
~~~

Spring Boot dependency management should manage Micrometer versions compatible with the Boot version in use. Avoid pairing Micrometer versions from different generations without explicit intent.

If the application does not use Spring Boot auto-configuration, you can create and manage OtlpMeterRegistry manually using OtlpConfig and a Clock. When creating the registry manually, the application must manage its lifecycle, shutdown, and resource closing.

### Configuring the Metrics Endpoint

With Spring Boot supporting OTLP metrics export, configuration can be placed in application.yml:

~~~yaml
management:
  otlp:
    metrics:
      export:
        url: http://otel-collector:4318/v1/metrics
        step: 30s
        resource-attributes:
          service.name: checkout-service
          service.namespace: commerce
          deployment.environment.name: production
~~~

Exact properties and property names can change across Spring Boot versions. Check the reference documentation for your project's version before applying. The URL in the example uses OTLP/HTTP and the Collector's metrics endpoint.

step determines the interval at which the registry collects and exports data. It is not the trace exporter's batch interval, nor is it a Prometheus scrape interval. If step is 30 seconds, metric data is published at the registry's intervals; the backend receives data on that cadence.

Micrometer's OTLP registry typically uses OTLP/HTTP with protobuf. The HTTP metrics endpoint usually ends with /v1/metrics on the OTLP/HTTP port, commonly 4318. Do not point the HTTP registry at gRPC port 4317 if the Collector only exposes OTLP/gRPC on that port.

### Registering Meters Normally

Instrumentation code continues using the Micrometer API:

~~~java
@Component
public class CheckoutMetrics {

    private final Counter completed;
    private final Timer paymentDuration;

    public CheckoutMetrics(MeterRegistry registry) {
        this.completed = Counter.builder("checkout.orders.completed")
            .description("Number of completed orders")
            .baseUnit("orders")
            .register(registry);

        this.paymentDuration = Timer.builder("checkout.payment.duration")
            .description("Payment processing duration")
            .register(registry);
    }

    public void orderCompleted() {
        completed.increment();
    }

    public void recordPayment(Runnable action) {
        paymentDuration.record(action);
    }
}
~~~

Business components depend only on MeterRegistry. The registry configured by Spring Boot determines how data is exported. When using the OTLP registry, meters are converted to metric data; when using another registry, the same instrumentation maps according to that backend's conventions.

You do not need to create a separate Counter just for OTLP. Avoid recording the same event into multiple parallel meters unless there are distinct analytical requirements.

## Configuring Trace Export over OTLP

### Dependencies for Tracing

In Spring Boot, tracing built on Micrometer Tracing and bridged to OpenTelemetry can use the following dependencies:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
~~~

This set of dependencies serves the trace pipeline. It does not replace micrometer-registry-otlp when the application also needs to export metrics via OTLP.

Spring Boot can auto-configure the Tracer, OpenTelemetry SDK, and exporter when the classpath and properties match. Auto-configuration details and property names depend on the Boot version. For applications managing the OpenTelemetry SDK directly, create the span exporter, batch span processor, and tracer provider with their own lifecycle.

### Configuring the Traces Endpoint

Example Spring Boot configuration supporting OTLP tracing:

~~~yaml
management:
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
  tracing:
    sampling:
      probability: 0.1
~~~

endpoint specifies where spans are sent. sampling.probability controls the fraction of traces sampled under the corresponding sampler configuration. Sampling affects trace export volume; it does not mean metrics are also sent at that same fraction.

Do not set the trace endpoint to /v1/metrics, and do not set the metrics endpoint to /v1/traces. The two paths accept different payload schemas. If using OTLP/gRPC instead of OTLP/HTTP, configure both the exporter and the Collector for the same transport; do not merely change the port in an HTTP URL.

### Creating Spans via Instrumentation

Once tracing is configured, spans can be created manually or through Observation instrumentation. Example using Tracer with the Micrometer Tracing API:

~~~java
@Service
public class PaymentProcessor {

    private final Tracer tracer;

    public PaymentProcessor(Tracer tracer) {
        this.tracer = tracer;
    }

    public void process() {
        Span span = tracer.nextSpan().name("payment.process").start();
        try (Tracer.SpanInScope scope = tracer.withSpan(span)) {
            callPaymentGateway();
        } catch (RuntimeException ex) {
            span.error(ex);
            throw ex;
        } finally {
            span.end();
        }
    }

    private void callPaymentGateway() {
        // Call payment gateway.
    }
}
~~~

This snippet illustrates the span lifecycle: create, place in scope so context propagates during processing, record errors if any, and end the span. The exporter sends spans after they end via batching.

In Spring Boot applications, prefer automatic instrumentation or the Observation API where appropriate so context propagation and parent-child relationships are preserved across calls. Do not create manual spans for every small operation if automatic instrumentation already creates equivalent spans.

## OTLP Endpoints and Transports

### OTLP/HTTP

OTLP/HTTP commonly uses port 4318. Standard signal paths:

| Signal | HTTP path |
|---|---|
| Metrics | /v1/metrics |
| Traces | /v1/traces |
| Logs | /v1/logs |

Each endpoint receives payloads matching its signal schema. The metrics registry sends metric data to /v1/metrics; the trace exporter sends span data to /v1/traces.

### OTLP/gRPC

OTLP/gRPC commonly uses port 4317. gRPC exporters send requests to OTLP protocol services/methods rather than using HTTP paths /v1/metrics or /v1/traces as in HTTP transport.

Some exporters and registries support only one specific transport. The Micrometer OTLP registry must be configured according to the transport its implementation supports; do not assume every component with OTLP in its name supports both HTTP and gRPC.

### Avoiding Port and Path Confusion

Common configuration mistakes:

- Sending HTTP protobuf to the gRPC port.
- Sending trace payloads to the metrics endpoint.
- Sending metric payloads to the traces endpoint.
- Configuring an exporter to use TLS while the Collector accepts only plaintext, or vice versa.
- Reaching an internal Collector endpoint from another container while pointing to localhost.
- Omitting /v1/metrics or /v1/traces when the exporter expects a full endpoint URL.

Verify transport, host, port, TLS, path, and authentication headers on both the sender and the Collector.

## Configuring the OpenTelemetry Collector to Receive Both Metrics and Traces

The Collector can expose both OTLP/gRPC and OTLP/HTTP:

~~~yaml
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
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

The example uses the debug exporter to illustrate data received by the Collector. In production, replace with exporters suited to your deployed metrics backend and traces backend.

The Collector has a single OTLP receiver yet defines two independent pipelines:

- The metrics pipeline processes metric data.
- The traces pipeline processes span data.

Receivers and some processors can be shared, but each pipeline must still declare its respective target exporters. The Collector receiving metrics does not prove the traces pipeline is configured; likewise, traces flowing through the Collector do not prove the metrics exporter is sending data.

If the metrics and traces backends differ, configure each pipeline's exporter for its target backend. Also verify the Collector has enabled the right receiver protocols, ports, and network interfaces.

## Resource Attributes and Metric Tags Are Not the Same

### Resource Attributes Describe the Source

Resource attributes identify the entity emitting telemetry, for example:

- service.name: service name.
- service.namespace: service namespace.
- service.instance.id: instance identifier.
- deployment.environment.name: deployment environment.

These attributes attach to the resource in OTLP and apply across metrics or spans emitted from that same resource.

### Meter Tags Describe Measurement Dimensions

Micrometer tags become attributes attached to a meter or data point. Example:

~~~java
Counter.builder("checkout.orders.completed")
    .tag("payment_method", "card")
    .tag("outcome", "success")
    .register(registry);
~~~

payment_method and outcome describe classification dimensions of order counts. They do not replace service.name or service.instance.id.

Do not put trace_id, span_id, request ID, or user ID into metric tags. Those values usually have very high cardinality. If you need to link a metric to a trace, use exemplars when supported and configured by the registry/backend, or use correlation IDs in log/trace context.

### Configuring Resource for Metrics Does Not Automatically Configure Resource for Traces

The metrics registry and the OpenTelemetry SDK trace exporter can have separate resource configurations. Setting service.name in metrics resource attributes does not guarantee the span exporter receives the same value. Configure resource identity consistently across both pipelines or use the framework's shared auto-configuration if supported by your version.

If metrics show the service as checkout-service while traces show a different service or omit service.name, correlation queries and navigation in the backend will be hard to use.

## Metrics Temporality vs. Trace Batching

### Metrics: Step and Aggregation Temporality

OTLP metrics can represent data with cumulative or delta aggregation temporality. Cumulative carries the accumulated value from the series start; delta carries the change within a collection interval.

Micrometer's OTLP registry has configuration for aggregation temporality and step interval. Default values depend on registry version and configuration. Check OtlpConfig or the corresponding properties for your version and confirm the Collector/backend understands that temporality.

Do not assume every OTLP backend handles delta and cumulative identically. If a pipeline converts temporality, verify reset rules, start timestamps, and how the backend computes rates or aggregations.

### Traces: Batching and Sampling

The trace exporter does not use step to accumulate count/sum. Spans are created while an operation runs, then ended and handed to the exporter. The batch span processor groups multiple spans before sending to reduce overhead.

Tracing configurations commonly involve:

- Sampling probability or sampler policy.
- Batch schedule delay.
- Maximum batch size.
- Queue capacity.
- Export timeout and retry behavior.
- Resource attributes and propagation format.

Do not use the metrics registry's step to control when spans are sent. Do not use trace sampling probability to explain why a Counter or Timer is missing data.

### Metrics Are Not Dropped by Trace Sampling

Metrics are typically aggregate measurements exported on the registry's schedule. Trace sampling may retain only a subset of requests to cut trace storage costs, yet that does not mean only traced requests are counted in a Counter or Timer.

When shared Observation instrumentation creates both metrics and spans, the metrics handler and tracing handler still have separate processing configurations. Distinguish tracing sampling from how meters record and export data.

## Combining Metrics and Traces to Investigate Incidents

Metrics show that an issue is occurring at the service or request-group level. Traces let you drill into a specific execution.

An investigation workflow typically follows:

1. Metrics dashboards detect elevated p95 latency or error rate.
2. Narrow down the anomalous service, operation, region, or outcome.
3. Use the trace backend to find traces matching that time window and service.
4. Open a slow trace to pinpoint the span consuming time or raising an error.
5. Cross-reference logs carrying the trace ID/span ID if event details are needed.
6. After remediation, monitor metrics to confirm the trend returns to normal.

Do not turn trace IDs into metric tags to create links. Doing so can create a time series per trace. Use exemplars or the backend's metrics-traces linking features when supported; otherwise, rely on logs and trace context.

Note also that metrics and traces may arrive at the backend at different times. Metrics export per step; traces export via batching and sampling. When investigating a narrow time window, export latency and retention differences between backends can cause data not to appear simultaneously.

## Testing the Two Configurations Separately

### Testing the Metrics Registry

You can test MeterRegistry and the metrics endpoint:

- Meters are registered with the right name, unit, and tags.
- Counters increment properly after events.
- Timers record count and total time.
- OTLP registry sends requests to /v1/metrics.
- Resource attributes and metric attributes are exported properly.
- Temporality, step, and histograms are received by the backend as expected.
- Metrics connection errors are logged or observed through suitable health/diagnostic signals.

Use a test registry or mock HTTP sender in tests to inspect payloads if needed. Do not verify only that the application starts up; the registry may still fail to send data if the endpoint or transport is wrong.

### Testing the Trace Exporter

The trace pipeline requires different tests:

- Instrumentation creates spans with the right names and attributes.
- Parent-child relationships and context propagation are preserved across calls.
- Spans are ended even when exceptions occur.
- The sampler keeps or drops spans according to policy.
- The batch processor sends spans to /v1/traces.
- Span resource attributes and statuses are received by the backend.
- Queues, timeouts, and exporter failures are handled as configured.

A test verifying a Counter appears at the metrics endpoint does not prove the trace exporter works. A test seeing spans in the Collector does not prove the OTLP metrics registry is sending data.

### Checking the Collector and Backend

At the integration layer, verify both pipelines:

| Check | Metrics | Traces |
|---|---|---|
| Receiver gets right signal | Metric data points present | Spans present |
| Resource identity | service.name, instance, environment | service.name, instance, environment |
| Attributes | Meter tags/data point attributes | Span attributes |
| Routing | Metrics pipeline | Traces pipeline |
| Target exporter | Metrics backend | Traces backend |
| Send errors | Registry/metric exporter | Span exporter/batch processor |

Have an end-to-end test that sends at least one metric and one span through the Collector, then verifies they reach their respective backends or test exporters.

## Common Mistakes

**Adding only micrometer-registry-otlp and expecting traces.** That dependency is for metrics. Traces require Micrometer Tracing/OpenTelemetry and the corresponding trace exporter.

**Configuring only the trace endpoint and expecting Counters to be sent.** A trace exporter does not replace MeterRegistry. Configure the OTLP metrics registry separately.

**Sharing /v1/metrics and /v1/traces endpoints.** The two signals have separate payloads and paths. Configuring the wrong path causes the Collector to reject requests or miss expected data.

**Confusing OTLP/HTTP with OTLP/gRPC.** Ports, transports, and endpoint configuration differ. Align the exporter and Collector.

**Using metrics step to configure span batching.** Step belongs to the metrics registry; batch delay and queue belong to the trace processor.

**Thinking trace sampling reduces Counter values.** Sampling controls which spans are retained. Metrics are recorded separately by instrumentation and the registry.

**Assuming metrics resource attributes automatically apply to traces.** The two pipelines may have separate resource configurations. Verify service.name on both signals.

**Putting trace IDs in metric tags.** Cardinality explodes. Use exemplars or log/trace correlation.

**Assuming the Collector has one shared pipeline for all signals.** Receivers can be shared, but metrics and traces pipelines need processors/exporters configured per data type.

**Testing only one signal.** Metrics and traces have separate dependencies, endpoints, lifecycles, and export errors. Test both independently and end-to-end.

## Implementation Checklist for OTLP Metrics and Traces

Before deploying, verify:

1. Does the application have the micrometer-registry-otlp dependency if metrics export is needed?
2. Does the application have the Micrometer Tracing/OpenTelemetry bridge and OTLP trace exporter if trace export is needed?
3. Does the metrics endpoint use /v1/metrics and the trace endpoint use /v1/traces?
4. Do the exporter and Collector share the same HTTP or gRPC transport?
5. Has the Collector enabled receivers and separate pipelines for metrics and traces?
6. Are resource attributes, especially service.name, consistent across both signals?
7. Are metric tags low-cardinality and free of trace IDs?
8. Are metrics step and temporality compatible with the backend?
9. Are trace sampling, batching, queues, and timeouts suited to load?
10. Is metric export interval distinguished from trace batch schedule?
11. Do tests verify metrics and traces separately?
12. Do end-to-end tests verify both signals flow through the Collector to the right backends?

## Conclusion

OTLP is a shared transport protocol for multiple telemetry types, yet metrics and traces remain two distinct pipelines. Micrometer's OTLP registry exports meter data from MeterRegistry to the metrics endpoint; the trace exporter sends spans created by Micrometer Tracing/OpenTelemetry to the traces endpoint.

Configure dependencies, endpoints, transport, and lifecycle separately for each signal. Metrics require attention to step, aggregation temporality, meter tags, and histograms; traces require attention to sampling, span context, batch processors, and queues. The Collector can receive both, but must route them through the appropriate metrics and traces pipelines. Testing both signals independently and then end-to-end ensures the observability system works completely.
