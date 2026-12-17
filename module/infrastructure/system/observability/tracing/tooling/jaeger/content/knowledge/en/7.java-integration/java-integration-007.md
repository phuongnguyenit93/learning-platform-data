# Distinguishing Spring Boot Configuration, SDK Configuration, and Jaeger Configuration

## Objectives and Context

A Java application can generate traces using automatic instrumentation, OpenTelemetry APIs, or Spring Boot's built-in observability mechanism. After creating spans, the application needs an SDK to apply resources, samplers, batch processors, and exporters. Jaeger v2 ingests traces via OTLP, runs a processing pipeline, writes data to storage, and provides a query API along with the Jaeger UI.

These three configuration layers are related, yet each has a distinct scope:

1. **Spring Boot configuration** controls how Spring Boot enables tracing, integrates Micrometer Observation/Tracing, and configures samplers and exporters via `application.yml`.
2. **OpenTelemetry SDK configuration** controls how the SDK inside the Java process creates resources, performs sampling, processes spans, propagates context, and exports OTLP. The SDK can be configured by the Java agent, Spring Boot starter, OpenTelemetry Spring Boot starter, environment variables, system properties, or code.
3. **Jaeger configuration** controls the backend: OTLP receiver, Collector pipeline, storage, query/UI, and Jaeger extensions.

Understanding the boundaries accurately helps prevent issues such as an application creating two traces for the same request, the exporter sending to the wrong endpoint, inconsistent service names, or Jaeger receiving data without storing/querying it as expected. This lesson belongs to the `OBSERVABILITY_TRACING_TOOLING_JAEGER` module and focuses on Jaeger v2 as the distributed tracing backend for Java and Spring Boot applications.

## Responsibility Map of the Three Layers

| Layer | What Does It Configure? | Examples | Common Configuration Locations |
|---|---|---|---|
| Spring Boot | Observation, Micrometer Tracing, sampling, auto-configured OTLP exporter, log correlation | `management.tracing.sampling.probability`, `management.opentelemetry.tracing.export.otlp.endpoint` | `application.yml`, profiles, ConfigMap, or environment via property binding |
| OpenTelemetry SDK | Resource, sampler, propagator, span processor, exporter, span limits | `OTEL_SERVICE_NAME`, `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, `OTEL_BSP_MAX_QUEUE_SIZE` | Environment, JVM `-D` system properties, Java agent, starter, SDK code |
| Jaeger v2 | Receiver, processor pipeline, storage exporter/backend, query service, UI, and extensions | `receivers.otlp`, `jaeger_storage`, `jaeger_query`, `service.pipelines` | Jaeger YAML configuration file or supported built-in configs/overrides |

Overall data flow:

```mermaid
flowchart LR
    APP[Spring Boot / Java application] --> INST[Instrumentation / Micrometer Observation]
    INST --> API[OpenTelemetry API]
    API --> SDK[OpenTelemetry SDK]
    SDK -->|OTLP gRPC or HTTP| R[Jaeger v2 OTLP receiver]
    R --> P[Jaeger Collector pipeline]
    P --> E[Jaeger storage exporter]
    E --> DB[(Trace storage)]
    DB --> Q[Jaeger query]
    Q --> UI[Jaeger UI]
```

Spring Boot and the OpenTelemetry SDK reside inside the application process. Jaeger runs in a separate backend process. The SDK decides which spans are created and sent; Jaeger decides how data is received, processed, stored, and queried.

## Spring Boot Layer: Framework and Micrometer Configuration

Spring Boot provides observability through Micrometer Observation and Micrometer Tracing. Observation is the abstraction used by Spring and integrated libraries to record operations. When tracing is enabled, an Observation can be converted into a span and exported via the configured tracer implementation.

In current Spring Boot versions, one option is using OpenTelemetry with OTLP via the `org.springframework.boot:spring-boot-starter-opentelemetry` dependency. Spring Boot auto-configures Micrometer Tracing and the OpenTelemetry SDK, then sends traces over OTLP. Properties under `management.opentelemetry.tracing.export.otlp.*` control the exporter; `management.tracing.sampling.probability` controls the sampling rate. Starter names and properties may differ across Spring Boot lines, so use the BOM and documentation for your application's exact version.

Example `application.yml` for a Spring Boot application sending traces to Jaeger running on the same host:

```yaml
spring:
  application:
    name: checkout-service

management:
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces
```

In this example:

- `spring.application.name` sets the logical name of the application; confirm that the emitted resource has `service.name=checkout-service` when inspecting traces.
- `management.tracing.sampling.probability: 1.0` keeps all traces in testing environments. Spring Boot defaults to 10% sampling to limit backend load.
- `management.opentelemetry.tracing.export.otlp.endpoint` points the exporter to Jaeger's OTLP/HTTP receiver. If using gRPC, select the matching transport and endpoint per the documentation of the Spring Boot version in use.
- Properties under `management.*` are bound by Spring Boot and used during auto-configuration; they are not Jaeger server YAML settings.

In production, 100% sampling is not always necessary. Select a rate based on traffic, storage costs, SLOs, and error trace retention needs. When using OpenTelemetry, Spring Boot also supports selecting a sampler via `management.opentelemetry.tracing.sampler`, such as `parent-based-trace-id-ratio` or `always-on` as needed.

### Instrumentation and Context Propagation in Spring Boot

Spring Boot can automatically create Observations for HTTP servers, clients, and framework integrations. To ensure trace context propagates across HTTP calls, use auto-configured builders such as `RestClient.Builder` or `WebClient.Builder`. If you instantiate clients manually bypassing integrated builders, automatic instrumentation and propagation may not work.

Example creating a `RestClient` from a Spring-injected builder:

```java
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
class InventoryClient {

    private final RestClient restClient;

    InventoryClient(RestClient.Builder builder) {
        this.restClient = builder
                .baseUrl("http://inventory-service")
                .build();
    }

    InventoryResponse getInventory(String sku) {
        return restClient.get()
                .uri("/inventory/{sku}", sku)
                .retrieve()
                .body(InventoryResponse.class);
    }
}
```

Builders auto-configured by Spring can add observations and propagation for outbound calls. Verify whether the HTTP, messaging, and database libraries used by the application are instrumented; not every manually instantiated client propagates context automatically.

### Creating Business Spans via Observation

In applications following the Spring Boot/Micrometer model, prefer the Observation API to instrument business operations. Example:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
class CheckoutService {

    private final ObservationRegistry registry;

    CheckoutService(ObservationRegistry registry) {
        this.registry = registry;
    }

    void validateCart() {
        Observation.createNotStarted("checkout.validate-cart", registry)
                .lowCardinalityKeyValue("checkout.stage", "validation")
                .observe(() -> {
                    // Perform cart validation
                });
    }
}
```

Observation can generate both metrics and spans through registered handlers. Use stable, low-cardinality tags; do not place order IDs, emails, or dynamic values in span names or metric tags. If you need low-level spans without creating metric observations, you can use the Micrometer Tracer API per Spring Boot guidance.

## OpenTelemetry SDK Layer: Resource, Sampler, Processor, and Exporter

The OpenTelemetry SDK is the implementation executing the OpenTelemetry API. It manages tracer/span lifecycle, resources, samplers, propagators, span processors, and exporters. The SDK can be created by a framework or starter, auto-configured by the Java agent, or initialized in code.

Main configuration groups:

| SDK Component | Meaning | Configuration Examples |
|---|---|---|
| Resource | Describes the process emitting traces | `service.name`, `service.version`, `deployment.environment.name` |
| Sampler | Decides which traces are recorded | `parentbased_traceidratio`, ratio `0.1` or `1.0` |
| Propagator | Context format carried across services | W3C `tracecontext`, `baggage`, or B3 if required by the system |
| Span processor | Processes spans upon completion | `BatchSpanProcessor` |
| Exporter | Sends spans to the backend | OTLP/HTTP or OTLP/gRPC exporter |
| Span limits | Bounds on attributes, events, and links | Maximum attributes, value length, event/link counts |

### Configuring the SDK via Environment Variables

When using the OpenTelemetry Java agent or an autoconfigured SDK supporting OpenTelemetry standards, you can use the following variables:

```bash
export OTEL_SERVICE_NAME=checkout-service
export OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=dev
export OTEL_TRACES_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://localhost:4318/v1/traces
export OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
export OTEL_TRACES_SAMPLER=parentbased_traceidratio
export OTEL_TRACES_SAMPLER_ARG=1.0
export OTEL_BSP_MAX_QUEUE_SIZE=2048
export OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
```

These variables belong to the SDK layer:

- `OTEL_SERVICE_NAME` sets `service.name` on the resource.
- `OTEL_RESOURCE_ATTRIBUTES` adds resource metadata.
- `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` specifies the traces endpoint. For a trace-specific endpoint over HTTP, provide the full URL including `/v1/traces`.
- `OTEL_EXPORTER_OTLP_TRACES_PROTOCOL` selects the transport. `http/protobuf` uses OTLP/HTTP Protobuf; `grpc` uses OTLP/gRPC if supported by the exporter.
- `OTEL_TRACES_SAMPLER` and `OTEL_TRACES_SAMPLER_ARG` configure the SDK sampler.
- `OTEL_BSP_*` controls `BatchSpanProcessor` queuing and batching according to SDK support.

When using the shared `OTEL_EXPORTER_OTLP_ENDPOINT`, the SDK usually appends per-signal paths when using OTLP/HTTP. The trace-specific endpoint variable is used verbatim, so check the path. Handling of environment variables and system properties may vary across the Java agent, Spring Boot starter, and SDK versions; do not assume every integration reads a given variable identically.

### Attaching the OpenTelemetry Java Agent

The OpenTelemetry Java agent is a popular zero-code option for Java applications, including Spring Boot. The agent uses bytecode instrumentation to automatically instrument supported frameworks and libraries. It auto-configures the SDK and OTLP exporter, so you normally do not need to add exporter or SDK beans to application code.

Example launching a JAR:

```bash
java \
  -javaagent:./opentelemetry-javaagent.jar \
  -Dotel.service.name=checkout-service \
  -Dotel.exporter.otlp.endpoint=http://localhost:4318 \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -jar checkout-service.jar
```

Or passing environment variables:

```bash
export JAVA_TOOL_OPTIONS="-javaagent:/opt/otel/opentelemetry-javaagent.jar"
export OTEL_SERVICE_NAME=checkout-service
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://localhost:4318/v1/traces
export OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf

java -jar checkout-service.jar
```

The agent typically provides broader instrumentation than the Spring Boot starter. It fits well when you need to quickly instrument existing apps or many libraries without code edits. Verify supported library versions, overhead, compatible agents, and classloader settings. For native images or environments where a Java agent cannot be used, consider a starter or SDK instrumentation.

### OpenTelemetry Spring Boot Starter

The OpenTelemetry community also provides its own Spring Boot starter. This starter uses Spring autoconfiguration, can be configured via `application.yml`, and supports extending via the OpenTelemetry API. It is useful when declarative configuration in Spring files is needed, when running native images, or when avoiding the Java agent.

Example SDK configuration in `application.yml` using the OpenTelemetry Spring Boot starter schema:

```yaml
otel:
  service:
    name: checkout-service
  resource:
    attributes:
      deployment.environment: dev
      service.version: "1.4.0"
  propagators:
    - tracecontext
    - baggage
```

For exporters, samplers, and processors, the starter supports OpenTelemetry SDK autoconfigure options. Consult the exact starter documentation and version because the OpenTelemetry starter schema differs from Spring Boot native support's `management.*` namespace.

Do not simultaneously add the OpenTelemetry Java agent, OpenTelemetry Spring Boot starter, and Spring Boot native OpenTelemetry auto-configuration without an explicit design. Multiple mechanisms initializing the SDK or instrumenting the same libraries can cause duplicate spans, global provider conflicts, multiple exporter runs, or inconsistent context propagation.

### Initializing the SDK in Code

When fine-grained control over samplers, resources, exporters, or processors is needed beyond autoconfiguration, the application can construct the SDK using the Java API. In that case, the application is responsible for managing a single `SdkTracerProvider`, exporter, span processor, propagator, and shutdown lifecycle.

General example of creating custom spans via the OpenTelemetry API:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

class PaymentProcessor {

    private final Tracer tracer;

    PaymentProcessor(Tracer tracer) {
        this.tracer = tracer;
    }

    void authorize() {
        Span span = tracer.spanBuilder("payment.authorize").startSpan();
        try (Scope scope = span.makeCurrent()) {
            // Call payment provider and handle result
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            span.end();
        }
    }
}
```

In a Spring application, inject `Tracer` or an appropriate abstraction instead of creating a new provider inside each service. When configuring the SDK manually, create the provider once at the composition root, register it as global if required by integrations, and close the provider on application shutdown to flush batches. Do not create a new `SdkTracerProvider` per request.

## Jaeger v2 Layer: Backend Ingestion and Storage Configuration

Jaeger v2 runs on the OpenTelemetry Collector framework. It has receivers, processors, and exporters in pipelines, along with Jaeger's storage and query extensions. Jaeger configuration controls which ports the backend listens on for traces, how data is processed, which storage it writes to, and where the query service reads from.

Minimal Jaeger v2 configuration example for local development:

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
    timeout: 5s

exporters:
  jaeger_storage_exporter:
    trace_storage: dev_memory

extensions:
  jaeger_storage:
    backends:
      dev_memory:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: dev_memory

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Reading the configuration by role:

- `receivers.otlp` opens OTLP/gRPC `4317` and OTLP/HTTP `4318` for Java applications to send traces.
- `processors.batch` batches spans before forwarding.
- `jaeger_storage_exporter` writes traces into the backend declared under `jaeger_storage`.
- `jaeger_storage` defines the `dev_memory` backend.
- `jaeger_query` uses the same backend to serve the Query API and Jaeger UI.
- `service.extensions` and `service.pipelines` activate the extensions and pipeline.

This is a local configuration using in-memory storage; data is lost when the process stops and is unsuitable for production. Production requires durable storage, retention, capacity planning, TLS/credentials, and proper backup/restore policies. Storage backend configuration must conform to the Jaeger v2 components packaged in the running image.

The Jaeger server does not configure `spring.application.name`, create spans inside the JVM, or replace the SDK. Conversely, Spring Boot does not configure Jaeger storage or query. The two sides only need to agree on the OTLP endpoint, protocol, TLS, and context propagation.

## Combining All Three Layers in a Local Environment

An easy way to test is running Jaeger v2 all-in-one locally, then picking exactly one instrumentation mechanism for the Java application.

1. Start Jaeger v2 and publish OTLP receiver ports `4317`/`4318` along with UI `16686`.
2. Choose Spring Boot native Micrometer tracing, the Java agent, the OpenTelemetry Spring Boot starter, or a manually configured SDK.
3. Set a stable service name, such as `checkout-service`.
4. Configure the exporter to use OTLP/HTTP `http://localhost:4318/v1/traces` or OTLP/gRPC `localhost:4317`.
5. Send test requests and open the Jaeger UI at `http://localhost:16686`.
6. Find the `checkout-service` service, open a trace, and confirm server/client spans appear with the proper relationships.

If the application runs in a container on the same Docker network as Jaeger, use the service hostname instead of `localhost`, such as `http://jaeger:4318/v1/traces`. `localhost` inside an application container points to that container itself.

### Example Running the Java Agent with Local Jaeger

```bash
docker run --rm --name jaeger \
  -p 127.0.0.1:16686:16686 \
  -p 127.0.0.1:4317:4317 \
  -p 127.0.0.1:4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

In another terminal, configure the agent and launch the application:

```bash
export JAVA_TOOL_OPTIONS="-javaagent:./opentelemetry-javaagent.jar"
export OTEL_SERVICE_NAME=checkout-service
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://localhost:4318/v1/traces
export OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf

java -jar checkout-service.jar
```

Open `http://localhost:16686`, select the service, and send requests through the application's endpoints. If traces do not appear, check whether the agent loaded, whether the SDK retained spans, whether the exporter sent to the right host/port, and whether the Jaeger receiver ingested data.

## When to Change Configuration in Which Layer?

| Requirement | Layer to Modify | Example |
|---|---|---|
| Change sampling rate in a Spring Boot app using Micrometer | Spring Boot | `management.tracing.sampling.probability` |
| Change OTLP endpoint of Spring Boot's auto-configured exporter | Spring Boot | `management.opentelemetry.tracing.export.otlp.endpoint` |
| Change `service.name` when using the Java agent | SDK/agent | `OTEL_SERVICE_NAME` or `-Dotel.service.name` |
| Change propagator or sampler of the Java agent | SDK/agent | `OTEL_PROPAGATORS`, `OTEL_TRACES_SAMPLER` |
| Increase span queue on the Java side | SDK | `OTEL_BSP_MAX_QUEUE_SIZE` if supported by SDK |
| Add custom spans for Spring business logic | Application instrumentation | Micrometer Observation or OpenTelemetry API |
| Change Jaeger's OTLP receiver port | Jaeger | `receivers.otlp.protocols.*.endpoint` |
| Change trace storage backend | Jaeger | `jaeger_storage.backends` and exporter/query references |
| Change backend filter/batch/tail sampling pipeline | Jaeger | `service.pipelines.traces.processors` |
| Change UI or Query API endpoint | Jaeger | `jaeger_query` extension and server configuration |

If the application sends to an intermediate OpenTelemetry Collector, the endpoint in the SDK must point to that Collector; the Collector then routes to Jaeger. When sending directly, the SDK endpoint points to the Jaeger receiver. You do not change the storage backend by changing the exporter endpoint in Java: storage is Jaeger's responsibility.

## Avoiding Overlapping Configurations and Duplicate Spans

One common Java integration mistake is enabling multiple instrumentation mechanisms simultaneously. For instance, an application might run the Java agent, declare an OpenTelemetry SDK bean, and add Spring Boot tracing auto-configuration all at once. All three may attempt to create tracer providers, instrument HTTP client/server, or export spans.

Common symptoms:

- One request produces two nearly identical server spans.
- A trace shows two branches representing the same HTTP call.
- The SDK warns that a global OpenTelemetry instance is already registered or a provider is replaced.
- Spans from auto-instrumented libraries are not in the same trace as spans created by Spring.
- The application sends the same trace to Jaeger through multiple exporters.

Resolution process:

1. Identify who owns instrumentation and the SDK: Java agent, Spring Boot native, OpenTelemetry Spring Boot starter, or manual SDK.
2. Enable only one automatic instrumentation mechanism for a given library/framework, unless coordination is explicitly configured.
3. Configure a single primary OTLP export path for traces, avoiding exporting the same spans from multiple providers.
4. Use a stable `service.name` and verify resource attributes in Jaeger.
5. Verify propagation across HTTP/messaging via trace IDs and parent spans.
6. Send a simple request and confirm expected span counts before adding business instrumentation.

If you need custom spans in an application with the Java agent, use the OpenTelemetry API compatible with the agent without instantiating an extra SDK provider. If using Spring Boot native Micrometer, prefer the Observation API or Micrometer Tracer for manual instrumentation.

## Sampling: What the Application Decides vs. What Jaeger Decides

Head-based sampling is typically applied in the SDK on the application side. The SDK decides whether a trace is recorded and exported. If the SDK drops a trace before sending, Jaeger cannot retrieve those spans.

Spring Boot native has `management.tracing.sampling.probability`; OpenTelemetry Java SDK/agent has `OTEL_TRACES_SAMPLER` and `OTEL_TRACES_SAMPLER_ARG`. Configure only one source of sampling policy per SDK instance to avoid ambiguity about which setting takes effect.

Jaeger can serve remote sampling policies if the corresponding extension is enabled and the SDK is configured to use a remote sampler. This is a centralized sampling management model; it does not mean every sampler property in `application.yml` is automatically overridden by Jaeger. Check the SDK sampler, remote sampling endpoint, service name, and returned policy.

Tail sampling can be performed in an OpenTelemetry Collector pipeline before Jaeger storage. When using a standalone Collector or a pipeline supporting tail sampling, spans with the same trace ID must be routed to the same sampler instance, with sufficient memory and wait windows. Do not confuse Collector tail sampling with SDK head sampling.

## Diagnosing When Java Traces Do Not Appear in Jaeger

| Symptom | Layer to Check | How to Fix |
|---|---|---|
| No service in Jaeger | SDK/agent/starter not started or exporter not sending | Check dependencies, `-javaagent`, SDK initialization, and OTLP endpoint. |
| Service appears but requests are missing | Sampling or instrumentation | Check sampler, instrumentation libraries, and dropped spans. |
| Root span present but downstream spans missing | Context propagation or client instrumentation | Use auto-configured `RestClient.Builder`/`WebClient.Builder`; check W3C `traceparent`. |
| Two identical spans for one request | Multiple agents/starters/providers instrumenting | Pick one instrumentation owner and remove overlapping configuration. |
| Export connection refused error | SDK endpoint or Jaeger receiver | Verify `localhost`/service DNS, ports 4317/4318, protocol, and port mappings. |
| HTTP 404 or protocol error | Wrong endpoint/path | OTLP/HTTP traces require `/v1/traces`; gRPC uses a gRPC endpoint. |
| UI shows service but traces not found | Query time range, storage, or retention | Check time range, storage backend, and Jaeger logs. |
| Trace contains only part of the services | Inconsistent sampling or lost context | Check parent-based sampler, propagation headers, and per-service policies. |
| Trace has wrong service name | Resource configuration | Set `spring.application.name` or `OTEL_SERVICE_NAME`; check `service.name`. |
| Traces disappear after Jaeger restart | In-memory storage | Use a persistent backend for environments requiring data retention. |

### Practical Verification Sequence

1. **Identify the instrumentation mechanism:** check whether the JVM has `-javaagent`, which Spring Boot starter is declared, or which SDK is created in code.
2. **Check the SDK:** verify resource `service.name`, sampler, exporter, and propagator.
3. **Check the endpoint:** verify whether the app runs on a host or container, using the proper OTLP/gRPC or OTLP/HTTP and correct path.
4. **Check the Jaeger receiver:** inspect startup logs, receiver metrics, and listening ports.
5. **Check the pipeline/storage:** verify processors are not filtering spans, the storage exporter writes successfully, and query targets the same backend.
6. **Check propagation:** compare trace IDs in the calling and receiving services; confirm headers or messaging context are transmitted.
7. **Check the UI:** search under the proper service and time window, then open a test trace with a known trace ID.

Do not simultaneously modify Spring Boot properties, `OTEL_*`, and Jaeger YAML before isolating which layer causes the issue. Change one setting at the right layer, restart the relevant component, and resend a test request so results remain interpretable.

## Java and Jaeger v2 Integration Checklist

- [ ] Selected one primary instrumentation mechanism: Spring Boot native, Java agent, OpenTelemetry Spring Boot starter, or manual SDK.
- [ ] No unintended multiple SDKs/providers/exporters instrumenting the same request.
- [ ] `service.name` is stable and recognizable in Jaeger.
- [ ] SDK uses the right OTLP endpoint, protocol, TLS, and authentication.
- [ ] Spring Boot uses auto-configured HTTP client builders when context propagation is needed.
- [ ] Sampler fits the environment; 100% sampling is used only when traffic and backend allow.
- [ ] Jaeger v2 has an active OTLP receiver and traces pipeline.
- [ ] Storage exporter and query extension reference the same backend.
- [ ] Verified traces across multiple services via trace IDs and parent-child relationships.
- [ ] Application flushes/shuts down the SDK cleanly in lifecycle if managing the provider manually.
- [ ] Production storage has appropriate durability, retention, and capacity.

## Key Takeaways

Spring Boot configuration controls the framework, Micrometer Observation/Tracing, and auto-configuration properties such as sampling or the OTLP exporter. OpenTelemetry SDK configuration controls resources, samplers, propagators, span processors, and exporters inside the Java process; it can be managed by the Java agent, starter, or code. Jaeger configuration controls the receiver, pipeline, storage, and query on the backend.

Choose one primary instrumentation mechanism, align `service.name`, OTLP protocol, and endpoint, and verify cross-service context propagation. Jaeger can only store and query spans delivered by the SDK; backend configuration cannot compensate for an SDK that failed to create spans or dropped traces via sampling.

## References

- [Spring Boot – Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, OpenTelemetry with OTLP, sampling, propagation, and custom Observations.
- [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): OpenTelemetry integration, OTLP properties, and environment variable mapping.
- [OpenTelemetry – Java configuration](https://opentelemetry.io/docs/languages/java/configuration/): SDK autoconfigure, resource, sampler, exporter, and BatchSpanProcessor.
- [OpenTelemetry – Java agent](https://opentelemetry.io/docs/zero-code/java/agent/): installing and configuring auto-instrumentation for the JVM.
- [OpenTelemetry – Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/): choosing the starter, declarative configuration, and extending instrumentation.
- [OpenTelemetry – OTLP exporter configuration](https://opentelemetry.io/docs/specs/otel/protocol/exporter/): endpoint, protocol, and OTLP exporter configuration.
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): receiver, pipeline, storage, and query extensions.
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): Jaeger v2 backend architecture and data flow.
