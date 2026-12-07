# Integrating Tracing Backends Like Jaeger or Tempo via the Right Export Path

## Learning Objectives

After this lesson, learners will be able to:

- Explain the roles of the OpenTelemetry SDK, OTLP exporter, Collector, and trace backend in the trace pipeline.
- Choose between Jaeger and Grafana Tempo as the trace storage and query system for Java/Spring Boot applications.
- Configure the Java Agent or SDK to send OTLP/gRPC and OTLP/HTTP to a backend directly or via the Collector.
- Configure the Jaeger OTLP receiver and Tempo distributor receiver with the right protocol, endpoint, and bind address.
- Design a Collector pipeline that receives traces once and routes them to one or more backends.
- Distinguish ingest ports from query/UI ports and verify stored traces.
- Design TLS, authentication, multi-tenancy, sampling, and retention suited to the deployment environment.
- Migrate off legacy Jaeger clients/exporters to the OpenTelemetry API/SDK and OTLP.
- Diagnose protocol, endpoint, network, sampling, storage, and query issues.

## Context

This lesson belongs to the **Ecosystem Compatibility** chapter in the **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY** module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context; designing spans, propagation, sampling, and semantic conventions; and exporting telemetry via the Collector to diagnose cross-service request flows.

OpenTelemetry standardizes how applications generate and transmit telemetry. Jaeger and Grafana Tempo are systems for receiving, storing, and querying distributed traces. They do not require applications to use backend-specific SDKs: applications can be instrumented with the OpenTelemetry Java Agent or OpenTelemetry SDK and then send traces via OpenTelemetry Protocol (OTLP).

In this architecture, distinguish three roles:

- **Instrumentation and SDK:** create spans, attach Resource/attributes, apply samplers, and manage exports.
- **Collector or OTLP receiver:** receive telemetry, process/batch/filter/route, and forward it.
- **Trace backend:** store traces and provide APIs/UIs for searching and analysis.

Jaeger and Tempo focus on traces. Jaeger does not store metrics and logs as standalone OpenTelemetry signals. Tempo is also a trace backend; Tempo's metrics generator can derive certain metrics from spans, but it does not replace a metrics backend or log backend. Therefore, a complete observability system typically routes traces to Jaeger/Tempo, metrics to Prometheus or a compatible system, and logs to a log storage system.

## 1. Standard Path from Java/Spring Boot to a Trace Backend

An instrumented application can send traces directly to Jaeger/Tempo over OTLP, or send them to the OpenTelemetry Collector first:

```mermaid
flowchart LR
    A[Java / Spring Boot] --> B[OpenTelemetry Java Agent or SDK]
    B --> C[OTLP exporter]
    C --> D[OpenTelemetry Collector]
    D --> E[Jaeger]
    D --> F[Grafana Tempo]
    D --> G[Metrics backend]
    D --> H[Logs backend]
    E --> I[Jaeger UI / Query API]
    F --> J[Grafana Explore / TraceQL]
```

The Collector is not a strict prerequisite for using Jaeger or Tempo. For local environments, an application can send directly to the backend's OTLP receiver. In production, the Collector is often valuable for centralizing TLS/authentication, batching, retries, filtering, tail sampling, tenant routing, and fan-out to multiple backends.

### 1.1. OTLP Is the Transport Protocol; Jaeger/Tempo Is the Backend

OTLP defines how trace data is transmitted using Protobuf over gRPC or HTTP. The backend decides how data is stored, queried, and displayed. There is no need to convert spans into a Jaeger-specific format once Jaeger accepts OTLP.

| Component | Responsibility |
|---|---|
| OpenTelemetry Java Agent | Instruments libraries/frameworks and initializes the SDK |
| OpenTelemetry SDK | Manages TracerProvider, samplers, span processors, and exporters |
| OTLP exporter | Sends spans over gRPC or HTTP |
| OpenTelemetry Collector | Receives, processes, and routes telemetry |
| Jaeger | Receives and stores traces; provides query API and UI |
| Grafana Tempo | Receives and stores traces; serves queries via Grafana/API |
| Grafana | Displays traces from Tempo and links them with metrics/logs |

### 1.2. Ingest Ports Differ from Query Ports

Common ports in default deployments:

| System | Port | Function |
|---|---:|---|
| Jaeger OTLP/gRPC | 4317 | Receives traces over OTLP gRPC |
| Jaeger OTLP/HTTP | 4318 | Receives traces over OTLP HTTP; trace endpoint is `/v1/traces` |
| Jaeger UI/query HTTP | 16686 | Web UI and query API |
| Tempo OTLP/gRPC | 4317 | Distributor receives traces over OTLP gRPC |
| Tempo OTLP/HTTP | 4318 | Distributor receives traces over OTLP HTTP |
| Tempo HTTP API | 3200 | Query API and operational endpoints |
| Grafana UI | 3000 | Explore traces when using the Tempo datasource |

Default ports can be changed by configuration, Helm charts, reverse proxies, or deployment topology. Do not send OTLP to UI/query ports and do not use an ingest port as Grafana's datasource URL.

## 2. Choosing Jaeger or Grafana Tempo

Both can receive OTLP traces. The choice depends on storage architecture, query model, scale, operational capability, and the existing ecosystem.

| Criterion | Jaeger | Grafana Tempo |
|---|---|---|
| Focus | Distributed tracing backend with its own query API and UI | Distributed tracing backend deeply integrated with Grafana |
| Ingest | OTLP, Jaeger, and Zipkin receivers depending on version/config | OTLP is the recommended format; also supports Jaeger/Zipkin/Kafka |
| Interface | Built-in Jaeger UI | Grafana Explore and Tempo datasource |
| Querying | Search services, operations, tags, and traces via Jaeger query APIs | TraceQL and trace search via Grafana/Tempo API |
| Storage | Depends on storage backend and deployment mode | Object storage is the common model for scaled deployments |
| Metrics from traces | Can enable Service Performance Monitoring and related components | Metrics generator can produce span metrics/service graphs |
| Native logs/metrics | Requires separate backends | Requires separate backends |
| Deployment | All-in-one for local; collector/query/ingester for separated roles | Monolithic for simplicity; microservices mode for distributed deployments |

### 2.1. When to Choose Jaeger

Jaeger fits well when:

- Operations teams want a dedicated trace query UI and are familiar with the Jaeger model.
- Legacy producers still sending Jaeger or Zipkin formats need support during a migration phase.
- You want to deploy collector, query, and ingester roles separately as scale grows.
- You want to use the Jaeger query API and tooling ecosystem already integrated with Jaeger.

Jaeger v2 is built on the OpenTelemetry Collector framework and configured using YAML pipelines similar to the Collector. Jaeger all-in-one is convenient for experimentation, but its default in-memory configuration is not suitable for retaining data across restarts.

### 2.2. When to Choose Tempo

Tempo fits well when:

- The organization already uses Grafana for dashboards, alerts, and Explore.
- You want to store traces on object storage in a scalable architecture.
- You want to investigate traces using TraceQL and link them with metrics/logs via Grafana.
- You want to ingest OTLP directly or through the Collector/Alloy.

Tempo separates ingestion and querying. The distributor receives traces; processing and storage components write trace blocks to the configured backend; the querier/query frontend serves queries. In simple deployments, components can run in a single process; microservices mode requires appropriate storage and queue architecture.

### 2.3. No Instrumentation Changes Required When Switching Backends

If the application already emits OTLP with stable semantic conventions, you can switch the destination from Jaeger to Tempo simply by changing the endpoint or Collector exporter. Do not change span names, Resource attributes, or business instrumentation just to match a specific UI unless there is a clear reason.

## 3. Jaeger Receiving OTLP Traces

The Jaeger backend has supported receiving traces directly via OTLP since Jaeger v1.35. Standalone Jaeger clients/SDKs have been retired; new applications should use the OpenTelemetry API, SDK, and instrumentation, then send OTLP to Jaeger.

### 3.1. Running Jaeger All-in-One for Testing

Jaeger 2.x can run all-in-one in a container:

```bash
docker run --rm --name jaeger \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Open `http://localhost:16686` to access the Jaeger UI. All-in-one defaults to in-memory storage in the quickstart example; traces will be lost when the container restarts. Use this setup only for local development, demos, and integration tests.

With Jaeger v1 all-in-one, the OTLP receiver may need to be enabled via `COLLECTOR_OTLP_ENABLED=true` depending on version and packaging. Do not apply v1 configuration variables to Jaeger v2 without checking the corresponding version documentation.

### 3.2. Configuring Jaeger v2

Jaeger v2 takes configuration via a YAML file with a `receivers`/`processors`/`exporters`/`extensions` structure similar to the OpenTelemetry Collector. Example OTLP receiver snippet:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

The snippet above only describes OTLP reception; a complete Jaeger v2 config file must also declare pipelines, storage extensions, and query extensions matching the deployment role. Use official configuration examples for the exact Jaeger version and storage backend selected.

Jaeger v2 can read environment variables in YAML using Jaeger's own configuration syntax, but it does not behave identically to Jaeger v1's environment-variable mechanism. Prefer versioned config files and verify the schema for the running release.

### 3.3. Sending Directly from the Java Agent to Jaeger

With the Java Agent, point the OTLP exporter to Jaeger:

```bash
OTEL_SERVICE_NAME=orders-api \
OTEL_TRACES_EXPORTER=otlp \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4317 \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

If using OTLP/HTTP:

```bash
OTEL_SERVICE_NAME=orders-api \
OTEL_TRACES_EXPORTER=otlp \
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf \
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4318 \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

With OTLP/HTTP, the exporter usually appends `/v1/traces` to the base endpoint. If setting a trace-specific endpoint, the URL must follow the exporter's signal-specific endpoint rules; do not append the path twice. With Java Agent 2.x, declare the protocol explicitly to avoid relying on defaults that vary across versions.

Jaeger only accepts the trace signal in this OTLP pipeline. If the same application emits metrics and logs, configure separate exporters/pipelines for their corresponding backends.

## 4. Tempo Receiving OTLP Traces

Tempo receives OTLP at the distributor. OTLP/gRPC typically uses port 4317 and OTLP/HTTP uses port 4318. Grafana Tempo recommends OTLP as the ingest protocol for OpenTelemetry applications and the Collector.

### 4.1. Configuring the Tempo OTLP Receiver

Receiver configuration snippet:

```yaml
server:
  http_listen_port: 3200

distributor:
  receivers:
    otlp:
      protocols:
        grpc:
          endpoint: 0.0.0.0:4317
        http:
          endpoint: 0.0.0.0:4318
```

This is only the receiver/query server portion; it must be combined with storage, WAL, compaction, and Tempo deployment mode configuration. Do not use this snippet as a complete production config without configuring where trace blocks are stored and the other required components.

Since Tempo 2.7, OTLP receivers default to binding to localhost instead of all network interfaces. When running in Docker/Kubernetes and receiving data from a Collector or applications in other containers, configure a reachable bind endpoint such as `0.0.0.0` in the example. Only expose receivers within trusted networks or protect them with TLS, authentication, and network policies.

### 4.2. Sending Directly from the Java Agent to Tempo

OTLP/gRPC:

```bash
OTEL_SERVICE_NAME=orders-api \
OTEL_TRACES_EXPORTER=otlp \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
OTEL_EXPORTER_OTLP_ENDPOINT=http://tempo:4317 \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

OTLP/HTTP:

```bash
OTEL_SERVICE_NAME=orders-api \
OTEL_TRACES_EXPORTER=otlp \
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf \
OTEL_EXPORTER_OTLP_ENDPOINT=http://tempo:4318 \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

In Grafana, add a Tempo datasource pointing to Tempo's HTTP query endpoint, typically `http://tempo:3200` on the same network. Then open Explore, select the Tempo datasource, and search traces by service name, Trace ID, or TraceQL.

### 4.3. Multi-Tenancy in Tempo

When multi-tenancy is enabled, Tempo uses the `X-Scope-OrgID` header to identify the tenant. The Collector exporter must send the header matching the target tenant:

```yaml
exporters:
  otlp/tempo:
    endpoint: tempo:4317
    headers:
      X-Scope-OrgID: team-orders
    tls:
      insecure: true
```

In the example above, `insecure: true` is only for test environments without TLS. In production, configure TLS and appropriate authentication; do not allow clients to arbitrarily pick their own tenant without identity verification and routing controls.

## 5. Using the OpenTelemetry Collector as a Central Export Point

The Collector lets applications know only a single OTLP endpoint. The platform can change backends, add sampling/filtering, add tenant routing, or send traces to multiple destinations without modifying applications.

### 5.1. Collector Receiving OTLP and Sending Traces to Jaeger

Pipeline example using OTLP/gRPC:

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
    limit_mib: 400
  batch:

exporters:
  otlp/jaeger:
    endpoint: jaeger:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger]
```

The `otlp` exporter uses gRPC. `tls.insecure: true` is only suitable for local development or test networks without TLS. Production requires configuring CA and TLS matching the Jaeger receiver.

### 5.2. Collector Sending Traces to Tempo via gRPC

Change the target exporter:

```yaml
exporters:
  otlp/tempo:
    endpoint: tempo:4317
    tls:
      insecure: true
```

In the pipeline:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/tempo]
```

If Tempo enables TLS, the Collector must trust Tempo's CA and present a client certificate/key if mTLS is required. If Tempo enables multi-tenancy, add the tenant header according to an authenticated policy.

### 5.3. Collector Sending Traces to Tempo via HTTP

Use the `otlphttp` exporter:

```yaml
exporters:
  otlphttp/tempo:
    endpoint: http://tempo:4318
```

With a base endpoint, the exporter constructs the OTLP/HTTP signal path, such as `/v1/traces`. If using a signal-specific endpoint, supply the complete URL as required by the exporter config. When a reverse proxy sits in front, verify the proxy does not strip paths or alter methods/bodies.

### 5.4. Fanning Out Traces to Both Jaeger and Tempo

The Collector can export the same trace pipeline to multiple backends:

```yaml
exporters:
  otlp/jaeger:
    endpoint: jaeger:4317
    tls:
      insecure: true
  otlp/tempo:
    endpoint: tempo:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger, otlp/tempo]
```

Fan-out is useful during migrations or backend comparisons. It also increases network traffic, storage, ingestion, and indexing costs. If one exporter fails, monitor that exporter's queue/retries; do not assume both backends always hold identical data just because they share a pipeline.

### 5.5. Routing Metrics and Logs to Separate Backends

Jaeger and Tempo are trace backends. A single Collector can declare multiple pipelines:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/tempo]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [prometheusremotewrite/metrics]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/logs]
```

The exporter names in the metrics/logs example are placeholders for the respective backends; valid exporter instances must be declared in the `exporters` section. Do not configure a Jaeger or Tempo exporter as if it could store metrics/logs.

## 6. Configuring Spring Boot and the Java Agent

### 6.1. Using the Java Agent

The Java Agent is a fast way to instrument supported frameworks and libraries. Example of an application sending traces to the Collector:

```bash
OTEL_SERVICE_NAME=orders-api \
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging \
OTEL_TRACES_EXPORTER=otlp \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317 \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

When the Collector forwards to Jaeger or Tempo, the application does not need to know the specific backend. Changing backends only requires updating the Collector exporter.

### 6.2. Using Spring Boot OpenTelemetry SDK Integration

If the application manages the OpenTelemetry SDK itself, configure `OtlpGrpcSpanExporter` or `OtlpHttpSpanExporter` along with `BatchSpanProcessor`. With the Java SDK, exporter dependencies must match the API/SDK version in use.

Illustrative example of initializing a gRPC exporter:

```java
OtlpGrpcSpanExporter spanExporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .addSpanProcessor(
            BatchSpanProcessor.builder(spanExporter).build())
        .setResource(
            Resource.getDefault().merge(
                Resource.create(
                    Attributes.of(
                        AttributeKey.stringKey("service.name"),
                        "orders-api"))))
        .build();
```

This shows only the core `TracerProvider` setup; production applications also need to register `OpenTelemetrySdk`, configure propagators, register shutdown hooks, and manage lifecycles. Do not initialize a second SDK if a Spring Boot starter or the Java Agent already manages the SDK for the process.

### 6.3. Do Not Mix Two SDK Owners

A common mistake is loading the Java Agent while also creating another global SDK inside Spring configuration. This can cause duplicate spans, inconsistent context, or exporters sending data twice.

Pick one clear ownership model:

- The Java Agent owns auto-instrumentation and the SDK; the application uses the OpenTelemetry API to create manual spans if needed.
- The Spring Boot starter/SDK configuration owns providers and exporters; do not load the Java Agent at the same time unless integration is explicitly designed.

When using the Java Agent, retrieve the agent-provided OpenTelemetry API via the global API to create custom spans instead of instantiating an independent SDK.

## 7. Standardizing Resource and Trace Data

For consistent querying in Jaeger or Tempo, services should share conventions:

- `service.name`: stable service name without pod IDs or instance IDs.
- `service.namespace`: product/domain group if applicable.
- `service.version`: application version.
- `deployment.environment.name`: deployment environment.
- `cloud.region`, `k8s.cluster.name`, `k8s.namespace.name`: relevant infrastructure metadata.

Avoid using per-request changing values such as user ID, order ID, or request ID as Resource attributes. Those values belong in span attributes or log fields according to purpose and data policies.

### 7.1. Span Names and Semantic Conventions

Backends can display any span, but search quality depends on naming and attributes:

- HTTP spans follow HTTP semantic conventions.
- Database spans use database semantic conventions and avoid recording raw queries containing sensitive data.
- Messaging spans reflect appropriate operations and destinations.
- Custom spans use meaningful operation names without embedding dynamic IDs into the span name.

Good span name examples:

```text
POST /api/orders
orders.validate
payment.authorize
SELECT orders
```

Avoid span names like `POST /api/orders/12345` or `payment.authorize.customer-987`, because dynamic values inflate cardinality and make searching harder.

## 8. Propagation and Cross-Service Linking

Jaeger/Tempo store trace data after export; they cannot stitch two requests into one trace if context propagation was already lost upstream.

For HTTP, OpenTelemetry commonly uses W3C Trace Context:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Verify:

1. Server instrumentation extracts the incoming context.
2. The server span becomes the active span.
3. Client instrumentation injects context into the outbound request.
4. Downstream servers create child spans from the parent context.
5. All spans share the same Trace ID and have distinct Span IDs.

If each service generates an independent Trace ID, the backend still displays individual traces, but there is no cross-service distributed trace. Check propagators, proxy/header allowlists, async contexts, and message headers.

## 9. Sampling and Trace Completeness

Sampling usually happens before the backend stores data:

- Head sampling in the SDK decides up front whether a trace is recorded/exported.
- Parent-based sampling makes downstream services honor the sampled flag from the parent context.
- Tail sampling in the Collector can decide based on the full trace, but requires routing so spans sharing a Trace ID reach the same sampler instance.

Jaeger and Tempo can only query spans that were sent and stored. If a trace is missing, check sampling before concluding the backend is broken.

During integration testing, use appropriate sampling to keep test requests. Do not turn on 100% sampling in production just to troubleshoot a search issue. If sampling ratios differ across two backends during fan-out, the two backends may store different datasets when sampling happens on separate pipelines.

## 10. TLS, Authentication, and Network Boundaries

### 10.1. OTLP/gRPC

The Collector and backend must agree on:

- Hostname and port.
- gRPC transport.
- TLS CA trust.
- Server certificate name.
- Client certificate/key if using mTLS.
- Authentication metadata if required by the backend.

`tls.insecure: true` in a Collector exporter should only be used in local development. Production should enable TLS and not bypass certificate verification.

### 10.2. OTLP/HTTP

For HTTP, verify:

- Scheme (`http` or `https`).
- Port and base path.
- `/v1/traces` path.
- Content type and Protobuf payload.
- HTTP headers/authentication.
- Reverse proxy timeouts, body size limits, and request routing.

If receiving HTTP 404, the exporter may be sending to the wrong path or a proxy may be stripping a prefix. If 401/403, check tokens, tenants, and trace write permissions.

### 10.3. Securing the Query/UI

Ingest endpoints and query/UI endpoints may have different access privileges. Do not expose the Jaeger UI or Tempo query API directly to the public Internet without authentication, TLS, authorization, and network controls.

In particular, traces can contain URLs, database attributes, exception messages, tenant identifiers, and business metadata. Review data minimization and access policies before granting broad query access.

## 11. Finding Traces in Jaeger and Tempo

### 11.1. Jaeger UI

Open the Jaeger UI and select service name, operation, and time range. You can search by:

- Service.
- Operation.
- Duration.
- Tags/attributes.
- Trace ID.

If the trace ID is already known, look up the trace directly to inspect spans, parent-child structure, timestamps, events, and errors. With Jaeger v2, the query UI is provided via the `jaeger_query` extension; the default HTTP port is typically 16686.

### 11.2. Grafana Explore with Tempo

In Grafana:

1. Add a Tempo datasource pointing to the query endpoint, typically `http://tempo:3200`.
2. Open Explore and select the Tempo datasource.
3. Search by service/resource attributes or TraceQL.
4. Open a trace and inspect the span timeline, attributes, status, and service graph if the metrics generator is enabled.

Tempo does not provide a standalone Jaeger-style UI; Grafana is the common query interface. You can also use the Tempo HTTP API to query from automation or tests.

### 11.3. Distinguishing Un-ingested Traces from Unfound Traces

When the UI returns no results, check in order:

1. Did the application create spans and did the sampler keep the trace?
2. Did the exporter send OTLP successfully?
3. Did the Collector receive and forward it?
4. Did the backend accept the request?
5. Did storage write the trace and is the query path working?
6. Does the query use the right service name, tenant, and time range?

A trace may be ingested yet fail to show up in search results because of a wrong time range, wrong tenant header, unexpected Resource attribute, or index/search lag.

## 12. End-to-End Testing with `telemetrygen`

Before investigating the Java application, you can test the receiver/backend independently using `telemetrygen`.

Example sending traces over OTLP/gRPC to Jaeger or Tempo:

```bash
telemetrygen traces \
  --otlp-endpoint localhost:4317 \
  --otlp-insecure \
  --rate 5 \
  --duration 10s
```

This command sends a stream of test traces to the OTLP/gRPC receiver. With Tempo, you can test the query API using the default service name `telemetrygen`:

```bash
curl -G -s http://localhost:3200/api/search \
  --data-urlencode 'q={ resource.service.name = "telemetrygen" }'
```

With Jaeger, open the UI at `http://localhost:16686`, select the `telemetrygen` service, and choose the time range just sent. If `telemetrygen` succeeds while the Java application does not appear, focus on checking the Java Agent/SDK config, sampler, Resource, and exporter endpoint.

## 13. Migrating Off Legacy Jaeger Clients/Exporters

Jaeger client libraries have been retired, and the Jaeger community recommends using OpenTelemetry APIs, SDKs, and instrumentation. The Jaeger backend has accepted OTLP since v1.35.

Migration process:

1. Inventory existing Jaeger clients/SDKs and legacy exporters.
2. Replace legacy instrumentation with the OpenTelemetry Java Agent or OpenTelemetry SDK.
3. Standardize service Resource attributes and span names.
4. Configure an OTLP exporter instead of the Jaeger-specific exporter/client.
5. Send to the Jaeger OTLP receiver first to confirm trace parity.
6. Verify Trace ID, parentage, status, events, and attributes.
7. If changing backends, route additionally to Tempo via the Collector during the comparison phase.
8. Compare data, sampling, query behavior, and retention.
9. Switch dashboards/alerts/integrations to the new backend once validated.
10. Remove legacy clients/exporters after no producers depend on them.

Do not change instrumentation, semantic conventions, sampling, and the backend simultaneously without parity tests; if traces differ, pinpointing the cause will be difficult.

## 14. Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Connection refused on 4317 | gRPC receiver not enabled, wrong host/port, or bound to localhost | Check receiver config and network path |
| Connection refused on 4318 | OTLP/HTTP receiver not enabled or wrong endpoint | Check HTTP receiver and port |
| gRPC UNAVAILABLE | TLS/protocol mismatch, DNS, or backend not ready | Check TLS, DNS, and gRPC listener |
| HTTP 404 | Wrong `/v1/traces` path, proxy rewrite, or using query port by mistake | Check base endpoint and signal-specific endpoint |
| HTTP 401/403 | Invalid token, tenant header, or write permissions | Check authentication and tenant policy |
| Tempo receives from localhost but not other containers | Receiver bound only to localhost | Configure an appropriate bind endpoint and restrict network access |
| Jaeger has traces but no metrics/logs | Jaeger pipeline only accepts traces | Route metrics/logs to separate backends |
| UI cannot find traces | Wrong time range, service name, tenant, or sampler dropped trace | Check Resource, sampled flag, and query |
| Collector receives but backend has no traces | Processor drop/filter, exporter failure, or backend rejection | Check Collector logs, queues, and exporter metrics |
| Only some services appear in the trace | Context propagation lost or headers stripped | Check W3C headers and async/message propagation |
| Duplicate traces | Both Agent and SDK instrumenting, or fan-out mistaken for one backend | Check SDK ownership and number of receiving backends |
| Slow Tempo queries | Storage, query limits, block availability, or topology | Check Tempo storage/query metrics |
| Jaeger all-in-one loses traces after restart | Using in-memory storage | Switch to persistent storage for environments needing retention |
| Two backends show different trace counts | Different sampling, routing, exporter failures, or retention | Compare the same Trace IDs and Collector exporter status |

## 15. Deployment Checklist

- [ ] Choose Jaeger or Tempo based on query, storage, and operational capabilities.
- [ ] Use the OpenTelemetry Java Agent or SDK to generate traces.
- [ ] Use OTLP instead of legacy Jaeger clients/exporters.
- [ ] Choose OTLP/gRPC or OTLP/HTTP and configure the correct port.
- [ ] Verify receivers bind to an address reachable by applications/Collector.
- [ ] Use the Collector when batching, routing, sampling, security, or fan-out is needed.
- [ ] Route traces to Jaeger/Tempo and metrics/logs to their respective backends.
- [ ] Standardize `service.name`, `service.version`, and environment attributes.
- [ ] Verify W3C context propagation across services.
- [ ] Configure TLS, authentication, tenant isolation, and network policies.
- [ ] Verify traces in the Jaeger UI or Grafana Explore/TraceQL.
- [ ] Test queues, retries, exporter failures, and backend ingestion.
- [ ] Define sampling, retention, and access controls.
- [ ] Record versions of the Java Agent, Collector, Jaeger/Tempo, and running configs.

## Conclusion

Jaeger and Grafana Tempo can receive traces directly from the OpenTelemetry Java Agent/SDK via OTLP or through the OpenTelemetry Collector. OTLP/gRPC typically uses port 4317 and OTLP/HTTP uses 4318; Jaeger UI/query is typically on 16686, while Tempo's query API is typically on 3200 and explored through Grafana. The Collector centralizes batching, security, sampling, routing, and fan-out; Jaeger/Tempo only handle trace storage/querying, so metrics and logs require separate backends. During deployment, standardize Resource and propagation, configure receivers with proper bind addresses, protect TLS/tenant boundaries, verify ingest and querying step by step, and migrate legacy applications from Jaeger clients to OpenTelemetry APIs/SDKs and OTLP.

## References

- [OpenTelemetry — Migration from Jaeger clients](https://opentelemetry.io/docs/compatibility/migration/)
- [Jaeger — Migration to OpenTelemetry SDK](https://www.jaegertracing.io/sdk-migration/)
- [Jaeger 2.23 — APIs and OTLP receivers](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger 2.23 — Getting started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [Jaeger 2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Grafana Tempo — Distributor and receivers](https://grafana.com/docs/tempo/latest/reference-tempo-architecture/components/distributor/)
- [Grafana Tempo — OpenTelemetry Collector integration](https://grafana.com/docs/tempo/latest/set-up-for-tracing/instrument-send/set-up-collector/otel-collector/)
- [Grafana Tempo — Configuration](https://grafana.com/docs/tempo/latest/configuration/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)