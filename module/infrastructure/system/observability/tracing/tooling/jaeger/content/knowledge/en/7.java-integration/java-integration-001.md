# Choosing OpenTelemetry Java Agent, SDK, or Framework Integration to Send to Jaeger

Java applications can send distributed traces to Jaeger v2 in several ways. The most common choice is attaching the **OpenTelemetry Java agent** to the JVM to automatically instrument libraries and frameworks; using the **OpenTelemetry SDK** when you need control over the telemetry lifecycle and manual span creation; or using **framework integrations** such as the OpenTelemetry Spring Boot starter or Micrometer Tracing bridge when the application already follows a specific framework ecosystem.

All three approaches can export traces using OTLP to Jaeger. The main differences lie in the level of source code changes, auto-instrumentation capabilities, configuration control, and how the application manages the SDK. Before choosing, identify which calls the application needs to observe, whether custom spans are needed, and which tracing library the application currently uses.

Jaeger v2 is the backend that receives, stores, and queries traces. The Java application creates spans with OpenTelemetry and sends them over OTLP gRPC or OTLP HTTP to the Jaeger receiver or an OpenTelemetry Collector. Jaeger does not instrument Java code on its own; trace quality depends on the agent, SDK, framework instrumentation, and context propagation within the application.

## Comparing the Three Integration Approaches

| Approach | How It Works | Suitable When | Key Considerations |
| --- | --- | --- | --- |
| **OpenTelemetry Java agent** | Attaches the agent to the JVM via **-javaagent**; the agent automatically instruments many popular libraries and frameworks | You want traces quickly with minimal code changes, and the app uses supported libraries | Need to verify instrumented libraries, agent configuration, and avoid duplicate instrumentation with other starters/agents |
| **OpenTelemetry SDK** | The application initializes the SDK, exporter, and span processor; can create manual spans or integrate instrumentation libraries | You need precise control over lifecycle, resource, sampling, exporter, or deep integration with business code | Must manually manage initialization, shutdown, context, and instrumentation for libraries |
| **Framework integration** | A starter or bridge integrates OpenTelemetry into the framework's lifecycle and abstractions | Spring Boot applications or apps already using Micrometer Tracing | Need to select the right starter/bridge and avoid configuring multiple SDKs or multiple instrumentation layers simultaneously |

There is no single mandatory approach for every application. The Java agent is usually a fast starting point for existing applications; the SDK is suited for when you need to actively create spans and retain control; framework integration is useful when you want framework-standard configuration and to leverage existing dependency injection or observability abstractions.

~~~mermaid
flowchart TD
    A["Java Application"] --> B{"Required integration level?"}
    B -->|"Auto-instrumentation, minimal code changes"| C["OpenTelemetry Java agent"]
    B -->|"Control SDK and custom spans"| D["OpenTelemetry SDK"]
    B -->|"Framework-based integration"| E["Spring Boot starter / Micrometer bridge"]
    C --> F["OpenTelemetry OTLP exporter"]
    D --> F
    E --> F
    F -->|"OTLP gRPC :4317 or HTTP :4318"| G["Jaeger v2 / OTel Collector"]
    G --> H[("Trace storage")]
    H --> I["Jaeger UI"]
~~~

## Preparing Jaeger v2 to Receive OTLP

Before configuring Java, ensure that Jaeger v2 or an intermediate Collector has the OTLP receiver enabled and that the application can reach that endpoint. For local Jaeger with default configuration, the OTLP ports are typically:

| Endpoint | Protocol | Used For |
| --- | --- | --- |
| **localhost:4317** | OTLP gRPC | Java exporter using gRPC |
| **localhost:4318** | OTLP HTTP/protobuf | Java exporter using HTTP |
| **localhost:16686** | HTTP | Jaeger UI and Query API |

Example of running Jaeger v2 all-in-one using a container:

~~~bash
docker run --rm --name jaeger \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:<jaeger-version>
~~~

Replace **<jaeger-version>** with the Jaeger v2 tag selected and pinned in your environment. If Jaeger runs inside a container or Kubernetes, **localhost** from the application may point to the application's own container/Pod. When the two workloads are in separate containers, use a DNS/service name resolvable from the application's network, such as **http://jaeger:4317** or **http://jaeger-collector.observability.svc.cluster.local:4317**.

For production environments, you can place an OpenTelemetry Collector between the application and Jaeger to centralize TLS, authentication, batching, sampling, and retries. In that setup, the Java agent/SDK sends to the Collector's endpoint; the Collector then forwards traces to the Jaeger storage pipeline.

## Approach 1: OpenTelemetry Java Agent

The Java agent is a fast way to instrument an existing Java application. The agent is loaded at JVM startup, observes supported libraries, and automatically creates spans for operations such as HTTP server/client, servlet, JDBC, certain frameworks, messaging clients, and other common components.

The agent does not require changing business logic just to create basic spans. However, instrumentation coverage depends on the version of the agent, frameworks, and libraries in use. For internal libraries or custom business operations, custom instrumentation or the OpenTelemetry API may still be needed.

### Downloading and Pinning the Java Agent

Download the **opentelemetry-javaagent.jar** file from the official OpenTelemetry Java Instrumentation releases page. Specify the agent version explicitly in deployment configurations and verify the checksum/signature according to your organization's procedures. Pin the agent version independently of the Jaeger version: Jaeger is the backend, while the agent is the instrumentation library running inside the JVM.

Do not use an unpinned download URL in production startup scripts. Store the agent artifact along with its version and checksum so the exact environment can be reproduced.

### Configuring the Exporter via Environment Variables

Example of an application sending traces directly to Jaeger over OTLP gRPC:

~~~bash
export OTEL_SERVICE_NAME=checkout-api
export OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=dev,service.version=1.0.0
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_TRACES_EXPORTER=otlp
export OTEL_METRICS_EXPORTER=none
export OTEL_LOGS_EXPORTER=none

java -javaagent:/opt/opentelemetry-javaagent.jar -jar checkout-api.jar
~~~

Meaning of the variables:

- **OTEL_SERVICE_NAME** sets the service name displayed in the Jaeger UI. Use a stable name, such as **checkout-api**, and do not include user IDs in the service name.
- **OTEL_RESOURCE_ATTRIBUTES** adds resource information such as the environment and application version. These attributes describe the workload, not per-request data.
- **OTEL_EXPORTER_OTLP_ENDPOINT** sets the OTLP endpoint. For gRPC, use port 4317; for HTTP/protobuf, use port 4318.
- **OTEL_EXPORTER_OTLP_PROTOCOL** selects **grpc** or **http/protobuf**.
- **OTEL_TRACES_EXPORTER=otlp** enables the OTLP trace exporter.
- **OTEL_METRICS_EXPORTER** and **OTEL_LOGS_EXPORTER** are set to **none** in this example to demonstrate sending only traces to Jaeger. Metrics and logs, if present, should be routed to their appropriate backends.

If choosing OTLP HTTP/protobuf, configure as follows:

~~~bash
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
~~~

With OTLP HTTP, the exporter uses signal paths such as **/v1/traces**. When using a shared endpoint, the SDK/agent handles the path according to the OTLP specification. If setting a trace-specific endpoint via **OTEL_EXPORTER_OTLP_TRACES_ENDPOINT**, check the endpoint rules for your exporter and agent version; with HTTP, the dedicated endpoint typically must include the **/v1/traces** path.

### Running on Windows PowerShell

Example of setting environment variables for a PowerShell session:

~~~powershell
$env:OTEL_SERVICE_NAME = "checkout-api"
$env:OTEL_RESOURCE_ATTRIBUTES = "deployment.environment.name=dev,service.version=1.0.0"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4317"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "grpc"
$env:OTEL_TRACES_EXPORTER = "otlp"
$env:OTEL_METRICS_EXPORTER = "none"
$env:OTEL_LOGS_EXPORTER = "none"

java -javaagent:"C:\tools\opentelemetry-javaagent.jar" -jar .\checkout-api.jar
~~~

The variables exist only in the current PowerShell session and processes launched from that session. When running as a Windows Service, container, or orchestrator, set the variables in the respective service configuration rather than relying on an interactive shell.

### Sampling with the Java Agent

The agent supports configuring the sampler via environment variables. For example, keeping all traces in a local environment:

~~~bash
OTEL_TRACES_SAMPLER=always_on
~~~

In a production environment, you can use a parent-based trace ID ratio sampler:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

The example above probabilistically keeps approximately 10% of new traces while respecting sampling decisions from the parent according to parent-based rules. The appropriate ratio depends on traffic volume, storage costs, and observability goals. If you want to keep error traces or slow traces based on all spans, consider tail sampling at the Collector; SDK head sampling may have already dropped the trace before the collector ever sees it.

## Approach 2: Direct OpenTelemetry SDK Integration

Use the SDK when the application needs to decide when to create spans, attach business attributes, control the exporter, or integrate into a custom lifecycle. The SDK provides the API for creating spans and context; the OTLP exporter transmits spans to Jaeger or the Collector.

The direct SDK does not automatically instrument all libraries. If you need spans for HTTP server/client, JDBC, or messaging, add the corresponding instrumentation libraries or use framework integration. Adding only **opentelemetry-api** as a dependency does not automatically create spans for every call.

### Maven Dependencies

Use the OpenTelemetry BOM to keep the API, SDK, and exporter artifacts at the same compatible version:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>OTEL_VERSION</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
</dependencies>
~~~

Replace **OTEL_VERSION** with the chosen OpenTelemetry SDK version pinned in dependency management. If using Gradle, declare the corresponding dependencies with the same version or use the BOM via **platform(...)**.

### Initializing the SDK and OTLP Exporter

The following Java example creates an SDK with a batch span processor and an OTLP gRPC exporter:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

public final class Telemetry {
    private final SdkTracerProvider tracerProvider;
    private final Tracer tracer;

    public Telemetry() {
        OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
            .setEndpoint("http://localhost:4317")
            .build();

        Resource resource = Resource.getDefault().merge(
            Resource.create(Attributes.of(
                AttributeKey.stringKey("service.name"), "checkout-api",
                AttributeKey.stringKey("deployment.environment.name"), "dev"
            ))
        );

        tracerProvider = SdkTracerProvider.builder()
            .setResource(resource)
            .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
            .build();

        OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .build();

        tracer = openTelemetry.getTracer("com.example.checkout");
    }

    public void close() {
        tracerProvider.close();
    }

    public void validateCheckout(String orderId) {
        Span span = tracer.spanBuilder("checkout.validate")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("checkout.order_id", orderId);
            // Perform order validation here.
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
~~~

The example illustrates the basic lifecycle:

- **OtlpGrpcSpanExporter** sends spans to the Jaeger OTLP gRPC receiver.
- **BatchSpanProcessor** collects spans and exports them in batches; more suitable than SimpleSpanProcessor for typical applications.
- **Resource** attaches **service.name** and the environment to all spans created by the tracer provider.
- **Tracer** creates spans for the business operation **checkout.validate**.
- **Scope** sets the current span in context during processing so child instrumentations can create related spans.
- **span.end()** must be called to finish the span, even if the operation throws an exception.
- **tracerProvider.close()** flushes and closes resources during a controlled application shutdown.

In a real application, initialize one shared SDK across the application lifecycle rather than creating a new exporter and tracer provider per request. Register a shutdown hook or call **close()** from a framework lifecycle callback to flush batches before the process exits.

### Creating Custom Spans and Propagating Context

When a span is active, calls to create a child span inherit the current context if the API is invoked within that scope:

~~~java
Span parent = tracer.spanBuilder("checkout.process").startSpan();
try (Scope parentScope = parent.makeCurrent()) {
    Span child = tracer.spanBuilder("inventory.reserve").startSpan();
    try (Scope childScope = child.makeCurrent()) {
        // Call inventory service.
    } finally {
        child.end();
    }
} finally {
    parent.end();
}
~~~

There is no need to generate trace IDs or span IDs manually. The OpenTelemetry SDK manages IDs and parent relationships. For asynchronous code, thread pools, or reactive pipelines, use appropriate context propagation mechanisms so the current context is carried across execution boundaries. If a task processes multiple independent messages, consider span links rather than forcing all messages into a parent-child relationship.

## Approach 3: Framework Integration

Framework integration allows the application to use the framework's APIs and lifecycle to configure OpenTelemetry. This approach suits development teams that want explicit dependencies managed by Maven/Gradle and configured through application properties or environment variables.

### Spring Boot with OpenTelemetry Starter

The OpenTelemetry Spring Boot starter automatically configures the SDK and integrates instrumentation tailored for Spring Boot. Add the starter dependency with the chosen instrumentation version:

~~~xml
<dependency>
  <groupId>io.opentelemetry.instrumentation</groupId>
  <artifactId>opentelemetry-spring-boot-starter</artifactId>
  <version>OTEL_INSTRUMENTATION_VERSION</version>
</dependency>
~~~

Align the starter version with the OpenTelemetry Instrumentation release line chosen by the project. Configure the OTLP exporter via environment variables:

~~~bash
OTEL_SERVICE_NAME=checkout-api
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
~~~

The starter manages OpenTelemetry initialization according to the Spring Boot lifecycle. The application can inject **OpenTelemetry** or **Tracer** in the manner supported by the starter version to create custom spans. Do not initialize a second **OpenTelemetrySdk** in another bean if the starter already manages the global SDK; two independent SDKs can cause spans to be exported through two different pipelines or result in disconnected context.

### Spring Boot with Micrometer Tracing

Many Spring Boot applications already use Micrometer Observation or Micrometer Tracing. In this case, you can choose Micrometer's OpenTelemetry bridge and an OTLP exporter instead of adding another independent tracing stack.

Micrometer provides abstractions for tracing and observation; the OpenTelemetry bridge translates tracing data to OpenTelemetry. You must configure the bridge, exporter, and OTLP properties appropriately for the Spring Boot version in use. Property names may change across Spring Boot versions, so consult the documentation corresponding to your framework version rather than copying configuration from a different release.

If the application already uses Micrometer Tracing, identify the active bridge before adding the Java agent or the OpenTelemetry Spring Boot starter. Running multiple instrumentation layers simultaneously can create duplicate spans, differing operation names, or inconsistent traces.

### Other Frameworks

For frameworks or libraries without a dedicated starter, you can use the Java agent for automatic instrumentation or use the OpenTelemetry SDK with appropriate instrumentation libraries. Check the instrumentation support matrix of the agent/library version in use. If the framework already has its own observability abstraction, consider an official bridge to avoid building two parallel tracing systems.

## Context Propagation Between Java Services

Traces are only continuous across multiple services when context is propagated alongside requests. OpenTelemetry Java typically uses W3C Trace Context with **traceparent** and **tracestate** headers. When service A calls service B over HTTP, client instrumentation injects context into the request; B's server instrumentation extracts the context and creates a child server span.

~~~mermaid
sequenceDiagram
    participant A as checkout-api
    participant B as inventory-api
    participant J as Jaeger
    A->>A: Create span checkout.process
    A->>B: HTTP request + traceparent
    B->>B: Extract context, create server span
    B->>B: Create span inventory.reserve
    B-->>A: HTTP response
    A->>J: Export spans via OTLP
    B->>J: Export spans via OTLP
~~~

Items to verify:

- HTTP client/server instrumentation is enabled in both services.
- The **traceparent** header is not stripped by gateways, proxies, or middleware.
- Services use compatible propagators, typically **tracecontext,baggage**.
- Async executors, thread pools, and reactive context are properly propagated across callbacks or tasks.
- For Kafka or message brokers, the producer injects context into message headers and the consumer extracts context before creating a span.

The Java agent typically auto-instruments supported HTTP client/server and messaging frameworks. If writing custom instrumentation with the SDK, you must use the inject/extract API or an instrumentation library instead of manually constructing headers.

## Sampling and Trace Cost Control

The Java agent and SDK can configure head-based sampling in the application. Common samplers include:

| Sampler | Behavior |
| --- | --- |
| **always_on** | Keeps every new trace; useful for local/dev with low traffic. |
| **always_off** | Records no traces; useful when temporarily disabling tracing or testing the pipeline. |
| **traceidratio** | Keeps traces based on a configured probability. |
| **parentbased_traceidratio** | Respects the parent's decision; applies the ratio to new traces. |

Example keeping 10% of traces:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

The sampling rate should be based on request rate, trace length, storage capacity, and investigation goals. If you need to retain error traces or slow traces, tail sampling at the Collector can make decisions based on the entire received trace. However, the SDK head sampler must allow the trace through first; tail sampling cannot recover traces already dropped at the application.

If remote sampling is needed, verify that the Java agent/SDK version has the corresponding sampler and that Jaeger exposes a compatible endpoint/policy. Do not assume all Jaeger v1 remote sampling configurations apply identically to all v2 agent versions.

## Verifying Traces from a Java Application in Jaeger

After enabling the agent, SDK, or framework starter, generate an identifiable request, for example:

~~~bash
curl http://localhost:8080/orders/123
~~~

Assuming the application has this route and the service name is set to **checkout-api**, open the Jaeger UI at **http://localhost:16686/** and:

1. Select service **checkout-api**.
2. Choose the time range covering the request just sent.
3. Find the trace and open the timeline.
4. Inspect the root span, HTTP server/client spans, and any custom spans.
5. Verify resource attributes such as **service.name**, environment, and version.
6. If the request calls another service, verify the trace ID and parent-child relationship across the boundary.

At a minimum, a trace should have a span for the instrumented request. If you only see the root span without database or outbound HTTP calls, check whether the corresponding library is instrumented by the agent or add the appropriate instrumentation.

## Common Errors When Integrating Java

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| JVM fails to start with **-javaagent** | Wrong JAR path, agent incompatible with runtime, or JVM argument placed incorrectly | Check the JAR file, Java runtime, and place **-javaagent** before **-jar**. |
| Service not visible in Jaeger | Wrong **OTEL_SERVICE_NAME**, exporter not enabled, or app sending to wrong endpoint | Check resource, **OTEL_TRACES_EXPORTER**, host, port, and agent logs. |
| Connection refused error | **localhost** points to the wrong container/Pod or Jaeger OTLP receiver is not open | Use a service hostname resolvable from the application and check ports 4317/4318. |
| Spans present but downstream service missing | HTTP/message propagation broken or downstream not instrumented | Check **traceparent**, message headers, and instrumentation in the receiving service. |
| Duplicate spans | Java agent and framework starter/bridge instrumenting the same library | Choose one primary instrumentation layer or exclude duplicate modules. |
| Only manual spans visible | SDK lacks instrumentation for the framework/client in use | Add the instrumentation library or choose a supported Java agent/starter. |
| Traces do not appear when app exits quickly | Batch processor did not flush before process termination | Call shutdown/close according to lifecycle and wait for exporter completion. |
| Error traces not retained | Head sampling drops the trace or rate is too low | Check the sampler; consider tail sampling after traces are sent to the Collector. |
| Different Trace IDs across services | Context not extracted or code creating a new root span | Use the W3C propagator and inject/extract APIs. |

When troubleshooting, check in order: whether the application creates spans; whether the sampler keeps the trace; whether the exporter sends OTLP; whether the receiver accepts it; whether Jaeger storage writes it; and whether query reads from the right backend. This helps distinguish instrumentation, network, sampling, and storage errors.

## Choosing an Approach by Scenario

| Scenario | Usually Suitable Choice |
| --- | --- |
| Existing Java app, wanting traces quickly with minimal code edits | OpenTelemetry Java agent |
| App needing custom spans for business workflows and dedicated SDK management | OpenTelemetry SDK |
| Spring Boot wanting to configure OpenTelemetry via framework lifecycle | OpenTelemetry Spring Boot starter |
| Spring Boot already using Micrometer Observation/Tracing | Micrometer Tracing with OpenTelemetry bridge |
| Wanting centralized management of sampling, retries, and security across services | Agent/SDK sending to an OpenTelemetry Collector gateway, then forwarding traces to Jaeger |

Do not mix multiple SDKs or instrumentation agents just to increase span count. Start with one clear integration path, verify context and exporter operation, and then add custom spans at business boundaries that genuinely need observation.

## Best Practices

- Pin versions of the Java agent, OpenTelemetry SDK/starter, and Jaeger; document each version in deployment records.
- Set a stable **service.name**; add **service.version** and environment via resource attributes.
- Prefer the Java agent when fast auto-instrumentation is needed; use the SDK or framework integration when custom instrumentation and lifecycle control are required.
- Initialize only one SDK/tracer provider per application unless there is an explicit separation design.
- Propagate context across HTTP, RPC, message brokers, executors, and reactive pipelines.
- Use the batch span processor and flush/shutdown according to the application lifecycle.
- Choose sampling based on traffic and observability goals; consider tail sampling in the Collector if prioritizing error/slow traces.
- Do not record tokens, passwords, sensitive payloads, or personal data in span attributes.
- Do not use user IDs, request IDs, or trace IDs as high-cardinality resource attributes.
- Monitor exporter errors, retries, queues, and collector memory to detect dropped traces before searching in the UI.
- Send traces to Jaeger; route logs and metrics to their respective backends, and correlate via trace ID/span ID when needed.

## References

- [OpenTelemetry Java – Documentation](https://opentelemetry.io/docs/languages/java/)
- [OpenTelemetry Java Agent – Configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [OpenTelemetry Java – SDK](https://opentelemetry.io/docs/languages/java/sdk/)
- [OpenTelemetry Java – Instrumentation](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [OpenTelemetry Java Instrumentation – GitHub](https://github.com/open-telemetry/opentelemetry-java-instrumentation)
- [OpenTelemetry Java – Spring Boot starter](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/)
- [Jaeger v2 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
