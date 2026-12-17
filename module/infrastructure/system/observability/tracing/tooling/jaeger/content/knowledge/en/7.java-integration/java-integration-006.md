# Micrometer Tracing OpenTelemetry Bridge and the Role of the OTLP Exporter

## Objectives

In Java applications, Micrometer Observation provides a unified API to record application operations, and Micrometer Tracing provides a tracing facade. When using OpenTelemetry as the tracer implementation, the `micrometer-tracing-bridge-otel` bridge translates Micrometer operations to OpenTelemetry. The OTLP exporter then packages spans and sends them over the network to Jaeger v2 or an OTLP-capable OpenTelemetry Collector.

These three components have distinct responsibilities:

- **Micrometer Observation/Tracing:** where the application creates observations and spans, managing context, parent-child relationships, and metadata.
- **OpenTelemetry bridge:** implements the Micrometer facade using the OpenTelemetry API/SDK so the application continues using Micrometer APIs.
- **OTLP exporter:** transports spans processed by the SDK to a receiver via OTLP/HTTP or OTLP/gRPC.

The bridge does not send data over the network. The exporter does not automatically create business observations. Jaeger v2 does not replace in-application instrumentation; it receives, processes, stores, and serves queries for traces sent by the application.

After this lesson, you will be able to:

- Explain the path from Micrometer Observation to the OpenTelemetry SDK and OTLP exporter.
- Select appropriate dependencies for Spring Boot 3.5 or Spring Boot 4.x.
- Configure OTLP/HTTP or OTLP/gRPC endpoints to send traces to Jaeger v2.
- Create custom observations and propagate context across service calls.
- Understand sampling, batch queues, resource attributes, and log correlation.
- Verify traces in the Jaeger UI and diagnose errors when the application fails to export spans.

## Integration Architecture

```mermaid
flowchart LR
    A[HTTP request / Java business logic] --> B[Micrometer ObservationRegistry]
    B --> C[TracingAwareMeterObservationHandler]
    C --> D[Micrometer Tracing API]
    D --> E[micrometer-tracing-bridge-otel]
    E --> F[OpenTelemetry SDK]
    F --> G[Sampler and BatchSpanProcessor]
    G --> H[OTLP HTTP or gRPC exporter]
    H -->|OTLP| I[Jaeger v2 receiver]
    I --> J[Collector traces pipeline]
    J --> K[(Trace storage)]
    K --> L[Jaeger Query and UI]
```

Spring Boot automatically configures `ObservationRegistry`, the handler connecting Observation to Tracing, and the OpenTelemetry SDK when the right dependencies are on the classpath. An observation created from an HTTP request or business code can become a span. The SDK applies sampling, places spans into a queue, and groups them into batches. The exporter sends batches to Jaeger v2's OTLP receiver. Jaeger continues processing spans through the traces pipeline and writes them into storage so the Query API and UI can search them.

It is important to distinguish two paths:

1. **Telemetry creation path:** Observation/Tracing API, bridge, and SDK create spans and context.
2. **Telemetry transport path:** Span processor and OTLP exporter send data to Jaeger.

If the application creates spans but the exporter is inactive, traces do not reach Jaeger. If the exporter sends successfully but the sampler drops the trace, no spans are selected for export. If Jaeger receives spans but the pipeline or storage encounters errors, data still may not appear in the UI.

## Role of Each Component

### Micrometer Observation and Micrometer Tracing

Micrometer Observation is an operation-level API. A single observation can provide both metrics and traces depending on registered handlers. In Spring Boot, HTTP server requests are typically instrumented automatically; business operations can be instrumented with `Observation` to add meaningful spans.

Micrometer Tracing is a facade for tracer implementations. It provides concepts such as `Tracer`, `Span`, `SpanInScope`, baggage, and context propagation. Applications can use this API without coupling tightly to a specific tracer library.

### `micrometer-tracing-bridge-otel`

The bridge maps Micrometer APIs to OpenTelemetry. When Spring Boot uses this bridge, the Observation handler creates spans via Micrometer Tracing while the underlying implementation is OpenTelemetry. As a result, Micrometer-integrated instrumentations can emit OpenTelemetry-compatible spans and leverage capabilities like samplers, context propagators, and SDK span processors.

The bridge is not an OTLP exporter and does not determine network endpoints. Adding only the bridge without an exporter or export configuration allows the application to create spans in-process without sending them to Jaeger.

### OpenTelemetry SDK and OTLP Exporter

The OpenTelemetry SDK manages span lifecycle, samplers, resources, context propagators, and span processors. The OTLP exporter receives batches of spans forwarded by the processor, serializes them according to the OpenTelemetry Protocol, and sends them to the receiver.

With OTLP/HTTP, the exporter sends traces to the receiver's HTTP endpoint, typically `http://jaeger:4318/v1/traces`. With OTLP/gRPC, the exporter connects to the gRPC receiver, typically `jaeger:4317`; do not append an HTTP path to the gRPC address.

The exporter can use HTTP or gRPC, supporting timeouts, compression, headers, and TLS. It is responsible for data transport, not trace storage or visualization. When the receiver returns errors, the exporter/SDK may retry per configured policy; if the queue fills up or deadlines expire, spans may be dropped.

## Selecting Dependencies by Spring Boot Version

Do not mix dependencies and property namespaces across major versions. Spring Boot 3.5 and Spring Boot 4.x package OpenTelemetry differently.

### Spring Boot 3.5

With Spring Boot 3.5, configuring Micrometer Tracing with OpenTelemetry and OTLP requires the following dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>

    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
```

Let Maven or Gradle use the corresponding Spring Boot dependency management/BOM rather than manually picking mismatched Micrometer and OpenTelemetry versions without checking the compatibility matrix. The bridge and exporter must be compatible with Spring Boot, Micrometer Tracing, and the OpenTelemetry SDK on the classpath.

### Spring Boot 4.x

Spring Boot 4.x provides the `org.springframework.boot:spring-boot-starter-opentelemetry` starter to integrate OpenTelemetry and OTLP. The starter manages most required dependencies and auto-configurations. Use the dependency management of the exact Boot 4.x version and avoid adding a redundant standalone bridge/exporter set if the starter already provides them.

Dependency example:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-opentelemetry</artifactId>
</dependency>
```

Web applications typically still need the Spring Boot web starter and Actuator depending on operational endpoint requirements. Inspect the dependency tree if multiple versions of `opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-exporter-otlp`, or multiple tracer implementations appear simultaneously.

## Configuring OTLP with Spring Boot 3.5

Spring Boot 3.5 uses the `management.otlp.tracing.*` namespace for the OTLP tracing exporter. The following example sends traces over OTLP/HTTP to Jaeger running on the same machine:

```yaml
spring:
  application:
    name: order-service

management:
  tracing:
    sampling:
      probability: 1.0
    propagation:
      type: w3c
  otlp:
    tracing:
      export:
        enabled: true
      endpoint: http://localhost:4318/v1/traces
      transport: http
      compression: gzip
      connect-timeout: 2s
      timeout: 10s
```

In this configuration:

- `management.tracing.sampling.probability` sets the sampling ratio. `1.0` is suitable for learning and verification as it keeps every trace in testing environments.
- `management.tracing.propagation.type` selects W3C Trace Context to propagate trace context over HTTP.
- `management.otlp.tracing.export.enabled` enables OTLP tracing export.
- `endpoint` is the HTTP API URL receiving traces; Jaeger OTLP/HTTP requires the `/v1/traces` path.
- `transport` selects the HTTP transport.
- `compression` enables gzip to reduce bytes transmitted over the network.
- `connect-timeout` bounds connection establishment time; `timeout` bounds export call duration.

When the application runs in Docker Compose on the same network as Jaeger, replace `localhost` with the service DNS name, such as `http://jaeger:4318/v1/traces`. When running in Kubernetes, use the DNS of the OTLP receiver Service in the cluster.

If you want to use OTLP/gRPC, choose `transport: grpc` and the corresponding gRPC endpoint, such as `http://localhost:4317`. Do not keep the `/v1/traces` HTTP path in the gRPC endpoint.

## Configuring OTLP with Spring Boot 4.x

Spring Boot 4.x uses the `management.opentelemetry.tracing.export.otlp.*` namespace. HTTP configuration example:

```yaml
spring:
  application:
    name: order-service

management:
  tracing:
    sampling:
      probability: 1.0
    propagation:
      type: w3c
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces
          transport: http
          compression: gzip
          connect-timeout: 2s
          timeout: 10s
          headers:
            X-Environment: local
```

Spring Boot 4.x also supports shared configuration across signals via `management.opentelemetry.otlp.*`. Trace-specific properties take higher precedence when set. With HTTP, the shared endpoint may have the `/v1/traces` signal path appended; the trace-specific endpoint is used as configured. Verify the final endpoint when switching between environment variables and properties to avoid duplicating paths.

OpenTelemetry environment variables supported by Spring Boot can map to properties. For example, `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` takes precedence over `OTEL_EXPORTER_OTLP_ENDPOINT`. The trace-specific endpoint is used as-is; the shared endpoint may have `/v1/traces` appended when using HTTP.

**Version note:** `management.otlp.tracing.*` is the Spring Boot 3.5 namespace. `management.opentelemetry.tracing.export.otlp.*` is the Spring Boot 4.x namespace. Do not copy YAML files verbatim between the two major versions without updating properties according to the corresponding documentation.

## Creating Observations in Java Code

Spring Boot automatically instruments many entry points such as HTTP server requests. To observe business operations, use `ObservationRegistry` instead of manually initializing the OpenTelemetry SDK in each class.

```java
package com.example.orders;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ObservationRegistry observationRegistry;

    public OrderService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public OrderResult placeOrder(String channel) {
        return Observation.createNotStarted(
                        "orders.place",
                        observationRegistry)
                .lowCardinalityKeyValue("order.channel", channel)
                .observe(() -> performOrder());
    }

    private OrderResult performOrder() {
        // Validate order, reserve inventory and request payment.
        return new OrderResult("accepted");
    }
}
```

When the observation opens and closes, the tracing handler creates the corresponding span. The span is typically a child of the active context, so an HTTP request to `placeOrder` can become the parent of the `orders.place` span.

Only put bounded-value fields into low-cardinality key-values, such as `order.channel=web` or `payment.method=card`. Do not use order IDs, customer IDs, emails, or URLs with query strings as low-cardinality tags because they can generate huge series/metadata counts. Identifying data needed for investigation should be evaluated separately, bounded, and handled per security policies.

If you need to create spans directly without metric observations, Micrometer Tracing provides the `Tracer` API. However, prefer Observation when an operation is useful for both metrics and tracing; only use the low-level span API when specific span control is required.

## Propagating Context Across HTTP and Other Services

A trace only links services together if trace context is transmitted across network boundaries. W3C Trace Context uses the `traceparent` header and optionally `tracestate`. Micrometer/OpenTelemetry extracts context on incoming requests and injects context into outgoing requests.

With Spring Boot, use auto-configured builders such as `RestClient.Builder`, `WebClient.Builder`, or `RestTemplateBuilder` to construct HTTP clients. These builders are integrated with Observation and tracing instrumentation.

`RestClient` example:

```java
@Service
public class InventoryClient {

    private final RestClient restClient;

    public InventoryClient(RestClient.Builder builder) {
        this.restClient = builder
                .baseUrl("http://inventory-service")
                .build();
    }

    public InventoryItem findItem(String sku) {
        return restClient.get()
                .uri("/items/{sku}", sku)
                .retrieve()
                .body(InventoryItem.class);
    }
}
```

Builders configured by Spring Boot can attach observations and inject trace context into outbound requests. If you create an HTTP client via a constructor or non-auto-configured builder, trace context propagation may not work. In that case, add appropriate instrumentation or use a managed builder.

In a multi-service system, verify both sides: the calling service creates a client span and sends `traceparent`; the receiving service extracts context and creates a server span within the same Trace ID. If each service starts an independent root trace, inspect propagation headers, client instrumentation, and server instrumentation.

## Sampling and Export Queues

By default, Spring Boot samples only a fraction of requests to avoid overloading the backend; current documentation describes a default of 10%. In local environments, you can set probability `1.0` to observe every trace. In production, choose a rate based on throughput, storage cost, SLO requirements, and investigation needs.

With OpenTelemetry, samplers can be always-on, always-off, trace-id-ratio, or parent-based. A parent-based sampler keeps decisions consistent across services when receiving a sampled parent context. If parent context is missing, each service decides independently using its root sampler.

The OpenTelemetry SDK uses BatchSpanProcessor to batch spans before invoking the exporter. Queues and batches have limits; if the exporter is slower than span creation, the queue can fill up and new spans can be dropped. Spring Boot 4.x allows configuring properties such as `management.opentelemetry.tracing.export.max-queue-size`, `max-batch-size`, `schedule-delay`, and `timeout`. Batch size must be less than or equal to queue size.

Parameters to monitor:

| Parameter | Effect | When to Adjust |
|---|---|---|
| Sampling probability | Fraction of traces retained from the start | Balance investigation capability against traffic and cost |
| Export timeout | Maximum duration for one export call | When network or receiver has high latency |
| Connect timeout | Time to establish connection | When DNS/TLS/network handshake may be slow |
| Max queue size | Maximum spans waiting for export | When short bursts occur and queue frequently fills |
| Max batch size | Maximum spans in one export batch | When balancing request overhead and payload size |
| Schedule delay | Interval between batch exports | When balancing telemetry latency and overhead |

Increasing the queue only absorbs temporary bursts. If the exporter or Jaeger cannot keep up over long periods, the queue will still fill up. Measure dropped spans, export latency, receiver errors, and storage write latency before increasing limits.

## Role of the OTLP Exporter in Jaeger v2 Architecture

Jaeger v2 ingests OpenTelemetry data through its OTLP receiver. Java applications do not need a Jaeger-specific exporter; they only need to send valid OTLP. This makes it possible to swap backends or insert a Collector gateway without changing instrumentation APIs in the application.

A possible path looks like:

```text
Java application
  Micrometer Observation
    -> Micrometer Tracing
      -> OpenTelemetry bridge and SDK
        -> OTLP exporter
          -> Jaeger v2 OTLP receiver
            -> processors
              -> storage exporter
                -> trace storage
                  -> Jaeger Query/UI
```

The application's OTLP exporter and Jaeger's `jaeger_storage_exporter` are two different exporters in two separate processes:

| Exporter | Where It Runs | Input Data | Destination |
|---|---|---|---|
| OpenTelemetry OTLP exporter | Inside the Java application | Spans from SDK span processor | Jaeger or Collector OTLP receiver |
| `jaeger_storage_exporter` | Inside the Jaeger v2 pipeline | Spans received and processed in the Collector | Jaeger storage backend |

Do not configure a Java application to send directly to the storage backend. The application sends OTLP to the receiver; the Jaeger pipeline is responsible for writing to storage. Likewise, do not add `jaeger_storage_exporter` as a dependency in a Java application.

Jaeger stores traces; it does not automatically store all telemetry types. Having Micrometer metrics in an application does not mean metrics will appear in Jaeger. Configure a separate metrics registry and metrics backend if metric observability is needed.

## Verifying Traces in Jaeger

After Jaeger v2 is running with the OTLP receiver and the Java application starts:

1. Confirm the application has a clear `service.name`, such as `order-service`.
2. Send an HTTP request that triggers automatic observation.
3. Invoke a business operation with a custom observation.
4. If there is a downstream service, confirm the HTTP client was built from an auto-configured builder.
5. Open the Jaeger UI and select the `order-service` service.
6. Search for traces within the time window when the request was sent.
7. Open a trace and inspect the Trace ID, parent-child spans, operation names, and attributes.
8. Correlate Trace ID/Span ID in log correlation if a logging pattern is enabled.

The expected outcome is a trace containing an HTTP server span at entry, the business span `orders.place`, and client/server spans of dependencies if instrumented. Spans belonging to the same request must share the same Trace ID and proper parent relationships.

If traces do not appear, check `service.name`, sampling probability, OTLP endpoint, protocol, Jaeger receiver logs, and query time range in the UI. While learning, you can enable 100% sampling to rule out requests being dropped by the sampler.

## Diagnosing Java Integration Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| App runs but Jaeger has no service | Missing bridge/exporter or OTLP export disabled | Check dependency tree, auto-configuration, and exporter logs |
| Logs exist but no spans | Code does not create Observation or instrumentation inactive | Check `ObservationRegistry`, handlers, and Actuator dependency |
| Only a subset of requests visible | Low sampling or some operations uninstrumented | Check sampling probability and where spans are created |
| Each service has a different Trace ID | Context propagation not working | Check `traceparent`, HTTP client builder, and server instrumentation |
| Export connection refused | Wrong endpoint, port, or Jaeger receiver not listening | Check OTLP HTTP 4318/gRPC 4317 and bind address |
| HTTP 404 from receiver | Wrong endpoint path | For OTLP/HTTP traces, verify `/v1/traces` |
| gRPC protocol error | SDK set to HTTP but sending to gRPC port or vice versa | Align transport and port |
| Export timeout or queue full | Jaeger/network/storage slower than span creation rate | Check exporter timeout, queue usage, receiver errors, and storage latency |
| Spans missing in tests | Reporting component not auto-configured in `@SpringBootTest` | Use appropriate test configuration or test against a running app |
| Traces present but missing attributes | Attribute limits, filters, or code not attaching tags | Check span limits and Observation key-values |

### Isolation Workflow

1. Inspect the dependency tree to confirm only one compatible tracer implementation and OTLP exporter exist.
2. Check startup logs to confirm auto-configuration created the OpenTelemetry SDK and exporter.
3. Verify whether the sampler selects the request.
4. Check SDK exporter endpoint, transport, timeout, and TLS.
5. Confirm the Jaeger receiver receives the OTLP request.
6. Check Jaeger pipeline processors and storage exporter.
7. Search for traces by the right service and time range in the Query UI.
8. If traces are disconnected across services, inspect propagation headers and HTTP client builders.

Do not add the Java agent, manual OpenTelemetry SDK, and Micrometer bridge together without clearly designing instrumentation ownership. Two auto-instrumentation mechanisms can create duplicate spans or multiple tracer providers. Pick one primary instrumentation path, then add manual instrumentation for uncovered operations.

## Hands-on Exercises

### Exercise 1: Integrate Spring Boot with Jaeger v2

1. Create a Spring Boot 3.5 or 4.x application with a simple HTTP endpoint.
2. Add the Micrometer/OpenTelemetry dependencies matching the major version.
3. Configure Jaeger v2 to receive OTLP/HTTP on `4318`.
4. Configure 100% sampling locally and the `/v1/traces` endpoint.
5. Start the application, send a request, and find the service in Jaeger UI.
6. Note the Trace ID and inspect the automatically created server span.

### Exercise 2: Create a Business Observation

1. Add a custom observation `orders.place` to the service.
2. Attach a low-cardinality key-value such as `order.channel=web`.
3. Send a request and verify the business span appears underneath the HTTP server span.
4. Compare traces before and after adding the observation.

### Exercise 3: Propagate Traces Over HTTP

1. Create a dependent service such as `inventory-service`.
2. Use `RestClient.Builder` or `WebClient.Builder` auto-configured by Spring Boot.
3. Send a request through the dependent service.
4. Inspect the `traceparent` header and the client/server spans.
5. Create an uninstrumented client in a test setup to observe a broken trace, then switch back to the managed builder.

### Exercise 4: Experiment with Sampling and Exporter Queue

1. Send multiple requests with 100% sampling.
2. Lower sampling to a small percentage and compare trace counts in Jaeger.
3. Try adjusting batch size and queue within reasonable limits.
4. Slow down or temporarily stop the receiver locally.
5. Observe export timeouts, queue usage, and error logs.
6. Restore the receiver and confirm new requests resume exporting.

## Checklist Before Moving to Shared Environments

- [ ] Correct dependencies selected for the Spring Boot major version.
- [ ] Only one primary tracer implementation for the application.
- [ ] Micrometer Observation/Tracing bridge creates spans as expected.
- [ ] OTLP exporter configured with proper endpoint, transport, timeout, and compression.
- [ ] `service.name` and resource attributes stable across replicas.
- [ ] Sampling matches traffic and investigation requirements.
- [ ] Queue and batch sufficient for bursts while staying within memory budget.
- [ ] HTTP clients use builders with context propagation.
- [ ] Jaeger v2 receiver, pipeline, and storage backend receive traces.
- [ ] Query UI finds traces and logs can correlate Trace ID/Span ID.
- [ ] No tokens, personal data, or sensitive payloads added to span attributes/baggage.
- [ ] Graceful shutdown tested so pending batches have a chance to flush.

## Key Takeaway

Micrometer Observation/Tracing is the API used by the application; `micrometer-tracing-bridge-otel` translates that API to OpenTelemetry; the OpenTelemetry SDK manages samplers, context, and batches; the OTLP exporter transports spans to Jaeger v2. Jaeger ingests OTLP and uses its own pipeline and storage exporter to persist traces. When data is missing, trace each stage from Observation, bridge, SDK, exporter, receiver, to storage and the Query UI.

## References

- [Spring Boot 3.5 Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html) — Micrometer bridge dependencies, OTLP exporter, sampling, and propagation.
- [Spring Boot 3.5 Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/) — `management.otlp.tracing.*` configuration.
- [Spring Boot 4.2 Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html) — OpenTelemetry starter and OTLP export configuration in Boot 4.x.
- [Spring Boot 4.2 Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — OTLP endpoint, headers, compression, and environment variable mapping.
- [Micrometer Tracing Reference](https://docs.micrometer.io/tracing/reference/) — Tracer API, Observation integration, and bridge implementations.
- [OpenTelemetry OTLP Exporter Specification](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) — endpoint, protocol, timeout, retry, and compression.
- [Jaeger v2 Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/) — receiver configuration and sending traces via OTLP to Jaeger.
