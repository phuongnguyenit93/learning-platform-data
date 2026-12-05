# Integrating with Zipkin, OTLP, and Observability Platforms

When a Spring Boot application is partitioned into application modules with **Spring Modulith**, the module diagram and dependency rules show **how the architecture is designed**. When actually running, however, engineers also need to know which modules a request passed through, which events were published, which listeners took the most time, and where errors occurred. To answer these questions, the application must generate **telemetry**, export that data to a collection and analysis tool, and cross-check the results against module boundaries.

This lesson belongs to the **Insight starter** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**, focusing on **integrating Spring Modulith, Zipkin, OTLP, and observability platforms**. The goal is to understand trace flow, configure exporters by Spring Boot version, link module spans with metrics/logs, and handle cases where traces split across asynchronous flows.

After this lesson, you should be able to:

- Distinguish **Zipkin**, **OpenTelemetry**, **OTLP**, **OpenTelemetry Collector**, and **tracing backends**.
- Add Spring Modulith instrumentation to a Spring Boot application with Micrometer Tracing.
- Configure an export path directly to Zipkin or via OTLP to a compatible Collector/backend.
- Combine the **Actuator module graph**, spans, event publication metrics, and log correlation to observe a business flow.
- Detect exporter errors, wrong endpoints/protocols, sampling drops, and context loss at async boundaries.

## 1. Understanding Observability Components Correctly

First, separate **observability data**, **transport protocols**, **collectors**, and **storage/visualization destinations**:

| Component | Role | Is it where you view traces? |
| --- | --- | --- |
| **Micrometer Observation** | API for recording observations of application operations; integrates metrics and tracing. | No. |
| **Micrometer Tracing** | Bridge to tracers like OpenTelemetry or Brave; creates/manages spans and trace context. | No. |
| **Spring Modulith observability** | Creates observations/spans for interactions through module APIs, enriched with module details; records domain event publication metrics. | No. |
| **OpenTelemetry (OTel)** | Standardized ecosystem of APIs, SDKs, semantic conventions, and telemetry transport. | Not an analysis UI by itself. |
| **OTLP** | **OpenTelemetry Protocol**, used to transmit telemetry over HTTP or gRPC. | No: it is a protocol, not a UI product. |
| **OpenTelemetry Collector** | Receives, processes, batches, filters, and forwards telemetry to backends. | Typically no: Collector serves as a pipeline component. |
| **Zipkin** | System that receives, stores, and queries **distributed traces**, with a trace viewer UI. | Yes. |
| **Jaeger / Grafana Tempo / APM services** | Examples of different backends to store, search, and analyze traces in each product's supported way. | Usually have a direct UI or integration via another tool. |
| **Prometheus / Grafana** | Prometheus collects/stores time-series metrics; Grafana displays dashboards and combines data sources. | Grafana can view traces when connected to an appropriate trace datasource. |

**Three primary signals** to distinguish:

- **Traces** show the path of a request or job across spans; they include **traceId**, **spanId**, parent-child relationships or span links, timing, and attributes.
- **Metrics** aggregate measurements such as request counts, processing durations, published events, and error counts; suited for trends and alerting.
- **Logs** describe details of an event at a specific point in time; to locate logs for the same request, include **traceId** or a business correlation ID.

Turning on OTLP does not automatically export all three signals. **Traces, metrics, and logs have separate exporters, dependencies, configuration, and pipelines.** Spring Modulith primarily enriches telemetry collected by the Spring Boot/Micrometer ecosystem with module metadata.

## 2. Two Paths to Send Module Spans to Observability Systems

~~~mermaid
flowchart LR
    Client["HTTP Client"] --> App["Spring Boot + Spring Modulith"]
    App --> Obs["Micrometer Observation"]
    Obs --> Trace["Micrometer Tracing / OTel or Brave"]
    Trace -->|"Zipkin exporter"| Zipkin["Zipkin API and UI"]
    Trace -->|"OTLP HTTP/gRPC"| Collector["OpenTelemetry Collector"]
    Collector --> Processor["Filter / batch / route"]
    Processor --> Backend["Trace backend: Tempo, Jaeger, APM..."]
    App --> Metrics["Micrometer MeterRegistry"]
    Metrics --> MBack["Metrics backend"]
    App --> Logs["Structured logs"]
    Logs --> LBack["Log backend"]
~~~

These are **two alternative trace export paths**, not necessarily configured simultaneously on a single application. When enabling both exporters, understand the duplication purpose and its impact on cost, error handling, and sampling so two records are not mistaken for two business executions.

### Path A — Sending directly to Zipkin

~~~text
Spring Modulith module span
  -> Micrometer Tracing
  -> Zipkin exporter
  -> Zipkin HTTP API (typically /api/v2/spans on port 9411)
  -> Zipkin UI (typically http://localhost:9411)
~~~

This path works well when learning tracing locally or when a Zipkin server already exists. Zipkin provides both a span ingestion API and a search UI. **Zipkin API does not mean OTLP receiver**; do not send OTLP traffic to the Zipkin HTTP port expecting it to understand that protocol.

### Path B — Sending OTLP to a Collector

~~~text
Spring Modulith module span
  -> Micrometer Tracing + OpenTelemetry
  -> OTLP exporter
  -> Collector receiver (OTLP/HTTP or OTLP/gRPC)
  -> processors
  -> backend-compatible exporter
  -> trace backend and query UI
~~~

This path makes it convenient to add centralized processing: attaching resource attributes, batching, rate-limiting data, filtering attributes, and fanning out to multiple backends. It also avoids coupling each application to backend details behind the Collector. However, the Collector must have the right **receiver + service pipeline + exporter**; merely opening a port without wiring a pipeline to an exporter will produce no data in the backend.

## 3. What Does Spring Modulith Add to Tracing?

In production mode, **Spring Modulith Insight starter** provides Actuator and observability integration. If not using the umbrella starter, you can choose separate dependencies such as **spring-modulith-actuator** and **spring-modulith-observability-core**, paired with Spring Boot Actuator and the corresponding tracer.

When instrumentation is active, calls crossing **application module APIs** can be intercepted to create module entry spans showing inter-module interactions. Documented module attributes include:

| Span attribute | Meaning |
| --- | --- |
| **module.identifier** | Module identifier. |
| **module.name** | Module name. |
| **module.method** | Invoked module method. |
| **module.invocation-type** | Invocation type, e.g., bean invocation or event listener. |

These are useful for filtering traces by module or finding slow interaction segments. Still, **not every private method or SQL statement automatically gets its own module span**. To see deeper details, you may need HTTP client, database, or custom Observation instrumentation.

Spring Modulith also provides domain event publication metrics, notably:

- **module.events.published**: aggregate counter of published domain events.
- **module.events.published.$moduleIdentifier.$simpleEventTypeName**: per-module, per-event-type counter, extensible via Spring Modulith customizers.

These names are documented by Spring Modulith; they differ from custom business metrics like **event_listener_failed_total** or **event_publication_pending**. **Event publication count metrics do not prove listeners processed events successfully.**

Spring Modulith also provides a module-structure endpoint at **/actuator/modulith** when the matching dependency and endpoint exposure are configured. This endpoint describes modules, packages, and dependency relationships, including **EVENT_LISTENER** types. This is an **architectural view**, not a runtime trace viewer.

## 4. Setting Up Dependencies by Spring Boot Line

Starter names and trace export configuration vary across Spring Boot versions. When copying examples, **always verify your project's version line**. The Gradle snippets below assume the app already manages compatible versions via Spring Boot/Spring Modulith BOMs; therefore individual library versions are not pinned.

### 4.1. Spring Boot 3.x — OpenTelemetry and OTLP

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    // Interactions between application modules.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Spring Observation -> OpenTelemetry -> OTLP.
    implementation 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
~~~

~~~yaml
# application.yml — illustrative for Spring Boot 3.x
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 1.0  # Use only in labs to capture all traces.
  otlp:
    tracing:
      transport: http
      endpoint: http://localhost:4318/v1/traces
  endpoints:
    web:
      exposure:
        include: health,info,metrics,modulith
~~~

**management.otlp.tracing.endpoint** is the property group for OTLP tracing in Spring Boot 3.x. The example uses **OTLP/HTTP** and the **/v1/traces** path. If switching to OTLP/gRPC, configure the transport and address matching the collector; do not use the HTTP path on a gRPC connection.

**management.tracing.sampling.probability: 1.0** should only be used in demos or small tests. In production, sampling rates must balance diagnostic needs against traffic, storage costs, and security policies.

### 4.2. Spring Boot 3.x — sending directly to Zipkin

If choosing Zipkin instead of OTLP, use the matching exporter dependency set:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    implementation 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-zipkin'
}
~~~

~~~yaml
# application.yml — Spring Boot 3.x + Zipkin
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 1.0
  zipkin:
    tracing:
      endpoint: http://localhost:9411/api/v2/spans
  endpoints:
    web:
      exposure:
        include: health,info,metrics,modulith
~~~

In this configuration, the **Zipkin exporter** sends spans to the Zipkin API. **/api/v2/spans** is the ingestion endpoint, while the Zipkin web UI usually sits at the root **http://localhost:9411**. If choosing the **Brave** tracer instead of OpenTelemetry, switch the bridge and reporter dependencies accordingly; do not mix multiple tracer bridges without verifying auto-configuration behavior.

### 4.3. Spring Boot 4.x — using new starters and namespaces

On Spring Boot 4.x, official documentation provides **spring-boot-starter-opentelemetry** for OpenTelemetry/OTLP and **spring-boot-starter-zipkin** for Brave/Zipkin. The tracing exporter property namespace also differs from 3.x:

~~~groovy
// Choosing the OTLP path for a Spring Boot 4.x application.
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
~~~

~~~yaml
# application.yml — Spring Boot 4.x + OTLP/HTTP
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces
  endpoints:
    web:
      exposure:
        include: health,info,metrics,modulith
~~~

If a Boot 4.x app needs Zipkin instead of OTLP, replace the OpenTelemetry starter with **org.springframework.boot:spring-boot-starter-zipkin** and set the endpoint under **management.tracing.export.zipkin.endpoint**.

> **Compatibility note:** The configuration snippets above illustrate two Spring Boot lines. In real deployments, verify Spring Boot and Spring Modulith documentation for your exact versions, especially BOMs, starters, property names, and auto-configured modules. Avoid mixing Boot 3.x properties into 4.x, which can prevent the exporter from using your declared endpoint.

## 5. Setting Up OpenTelemetry Collector for the OTLP Path

The Collector follows the common structure **receivers → processors → exporters**. The **service.pipelines** section actually wires components into an active pipeline.

A **minimal illustrative** configuration that receives OTLP/HTTP and OTLP/gRPC, batches spans, and prints data to the Collector log to verify the pipeline:

~~~yaml
# otelcol-config.yaml — lab environment
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
~~~

In this example, spans appear in the **Collector logs**, not yet stored in Zipkin/Tempo/Jaeger. To search traces in a UI, add an **exporter compatible with a real backend** and configure the pipeline to point to it. Specific exporter names, supported capabilities, and authentication settings depend on your Collector version/distribution.

### Common Ports and Paths

| Target | Protocol | Example address | Key reminder |
| --- | --- | --- | --- |
| Zipkin API | Zipkin v2 over HTTP | **http://localhost:9411/api/v2/spans** | Not an OTLP endpoint. |
| Collector OTLP/HTTP traces | HTTP/protobuf | **http://localhost:4318/v1/traces** | Includes the **/v1/traces** path. |
| Collector OTLP/gRPC | gRPC | **localhost:4317** | Does not append **/v1/traces**. |
| Collector OTLP/HTTP metrics | HTTP/protobuf | **http://localhost:4318/v1/metrics** | Requires metrics exporter and separate metrics pipeline. |
| Collector OTLP/HTTP logs | HTTP/protobuf | **http://localhost:4318/v1/logs** | Requires log exporter and separate logs pipeline. |

**localhost** is always interpreted from the perspective of the process initiating the connection. If the application runs in one container and the Collector in another, **localhost:4318** inside the app points to the app container itself. Use the shared-network hostname/service name or an address appropriate for your deployment topology. When debugging trace export failures, check this first.

### Collector Does Not Replace the Backend Itself

The Collector can receive spans successfully while traces still fail to appear in the UI if the pipeline only exports to the **debug exporter** or the backend fails to ingest data. Check both hops:

1. **Application → Collector:** correct endpoint, receiver listening, request succeeds, batches received.
2. **Collector → backend:** exporter working, valid permissions, send/queue/drop errors, backend storing spans, and UI querying the right service/time range.

For production environments, add queue/retry policies, appropriate processors, memory limits, and access controls. Do not treat a demo config binding **0.0.0.0** as a safe default for public environments.

## 6. Reading Traces by Application Module Boundary

Suppose an application has three modules: **order**, **payment**, and **notification**. An order request executes a business transaction and then publishes an event to send an email:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant W as HTTP Controller
    participant O as Order module
    participant P as Payment module
    participant N as Notification module
    participant B as Trace backend
    U->>W: POST /orders
    W->>O: placeOrder()
    O->>P: reservePayment()
    P-->>O: payment reserved
    O->>O: publish OrderPlaced
    O-->>W: transaction commit
    W-->>U: HTTP 201
    Note over O,N: Listener may run after commit on another thread
    O-->>N: OrderPlaced event
    N->>N: sendConfirmation()
    O-->>B: export spans (batch)
    P-->>B: export spans (batch)
    N-->>B: export spans (batch)
~~~

Span export arrows are strictly logical illustrations; exporters usually **batch and send asynchronously**, not immediately after each method. A client receiving HTTP 201 also **does not prove the async listener finished**.

In the expected trace, engineers look for:

- The incoming HTTP request span, with a normalized route.
- Spans when crossing the **order** API and calling **payment**, with module metadata.
- The listener processing **OrderPlaced**, its execution duration, and error status if any.
- A Trace ID to filter spans sharing the same observation context; **eventId** or **orderId** in logs for business correlation if async creates a separate trace.

**Observing a single trace does not prove the entire architecture is sound:** it only shows interactions that were instrumented and sampled in one execution. To check module structure, use the module graph and **/actuator/modulith**; to enforce dependency rules, use architectural tests; to diagnose runtime latency/errors, use traces, metrics, and logs.

### Trace IDs and Module Attributes

An illustration of recorded spans:

~~~text
traceId = 4bf92f3577b34da6a3ce929d0e0e4736

HTTP POST /orders                          340 ms
  module=order    OrderService.placeOrder    300 ms
    module=payment PaymentService.reserve   110 ms
~~~

The listener may appear as a linked span in the same trace **if context is propagated properly**, or in a separate trace when an async boundary drops context. Whether in the same trace or a different one, log **eventId** on both publisher and consumer. Do not add **orderId**/**eventId** to metric tags: those values have high cardinality.

## 7. Context Propagation Across HTTP and Asynchronous Flows

**Trace context propagation** carries the information needed to connect spans across components or threads. Two common boundary types:

**Over HTTP.** If a module calls another service using a Spring Boot-auto-configured **RestClient.Builder** or **WebClient.Builder**, tracing can create and pass standard headers, typically W3C **traceparent** (and **tracestate** when applicable). Instantiating a client manually outside an instrumented builder may omit the headers. The receiving side also needs compatible tracer/instrumentation and propagation settings.

**Across executors/async listeners.** When switching to a thread pool, thread-bound context such as the current observation, MDC, or security context is not guaranteed to carry over automatically. Depending on your Spring Framework/Micrometer version and executor, configure context propagation or a **TaskDecorator**; verify the exact executor actually used by **@Async** or **@ApplicationModuleListener**.

Java example illustrating adding a decorator to a custom application-managed **ThreadPoolTaskExecutor**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class TaskExecutionConfig {

    @Bean
    ThreadPoolTaskExecutor observationTaskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("observed-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
~~~

This snippet only creates **one executor equipped with a decorator**. It **does not prove every listener uses this executor**. In a real application, wire the executor properly to the async mechanism, check corresponding context-propagation configuration, and test real traces. Nor is it a reason to embed a traceId in event payloads solely to force trace continuity.

**Tracing context is not transaction context.** Propagating trace context across threads preserves observation linkage, but does not carry a publisher thread's JDBC transaction to the listener. Async listeners need their own transaction and error-handling policies.

### Correlation IDs in Logs

When Micrometer Tracing is active, Spring Boot can populate **traceId/spanId** into MDC and log correlation formats. Example:

~~~text
INFO  traceId=4bf92f3577b34da6a3ce929d0e0e4736
      module=order action=order_placed eventId=e-102

INFO  traceId=4bf92f3577b34da6a3ce929d0e0e4736
      module=notification action=listener_started eventId=e-102
~~~

If the notification log line lacks a traceId or shows a different traceId, check context propagation first. **eventId** still enables business correlation even under low trace sampling or when a new trace starts; include it in structured logs when allowed by data policies.

Do not put emails, tokens, session IDs, card numbers, request payloads, or sensitive PII into span attributes/baggage. For baggage sent over the network, define an allowlist of permitted fields and size limits; baggage can even travel in HTTP headers.

## 8. Combining Actuator, Metrics, Traces, and Logs

Each signal type answers part of the question:

| Operational question | Appropriate inspection point |
| --- | --- |
| Which modules exist in the application right now? | **GET /actuator/modulith** once exposed. |
| Which module depends on which, and in what way? | Modulith Actuator JSON, architectural checks, and module graph. |
| Is the domain event rate rising or falling? | **module.events.published** metric and event-specific metrics. |
| Which module caused latency in a request? | Traces with module spans, checking duration and span relationships. |
| Are errors concentrated in a specific event listener? | Error logs, custom-instrumented listener error metrics, and traces with exceptions/status. |
| How many publications are pending completion? | Event Publication Registry or a custom gauge; do not infer from event-published counters. |
| Can an error be linked back to the original request? | traceId/spanId if propagated; eventId/correlation ID for async. |
| Is the Collector receiving telemetry? | Collector diagnostics, logs, receiver/exporter metrics, backend ingestion. |

### Metrics: Prometheus and OTLP Are Different Export Paths

If using Prometheus, the application typically needs **micrometer-registry-prometheus**, with **/actuator/prometheus** enabled and exposed for periodic Prometheus scraping. If using **OTLP metrics**, you need **micrometer-registry-otlp** and metrics URL/pipeline configuration. Do not assume sending traces via OTLP automatically forwards all Micrometer metrics to the same endpoint.

~~~groovy
// Example selecting Prometheus metrics export:
runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
~~~

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,modulith
~~~

**/actuator/metrics** lets you inspect meters inside the running application process; **/actuator/prometheus** serves a different scrape format and requires the corresponding registry. Do not expose all Actuator endpoints publicly: configure network/authentication/authorization per environment requirements.

For Spring Modulith, event publication metrics can carry **module.identifier**, **module.name**, and **module.event.type** tags. These are low-cardinality labels when the set of modules/event types is bounded. For custom business metrics you instrument, prefer labels like **module**, **eventType**, **listener**, and **outcome**; never use **eventId** or **orderId** as labels.

### Three Useful Dashboards

| Dashboard | Signals / sources | When needed |
| --- | --- | --- |
| **Module Event Flow** | Event-published rate by module/type; pending count and age if a registry exists; custom-instrumented listener error rate. | Detecting high publish rates that are not being processed in time. |
| **Business Flow Latency** | Request p95/p99, module spans, downstream API durations, error rate. | Finding latency-inducing modules and bottleneck dependencies. |
| **Telemetry Pipeline Health** | Collector received/sent/dropped counts, exporter errors, backend ingestion latency, trace search availability. | Distinguishing an app failing to create spans from an exporter/backend dropping spans. |

Actual Collector metrics vary by version; dashboards must use metric names actually emitted by your running system rather than assuming a fixed name list across all distributions.

## 9. How to Test End-to-End in a Learning Environment

A small practice exercise can use a Spring Boot app with **order** and **notification** modules. The **POST /orders** flow saves the order and publishes **OrderPlaced**; the notification module listens after commit.

**Step 1 — Pick one trace export path.** With Zipkin, start Zipkin and use the Zipkin exporter matching your Spring Boot line. With OTLP, start a Collector with a **4318 HTTP** receiver and a **traces** pipeline; initially use the debug exporter to confirm data arrives, then wire up a queryable backend.

**Step 2 — Enable instrumentation.** Add **spring-modulith-starter-insight**, Spring Boot Actuator, and the right tracer/exporter. Ensure versions are managed compatibly; set a meaningful **spring.application.name** so backends locate the service easily.

**Step 3 — Temporarily enable 100% sampling.** In the lab, set **management.tracing.sampling.probability: 1.0** and send several requests. If a test sends only one request at 10% sampling, not seeing a trace does not prove the exporter is broken.

**Step 4 — Inspect the module graph.** Access **/actuator/modulith** from a permitted environment and verify expected modules and **EVENT_LISTENER** dependencies when detected. If it returns 404/endpoint missing, check dependencies, exposure, and Actuator security.

**Step 5 — Inspect spans.** In Zipkin or another trace backend, search for service **shop-modulith** in the test time window. Open a trace, confirm module spans, and inspect **module.identifier** and **module.method** attributes on generated spans. If an async listener creates a separate trace, use eventId in logs to correlate.

**Step 6 — Inspect metrics.** Check **/actuator/metrics**, locate **module.events.published** if instrumentation is active, then publish more events to verify the counter increments. If exporting to Prometheus, confirm **/actuator/prometheus** serves scrape data. Never treat an increasing metric as proof the listener succeeded.

**Step 7 — Induce a controlled failure.** Make the notification listener fail in the test environment; find the exception in logs/traces, compare publication status if a registry is enabled, and confirm the order transaction committed independently. Next, fix the bug and test replay per your configuration, paired with idempotency to prevent duplicate side effects.

### Evidence Worth Keeping from the Lab

| Evidence | Acceptance criterion |
| --- | --- |
| Application configuration | Tracer and exporter specify a single primary trace export path using properties matching the Boot version. |
| Modulith Actuator | Lists modules and sensible dependency relationships. |
| Trace UI | Finds at least one trace with module spans and module attributes. |
| Event metrics | Publication counter increments when test events are published. |
| Logs | Contains correlation IDs linking request, publisher, and listener. |
| Collector or Zipkin ingress | Confirms spans were received with no protocol/endpoint errors. |
| Async processing | Demonstrates whether listener completed or failed independently of the HTTP response. |

## 10. Diagnosing Missing Traces or Missing Spans

| Symptom | Common cause | How to check and fix |
| --- | --- | --- |
| Zipkin UI shows no service | Wrong endpoint, Zipkin not running, missing exporter, low sampling | Check dependencies, exporter logs, **/api/v2/spans**, try 100% sampling in lab. |
| OTLP exporter reports connection error | Wrong hostname/port, Docker localhost, firewall, receiver disabled | Test from the **application's exact runtime** to the collector, check port bindings and receiver config. |
| gRPC/HTTP error or 404 at Collector | Sending gRPC to HTTP port, missing **/v1/traces**, or wrong transport | Compare **4317/gRPC** vs. **4318/HTTP** and the exporter endpoint. |
| Collector receives spans, yet backend is empty | Pipeline lacks backend exporter, exporter failing, or backend not ingesting | Check service.pipelines, exporter logs/meters, permissions, and backend UI. |
| HTTP trace exists, no module spans | Missing Spring Modulith observability or call bypassed instrumented API | Check **spring-modulith-starter-insight**, module API, version, and instrumentation conditions. |
| Listener span missing from same trace | Async context not propagated or listener runs at a different time | Check executor/TaskDecorator, correlation ID, and eventId; search for related trace. |
| Only some requests have traces | Sampling or filtering configured low | Check sampling probability and head/tail sampling policies across exporter/collector/backend. |
| Metrics exist, yet no traces | Metric registry works independently; tracer/exporter not ready | Check Micrometer Tracing, exporter, and trace backend. |
| Logs have traceId, yet Zipkin lacks trace | Span unsampled, export errored/dropped, or querying wrong time/service | Check sampling, exporter queue, clock/timezone, and batch delay. |
| Traces have excessive labels or sensitive data | Custom span/metric using personal identifiers or payloads | Remove unnecessary attributes; enforce low-cardinality labels and data policies. |

### Diagnostic Order to Avoid Confusing Layers

~~~mermaid
flowchart TD
    A["No trace found"] --> B{"Does app have tracer and exporter?"}
    B -->|No| C["Fix dependencies and auto-configuration"]
    B -->|Yes| D{"Did sampling keep the test trace?"}
    D -->|No| E["Temporarily raise sampling in lab"]
    D -->|Yes| F{"Did receiver receive spans?"}
    F -->|No| G["Check hostname, port, HTTP/gRPC, TLS"]
    F -->|Yes| H{"Did backend ingest and store?"}
    H -->|No| I["Check pipeline/exporter and backend"]
    H -->|Yes| J["Check service name, time range, and UI filters"]
~~~

If a trace is **missing a module segment**, take a different diagnostic branch: verify Spring Modulith instrumentation and context propagation. Successful export does not mean every method in the application is instrumented.

## 11. Notes When Designing a Real-World Observability Stack

**Standardize resource naming.** **spring.application.name** and resource attributes should distinguish service, environment, and deployment version for filtering; avoid generating a unique service name per random instance.

**Choose sampling deliberately.** Sampling controls tracing cost, yet prevents traces from capturing every request. Metrics and logs are vital complementary sources when investigating an unsampled request. When multiple sampling tiers exist, document which tier makes the decision.

**Never make business decisions from traces.** Tracing is a diagnostic tool. Async task reliability rests on transaction boundaries, the Event Publication Registry (if enabled), retry policies, and idempotent listeners—not on whether a span was exported.

**Protect telemetry.** Span names, attributes, log fields, baggage, and exporter headers can carry sensitive information. Control Actuator access, use TLS in real environments, keep tokens in a secret manager, and set proper retention policies.

**Observe the observability pipeline itself.** Collectors, exporters, and backends can overload too. Monitor receive/send/drop rates, queue sizes, auth errors, and ingestion latency; if telemetry goes missing, determine first whether it was lost inside the app or along the export path.

**Keep architectural docs and runtime linked.** Each module should maintain a stable name/identifier; key event types should have clear contracts. Dashboards can filter by module to compare against the module graph, while traces remain evidence of observed executions.

## 12. References and Self-Study Guide

Official documentation to prioritize when configuring or upgrading versions:

- **Spring Modulith — Production-ready Features:** https://docs.spring.io/spring-modulith/reference/production-ready.html — Insight starter, **/actuator/modulith** endpoint, module spans, and event publication metrics.
- **Spring Boot 3.5 — Tracing:** https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html — OpenTelemetry/Brave bridges, Zipkin and OTLP exporters, 3.x properties.
- **Spring Boot 4.x — Tracing:** https://docs.spring.io/spring-boot/4.0/reference/actuator/tracing.html — OpenTelemetry/Zipkin starters, 4.x exporter property namespaces, log correlation, and sampling.
- **Spring Boot — Metrics:** https://docs.spring.io/spring-boot/reference/actuator/metrics.html — Micrometer registries, Actuator metrics, Prometheus, and OTLP metrics.
- **OpenTelemetry Collector — Configuration:** https://opentelemetry.io/docs/collector/configuration/ — receiver/processor/exporter/service pipeline structure, protocols, and extensions.

## 13. Conclusion

In Spring Modulith, the **module graph** describes architecture, while **Micrometer Observation/Tracing** reveals part of the module interactions occurring at runtime. **Zipkin** is a system for searching and viewing traces; **OTLP** is a telemetry transport protocol; the **Collector** connects instrumentation to observability backends. Your chosen path must stay consistent across dependencies, Spring Boot version, ports/protocols, and backend ingestion expectations.

A well-observed application offers more than a trace viewer UI. It combines event publication counters, listener health signals, structured logs linked via traceId or eventId, module-scoped dashboards, and a troubleshooting workflow for lost telemetry. Putting all that evidence together answers: **which cross-module interactions actually happened, how long did they take, where did they fail, and can they be verified after deployment?**
