# OTLP HTTP and gRPC Endpoints

In a Spring Boot application using **Spring Modulith**, modules such as `order`, `inventory`, and `payment` can create observations/spans to describe a business flow. To inspect traces in Jaeger, Grafana Tempo, or another tracing backend, the application must **export spans to an OpenTelemetry Collector or an OTLP receiver**.

OTLP (OpenTelemetry Protocol) has two common transport modes: **OTLP/HTTP** and **OTLP/gRPC**. Both transmit the same OpenTelemetry telemetry data model, but differ in how data is sent, their endpoints, default ports, and network requirements. Choosing the wrong transport or pairing it with the wrong endpoint is a common reason why an application creates spans yet the backend receives no traces.

This lesson belongs to the **Export traces** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. The module uses Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation. This lesson focuses on configuring **OTLP HTTP and gRPC endpoints** properly, checking the receiver, and verifying that data completes the full path from application to backend.

After this lesson, you will be able to:

- Distinguish OTLP/HTTP from OTLP/gRPC at the protocol level.
- Identify the default ports `4318` for HTTP and `4317` for gRPC.
- Configure Spring Boot 3.5 using `management.otlp.tracing.transport` and `management.otlp.tracing.endpoint`.
- Know that the HTTP traces endpoint must include the `/v1/traces` path, whereas the gRPC endpoint is a host/port service address.
- Configure OpenTelemetry Collector to accept both protocols.
- Check sampling, connectivity, TLS, authentication, pipeline, and backend when traces do not appear.
- Understand that the export protocol does not govern span creation, the module graph, or context propagation.

> **Version scope:** Examples use Spring Boot **3.5.x** with the Micrometer Tracing OpenTelemetry bridge and OpenTelemetry OTLP exporter. Spring Boot has supported configuring the OTLP transport via property since the **3.4** line; Boot 3.5 defaults to HTTP/protobuf and lets you select gRPC via `management.otlp.tracing.transport=grpc`. If you use Boot 3.3 or earlier, do not assume this transport property exists; check the documentation and APIs for the release line you are using.

## 1. What Is OTLP and Where Do Traces Travel?

**OTLP** is the standard protocol for transmitting telemetry between an SDK/exporter and an OTLP receiver, typically OpenTelemetry Collector. For traces, the payload carries spans, resource attributes, instrumentation scope, and related attributes.

An overview of the flow:

```mermaid
flowchart LR
    APP["Spring Boot + Spring Modulith"]
    OBS["Micrometer Observation"]
    BRIDGE["Micrometer Tracing bridge"]
    EXP["OTLP Span Exporter"]
    COL["OpenTelemetry Collector"]
    BACK["Jaeger / Tempo / Trace backend"]

    APP --> OBS --> BRIDGE --> EXP
    EXP -->|"OTLP HTTP or gRPC"| COL
    COL --> BACK
```

The layers have distinct responsibilities:

| Layer | Responsibility | Example Components |
| --- | --- | --- |
| Instrumentation | Creates observations/spans when tracked operations execute | Spring Boot, Spring Modulith, Micrometer Observation |
| Tracing bridge | Converts Observations into tracer spans | `micrometer-tracing-bridge-otel` |
| Exporter | Packages and sends spans over OTLP | `opentelemetry-exporter-otlp` |
| Receiver | Accepts OTLP data from applications | OpenTelemetry Collector |
| Processor | Batches, filters, enriches resource attributes, or processes telemetry | Collector `batch`, other processors |
| Destination backend/exporter | Stores and indexes traces for querying | Jaeger, Tempo, vendor backend |

**HTTP and gRPC differ only on the leg from the exporter to the receiver.** If spans are not created due to missing instrumentation or are dropped by sampling, switching port 4318 to 4317 will not solve the problem. Likewise, if the Collector receives spans but has no pipeline/exporter forwarding them, the backend will still display no traces.

## 2. Comparing OTLP/HTTP and OTLP/gRPC

| Characteristic | OTLP/HTTP | OTLP/gRPC |
| --- | --- | --- |
| Transmission mode | HTTP POST with Protobuf payload | gRPC RPC with Protobuf |
| HTTP version | Can use HTTP/1.1 or HTTP/2 | Uses HTTP/2 |
| Default port | `4318` | `4317` |
| Trace path | `/v1/traces` | Do not append `/v1/traces` to the endpoint |
| Example endpoint | `http://otel-collector:4318/v1/traces` | `http://otel-collector:4317` |
| Spring Boot transport property | `http` | `grpc` |
| Through HTTP reverse proxy | Often easier to integrate with standard HTTP proxies | Proxy must properly support gRPC/HTTP2 |
| Default payload in Boot 3.5 | HTTP/protobuf | Protobuf over gRPC |

Both protocols share the same OpenTelemetry data model, yet **endpoints are not interchangeable**. Sending HTTP POST to a gRPC port or sending gRPC to an HTTP port typically results in protocol errors, connection resets, or unexpected HTTP statuses.

### Signal-Specific Paths in OTLP/HTTP

OTLP/HTTP uses separate paths per signal type:

| Signal | Default Path |
| --- | --- |
| Traces | `/v1/traces` |
| Metrics | `/v1/metrics` |
| Logs | `/v1/logs` |

This lesson configures **trace export** only. Do not use `/v1/metrics` or `/v1/logs` for the `management.otlp.tracing.endpoint` property.

### HTTP/protobuf Is Not the Same as HTTP/JSON

The OTLP specification defines that HTTP payloads can use binary Protobuf or JSON mapping. However, Spring Boot 3.5 uses the OpenTelemetry Java SDK exporter and auto-configuration supporting **HTTP/protobuf** or **gRPC/protobuf**; do not assume you can switch to HTTP/JSON simply by changing the Content-Type or URL. If a backend/proxy requires HTTP/JSON, verify the specific exporter's capabilities or use an appropriate converter component.

## 3. Configuring Dependencies for Spring Boot

For Spring Boot to record observations and send traces via OpenTelemetry OTLP, the main dependencies are:

```xml
<dependencies>
    <!-- Spring Boot Actuator and tracing auto-configuration. -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <!-- Bridges the Observation API to OpenTelemetry. -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>

    <!-- OTLP exporter supporting HTTP/protobuf and gRPC/protobuf. -->
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
```

Versions should be managed by the Spring Boot dependency management/BOM. Avoid forcing an OpenTelemetry exporter version that is incompatible with the Micrometer Tracing version managed by Spring Boot.

For applications wanting instrumentation at Spring Modulith application module boundaries, add the starter/observability artifact matching your Spring Modulith version line, such as `spring-modulith-starter-insight` when that version provides the corresponding integration. **Dependencies that create module observations are separate from OTLP export dependencies**: the exporter does not automatically instrument cross-module calls.

If you only have Actuator and the bridge without the OTLP exporter, the application may create spans without a suitable exporter to send them to the Collector. Conversely, having only the exporter without a tracer/bridge will not generate business spans on its own.

## 4. OTLP/HTTP Endpoint: Host, Port, and Path

OTLP/HTTP sends trace data using HTTP POST. The standard default path for traces is `/v1/traces`, and the default port is `4318`.

Example when the application runs on the same Docker Compose network as the Collector:

```text
http://otel-collector:4318/v1/traces
```

Example when running the Collector on your development machine and the application directly on the host:

```text
http://localhost:4318/v1/traces
```

Spring Boot 3.5 configuration:

```yaml
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 1.0 # Suitable only for low-traffic local/test environments
  otlp:
    tracing:
      transport: http
      endpoint: "http://localhost:4318/v1/traces"
      connect-timeout: 10s
      timeout: 10s
```

Explanation:

- `transport: http` selects OTLP/HTTP; this is also the default transport in Spring Boot 3.5.
- `endpoint` is the Collector's HTTP API URL for traces, so it requires the `/v1/traces` path.
- `connect-timeout` bounds the time allowed to establish a connection.
- `timeout` bounds the duration of a single export operation per exporter configuration.
- `sampling.probability: 1.0` samples 100% for easy testing; do not default to this level in production.

With the HTTP transport, Spring Boot can configure HTTP headers via `management.otlp.tracing.headers.*` when the Collector requires authentication credentials. Header values must come from runtime secrets/config and match how the backend authenticates. For gRPC metadata, mTLS, or custom trust material, use an exporter builder customizer suited to the transport. Never store real tokens in committed YAML files.

### HTTP Endpoints with Custom Prefixes

If a reverse proxy or gateway places the Collector behind a prefix, the signal-specific URL must point to the **actual path accepted by the receiver/gateway**. For example:

```text
https://telemetry.example.internal/otel/v1/traces
```

This only works when the proxy is configured to route that prefix to the OTLP HTTP receiver. Do not invent `/otel` or `/api` prefixes if the infrastructure has no matching route.

## 5. OTLP/gRPC Endpoint: Host and Port, Without HTTP Trace Path

OTLP/gRPC invokes an RPC on the Collector service over HTTP/2. The default OTLP/gRPC port is `4317`. The endpoint is the service address, for example:

```text
http://otel-collector:4317
```

Spring Boot 3.5 configuration:

```yaml
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 1.0 # For local/test only
  otlp:
    tracing:
      transport: grpc
      endpoint: "http://localhost:4317"
      connect-timeout: 10s
      timeout: 10s
```

In the gRPC configuration:

- `transport: grpc` selects the gRPC exporter.
- `endpoint` specifies the gRPC server address, typically including scheme, host, and port.
- **Do not** append `/v1/traces` to the gRPC endpoint.
- gRPC connections require HTTP/2; intermediate proxies/load balancers must support gRPC end-to-end.

When using TLS, the endpoint typically uses the `https` scheme and the Collector must have valid TLS/certificate configuration. Do not use `http` or disable TLS verification in production if the infrastructure requires encryption.

### Why Can One Dependency Support Both Transports?

The OpenTelemetry Java `opentelemetry-exporter-otlp` artifact provides exporters for both OTLP HTTP and gRPC. Spring Boot 3.5 auto-configuration selects the exporter based on `management.otlp.tracing.transport`. Thus, in typical setups, you do not need to change dependencies just to switch between HTTP and gRPC.

If your application manually declares an `OtlpHttpSpanExporter` or `OtlpGrpcSpanExporter` bean, Spring Boot auto-configuration may **back off**. In that case, you take responsibility for configuring the exporter, SDK, and bean lifecycle. Only define custom exporter beans when advanced customization is needed and you understand the impact on auto-configuration.

## 6. Configuring OpenTelemetry Collector for Both HTTP and gRPC

The Collector can expose OTLP HTTP and gRPC receivers simultaneously. This lets different applications or teams choose different transports while still sending to the same Collector.

Minimal learning configuration example, with receivers listening on all interfaces inside a container and a debug exporter writing data to Collector logs:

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
```

Explanation:

- `receivers.otlp.protocols.grpc` opens gRPC port `4317`.
- `receivers.otlp.protocols.http` opens HTTP port `4318`.
- `processors.batch` batches spans before forwarding.
- `exporters.debug` prints telemetry details to logs so you can verify the Collector receives spans.
- `service.pipelines.traces` connects the receiver, processor, and exporter into a pipeline for the trace signal.

This is a **local/test configuration**. The debug exporter is not long-term trace storage. In production, replace the debug exporter with an exporter matching your backend/Collector distribution, configure TLS/authentication, and restrict receiver access. Destination exporter names and configurations may differ between OpenTelemetry Collector core/contrib releases; use components included in your distribution.

### Bind Address and Client Address Are Different

In containers, receivers often need to bind to an interface reachable by other containers, such as `0.0.0.0:4318`. Clients, however, use the service hostname on the network, such as `otel-collector:4318`. Never configure a client to call `0.0.0.0`; that is a server-side bind address, not a client destination address.

If the application runs in a container, `localhost` refers to the application container itself. When the Collector is in another container, use the Collector's internal service/DNS name. If the application runs directly on the host machine, use the hostname/port published to the host.

## 7. Choosing HTTP or gRPC?

Neither protocol is universally better across all infrastructures. Choose based on compatibility, network requirements, and operations.

| Selection Criterion | Consider HTTP when | Consider gRPC when |
| --- | --- | --- |
| Proxy/ingress | Infrastructure already supports HTTP routes and POST | Proxies explicitly support gRPC/HTTP2 |
| Gateway routing | You want path-based routing on `/v1/traces` | You want service/port-based gRPC routing |
| Firewall/network policy | Only HTTP receiver port 4318 is open | gRPC port 4317 and HTTP/2 can be opened |
| Network debugging | Standard HTTP tools can inspect requests/responses | Operations team is comfortable inspecting gRPC/HTTP2 |
| Existing telemetry infra | Collector already exposes OTLP HTTP | Collector and backend standardize on gRPC |

HTTP is often easier to integrate through HTTP ingress, though not every proxy passes OTLP payloads cleanly by default. gRPC shines when infrastructure already supports HTTP/2 and RPC services, provided proxies/load balancers are configured properly.

**Do not choose a protocol based on guessed performance.** Measure throughput, batch size, retries, latency, queuing, and Collector load in a production-like environment. An application can use HTTP locally and gRPC in production, as long as the real configuration is tested before release.

## 8. What Does Not Change When Switching Transports

Switching from HTTP to gRPC **does not change**:

- How Spring Boot creates Observations or how Spring Modulith instruments module calls.
- Trace IDs, span IDs, or parent-child relationships already created inside the application.
- How context propagation works across threads/reactive pipelines.
- Sampling policy, unless you explicitly change sampling configuration.
- Semantics of resource attributes, span attributes, and events.

Changing the transport only changes how the exporter ships data outward. If a trace loses context between `order` and `inventory`, switching from HTTP to gRPC will not fix it. If no span exists because module boundary instrumentation is missing, the exporter cannot manufacture that span either.

A single trace can span multiple modules within the same JVM:

```text
Trace T1
└── HTTP POST /orders
    └── order.place
        ├── inventory.reserve
        └── payment.capture
```

Once spans are created and selected by sampling, the exporter sends them over the configured protocol. The Collector receives the data and forwards it to the backend. To validate architecture, combine runtime traces with Spring Modulith's module graph and structural verification.

## 9. End-to-End Verification from Application to Collector

An OTLP endpoint is not a plain REST API to invoke with `curl` and arbitrary JSON. OTLP/HTTP uses schema-defined Protobuf payloads; OTLP/gRPC uses RPC. Therefore, the most valid test is to **generate real traces from the application** and verify that the Collector receives them.

### Step 1 — Start the Collector

Use the Collector configuration from section 6. Confirm the process starts and the HTTP/gRPC receivers listen on the right ports. Check Collector logs for configuration errors or port-in-use messages.

### Step 2 — Select the matching transport

For HTTP, point the application to `http://localhost:4318/v1/traces` with `transport: http`. For gRPC, point the application to `http://localhost:4317` with `transport: grpc`. Never change one side and forget the other.

### Step 3 — Trigger a business request

Start the application with `spring.application.name=shop-modulith`. Send an HTTP request through the order flow or invoke an instrumented operation. Locally, you can set sampling probability to `1.0` to avoid test traces being dropped by head sampling.

### Step 4 — Verify the Collector receives spans

With the debug exporter, Collector logs should show ResourceSpans/ScopeSpans/Spans or equivalent output. Check:

- The resource has `service.name` matching the application name.
- Spans have the expected operation names.
- Trace ID and Span ID have valid values.
- Parent/child spans reflect the instrumented flow.
- Timestamps and durations look reasonable.

### Step 5 — Verify the backend receives traces

Once the Collector forwards to a backend, search by `service.name`, operation name, or trace ID. If the Collector receives spans but the backend shows no traces, check the destination pipeline/exporter, authentication, TLS, networking, and Collector error logs.

### Step 6 — Test both protocols

Test HTTP and gRPC sequentially in local/staging. Each time, use the matching endpoint/transport pair and record the results and Collector logs. Once both work, choose the production protocol based on infrastructure requirements rather than a one-off guess.

## 10. Securing OTLP Endpoints

Traces can contain URLs, method names, errors, resource attributes, correlation data, or business attributes added by the application. Collector endpoints must be protected like internal ingestion ports.

Principles:

1. Never expose ports `4317` or `4318` directly to the Internet without proper security design.
2. Use TLS when data traverses untrusted networks; for gRPC, proxies must properly support HTTP/2 and TLS.
3. Enforce appropriate authentication on the Collector/gateway; grant telemetry submission permissions only to authorized workloads.
4. Provide tokens via a secret manager or managed environment variables—never commit them to a repository.
5. Avoid attributes containing emails, tokens, payment data, or sensitive identifiers.
6. Restrict network access with firewalls, security groups, or Kubernetes NetworkPolicies.
7. Monitor rejected request rates, TLS errors, authentication failures, and ingested telemetry volume.

Spring Boot 3.5 provides `management.otlp.tracing.headers.*` for exporter header configuration. For mTLS, custom trust material, or advanced gRPC credentials, you may need `OtlpHttpSpanExporterBuilderCustomizer` or `OtlpGrpcSpanExporterBuilderCustomizer`. Check the API for your exact version and configure certificates/secrets at runtime; never disable certificate validation just to make a test connection succeed.

## 11. Common Mistakes When Choosing Endpoints

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| HTTP returns 404 | Missing `/v1/traces` path or wrong proxy route | Check the signal-specific endpoint and route |
| HTTP returns 415 | Incorrect Content-Type/payload for OTLP | Use the official OTLP exporter; do not send arbitrary JSON |
| Connection to 4317 resets | Sending HTTP to gRPC receiver or receiver not enabled | Check `transport` and Collector protocols |
| Connection to 4318 resets | Using gRPC against HTTP receiver or wrong port | Check `transport` and endpoint |
| gRPC reports HTTP/2 error | Proxy/load balancer does not properly support gRPC | Verify end-to-end HTTP/2 and proxy config |
| Application reports connection refused | Collector not running, port unpublished, or wrong hostname | Check listeners, container network, and port mappings |
| Calling localhost inside container fails | `localhost` resolves to the application container | Use the Collector's DNS/service name |
| Collector receives traces but backend is empty | Pipeline lacks destination exporter or exporter fails | Check `service.pipelines.traces` and Collector logs |
| Collector shows spans but trace is partial | Insufficient instrumentation/sampling/context propagation or unflushed batch | Check sampling, module instrumentation, context, and shutdown |
| No traces despite valid configuration | Boot defaults to ~10% sampling, or observation not created | Test with 1.0 sampling locally, trigger an instrumented request |
| Switching to gRPC has no effect | Spring Boot older than the line supporting `management.otlp.tracing.transport` or config overridden | Check Boot version, effective config, and auto-configuration |
| Custom exporter bean disables properties | Auto-configuration backed off | Inspect custom exporter bean and manual configuration |

### Troubleshooting in Order

```mermaid
flowchart TD
    A["No traces visible in backend"] --> B{"Is the application creating spans?"}
    B -->|No| C["Check instrumentation, Observation, and sampling"]
    B -->|Yes| D{"Is the Collector receiving spans?"}
    D -->|No| E["Check transport, endpoint, port, TLS, auth, and network"]
    D -->|Yes| F{"Is the Collector pipeline exporting?"}
    F -->|No| G["Check service.pipelines.traces and destination exporter"]
    F -->|Yes| H["Check backend, tenant, index, and query"]
```

This workflow isolates failures across the **application**, **OTLP connection**, **Collector pipeline**, and **backend**. Avoid flipping ports/transports back and forth before knowing which layer drops the data.

## 12. Hands-On Exercise: Comparing OTLP HTTP and gRPC

**Scenario:** a Spring Boot application with Spring Modulith containing modules `order`, `inventory`, and `payment`. You want to send traces of the order-placement flow to a locally running OpenTelemetry Collector.

1. Add Actuator, the Micrometer Tracing OpenTelemetry bridge, and the OTLP exporter; verify dependencies are managed by the Spring Boot BOM.
2. Configure the Collector to expose both the HTTP receiver on `4318` and gRPC receiver on `4317`, creating a traces pipeline with the debug exporter.
3. Configure the application with `transport: http` and endpoint `http://localhost:4318/v1/traces`.
4. Set sampling to `1.0` locally, start the application, and send an order creation request.
5. Check Collector logs to confirm spans are received for the HTTP request and instrumented module calls.
6. Switch to `transport: grpc` and endpoint `http://localhost:4317`. Restart the application and verify the Collector receives traces.
7. Intentionally misconfigure the app by pairing HTTP transport with the gRPC port or adding `/v1/traces` to the gRPC endpoint. Record the symptoms and explain the protocol error.
8. Replace the debug exporter with an exporter for your test backend; verify traces can be queried in the backend.
9. Inspect the `service.name` resource attribute, trace ID, span ID, parent-child relationships, and sampling.
10. Write a short runbook for operations: which transport is used, endpoint/port, where secrets are managed, how to check Collector logs, and the rollback procedure.

**Expected outcome:** ability to configure both OTLP HTTP and gRPC; explain why HTTP uses `/v1/traces` while gRPC uses host/port; know how to verify receiver/pipeline/backend; and avoid confusing export failures with instrumentation or context propagation issues.

## References

- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): Micrometer Tracing/OpenTelemetry dependencies, OTLP exporter, and `management.otlp.tracing.*` configuration.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html): `management.otlp.tracing.endpoint`, `transport`, `headers`, `timeout`, and `connect-timeout`.
- [Spring Boot 3.5 — OtlpTracingAutoConfiguration API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/autoconfigure/tracing/otlp/OtlpTracingAutoConfiguration.html): HTTP/protobuf default and how to select gRPC via the transport property.
- [OpenTelemetry — OTLP Specification](https://opentelemetry.io/docs/specs/otlp/): OTLP/gRPC, OTLP/HTTP structure, paths, and default ports.
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/): receivers, processors, exporters, and service pipelines.
- [OpenTelemetry Collector — OTLP Receiver](https://github.com/open-telemetry/opentelemetry-collector/tree/main/receiver/otlpreceiver): OTLP receiver configuration for HTTP/gRPC.

**Key takeaway:** OTLP/HTTP sends traces via HTTP POST to `/v1/traces` (default port 4318); OTLP/gRPC sends RPCs over gRPC/HTTP2 to a host/port endpoint (default port 4317). Spring Boot 3.5 selects the transport via `management.otlp.tracing.transport`. Always verify **transport, endpoint, receiver, and pipeline** together before concluding trace export works.
