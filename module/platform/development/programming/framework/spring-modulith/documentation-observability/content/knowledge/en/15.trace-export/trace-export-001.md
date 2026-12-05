# Configuring the Exporter for OTLP

In a Spring Boot application using **Spring Modulith**, observation points can record HTTP requests, calls across application module boundaries, and instrumented business operations. To view those traces in Jaeger, Tempo, or an OpenTelemetry-compatible observability platform, the application needs to **export spans out of process**. OTLP (OpenTelemetry Protocol) is the standard protocol for this transport step.

A complete configuration connects the components: **Micrometer Observation/Tracing → OpenTelemetry tracer → OTLP exporter → receiver (typically OpenTelemetry Collector) → tracing backend**. Simply adding the exporter dependency is not enough if the receiving endpoint is missing, the transport is wrong, or sampling drops the traces. This lesson explains how to configure the OTLP exporter in Spring Boot, set up a minimal Collector for testing, and verify that module spans arrive at the backend.

This lesson belongs to the **Export traces** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. The overall goal of the module is to generate application module boundary documentation and observe interactions between parts in Spring Boot via the module graph, Actuator, event metrics, tracing, and context propagation. This lesson specifically focuses on **exporting traces**, clearly distinguished from exporting metrics or logs.

> **Version scope:** The main configuration examples use **Spring Boot 3.5.x** with Micrometer Tracing and OpenTelemetry OTLP. A dedicated section below outlines the differences in **Spring Boot 4.2.x**, where the starter and configuration prefix have changed. Choose one consistent set of dependencies and properties matching your project BOM—do not mix the two version lines.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain the roles of Micrometer Tracing, the OpenTelemetry bridge, the OTLP exporter, the Collector, and the tracing backend.
2. Select dependencies for Spring Boot 3.5.x and configure the OTLP endpoint.
3. Distinguish between OTLP/gRPC and OTLP/HTTP protobuf and configure the corresponding endpoint.
4. Set up an OpenTelemetry Collector receiver and trace pipeline to receive spans.
5. Configure service identity, sampling, timeout, compression, and headers.
6. Verify that an HTTP span or module span travels from the application to the backend.
7. Diagnose wrong endpoints, wrong protocols, container networking issues, sampling, and non-functioning exporters.
8. Recognize configuration differences between Spring Boot 3.5.x and 4.2.x.

## 2. Where Does the OTLP Exporter Sit in the Trace Path?

When a request enters the application, Spring Boot and the corresponding instrumentations can create an observation. Micrometer Tracing connects the observation to the OpenTelemetry tracer. The span is then sent by the exporter to the receiver via OTLP:

~~~mermaid
flowchart LR
    Request["HTTP / module interaction"] --> Obs["Micrometer Observation"]
    Obs --> Tracer["Micrometer Tracing"]
    Tracer --> Span["OpenTelemetry Span"]
    Span --> Exporter["OTLP Span Exporter"]
    Exporter --> Receiver["OTLP Receiver / Collector"]
    Receiver --> Pipeline["Processors"]
    Pipeline --> Backend["Trace backend"]
    Backend --> UI["Trace search / waterfall"]
~~~

| Component | Responsibility | Example |
| --- | --- | --- |
| **Spring Modulith instrumentation** | Instruments module interactions within the supported scope | Calls across the API of `order` and `inventory` |
| **Micrometer Observation** | Describes the operation, context, timing, and outcome | HTTP observation, business observation |
| **Micrometer Tracing bridge** | Bridges the abstraction to a concrete tracer | `micrometer-tracing-bridge-otel` |
| **OpenTelemetry SDK/exporter** | Creates and exports spans over OTLP | HTTP protobuf or gRPC |
| **OpenTelemetry Collector** | Receives, processes, routes, and forwards telemetry | OTLP receiver + batch processor |
| **Tracing backend** | Stores and queries traces/spans | Jaeger, Tempo, or a compatible backend |

Not every Java call automatically produces a module span. You must enable the appropriate Spring Modulith integration, have a valid module graph, and execute calls within the instrumentation scope. The exporter only transports spans that have been created and kept by sampling.

## 3. Distinguishing OTLP/HTTP and OTLP/gRPC

Two common transports:

| Characteristic | OTLP/HTTP protobuf | OTLP/gRPC |
| --- | --- | --- |
| Protocol | HTTP with protobuf payload | gRPC with protobuf |
| Common Collector port | `4318` | `4317` |
| Common traces endpoint | `http://collector:4318/v1/traces` | `http://collector:4317` |
| Signal path | Includes `/v1/traces` in the HTTP endpoint | Does not add the HTTP path shown in the example |
| Spring Boot 3.5 | `transport: http` | `transport: grpc` |

Ports `4317` and `4318` are common conventions, **not mandatory ports**. The Collector can be configured on different ports; the application must match the actual receiver address.

With OTLP/HTTP, the traces URL typically ends with `/v1/traces`. With OTLP/gRPC, the endpoint is typically the server address without this HTTP path. If the backend/gateway only supports one transport, the application must use the same protocol.

## 4. Dependencies for Spring Boot 3.5.x

Spring Boot 3.5.x uses Actuator to manage Micrometer Tracing and auto-configuration. To export traces using OpenTelemetry/OTLP, three main dependencies are needed:

~~~xml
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
~~~

Roles:

- `spring-boot-starter-actuator` provides the observability foundation and auto-configuration.
- `micrometer-tracing-bridge-otel` connects Micrometer Observation/Tracing with OpenTelemetry.
- `opentelemetry-exporter-otlp` provides the exporter that sends spans to the OTLP receiver.

For applications that need to observe application module interactions, you can add the compatible Spring Modulith Insight integration:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
</dependency>
~~~

Insight handles module-related instrumentation; it **does not replace** the tracing bridge or the OTLP exporter. The Spring Modulith version must be compatible with your project's Spring Boot/BOM. Do not arbitrarily declare versions for individual artifacts if the project already manages them via dependency management.

Inspect the dependency tree to confirm that the bridge and exporter use the right versions, while avoiding multiple conflicting tracing implementations:

~~~bash
mvn dependency:tree
~~~

If the project uses Gradle, run the corresponding Gradle dependency report command.

## 5. Configuring OTLP/HTTP in Spring Boot 3.5.x

For HTTP protobuf, `application.yml` can look like this:

~~~yaml
spring:
  application:
    name: shop-application

management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
      transport: http
      timeout: 10s
      connect-timeout: 5s
      compression: gzip
~~~

| Property | Meaning |
| --- | --- |
| `spring.application.name` | Application name; usually used as the basis for resource identity such as `service.name` |
| `management.tracing.sampling.probability` | Fraction of traces sampled; `1.0` means 100% sampling |
| `management.otlp.tracing.endpoint` | Collector HTTP API URL, including the `/v1/traces` path |
| `management.otlp.tracing.transport` | Selects the transport; `http` for OTLP/HTTP protobuf |
| `management.otlp.tracing.timeout` | Maximum duration for an export operation |
| `management.otlp.tracing.connect-timeout` | Connection wait timeout |
| `management.otlp.tracing.compression` | Payload compression, e.g., `gzip` if the receiver supports it |

By default, Spring Boot samples only a fraction of requests (typically 10%) to avoid sending too much data. `probability: 1.0` is helpful during local testing because it makes traces easy to see, but **should not be used by default in production** without accounting for load, storage cost, and sampling policy.

The endpoint above assumes the Collector has an HTTP receiver listening locally on port `4318`. If the application runs inside a container, `localhost` refers to the application container itself; replace it with a hostname/service name reachable within the network.

## 6. Configuring OTLP/gRPC in Spring Boot 3.5.x

If the Collector accepts OTLP/gRPC, change the transport and endpoint:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4317
      transport: grpc
      timeout: 10s
      connect-timeout: 5s
~~~

In Spring Boot 3.5.x, OTLP tracing auto-configuration supports both HTTP/protobuf and gRPC; the default is HTTP/protobuf. Set `management.otlp.tracing.transport: grpc` to use gRPC. Do not use an HTTP-style `/v1/traces` URL when configuring a gRPC endpoint.

## 7. Configuration Differences in Spring Boot 4.2.x

Spring Boot 4.x changed the packaging and configuration prefix for OpenTelemetry. In Spring Boot 4.2.x, current documentation uses the starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-opentelemetry</artifactId>
</dependency>
~~~

Instead of manually combining the bridge and OTLP exporter as in 3.5, this starter provides OpenTelemetry integration managed the Spring Boot 4.x way. Trace configuration uses the new prefix:

~~~yaml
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
          endpoint: http://localhost:4318/v1/traces
          transport: http
          timeout: 10s
~~~

In Spring Boot 4.x, trace export configuration lives under `management.opentelemetry.tracing.export.otlp.*`. Common OTLP properties (endpoint, headers, compression) can also be declared under `management.opentelemetry.otlp.*`; trace-specific properties take higher precedence when both are set.

**Do not copy a 3.5 configuration verbatim into 4.2 or vice versa.** Use the exact starter, property prefix, and documentation matching your BOM. If your project uses another 4.x release, check the application properties appendix for that exact minor version.

## 8. Setting Up OpenTelemetry Collector to Receive Traces

The Collector typically sits between the application and the backend. It can receive OTLP, batch the data, and forward it to the tracing backend. To verify the exporter first, you can use the `debug` exporter so the Collector logs received span details.

Minimal local `otel-collector.yaml` configuration example:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
      http:
        endpoint: 127.0.0.1:4318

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
~~~

This pipeline has three parts:

1. **Receiver:** accepts both OTLP/gRPC and OTLP/HTTP.
2. **Processor:** `batch` groups spans before forwarding.
3. **Exporter:** `debug` prints telemetry details for inspection; it is not long-term trace storage for querying.

The Collector only activates components declared in a pipeline under the `service` section. Defining a receiver or exporter at the top of the file **does not automatically enable** that component if no pipeline references it.

Validate and run the configuration using the command for your installed Collector distribution:

~~~bash
otelcol validate --config=otel-collector.yaml
otelcol --config=otel-collector.yaml
~~~

The executable name may be `otelcol-contrib` or another name depending on the distribution. Use the exact binary installed. If the application and Collector run on the same machine, binding `127.0.0.1` is suitable for local use. If they run in separate containers, bind to a network interface reachable by the application and restrict access using network policies/firewalls. Do not expose an unauthenticated receiver to the Internet.

### Forwarding to a Real Backend

When you want to store traces in a backend, replace the `debug` exporter with the appropriate exporter. For example, if the backend receives OTLP/gRPC at service `trace-backend:4317`:

~~~yaml
exporters:
  otlp/trace-backend:
    endpoint: trace-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/trace-backend]
~~~

This is an **exporter replacement snippet** for an internal test environment, not a complete standalone Collector file. `tls.insecure: true` only illustrates an unencrypted connection in a controlled local/dev network; production should configure TLS and authentication as required by the backend. If the backend accepts OTLP/HTTP instead of gRPC, use the corresponding exporter and endpoint/transport.

## 9. Setting Service Identity and Resource Attributes

A trace must indicate **which service/process emitted the span**. In a modular monolith, modules such as `order`, `inventory`, and `billing` typically run in the same application and therefore can share `service.name=shop-application`.

| Attribute | Example | Purpose |
| --- | --- | --- |
| `service.name` | `shop-application` | Identifies the service/process |
| `service.version` | `2.4.0` | Distinguishes deployed versions |
| `deployment.environment.name` | `staging` | Identifies the environment |
| `module.identifier` | `inventory` | Distinguishes the application module if provided by instrumentation |
| `traceId` | ID of a trace | Correlates spans within a trace |
| `spanId` | ID of a span | Identifies a single operation |

Do not give each application module a different `service.name` if they still run within the same application/process. Doing so misleads viewers into treating a modular monolith as multiple independent services. Module information should be represented via span names/attributes supported by instrumentation.

Example application name:

~~~yaml
spring:
  application:
    name: shop-application
~~~

When the backend receives traces, inspect resource attributes to verify `service.name` is accurate. If you need to add environment or version, configure resource attributes via your Spring Boot version's properties or the corresponding environment variables/OTel resource configuration. Avoid putting dynamic values such as order ID or request ID into the resource: the resource describes the telemetry producer, not individual requests.

## 10. Sampling and Batch Export

### Sampling

Sampling decides which traces are kept for export. If the probability is 10%, some requests will not have traces in the backend even though the application processed them successfully.

| Environment | Common configuration approach |
| --- | --- |
| Local/dev | Can use `1.0` to observe every trace during hands-on exercises |
| Test/integration | Choose a rate high enough to verify flows; mind cost and repeatability |
| Staging | Close to production policy to load-test and verify the pipeline |
| Production | Choose based on traffic, SLOs, cost, and investigation needs; do not default to 100% |

When a parent trace exists, a parent-based sampler can keep parent/child span decisions consistent. Exact sampler configuration depends on Spring Boot and the tracer implementation.

### Batch export

The exporter typically batches spans before sending rather than making a separate HTTP request per span. This reduces network overhead, though it introduces a short delay between request completion and trace visibility in the backend.

Parameters to tune:

- **Batch schedule delay:** wait interval before the exporter sends a batch.
- **Maximum batch size:** maximum number of spans in a single export call.
- **Queue capacity:** number of spans buffered when the backend is temporarily slow.
- **Export timeout:** maximum duration for a single export attempt.
- **Retry/backoff:** how transient errors are handled, if supported by the exporter/SDK.

Spring Boot 3.5 provides properties for timeout, connect timeout, compression, and headers for OTLP tracing. Detailed batching parameters may be controlled via the OpenTelemetry SDK or builder customizers depending on the version; do not assume every OpenTelemetry Java Agent property has a matching property name in Spring Boot.

## 11. Headers, Authentication, and TLS

A remote Collector or backend may require authentication headers. In Spring Boot 3.5:

~~~yaml
management:
  otlp:
    tracing:
      endpoint: https://otel-gateway.example.internal/v1/traces
      transport: http
      headers:
        Authorization: "Bearer <token-from-secret-store>"
      timeout: 10s
      connect-timeout: 5s
~~~

In real deployments, tokens must come from a secret manager or protected environment variables. Do not commit real tokens to Git, do not print headers to logs, and do not share configs containing credentials in tickets.

When using HTTPS/gRPC TLS:

- Configure trusted CA certificates in the runtime.
- Use mTLS if the backend requires a client certificate.
- Verify that the certificate hostname/SAN matches the endpoint.
- Never disable certificate verification in production as a "quick fix" for connection errors.
- If the Collector is an internal gateway, restrict which sources can connect to the receiver.

Spring Boot 3.5 provides `OtlpHttpSpanExporterBuilderCustomizer` and `OtlpGrpcSpanExporterBuilderCustomizer` to customize the builder when standard properties are insufficient. Only add customizers when specific requirements such as custom TLS/client authentication demand them; prefer standard configuration first.

## 12. Verifying the Exporter End-to-End

Verification should follow the exact order of data flow:

~~~mermaid
flowchart TD
    A["Application starts with tracing bridge + exporter"] --> B["Send a repeatable request"]
    B --> C{"Observation/span created?"}
    C -->|"No"| D["Check instrumentation and sampling"]
    C -->|"Yes"| E{"Exporter sends to receiver?"}
    E -->|"No"| F["Check endpoint, transport, auth, TLS, timeout"]
    E -->|"Yes"| G{"Collector receives trace?"}
    G -->|"No"| H["Check receiver and network"]
    G -->|"Yes"| I{"Backend queryable?"}
    I -->|"No"| J["Check Collector pipeline/exporter/backend"]
    I -->|"Yes"| K["Verify traceId, service.name, and module spans"]
~~~

### Step 1 — Check configuration and startup

Ensure:

- Bridge and exporter dependencies are on compatible versions.
- Property prefixes match your Spring Boot version line.
- Endpoint/transport matches the receiver.
- A Collector or backend is running.
- Sampling is not dropping all traces.

### Step 2 — Trigger an operation that produces a span

Send an HTTP request to the application. To verify module spans, invoke a module API instrumented by Spring Modulith Insight. To test tracing independently, you can create a business observation:

~~~java
package com.example.shop.order;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
class OrderDiagnostics {

    private final ObservationRegistry observations;

    OrderDiagnostics(ObservationRegistry observations) {
        this.observations = observations;
    }

    void inspectOrder() {
        Observation.createNotStarted("shop.order.inspect", observations)
                .lowCardinalityKeyValue("application.module", "order")
                .observe(() -> {
                    // Verification operation in a test environment.
                });
    }
}
~~~

This observation can be converted into a span when a tracing handler is registered. The `application.module` tag is custom to this example; it does not replace Spring Modulith module instrumentation.

### Step 3 — Check the Collector

With the `debug` exporter, inspect the Collector logs. If the Collector receives spans, span details are written to the logs according to the configured verbosity level. If no data appears, check whether the application is sending to the right protocol/port and whether the Collector has enabled the traces pipeline.

### Step 4 — Check the backend

In Jaeger/Tempo or the backend UI:

1. Select the right `service.name`, e.g., `shop-application`.
2. Select the time range covering your test request; account for batch/export delay.
3. Locate the trace and open the waterfall view to inspect spans.
4. Cross-check `traceId`, span names, durations, and resource attributes.
5. If Spring Modulith instrumentation is active, look for module-related spans/attributes; exact names vary by version.

### Step 5 — Correlate with logs

Spring Boot with Micrometer Tracing can add correlation IDs containing `traceId` and `spanId` to logs via MDC. Use the same IDs to link logs with traces. Exporting traces via OTLP **does not automatically export application logs** to the same backend; a log pipeline may require a separate agent/collector.

## 13. Testing in Tests and Container Environments

### Notes on `@SpringBootTest`

A test context may not auto-configure tracing components responsible for **reporting data externally** the same way a normally running application does. Therefore:

- Bean/observation tests can verify that instrumentation produces data.
- Exporter tests may require explicit configuration or a test double/test collector.
- Final end-to-end verification should run the application in a profile/environment close to real deployment.

Do not conclude that the production exporter is broken merely because a test context does not send traces to the backend.

### Docker/Kubernetes networking

If the application and Collector run in separate containers, configure:

~~~yaml
management:
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
      transport: http
~~~

The name `otel-collector` must be a hostname/service name resolvable on the application's network. `localhost` inside an application container does not point to the Collector container. If the Collector runs in Kubernetes, use the service DNS and port declared in the cluster.

If the Collector binds its receiver only to `127.0.0.1` inside its container, other application containers will not be able to reach it. When binding to a network interface, restrict network access and protect the receiver with appropriate policies; do not expose telemetry ingestion ports to public networks.

## 14. Common Issues and Troubleshooting

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| Application runs but backend has no traces | Missing bridge/exporter or no instrumented observation | Dependency tree, tracing handler, actual request |
| Collector reports connection refused | Wrong host/port or receiver not running | Application endpoint, Collector startup, and network |
| HTTP exporter returns 404 | Wrong `/v1/traces` path or receiver does not use OTLP/HTTP | Transport, URL, receiver configuration |
| gRPC exporter protocol error | Application uses gRPC while receiver only opens HTTP, or vice versa | Pair of `transport` and receiver protocol |
| Backend only shows some requests | Default sampling or parent trace not sampled | Sampling probability and sampler |
| Traces appear delayed | Batch, queue, or backend ingest delay | Wait for export interval, check Collector/SDK logs |
| Collector receives traces but backend is empty | Pipeline exporter not referenced in `service.pipelines.traces` or backend exporter error | Collector config, exporter logs, auth/TLS |
| Backend cannot find the service | Resource `service.name` differs from filter | Resource attributes and `spring.application.name` |
| Only HTTP spans appear, missing module spans | Insight not enabled, wrong module detection, or call outside instrumentation scope | Spring Modulith dependency, module graph, call site |
| Trace splits at async listener | Context propagation across executor/broker not working | Executor, task decorator, messaging headers |
| Export fails due to TLS | Mismatched CA, hostname, or client certificate | Certificate chain, endpoint DNS, mTLS config |
| Requests slow down when tracing is enabled | Sampling too high, slow exporter/network, or blocked queue | Compare latency, exporter timeout, Collector throughput |

When troubleshooting, distinguish between **spans not created**, **spans not sent**, **Collector not receiving**, and **backend not displaying**. These four situations occur at different stages and require different evidence.

## 15. Security and Operational Considerations

Traces can contain routes, methods, exceptions, module names, database attributes, and business metadata. Before sending them to a backend:

1. Never attach passwords, access tokens, session cookies, or payment details to span attributes.
2. Do not include tenant IDs, emails, order IDs, or personal data in spans without a clear investigative need and data protection policy.
3. Limit sampling according to traffic and SLO targets; monitor queue/drop/export failures.
4. Use TLS and authentication when transmitting across untrusted networks.
5. Restrict access to the tracing backend because traces can reveal internal structure.
6. Set appropriate retention periods and deletion policies.
7. Avoid exposing Collector receivers publicly without authentication/network controls.
8. Monitor the Collector itself: receiver accepted/refused spans, exporter sent/failed, queue size, and memory pressure as supported by your distribution.

**OTLP is not a storage system.** It is only a data transport protocol; retention, indexing, querying, access control, and storage costs are the backend's responsibility.

## 16. Hands-On Exercise: Exporting Module Spans via OTLP

Prepare a Spring Boot application with two application modules `order` and `inventory`, the compatible Spring Modulith Insight integration, the Micrometer Tracing bridge, and the OTLP exporter. Use a local OpenTelemetry Collector with the `debug` exporter.

1. **Confirm versions:** note Spring Boot/Spring Modulith versions and select the matching dependencies and property prefix.
2. **Enable instrumentation:** configure Actuator, Insight, and the tracing bridge; verify that the module graph accurately recognizes both modules.
3. **Configure HTTP protobuf:** set endpoint `http://localhost:4318/v1/traces`, transport `http`, and 100% sampling locally.
4. **Start the Collector:** enable the OTLP/HTTP receiver and the traces pipeline with batch processor + debug exporter.
5. **Send a request:** call an endpoint in `order` that interacts with the `inventory` API.
6. **Check Collector logs:** confirm spans are received; if not, check exporter endpoint, protocol, and network.
7. **Switch to backend:** replace the debug exporter with an exporter targeting a test tracing backend, configuring TLS/auth for the environment.
8. **Query traces:** search by `service.name` and inspect HTTP spans and module spans if supported by instrumentation.
9. **Test gRPC:** enable the Collector gRPC receiver, switch the app to `transport: grpc` and port `4317`; verify traces still reach the backend.
10. **Test low sampling:** reduce probability, send multiple requests, and explain why not every request appears.
11. **Controlled failure test:** change the port to an invalid one or stop the receiver locally; identify the failure at the export stage, then restore it.
12. **Document operations:** record service identity, sampling policy, transport, endpoint, timeout, security, and verified evidence.

Result recording template:

| Check | Expected Result | Evidence |
| --- | --- | --- |
| Dependency | Bridge and OTLP exporter on right versions | Dependency tree |
| Instrumentation | Spans exist for invoked operations | Collector/backend |
| HTTP/gRPC | Transport matches receiver | Collector log |
| Resource | `service.name` matches the application | Trace resource attributes |
| Module | Module spans appear if call site is instrumented | Actual span attributes/names |
| Sampling | Trace ratio matches configuration | Compare requests with received traces |
| Export | No send/receive errors | Exporter/Collector logs |
| Backend | Traces queryable by service and time range | Trace UI/query |

### Self-Check Questions

1. Why can't `micrometer-tracing-bridge-otel` send spans on its own without an OTLP exporter?
2. How do OTLP/HTTP protobuf and OTLP/gRPC differ in transport and endpoint?
3. Why does the HTTP traces endpoint usually include `/v1/traces` while the gRPC endpoint does not use that path?
4. What happens if a Collector defines a receiver but does not declare it in `service.pipelines.traces`?
5. Why is the Collector receiving a span not sufficient proof that the backend has stored the trace?
6. Why should `spring.application.name`/`service.name` not be set per module in a modular monolith?
7. What misunderstanding can 10% sampling cause when testing with a single request?
8. Why does `localhost` inside an application container not always reach the Collector?
9. If HTTP spans appear but module spans are missing, which components should you check before concluding the exporter is broken?
10. Why should tenant ID or order ID not be added to span attributes without clear need and data policy?

## 17. Summary

To export traces via OTLP, a Spring Boot application needs a **Micrometer Tracing bridge**, an **OpenTelemetry OTLP exporter**, and a running **receiver**. For Spring Boot 3.5.x, the main configuration uses `management.otlp.tracing.*` along with `micrometer-tracing-bridge-otel` and `opentelemetry-exporter-otlp`. For Spring Boot 4.2.x, the starter and prefix have moved to `spring-boot-starter-opentelemetry` and `management.opentelemetry.tracing.export.otlp.*`.

OTLP/HTTP protobuf and OTLP/gRPC require endpoints/transports matching the Collector. The Collector must enable the receiver in the traces pipeline, use appropriate processors/exporters, and forward to the backend. Sampling, batching, timeouts, service identity, TLS, and authentication determine pipeline operational quality. When verifying, follow the evidence from **span created → exporter sent → Collector received → backend stored and queried**; only when the entire chain works do Spring Modulith module spans become useful data for validating interactions in a modular architecture.

## References

- [Spring Boot 3.5 — Tracing and OpenTelemetry with OTLP](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html).
- [Spring Boot 3.5 — OtlpTracingProperties API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/autoconfigure/tracing/otlp/OtlpTracingProperties.html).
- [Spring Boot 4.2 — Tracing and OpenTelemetry with OTLP](https://docs.spring.io/spring-boot/reference/actuator/tracing.html).
- [Spring Boot — Observability and OpenTelemetry](https://docs.spring.io/spring-boot/reference/actuator/observability.html).
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/).
- [OpenTelemetry — OTLP Specification](https://opentelemetry.io/docs/specs/otlp/).
- [Micrometer Tracing — Reference](https://docs.micrometer.io/tracing/reference/).
