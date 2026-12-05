# Choosing a Backend to Store and Display Traces
## 1. From Module Spans to Investigatable Traces

In the **Export traces** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, we explore how to get tracing data produced by a Spring Boot application into a system that can store, search, and display it. Spring Modulith helps document application module boundaries, expose the module graph via Actuator, record event metrics, and create module entry spans. However, creating spans inside the application is only the first step: to investigate a slow request, a failing event listener, or an unexpected cross-module call, you also need a destination to receive and retain traces.

A complete trace pipeline typically has four components:

1. **Instrumentation:** Spring Modulith and Micrometer Observation create module spans; Spring Boot adds HTTP, database, messaging, or client spans when corresponding instrumentations are present.
2. **Exporter:** converts spans from the application into a format and protocol such as OpenTelemetry Protocol (OTLP).
3. **Intermediate pipeline (optional):** OpenTelemetry Collector receives, processes, batches, filters, or forwards traces.
4. **Backend and query interface:** stores traces, searches by service/trace ID/attributes, and renders the span tree.

After this lesson, you can compare Jaeger, Grafana Tempo, and Zipkin; configure Spring Boot to export OTLP; understand the Collector's role; choose sampling, retention, and security settings; verify traces have reached the backend; and diagnose missing spans.

## 2. Overall Trace Export Architecture

```mermaid
flowchart LR
    A["Spring Boot application"] --> B["Spring Modulith<br/>module entry spans"]
    A --> C["Micrometer Observation<br/>HTTP / DB / client spans"]
    B --> D["Micrometer Tracing"]
    C --> D
    D --> E["OTLP exporter"]
    E --> F["OpenTelemetry Collector<br/>(optional)"]
    F --> G["Trace backend<br/>Jaeger / Tempo / Zipkin"]
    G --> H["UI / Query API"]
```

**An exporter is not a backend.** The exporter only sends data outward. The Collector is an ingestion and forwarding layer, yet the Collector itself is not long-term trace storage. The backend is what stores, queries, and serves the investigation UI.

| Component | Responsibility | Example |
| --- | --- | --- |
| Instrumentation | Creates spans for observed operations | Spring Modulith module spans, Micrometer Observation |
| Exporter | Sends data over a protocol | OTLP HTTP, OTLP gRPC |
| Collector | Collects, processes, and routes telemetry | OpenTelemetry Collector, Grafana Alloy |
| Backend | Stores traces and provides query APIs | Jaeger, Grafana Tempo, Zipkin |
| UI | Searches traces, displays timelines and attributes | Jaeger UI, Grafana Explore, Zipkin UI |

A request may flow from the `order` module to the `payment` API. Once the trace is exported and stored successfully, the UI can show the span tree to compare time spent in each module. If the backend receives no data, instrumentation inside the application may still be running, yet operators will find no traces.

## 3. Criteria for Choosing a Backend

Do not choose a backend solely on UI looks or how easy it is to run locally. Evaluate:

| Criterion | Questions to Ask When Choosing |
| --- | --- |
| Ingestion protocol | Does the backend accept OTLP directly? Is a Collector needed for protocol conversion? |
| Ingestion scale | What is the span rate per second and maximum trace size? |
| Storage | Does data live in memory, a database, or object storage? |
| Retention | How long must traces be kept? Do incident-investigation traces need archiving? |
| Searchability | Can you filter by service, time, duration, status, span name, and attributes? |
| Integration | Can traces link to existing logs, metrics, dashboards, and alerts? |
| Operations | How many components, replicas, storage systems, and backup mechanisms must be managed? |
| Security | Are authentication, authorization, TLS, tenant isolation, and data policies supported? |
| Cost | Do ingestion, indexing, storage, query, and operational costs fit the budget? |

Before deciding, answer four questions:

- Who will read traces: developers, SREs, operations, or multiple teams with different permissions?
- How long must traces be retained, and are there audit/incident-investigation requirements?
- Does the organization already use Grafana, Prometheus, Loki, or an existing tracing platform?
- Is a Collector needed to centralize processing, routing, and data protection before export?

## 4. Comparing Jaeger, Grafana Tempo, and Zipkin

| Criterion | Jaeger v2 | Grafana Tempo | Zipkin |
| --- | --- | --- | --- |
| Focus | Dedicated distributed tracing platform | Large-scale tracing backend integrated with Grafana | Lightweight tracing system, easy to start |
| Protocols | Accepts OTLP; supports some legacy formats | Accepts OTLP, Jaeger, and Zipkin formats | Zipkin ingestion API; can receive OTLP via Collector forwarding |
| Storage | OpenSearch/Elasticsearch/Cassandra as primary distributed backends; ClickHouse is experimental per version docs | Object storage such as S3-compatible, GCS, Azure; local mainly for dev/test | Pluggable storage such as MySQL, Elasticsearch, Cassandra |
| Querying | Search traces and view span trees via Jaeger UI/API | TraceQL, lookup by trace ID/attributes via Grafana | Filter by service, time, annotations, and view traces via UI |
| Ecosystem | Focused on tracing | Integrates with Grafana, Loki, and Prometheus | Simple, suited to small tracing setups |
| Best suited when | You need dedicated tracing and control over storage/querying | You already run the Grafana stack and need object-storage scale | You want a lightweight option or already run Zipkin |
| Trade-offs to consider | Requires operating a storage backend in production | Requires managing object storage and Tempo architecture | Must evaluate scalability, querying, and UI security |

### 4.1. Jaeger

**Jaeger** is an open-source distributed tracing platform. Jaeger v2 is built on the OpenTelemetry Collector framework and accepts OTLP natively. It can be deployed in all-in-one, collector, query, or ingester roles; Jaeger UI lets you find services, inspect trace trees, and investigate bottlenecks.

Strengths:

- Accepts OTLP over gRPC or HTTP, so Spring Boot applications can export directly with OpenTelemetry.
- UI is purpose-built for trace investigation and span timelines.
- Storage scales with OpenSearch, Elasticsearch, or Cassandra; ClickHouse is marked experimental in current docs.
- Stateless collector/query components can scale with load.

Points to note:

- All-in-one defaults to **in-memory storage**, suited for demos/local use; data is lost when the process stops.
- Production requires durable storage, retention, backups, and proper role separation.
- Jaeger is a backend for traces; metrics and logs still require their own systems.

### 4.2. Grafana Tempo

**Grafana Tempo** is a tracing backend designed for high-scale trace ingestion and cost-effective storage on object storage. Tempo accepts OTLP, Jaeger, and Zipkin formats; Grafana provides a datasource to query and visualize traces.

Strengths:

- Long-term trace storage on S3-compatible storage, Google Cloud Storage, or Azure Blob Storage.
- Supports **TraceQL** to query traces by spans and attributes.
- Connects with Grafana, Loki, and Prometheus; you can jump from metrics to traces or from traces to logs.
- Can derive metrics/service graphs from spans via the metrics-generator depending on configuration.

Points to note:

- Requires operating object storage and configuring retention/compaction properly.
- Local filesystem backend is for development and testing; production should use object storage.
- The query UI lives inside Grafana, requiring datasource configuration and access control.

### 4.3. Zipkin

**Zipkin** is a compact tracing option providing a collector, storage, query service, and web UI. It supports storage backends such as Cassandra, Elasticsearch, and MySQL. Spring Boot can pair Brave with Zipkin via the corresponding starter; alternatively, applications can export OTLP to a Collector that forwards to Zipkin.

Strengths:

- Easy to get started for small systems or basic tracing needs.
- Clear UI and query API.
- Can leverage familiar storage backends if you already operate MySQL, Elasticsearch, or Cassandra.

Points to note:

- Must evaluate search capabilities, scaling, and retention against real requirements.
- Zipkin architecture docs note that the web UI has no built-in authentication; place it behind an authenticated reverse proxy/gateway or expose it only on an administrative network.
- With Spring Boot 4, if standardizing on OpenTelemetry, prefer OTLP with a Collector. Support for the OpenTelemetry Zipkin exporter has undergone changes/deprecation; the Brave + Zipkin option has its own starter.

## 5. Quick Selection by Context

| Context | Option to Consider | Rationale |
| --- | --- | --- |
| Learning tracing, running locally, inspecting single requests | Jaeger all-in-one | Fast to run, includes OTLP receiver and UI |
| Team already uses Grafana, Prometheus, Loki | Tempo | Trace-to-logs/metrics integration and object storage |
| Small system wanting a basic tracing UI | Zipkin | Simple components, easy to adopt |
| Production with multiple apps and backends | OpenTelemetry Collector + appropriate backend | Decouples apps from backends, centralizes processing and routing |
| Need long-term trace retention on object storage | Tempo | Designed for object storage and TraceQL |

**Tip for Spring Modulith apps:** start with Jaeger locally to verify module spans. When moving to production, evaluate traffic and retention; if your organization already has a Grafana stack, consider Tempo. Whichever backend you choose, keeping instrumentation based on Micrometer/OTLP reduces vendor lock-in.
## 6. Enabling Trace Instrumentation in Spring Boot and Spring Modulith

### 6.1. Dependencies

The example below targets **Spring Boot 4.x** and a compatible Spring Modulith version. Use the BOM to manage versions instead of pinning individual artifacts:

```groovy
dependencies {
    implementation platform(
        "org.springframework.modulith:spring-modulith-bom:" + springModulithVersion
    )
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"
    implementation "org.springframework.boot:spring-boot-starter-opentelemetry"
}
```

`springModulithVersion` is a build variable that must be set to a **stable version compatible with the active Spring Boot release**. Do not copy preview or milestone versions into production. `spring-modulith-starter-insight` provides Modulith's Actuator and observability support; it instruments Spring components belonging to application module APIs to emit module entry spans. `spring-boot-starter-opentelemetry` adds Spring Boot's OpenTelemetry tracer/exporter to export traces via OTLP.

If you only need module instrumentation without Modulith Actuator, you can use the appropriate core observability artifact instead of the Insight starter.

### 6.2. Configuring service name, endpoint, and sampling

Example OTLP/HTTP configuration sending to an OpenTelemetry Collector listening on port 4318:

```yaml
spring:
  application:
    name: shop-application

management:
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: "http://localhost:4318/v1/traces"
```

Meaning:

- `spring.application.name` sets a stable service name for finding traces in the backend.
- `management.opentelemetry.tracing.export.otlp.endpoint` is the OTLP/HTTP trace ingestion URL. If the Collector or backend runs on another host/container, replace `localhost` with a hostname reachable from the application.
- `management.tracing.sampling.probability: 1.0` samples 100% in learning/test environments. **Do not default to 100% in production** under high traffic.

Spring Boot currently samples 10% of requests by default to avoid overloading backends. Choose a ratio based on volume, cost, and investigation goals. With OpenTelemetry, Spring Boot also supports parent-based trace ID ratio sampling; ensure spans within the same trace follow the parent's sampling decision.

**Version note:** Examples use Spring Boot 4.x configuration. Spring Boot 3.x lines use different OTLP dependencies and property names; consult the reference documentation for your exact Boot line before copying. Do not mix the Zipkin/Brave starter with the OpenTelemetry starter in the same pipeline unless intentionally configured.

## 7. Running Jaeger Locally to Verify Traces

Jaeger all-in-one is a quick way to check whether an application is exporting OTLP. Example using the Jaeger 2.23.0 image:

```bash
docker run --rm --name jaeger -p 16686:16686 -p 4317:4317 -p 4318:4318 cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Once the container is running:

| Port | Role |
| --- | --- |
| `4317` | OTLP/gRPC receiver |
| `4318` | OTLP/HTTP receiver |
| `16686` | Jaeger UI |

If the application runs on the same host machine, configure the endpoint:

```yaml
management:
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: "http://localhost:4318/v1/traces"
```

Open `http://localhost:16686`, select service `shop-application` and the most recent time window, and search for traces after sending a test request.

**Limitation:** all-in-one defaults to in-memory storage. Traces exist only while the Jaeger process is running and are unsuitable for production retention. Do not expose container UI/OTLP ports to public networks.

## 8. Using OpenTelemetry Collector as an Intermediate Pipeline

In production, running a Collector close to applications decouples application lifecycles from backends. The Collector can receive OTLP, apply processors, batch data, and forward to one or more backends. It can also filter or redact sensitive attributes before export.

```mermaid
flowchart LR
    A["Spring Boot services"] -->|"OTLP HTTP/gRPC"| B["OpenTelemetry Collector"]
    B --> C["memory_limiter"]
    C --> D["batch / filter / attributes"]
    D --> E["OTLP exporter"]
    E --> F["Jaeger / Tempo / backend"]
```

### 8.1. Minimal Collector configuration example

The example below shows a Collector receiving OTLP on both HTTP and gRPC, limiting memory, batching, and sending OTLP/gRPC to Tempo on the same internal network:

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
  otlp/tempo:
    endpoint: tempo:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/tempo]
```

In this example:

- `tempo:4317` is Tempo's DNS/service name and OTLP/gRPC port on the deployment network. For another backend, change the exporter and endpoint to match a protocol the backend supports.
- `memory_limiter` helps bound memory pressure; `batch` reduces send frequency and connection overhead.
- `0.0.0.0` is only for listening inside a protected container network. In other environments, restrict the bind address and firewall rules per network design.
- Collector config must reference components in `service.pipelines`; defining a receiver/exporter without attaching it to a pipeline does not enable it.

This is a minimal template to understand the flow. Production requires adding TLS/mTLS, authentication, appropriate queue/retry settings, resource limits, health checks, and telemetry for the Collector itself.

### 8.2. Pointing the application to the Collector

When the Collector shares a network with the application, update the Spring Boot endpoint:

```yaml
management:
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: "http://otel-collector:4318/v1/traces"
```

The application only needs to know the Collector address; the Collector handles routing to Tempo/Jaeger. This lets you switch backends or fan out to multiple destinations without modifying every service's config.

### 8.3. When should you send directly?

| Send directly to backend | Send via Collector |
| --- | --- |
| Local demo, one app, one backend | Multiple apps and multiple backends |
| Minimal data processing needs | Need batching, filtering, redaction, routing, or tail sampling |
| Fewer operational components | Need centralized TLS, authentication, and exporter management |
| Suited for initial verification | Suited as a shared production pipeline |

The Collector does not automatically guarantee zero data loss. Configure sending queues, retries, persistent queues where appropriate, and monitor rejected or dropped spans.
## 9. Configuring Other Backends

### 9.1. Jaeger via OTLP

Jaeger v2 accepts OTLP/gRPC on port 4317 and OTLP/HTTP on port 4318. A Spring Boot application can therefore send directly:

```yaml
management:
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: "http://jaeger:4318/v1/traces"
```

Or send to a Collector and use an OTLP/gRPC exporter pointing to `jaeger:4317`. The Jaeger UI is typically exposed on port 16686 in all-in-one setups. Production must configure durable storage instead of memory.

### 9.2. Grafana Tempo via OTLP

Tempo accepts OTLP. With a Collector on the same network, an exporter can send to Tempo's receiver. Grafana must be configured with a Tempo datasource to query and display traces.

Key setup items:

- Expose Tempo's OTLP ingest endpoint only inside the service network.
- Object storage (S3-compatible, GCS, or Azure Blob Storage) for production persistence.
- Retention, compaction, and ingest/query limits sized to load.
- Grafana datasource pointing to the right Tempo query endpoint; enable team-based access controls.
- TraceQL or filters searching by service, span name, duration, and attributes.

Tempo supports lookup by trace ID and searching over trace data. When using object storage, query cost and speed depend on data volume, retention, compaction, and how attributes are queried.

### 9.3. Zipkin with Spring Boot

If your project chose **Brave + Zipkin**, Spring Boot provides a dedicated starter and Zipkin endpoint:

```groovy
dependencies {
    runtimeOnly "org.springframework.boot:spring-boot-starter-zipkin"
}
```

```yaml
management:
  tracing:
    export:
      zipkin:
        endpoint: "http://zipkin:9411/api/v2/spans"
```

This is the Brave/Zipkin approach, not an OTLP configuration. If you want to standardize applications on OpenTelemetry, you can send OTLP to a Collector and have the Collector forward to Zipkin using an exporter included in your distribution. Check your Spring Boot version because OpenTelemetry Zipkin exporter support has changed; do not assume both configurations can be toggled on together arbitrarily.

## 10. Sampling: Controlling Exported Trace Volume

Recording every request under heavy load can rapidly explode span volume. Sampling decides which traces are stored and sent to the backend.

### Head sampling

Spring Boot configures sampling probability at the start of the flow:

```yaml
management:
  tracing:
    sampling:
      probability: 0.1
```

With `0.1`, the goal is to sample about 10% of traces per the configured sampler. Spring Boot's current default sampling is 10%. Pick a ratio based on volume, cost, and investigation goals. With OpenTelemetry, Spring Boot also supports a parent-based trace ID ratio sampler; ensure spans within the same trace follow the parent's sampling decision.

### Tail sampling

Tail sampling decides whether to keep a trace after the Collector has received enough data, allowing you to prioritize error traces, slow traces, or traces with specific attributes. It helps retain anomalous traces without storing 100% of traffic.

However, tail sampling requires managing trace state and memory in the Collector; spans belonging to the same trace must be routed to the same sampler instance/trace-aware pipeline. You must control timeouts, decision wait times, and in-flight trace limits. Do not add tail sampling just to boost error trace capture without sizing Collector capacity first.

### Suggested strategy

| Environment | Strategy |
| --- | --- |
| Local/dev | Sample 100% during learning and testing |
| Test/staging | Sample high enough to cover main flows, errors, and async paths |
| Low-traffic production | Can use a higher ratio after measuring cost |
| High-traffic production | Ratio-based head sampling; consider tail sampling to prioritize errors/slow traces |

Sampling must remain consistent across a distributed trace. Do not let individual modules pick independent ratios in a way that leaves a trace with only fragmented spans.

## 11. Querying and Verifying Stored Traces

Once the backend is running, verify layer by layer instead of merely opening the UI and jumping to conclusions.

### Verification checklist

1. **Application creates spans:** send a real request through a module API, e.g., `order` calling `payment`.
2. **Sampling allows it:** the request falls within the sampled ratio.
3. **Exporter sends successfully:** endpoint, HTTP/gRPC protocol, port, TLS, and authentication are correct.
4. **Collector receives it:** no receiver, processor, or exporter errors; pipeline is enabled.
5. **Backend stores it:** ingest/storage limits are not exceeded and the trace is not dropped.
6. **UI queries accurately:** select the right service, time range, and backend datasource.
7. **Module spans carry metadata:** check `module.identifier`, `module.name`, `module.method`, and `module.invocation-type`.

### Expected trace tree example

```text
HTTP POST /orders
└── order / OrderFacade.place
    ├── payment / PaymentOperations.authorize
    │   └── HTTP client / payment-gateway
    └── inventory / InventoryListener.on
```

This is an illustrative structure. The `inventory` listener may run asynchronously and appear in a separate trace if context is not propagated or if the event is reprocessed after a transaction/restart. When reading traces, distinguish **static module dependencies** from **executed spans**.

### Searching by trace ID and attributes

An investigation typically starts from:

- Service name: `shop-application`.
- Time window when the request occurred.
- Target span name or module method.
- Trace ID taken from logs containing correlation/tracing context.
- Attributes such as `module.identifier=payment` or `module.invocation-type=bean`.
- Span duration and error status.

Do not put `orderId`, email, tokens, or sensitive payloads into attributes just for search convenience. If you need to correlate an order, use an approved correlation ID with appropriate data protection policies.

## 12. Security, Retention, and Operational Cost

Traces can contain URLs, SQL metadata, exceptions, user/tenant attributes, and business correlation details. Before exporting outside the application, define what data may be stored and who may access it.

### Securing the pipeline

- Use TLS or mTLS between applications, the Collector, and the backend across networks.
- Enable authentication on OTLP receivers/exporters or place the Collector behind a secured gateway.
- Restrict ingest/query ports to private networks; do not expose Jaeger UI, Grafana, or Zipkin UI to the Internet without proper authentication.
- Use Collector processors to strip/redact sensitive attributes before export when policy requires.
- Enforce datasource and tenant permissions per user group; audit access when needed.

### Retention and sampling

Traces are often high-volume and lose investigative value over time. Choose retention based on investigation needs, sampling ratio, spans per trace, attribute size, index/query/storage costs, and archival requirements. Do not retain all traces indefinitely.

## 13. Diagnosing Missing Traces

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Service missing in UI | No spans exported yet; sampling dropped requests; different service name | Check app logs, sampling, resource attributes, and service name |
| Collector receives no traces | Wrong host/port/path or protocol; receiver not enabled | Check OTLP HTTP endpoint, ports 4317/4318, and pipeline |
| HTTP 404 on export | Wrong path or sending OTLP to query/UI port | Verify exact receiver endpoint; UI port is not the ingest port |
| HTTP 401/403 | Missing or invalid authentication | Check headers/tokens, gateway policy, and receiver permissions |
| TLS handshake error | Mismatched CA/certificate/hostname | Check TLS trust chain and hostname |
| Collector receives but backend has no traces | Wrong exporter endpoint, queue failure, backend rejects or drops | Check Collector logs/metrics and backend ingestion metrics |
| Only partial spans visible | Inconsistent sampling, lost propagation, dropped spans | Check parent-based sampling, trace context, and collector pipeline |
| Trace lacks module spans | Missing Modulith observability or bean not in module API | Check Insight starter, API package, and Spring bean call site |
| Async listener appears in separate trace | Missing context propagation or event retried | Check Reactor/Executor context propagation and correlation ID |
| Traces vanish after local Jaeger restart | All-in-one uses in-memory storage | Use persistent storage where data durability is needed |
| Slow queries or old traces missing | Retention/index/object storage/query range | Check retention, backend health, time window, and indexed attributes |

### Practical debugging order

1. Check whether the application creates module spans in trace/debug output.
2. Check exporter logs and the OTLP endpoint.
3. Send a sample trace to the Collector; confirm the Collector receiver gets it.
4. Check whether processors filter/drop the trace.
5. Check the exporter and backend ingestion status.
6. Search the UI with service name and a wider time range; then filter by module attributes.
7. If still missing, verify sampling and trace context propagation.

## 14. Hands-On Exercise

A Spring Boot application has modules `order`, `payment`, and `inventory`. The application already produces module spans, yet the development team cannot view traces on a dashboard.

**Requirements:**

1. Explain why having `spring-modulith-starter-insight` alone is not enough for traces to appear in the UI.
2. Pick one backend among Jaeger, Tempo, and Zipkin for a local environment; state your reasoning.
3. Configure Spring Boot 4 to send OTLP/HTTP to a Collector on port 4318.
4. Write a Collector config receiving OTLP, applying `memory_limiter` and `batch`, and forwarding to the backend.
5. Describe how to verify the `payment` module span is present in the trace.
6. Explain why Jaeger all-in-one is unsuitable for storing production traces by default.
7. Propose appropriate sampling and retention settings for staging and production.

**Suggested answers:**

- The Insight starter enables Modulith Actuator/observability; you still need a tracer/exporter and a backend to receive/store traces.
- Jaeger all-in-one is convenient locally because it includes an OTLP receiver and UI; default storage is in-memory.
- A Boot 4 endpoint looks like `http://otel-collector:4318/v1/traces` when the Collector uses OTLP/HTTP.
- The Collector must declare receivers, processors, exporters, and wire them into `service.pipelines.traces`.
- Search by service name and check `module.identifier=payment`, `module.method`, and parent/child spans.
- Production requires durable storage, authentication, TLS, retention, and load-aware sampling.

## 15. Key Takeaways

**Choosing a backend to store and display traces is a decision about protocols, storage, query capabilities, retention, and operational capacity.** Jaeger fits dedicated tracing and OTLP; Tempo fits the Grafana stack and object storage; Zipkin is a compact choice for basic needs. OpenTelemetry Collector can sit between applications and backends to centralize ingestion, processing, and routing.

In Spring Modulith, enable module observability, configure Spring Boot's Micrometer Tracing/OTLP exporter, choose appropriate sampling, and verify step by step from application to backend. Once traces are stored, read module spans alongside the trace tree to see which modules were actually invoked, where time is spent, and whether asynchronous listeners remain part of the same trace. Protect data, bound retention, and monitor dropped spans so observability remains reliable in real operations.

## References

1. [Spring Modulith – Production-ready Features, Observing Application Modules](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, module entry spans, and observability.
2. [Spring Boot 4 – Tracing](https://docs.spring.io/spring-boot/4.0/reference/actuator/tracing.html): OpenTelemetry OTLP starter, Zipkin/Brave, exporter endpoints, and sampling.
3. [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): OTLP common configuration, endpoints, and headers.
4. [OpenTelemetry Collector – Configuration](https://opentelemetry.io/docs/collector/configuration/): receivers, processors, exporters, and pipelines.
5. [Jaeger 2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): OTLP ingest ports, read APIs, and formats.
6. [Jaeger 2.23 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): distributed storage and archive storage.
7. [Jaeger 2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): all-in-one and local UI.
8. [Grafana Tempo – Overview](https://grafana.com/docs/tempo/latest/): tracing backend, TraceQL, and Grafana integration.
9. [Grafana Tempo – Object Storage](https://grafana.com/docs/tempo/latest/reference-tempo-architecture/object-storage/): S3, GCS, Azure, and local storage.
10. [Grafana Tempo – Set up for Tracing](https://grafana.com/docs/tempo/latest/set-up-for-tracing/): instrumentation, Collector/pipeline, and backend.
11. [OpenZipkin – Architecture](https://zipkin.io/pages/architecture.html): collector, storage, query service, and UI.