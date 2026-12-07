# Preparing a Java Application and Test Receiver

Before instrumenting a Java/Spring Boot application, you need to prepare both ends of the telemetry flow: the application that generates and sends data, and a test receiver that accepts it to verify that data has left the process. With OpenTelemetry (OTel), the application can use the Java agent to automatically instrument supported libraries or initialize the OTel SDK inside the application to control how telemetry is generated. Both approaches can send data via OTLP to the OpenTelemetry Collector.

This lesson sets up a minimal test environment for a Java service: identifying runtime requirements, choosing an integration approach, configuring the Collector to receive OTLP, connecting the application, and verifying that spans appear at the receiving end. The goal is to verify the telemetry path before expanding to metrics, logs, sampling, and production configuration.

## Test Model

The test flow consists of three parts:

1. **Java/Spring Boot application:** generates telemetry via the Java agent or the OTel SDK.
2. **OpenTelemetry Collector:** receives OTLP data over gRPC or HTTP, then forwards it to an exporter used for inspection.
3. **Debug output:** prints telemetry received by the Collector to logs so you can verify the Resource, trace ID, span ID, and span name.

```mermaid
flowchart LR
    A[Java / Spring Boot] -->|OTLP gRPC :4317| B[OpenTelemetry Collector]
    A -->|OTLP HTTP :4318| B
    B --> C[Batch Processor]
    C --> D[Debug Exporter]
    D --> E[Collector logs]
```

In this test exercise, the Collector serves as the data receiver and the debug exporter is where results are observed. In an actual deployment, you can replace or add exporters to send telemetry to storage backends. Do not use the debug exporter to handle production data because it writes detailed telemetry to logs and can expose sensitive information in attributes or events.

## Preparing the Java Environment

Before adding OTel, check the following components:

| Component | What to Prepare |
| --- | --- |
| Java runtime | Choose a JDK version compatible with your Spring Boot version and application libraries; use the same version for building and testing. |
| Build tool | Maven or Gradle with a wrapper in the repository so everyone uses the same build method. |
| Sample application | An endpoint or task that can be called repeatedly to generate telemetry, such as `GET /test/otel`. |
| OpenTelemetry | Choose the Java agent or OTel SDK; if using manual API calls, add compatible API and SDK dependencies. |
| Collector | Docker/Podman or a Collector reachable over the test network. |
| Network ports | Allow the application to reach the Collector's OTLP gRPC port `4317` or OTLP HTTP port `4318`. |

For an existing Spring Boot project, you do not need to create a new application just to test OTel. Choose an endpoint that does not modify business data, run it in a local or test environment, and observe the generated spans. If the application runs in a container alongside the Collector, the target address is usually the service name on the container network, such as `otel-collector:4317`; `localhost` inside the application container points to that container itself.

## Choosing an Integration Approach for the First Test

### Using the Java Agent When You Want to Quickly Verify Automatic Instrumentation

The Java agent is loaded into the JVM using the `-javaagent` option. The agent configures the SDK automatically and instruments many supported frameworks, HTTP clients, JDBC drivers, and libraries. This approach is suitable for verifying that requests and dependency calls produce spans without modifying business source code.

Example of running a Spring Boot application from the terminal:

```bash
export OTEL_SERVICE_NAME=order-service
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=development
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_TRACES_EXPORTER=otlp
export OTEL_METRICS_EXPORTER=otlp

java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -jar target/order-service.jar
```

The agent and JAR paths must match the actual file locations. Choose a Java agent version compatible with your JDK and application libraries. This example sends traces and metrics over OTLP/gRPC; logs must be configured according to the logging framework and the capabilities of the agent integration in use. You can add `OTEL_LOGS_EXPORTER=otlp` once the corresponding log collection pipeline is set up.

### Initializing the OTel SDK When You Need In-Code Application Instrumentation

If the team wants to manually create spans or metrics for business logic, the application needs the OTel API and an active SDK. The SDK manages the Resource, span processing, sampling, and exporters. Business code calls the API to generate telemetry; the exporter sends data to the Collector.

These two integration approaches can complement each other, but you must clearly establish which component owns the SDK. When using the Java agent, the agent already configures the SDK for the process. Avoid simultaneously creating an independent SDK in the Spring context without a clear design, as this can lead to multiple providers, multiple exporters, or duplicate telemetry. The manual SDK example below assumes the application manages its own SDK and does not attach the Java agent.

## Adding Dependencies to a Maven Application

For an application that manages its own SDK, use the OpenTelemetry BOM so that OTel artifacts share the same version. Example of the relevant section in `pom.xml`:

```xml
<properties>
    <otel.version>REPLACE_WITH_COMPATIBLE_VERSION</otel.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-bom</artifactId>
            <version>${otel.version}</version>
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
```

Replace `REPLACE_WITH_COMPATIBLE_VERSION` with a released version verified to be compatible with your JDK and application ecosystem. Keep OTel artifacts under the same BOM to prevent version mismatches across the API, SDK, and exporter. If using Gradle, declare the same artifacts and version through the corresponding platform BOM.

If you only use the Java agent for automatic instrumentation, you usually do not need to add the SDK and exporter to the application just for the agent to export telemetry. If the application needs to call the OTel API manually alongside the agent, add a compatible API dependency, but let the agent manage the SDK unless there is another architectural reason.

## Preparing the OpenTelemetry Collector as a Test Receiver

You can run the Collector locally using Docker Compose. Create a `compose.yaml` file in the test directory:

```yaml
services:
  otel-collector:
    image: otel/opentelemetry-collector-contrib:${OTEL_COLLECTOR_VERSION:?set OTEL_COLLECTOR_VERSION}
    command: ["--config=/etc/otelcol-contrib/config.yaml"]
    volumes:
      - ./otel-collector-config.yaml:/etc/otelcol-contrib/config.yaml:ro
    ports:
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
```

Set `OTEL_COLLECTOR_VERSION` in an `.env` file in the same directory to a chosen and explicitly pinned Collector tag. The `contrib` distribution is used in this example because it includes the demonstrated receiver/exporter components. When upgrading the Collector version, re-verify the configuration and the components available in the distribution.

Create the `otel-collector-config.yaml` file:

```yaml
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
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

The `otlp` receiver opens both gRPC and HTTP inside the container network. The host ports are bound to `127.0.0.1` so only the local machine can access them during testing. `batch` groups data before forwarding; `debug` prints details of the received data. Three pipelines are declared so the Collector is ready to receive traces, metrics, and logs, even though the next SDK example only generates traces.

Start the Collector and follow the logs:

```bash
docker compose up -d
docker compose logs -f otel-collector
```

If the application runs directly on the host machine, the gRPC endpoint is `http://localhost:4317`. If the application runs on the same Docker Compose network, use `http://otel-collector:4317`, and you do not need to publish ports to the host unless you need to test from outside that network.

## Initializing the SDK in Spring Boot

The following example creates an SDK configured for Traces only to keep the test small and easy to observe. The Resource identifies the service; the OTLP gRPC exporter sends spans to the Collector; `BatchSpanProcessor` batches spans before exporting.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenTelemetryConfiguration {

    @Bean(destroyMethod = "close")
    OpenTelemetrySdk openTelemetrySdk() {
        Resource resource = Resource.getDefault().merge(
                Resource.create(Attributes.of(
                        AttributeKey.stringKey("service.name"), "order-service",
                        AttributeKey.stringKey("service.namespace"), "commerce")));

        OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
                .setEndpoint("http://localhost:4317")
                .build();

        SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
                .setResource(resource)
                .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
                .build();

        return OpenTelemetrySdk.builder()
                .setTracerProvider(tracerProvider)
                .build();
    }

    @Bean
    Tracer orderTracer(OpenTelemetrySdk openTelemetrySdk) {
        return openTelemetrySdk.getTracer("com.example.orders", "1.0.0");
    }
}
```

The `OpenTelemetrySdk` bean has its lifecycle managed by Spring, which calls `close()` when the context shuts down, helping flush and release resources. The `Tracer` is created once and injected into business classes; do not create a new SDK or tracer per request. `service.name` and `service.namespace` describe the service emitting telemetry, while the name/version passed to `getTracer` identify the instrumentation scope.

A service can use this tracer to create a test span:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class TelemetryProbeService {
    private final Tracer tracer;

    public TelemetryProbeService(Tracer tracer) {
        this.tracer = tracer;
    }

    public void runProbe() {
        Span span = tracer.spanBuilder("telemetry.probe")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();
        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("probe.kind", "startup-check");
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
```

Call `runProbe()` from an endpoint or an integration test to generate a span. In a real application, replace `telemetry.probe` with a meaningful operation name and record only attributes needed for diagnostics. The example above creates an internal span; it does not automatically instrument the HTTP server or HTTP client. To obtain those technical spans, add the corresponding instrumentation or use the Java agent.

When the application needs metrics and logs, additionally configure `SdkMeterProvider` with a metric exporter/reader and `SdkLoggerProvider` with a log exporter/processor according to the SDK version in use. All three providers should share the same Resource and have proper shutdown lifecycles. Do not enable pipelines on the Collector and assume the application is already producing those signals.

## Verifying That Data Has Reached the Collector

Once the Collector is running and the application has started, call the endpoint or run the test that invokes `runProbe()`:

```bash
curl http://localhost:8080/test/otel
```

This path is an example; use the actual endpoint wired to `TelemetryProbeService`. Watch the terminal running `docker compose logs -f otel-collector`. When configured properly, the debug exporter will display the received trace batch, in which you should verify:

- The Resource contains `service.name=order-service` and `service.namespace=commerce`.
- The span has name `telemetry.probe` and kind `Internal`.
- The span has a valid trace ID and span ID.
- The `probe.kind` attribute has the value `startup-check`.
- No connection errors or exporter errors appear on either the application or Collector side.

If using the Java agent, you may also observe server spans for HTTP requests and client/JDBC spans if the corresponding libraries are supported. If using the manual SDK in the example, only spans created through `Tracer` appear; that is expected behavior.

## Common Errors When Preparing the Environment

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| Application runs but Collector has no spans | No span created, agent not attached, SDK in no-op mode, or exporter not configured. | Verify how the SDK/agent is initialized and invoke an instrumented operation. |
| Connection error to `localhost:4317` | Collector not running, port not published, or application running in a different container. | Check Compose status and use the service hostname within the same network. |
| Collector receives requests but reports decode/protocol errors | Application uses OTLP/HTTP while endpoint/protocol is configured for gRPC or vice versa. | Match the protocol with port `4317` (gRPC) or `4318` (HTTP). |
| Collector fails to start | Incorrect config path, invalid YAML, or component missing in the distribution. | Inspect Collector logs, check mount paths, and use an image that includes the required components. |
| Spans appear only when the application shuts down | Batch processor is buffering data or flush conditions have not been met yet. | Close the SDK properly with lifecycle management; in tests, explicitly flush before test completion. |
| Two similar spans appear | Agent and SDK/starter are both instrumenting the same operation or exporting data. | Establish a single primary SDK mechanism and remove duplicate instrumentation. |

The batch processor intentionally buffers spans to reduce export overhead, so spans will not always appear immediately. In automated tests, close the SDK after assertions or invoke the appropriate flush mechanism before the test finishes. Avoid using `SimpleSpanProcessor` as the default production configuration just to see data faster.

## Preparing Before Expanding to Real Environments

A debug receiver is only suitable for local testing. Before moving configuration into a shared environment, replace the test endpoint with an appropriate Collector, enable TLS and authentication according to network policy, restrict telemetry ingestion ports, choose sampling, filter sensitive attributes, and monitor queues/retries. Do not record tokens, passwords, personal data, or sensitive request content in span attributes, logs, or baggage.

Standardize `service.name`, `service.namespace`, `service.version`, and `deployment.environment.name` across environments. Choose a single SDK owner per process, verify context propagation across inter-service calls, and verify traces, metrics, and logs per pipeline. Once you see a test span arrive at the Collector with the right Resource, the application and receiver are ready for deeper instrumentation steps.
