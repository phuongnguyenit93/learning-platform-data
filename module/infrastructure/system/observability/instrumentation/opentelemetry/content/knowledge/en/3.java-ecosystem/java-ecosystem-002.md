# Automatic instrumentation with the Java agent

The OpenTelemetry Java agent helps Java applications emit traces, metrics, and logs without modifying source code at every call site. The agent is loaded into the JVM at startup, automatically instruments supported frameworks and libraries, creates telemetry following shared conventions, and forwards data through the OpenTelemetry SDK and exporter. For Java/Spring Boot applications, this quickly provides visibility into HTTP requests, database queries, outbound HTTP calls, and messaging operations.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, the Java agent serves as the automatic collection layer for technical boundaries. Development teams still need to add manual instrumentation for business steps the agent cannot understand, while also configuring Resources, propagation, sampling, and the Collector so telemetry can be analyzed across services.

## 1. What problem does the Java agent solve?

A Spring Boot application typically passes through many libraries before completing a request: web server, MVC framework, HTTP client, JDBC driver, message broker client, and internal libraries. Manually adding instrumentation code everywhere forces teams to maintain numerous changes, risks missing points when upgrading libraries, and introduces inconsistent attribute naming.

The Java agent automates most instrumentation at common boundaries. Once loaded into the JVM, the agent observes class loading and applies bytecode transformations to attach observation behavior to supported libraries. The application continues running existing business logic; instrumentation creates spans, records attributes, measures duration, and propagates context as configured.

Key benefits:

- Obtain traces for incoming requests and downstream operations without modifying every controller or repository.
- Create client/server spans with parent-child relationships when context is properly propagated.
- Collect select runtime metrics or metrics from supported instrumentations.
- Correlate logs with trace context when the agent and logging framework have matching integration.
- Standardize data using the OpenTelemetry API, SDK, and semantic conventions.
- Reduce initial implementation effort and establish a baseline for adding custom instrumentation later.

The Java agent does not automatically understand the meaning of every business method. It knows a request invoked JDBC, but it cannot infer whether that query belongs to "calculate shipping fee" or "confirm order." Important business boundaries still need to be named and instrumented by the development team.

## 2. How does the agent work inside the JVM?

The Java agent uses the JVM instrumentation mechanism, usually loaded via the `-javaagent` option. The agent initializes before the application's `main` method runs, installs transformers, and prepares the OpenTelemetry runtime. When the JVM loads classes belonging to supported libraries, transformers can modify bytecode to insert instrumentation calls.

High-level flow:

```mermaid
flowchart TD
    A[JVM starts] --> B[Load OpenTelemetry Java agent]
    B --> C[Initialize agent and SDK]
    C --> D[Register bytecode transformers]
    D --> E[Spring Boot loads frameworks and libraries]
    E --> F[Instrument supported classes]
    F --> G[Application handles request]
    G --> H[Create spans, metrics, and log context]
    H --> I[SDK processors and readers]
    I --> J[OTLP exporter]
    J --> K[OpenTelemetry Collector]
```

Different components have distinct responsibilities:

| Component | Responsibility |
| --- | --- |
| Java agent bootstrap | Loaded early by the JVM, initializes the instrumentation environment |
| Instrumentation modules | Identify libraries/frameworks and attach telemetry-creation logic |
| OpenTelemetry API | Provides the contract for creating spans, metrics, and context |
| OpenTelemetry SDK | Manages Resource, sampling, processors, readers, and exporters |
| Exporter | Transports data out of the process, typically via OTLP |
| Collector | Receives, processes, and routes telemetry to backends |

The agent typically bundles the SDK and many instrumentation modules so the application does not have to assemble every piece itself. Modules only operate when library versions in the application fall within the compatible range. An unsupported dependency or one implemented differently may emit no telemetry even though the agent loaded successfully.

It is important to distinguish **agent started** from **instrumentation produced data**. The JVM may load the agent successfully yet produce no expected spans if the library is unsupported, instrumentation is disabled, requests do not hit instrumented components, or the exporter fails to send data.

## 3. Loading the Java agent into an application

### 3.1 Preparing the agent file

Download the OpenTelemetry Java agent release from the project's official release channel, verify artifact integrity according to your organization's software supply chain process, and pin a specific version. Do not download an unpinned latest release on every production startup because the same image could run with different instrumentation across deployments.

For example, place the agent file at:

```text
/opt/otel/opentelemetry-javaagent.jar
```

The agent must be compatible with the application's Java runtime version. Before upgrading, check Java requirements, instrumentation changes, removed configurations, and supported libraries in the target version's release notes.

### 3.2 Adding the -javaagent option

For an application packaged as an executable JAR:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar /app/order-service.jar
```

The `-javaagent` option is a JVM argument, so it must be placed before `-jar` and the application JAR filename. If placed after the JAR name, that string may be passed to the application as a program argument rather than processed by the JVM.

JVM configuration can be set via system properties:

```bash
java \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4318 \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar /app/order-service.jar
```

In container or orchestration environments, configuring via environment variables is often more convenient because the same image can be deployed across multiple environments with different endpoints and Resources.

### 3.3 Configuring via environment variables

Example sending telemetry over OTLP/HTTP to the Collector:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=staging
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Meaning of these settings:

| Variable | Meaning |
| --- | --- |
| `OTEL_SERVICE_NAME` | Logical name of the service |
| `OTEL_RESOURCE_ATTRIBUTES` | Additional Resource attributes such as version and environment |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Target OTLP endpoint |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | Transport protocol, e.g., `grpc` or `http/protobuf` |
| `OTEL_TRACES_EXPORTER` | Exporter for traces |
| `OTEL_METRICS_EXPORTER` | Exporter for metrics |
| `OTEL_LOGS_EXPORTER` | Exporter for logs |
| `OTEL_TRACES_SAMPLER` | Trace sampling policy |
| `OTEL_TRACES_SAMPLER_ARG` | Argument for the sampler, here a ratio of 0.10 |

Configure an endpoint and protocol compatible with the Collector receiver. The example above uses the common OTLP/HTTP port 4318. If using OTLP/gRPC, configure the corresponding protocol and port, typically 4317. Endpoints can be overridden per signal using separate configuration variables when required by the architecture.

The variables above are configuration examples. Check the agent version in use to confirm supported options and defaults. Do not rely on implicit defaults when deploying across multiple environments.

## 4. Selecting instrumentation scope

The Java agent supports many common frameworks and libraries, though exact coverage depends on agent version and dependency versions. A Spring Boot application can receive automatic telemetry from several groups such as:

| Library group | Data that can be collected |
| --- | --- |
| Servlet containers and Spring Web MVC | Server spans for HTTP requests, route, method, and status |
| Spring WebFlux and reactive stack | Context and spans for supported reactive processing flows |
| HTTP clients | Client spans, target destination, timing, and request result |
| JDBC and database libraries | Query spans, database system, and permitted operation details |
| Kafka and messaging clients | Producer/consumer spans, metadata, and propagation |
| Executors and supported async mechanisms | Context propagation across select task boundaries |
| JVM runtime | Metrics for memory, threads, garbage collection, and runtime depending on integration |
| Logging frameworks | Correlates log records with trace context when matching integration is enabled |

This table describes common integration groups and is not a guarantee that every version of every library is supported. Check the instrumentation list and compatibility matrix of the specific agent release.

### 4.1 Enabling or disabling instrumentation

Individual instrumentations can be enabled or disabled via system properties. For example, to disable JDBC instrumentation:

```bash
java \
  -Dotel.instrumentation.jdbc.enabled=false \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar /app/order-service.jar
```

Property names must match what the agent supports. Environment variable mapping typically converts property names to uppercase separated by underscores; check configuration documentation for the running version before applying them in manifests.

Disabling instrumentation can be helpful when:

- A library creates spans that duplicate custom instrumentation.
- An integration introduces unnecessary overhead.
- Data produced by an instrumentation violates security policies.
- The team needs to isolate a root cause when a library conflicts with the agent.

Do not disable instrumentations wholesale just to reduce span counts without identifying which data is actually useful. Check sampling, attributes, cardinality, and processing pipelines first.

### 4.2 Controlling spans and attributes

Automatic instrumentation can generate many spans for a single request. Review:

- Which spans represent service boundaries and which merely describe internal details.
- Whether attributes follow semantic conventions.
- Whether URLs, SQL statements, and error details might contain sensitive data.
- Whether attributes with continuously changing values increase metric cardinality.
- Whether spans have stable names that are easy to group and compare across releases.

Do not put user IDs, request IDs, or order IDs into metric labels if they produce an unbounded number of values. Such identifiers may belong in controlled spans or logs, depending on data policy.

## 5. Context propagation in Java applications

A major benefit of the Java agent is automatically propagating trace context across supported frameworks and libraries. When a request arrives at Spring Boot, instrumentation can extract context from headers, create a server span, and place the span into the current context. When the application invokes an HTTP client or sends a message, the corresponding instrumentation can inject context into the request or metadata.

Example flow:

```mermaid
sequenceDiagram
    participant Client
    participant Gateway
    participant Order as Order Service
    participant DB as Database
    participant Payment as Payment Service
    Client->>Gateway: HTTP request + traceparent
    Gateway->>Order: Forward trace context
    Order->>DB: JDBC operation
    DB-->>Order: Result
    Order->>Payment: HTTP request + trace context
    Payment-->>Order: Payment result
    Order-->>Client: HTTP response
```

Spans created across multiple services can belong to the same trace when propagation works properly. W3C Trace Context typically uses the `traceparent` header; W3C Baggage can carry additional key-value pairs across services.

However, not every asynchronous boundary preserves context automatically. When an application uses custom executors, callbacks, schedulers, or unsupported messaging frameworks, check whether context is captured and restored properly. If a child span unexpectedly becomes a root span, inspect thread boundaries and propagation before modifying the sampler.

Baggage must be bounded and sanitized. Because data may travel across multiple services, do not place tokens, personal data, or secrets into baggage. Do not use trace context as an authentication or authorization mechanism.

## 6. Combining the Java agent with manual instrumentation

The agent provides the technical view. Application code adds business semantics the agent cannot infer. These two approaches combine cleanly when sharing the same OpenTelemetry context and avoiding duplicate spans.

For example, the agent already creates spans for the HTTP server and JDBC. The application can create a span for the business step of reserving inventory:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class ReservationService {
    private final Tracer tracer;

    public ReservationService(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.inventory",
            "1.0.0"
        );
    }

    public void reserve(String sku) {
        Span span = tracer.spanBuilder("inventory.reserve")
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("inventory.sku", sku);
            // Invoke inventory reservation logic here.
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

The example assumes the application has an `OpenTelemetry` instance configured by the runtime agent or a compatible SDK initialization mechanism. In Spring Boot, inject this object via dependency configuration instead of creating a new SDK inside each service.

When a business span is created within the current request context, it typically becomes a child span of the active span. The Scope ensures context is set during execution and restored afterward. For asynchronous tasks, propagate context across executors or callbacks appropriately.

If the agent already instruments a method or library automatically, do not add a manual span wrapping the exact same operation just to repeat timing. Manual spans should add business names, status, and attributes with diagnostic value.

## 7. Logs and metrics when using the Java agent

The Java agent can provide integrations for certain logging frameworks and runtime metrics. Exact capabilities depend on the agent version, configuration, and frameworks in the application.

### 7.1 Logs with trace context

When logging integration is active, log records can be enriched with the trace ID and span ID of the current context. This lets operators jump from an error log to the related trace. This depends on supported loggers and bridges; do not assume all logs from every library are automatically forwarded into the OpenTelemetry Logs pipeline.

When integrating logs, verify:

- Log records have proper timestamps, severity, and body.
- Trace ID and span ID match the request trace.
- Two pipelines are not collecting the same log and causing duplicate records.
- Log content does not contain credentials or sensitive data.
- Logs exporter configuration is actually enabled if sending logs via OTLP.

### 7.2 Runtime metrics and business metrics

The agent can collect some JVM runtime metrics or metrics produced by instrumentation. Business metrics such as orders processed, payment success rate, or inventory rejections typically need to be created via the API or derived from appropriate data.

Use a Histogram for processing duration distributions, a Counter for cumulative event counts, and an UpDownCounter for quantities that can go up and down. Choose attributes with bounded cardinality, such as sales channel or operation type.

Do not treat the Java agent as a replacement for all business metrics. The agent observes technical boundaries; the development team decides which metrics reflect product goals and health.

## 8. Sending telemetry through the OpenTelemetry Collector

In real environments, the agent typically exports telemetry to a local Collector or a centralized gateway. The Collector can limit memory, batch data, filter records, apply appropriate sampling, and route to backends.

An illustrative Collector configuration for OTLP/HTTP:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

This is a simplified structural example. The backend must support OTLP/HTTP or the configured endpoint protocol. `insecure: true` is only appropriate for controlled test environments; production requires TLS and proper authentication. Components and settings must exist in the Collector distribution being used.

Distinguish the agent's endpoint from the Collector exporter's endpoint. The agent sends to the Collector's receiver; the Collector then sends to the backend using its own exporter. The two hops can use different protocols, ports, and security mechanisms.

## 9. Deployment in Docker and Kubernetes

### 9.1 Docker image

The agent can be packaged alongside the application in the image:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY app.jar /app/app.jar
COPY opentelemetry-javaagent.jar /opt/otel/opentelemetry-javaagent.jar

ENTRYPOINT ["java", "-javaagent:/opt/otel/opentelemetry-javaagent.jar", "-jar", "/app/app.jar"]
```

When running the container, pass Resource and endpoint via environment variables:

```bash
docker run --rm \
  -e OTEL_SERVICE_NAME=order-service \
  -e OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=staging \
  -e OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318 \
  -e OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf \
  order-service:1.4.0
```

The container must be able to reach the Collector's hostname and port over the network. Do not use `localhost` to point to a Collector in another container unless both processes genuinely share the appropriate network namespace.

### 9.2 Kubernetes

In Kubernetes, the agent can be baked into the application image or mounted into the container through a controlled deployment mechanism. The pod needs JVM configuration to load the agent and environment variables for service identity, environment, endpoint, and sampling.

Deployment principles:

- Use a version-pinned agent image or artifact.
- Set a stable `service.name` matching the service name; do not use the pod name as the service name.
- Use `service.instance.id` or an appropriate runtime attribute to distinguish instances.
- Allocate CPU and memory accounting for instrumentation overhead.
- Ensure DNS, network policies, and TLS for the path to the Collector.
- Monitor startup logs, exporter queues, and data-sending errors.
- Check rollouts after upgrading the agent because instrumentation changes can affect spans and attributes.

If using the OpenTelemetry Operator or platform auto-instrumentation mechanisms, clearly determine who is responsible for mounting the agent and who manages configuration. Never attach the agent multiple times to the same pod through multiple deployment mechanisms.

## 10. Sampling, performance, and resources

Instrumentation adds work inside the JVM: transformers during class loading, span creation, recording attributes, context handling, batching, and exporting data. Actual cost depends on load, number of active instrumentations, telemetry size, sampling, and Collector capacity.

### 10.1 Sampling

Head sampling makes an early decision when a span is created. A parent-based configuration ensures child spans follow the parent span's decision. Example:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

A 10% rate is just an example. High-traffic services may need lower sampling to control cost; systems needing to investigate rare errors may need policies that retain error traces. If using tail sampling at the Collector, ensure spans belonging to the same trace are routed to the same processor instance so decisions have complete data.

Sampling is not the same as filtering sensitive data. Attributes not permitted for collection must be stripped or masked before leaving the process or at a trusted control boundary.

### 10.2 Managing overhead

Measures to reduce overhead:

- Enable only necessary and supported instrumentations.
- Choose sampling appropriate for traffic and investigation goals.
- Reduce redundant attributes and large payloads.
- Use batch exporters and the Collector to reduce send frequency.
- Monitor queues, memory limiters, retries, and exporter errors.
- Benchmark under production-like load before broad rollout.
- Measure CPU, heap, latency, and throughput before and after enabling the agent.

Do not optimize by blindly turning off instrumentation. Identify which spans or attributes drive cost, then tune at the right layer.

## 11. Security and privacy

The agent runs inside the application process and can observe data at library call sites. Enabling instrumentation should therefore be treated as part of security design.

- Do not record access tokens, passwords, cookies, session secrets, or private keys in attributes, baggage, or logs.
- Review whether URLs, SQL statements, or exception messages might contain personal data.
- Restrict read permissions on configuration and the agent file.
- Store exporter credentials in a secret manager or platform secret mechanism; do not hardcode them in images.
- Use TLS and authentication for telemetry transport over untrusted networks.
- Apply data filtering or masking at the source or Collector according to organizational policy.
- Control backend access permissions and telemetry retention periods.

Do not assume data generated by automatic instrumentation is always safe to store. Before enabling an integration, identify what attributes it emits and who has access to that data.

## 12. Common troubleshooting

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| JVM fails to start after adding agent | Wrong JAR path, agent incompatible with Java, or initialization error | Check file path, Java version, startup logs, and compatibility |
| Agent loaded but no spans appear | No requests sent, framework unsupported, or instrumentation disabled | Send test request, check corresponding instrumentation and enable settings |
| Server span exists but database span is missing | JDBC driver or data access library unsupported, or operation bypasses integration | Check dependencies and instrumentation scope |
| Trace splits into multiple traces | Context propagation lost across HTTP, messaging, or async tasks | Check headers, metadata, and executor/context bridges |
| Duplicate spans | Agent and starter or manual instrumentation both measure the same operation | Identify SDK owner and disable the overlapping instrumentation |
| No data visible in backend | Wrong endpoint, protocol, port, TLS, or Collector pipeline | Check exporter logs, receivers, and network connectivity |
| Metric cardinality grows | Attribute has too many distinct values | Remove dynamic IDs from metric dimensions; use spans/logs for detailed investigation |
| Logs missing trace ID | Logging integration not enabled or log emitted outside current context | Check framework, bridge, and context propagation |
| Telemetry lost on shutdown | Queue not flushed or process terminated too quickly | Allow shutdown grace period and check flush timeouts |

When diagnosing the agent, temporary debug mode can be enabled via the corresponding agent property, such as `-Dotel.javaagent.debug=true`, then inspect startup logs to see which instrumentations are loaded or skipped. Debug mode can generate large log volumes and expose environment details; enable it only during controlled investigation and disable it afterward.

The check sequence should proceed from JVM to backend:

1. Confirm the JVM received the `-javaagent` argument properly.
2. Check agent startup logs and runtime version.
3. Generate a request passing through a supported framework.
4. Inspect spans and Resource in the received data.
5. Check the agent exporter and connectivity to the Collector.
6. Check Collector receivers, processors, exporters, and backend.
7. Check propagation if traces break between services.

## 13. Upgrading and managing the agent lifecycle

The Java agent runs in the same process as the application. Upgrading versions can change bytecode instrumentation, attributes, span names, context propagation behavior, or framework support levels. Therefore, agent management should accompany the application's dependency upgrade workflow.

Recommended process:

- Pin the agent version in the build or image.
- Read release notes and the compatibility matrix before upgrading.
- Run integration tests covering critical HTTP, database, messaging, and async flows.
- Compare span counts, span names, Resource, and attributes before and after upgrading.
- Benchmark overhead under representative load.
- Roll out gradually by environment or instance group.
- Monitor exporter errors, queues, latency, and cardinality shifts after rollout.
- Maintain the ability to roll back to a known stable agent version.

Do not silently update the agent by downloading the latest version every time a container starts. Version pinning keeps telemetry results reproducible and supports investigation when unexpected changes occur.

## 14. When to use Java agent, starter, or manual API?

| Option | Appropriate when | Points to note |
| --- | --- | --- |
| Java agent | Want to automatically instrument many libraries with minimal code changes | Must manage compatibility, JVM config, and overhead |
| Spring Boot starter | Want to integrate OpenTelemetry using Spring configuration and lifecycle mechanisms | Must manage dependencies, SDK config, and auto-configuration scope |
| Manual API | Need to represent custom business semantics or unsupported libraries | Must manage span lifecycle, context, and attributes |

Choose one consistent way to manage the SDK and exporter configuration. You can combine the agent with the manual API to add business spans, but avoid initializing multiple independent SDKs or creating duplicate instrumentation. If using a starter alongside the agent, carefully check how they coordinate in your exact version and define which component owns SDK configuration.

## 15. Pre-production checklist for the Java agent

- [ ] Select an agent version compatible with the Java runtime and frameworks.
- [ ] Pin the agent artifact and verify file integrity.
- [ ] Load the agent using `-javaagent` before `-jar`.
- [ ] Set `service.name`, `service.version`, instance, and environment consistently.
- [ ] Configure OTLP endpoint, protocol, TLS, and authentication.
- [ ] Verify instrumentation for the application's actual HTTP server, HTTP client, JDBC, and messaging.
- [ ] Confirm trace context flows across services and asynchronous tasks.
- [ ] Add business spans at steps the agent cannot recognize.
- [ ] Control attributes, baggage, log bodies, and sensitive data.
- [ ] Choose an appropriate sampler and bound cardinality.
- [ ] Measure CPU, memory, latency, and throughput before and after enabling the agent.
- [ ] Verify shutdown flush, Collector queues, and resilience when the backend is disrupted.
- [ ] Have an agent upgrade and rollback plan.

The Java agent is a fast way to bring observability into Java/Spring Boot applications because it instruments technical boundaries directly inside the JVM. When paired with consistent Resources, proper propagation, intentional sampling, custom spans for business logic, and a well-operated Collector, the agent establishes the foundation for following a request across services and diagnosing issues from traces, metrics, and logs.
