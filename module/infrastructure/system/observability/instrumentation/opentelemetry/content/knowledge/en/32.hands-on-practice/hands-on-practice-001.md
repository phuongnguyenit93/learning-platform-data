# Attaching the Java Agent and Verifying Data through the Collector

This hands-on lab adds OpenTelemetry to a Java/Spring Boot application using the Java Agent, sends telemetry over OTLP to the OpenTelemetry Collector, and inspects the data directly at the Collector. The lab creates an automatic HTTP server span, a custom business span, a counter metric, and a log record through the OpenTelemetry Logs API. As a result, all three signals—traces, metrics, and logs—can be verified within a single request.

The goal is to complete an observable pipeline:

~~~mermaid
flowchart LR
    U["curl / client"] --> A["Spring Boot"]
    A --> J["Java Agent + OTel API"]
    J -->|"OTLP gRPC :4317"| C["OpenTelemetry Collector"]
    C --> D["debug exporter"]
    D --> O["Collector container logs"]
~~~

In the lab environment, the debug exporter prints received data to the Collector logs. This approach enables quick inspection of the structure and Resource without installing a separate traces, metrics, or logs backend. The debug exporter is only suitable for testing and troubleshooting; production should export to appropriate backends and protect log output.

## 1. Expected Outcomes

After completing this lab, you can:

- Load the OpenTelemetry Java Agent into the JVM of a Spring Boot application.
- Set service identity and the OTLP endpoint using environment variables.
- Start the Collector with the OTLP receiver for gRPC and HTTP.
- Confirm that an HTTP request automatically creates a SERVER span.
- Create an INTERNAL span for business logic and verify the parent-child relationship.
- Export a counter metric and locate the metric point at the Collector.
- Emit a log record via the OpenTelemetry Logs API and check its trace context.
- Distinguish between application console logs, Java Agent internal logs, and the OpenTelemetry logs signal.
- Isolate faults in the application, exporter, network, or Collector.

## 2. Environment Setup

Requirements:

- A JDK compatible with the chosen Spring Boot and OpenTelemetry Java Agent versions.
- A Spring Boot application with the web starter.
- Docker Engine and the Docker Compose plugin.
- The OpenTelemetry Java Agent JAR.
- The OpenTelemetry Collector Contrib image.
- `curl` or an equivalent HTTP client.

Select and pin the versions of the Java Agent, OpenTelemetry API, and Collector before running the lab. Do not use the `latest` tag for reproducible tests. The API dependency in the application should be managed by the OpenTelemetry BOM or a unified version compatible with the agent.

Example version variables in the `.env` file:

~~~dotenv
OTEL_JAVA_AGENT_VERSION=<pinned-agent-version>
OTEL_COLLECTOR_VERSION=<pinned-collector-version>
~~~

Download the exact version of the Java Agent JAR from the official OpenTelemetry Java Instrumentation release page. Place the file at the path that Docker Compose will mount, for example:

~~~bash
curl -fL "https://github.com/open-telemetry/opentelemetry-java-instrumentation/releases/download/v${OTEL_JAVA_AGENT_VERSION}/opentelemetry-javaagent.jar" -o opentelemetry-javaagent.jar
~~~

Run the command inside the lab directory after declaring `OTEL_JAVA_AGENT_VERSION` in the `.env` file. Verify that the downloaded file has a reasonable size and is the correct artifact before mounting it into the container.

~~~text
lab/
  .env
  docker-compose.yml
  otel-collector.yaml
  opentelemetry-javaagent.jar
  app/
    Dockerfile
    pom.xml
    src/
~~~

Do not commit the JAR file if the repository has a separate artifact storage policy; it can be downloaded during the build step or mounted from the lab directory.

## 3. Creating the OpenTelemetry Collector Configuration

Create the `otel-collector.yaml` file:

~~~yaml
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
    send_batch_size: 512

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
~~~

Explanation:

- The OTLP receiver opens gRPC on port 4317 and HTTP on port 4318.
- The batch processor groups telemetry before exporting.
- The debug exporter prints the Resource and signal contents for inspection.
- Each signal has its own pipeline; the receiver, processor, and exporter must be declared in their respective pipelines.

This configuration intentionally omits authentication or TLS because the containers communicate within a local lab network. Do not expose an unauthenticated receiver to a production network. In real deployments, configure TLS/mTLS, authentication, network policies, and backend exporters according to trust boundaries.

## 4. Creating Docker Compose for the Application and Collector

Create `docker-compose.yml` in the lab directory:

~~~yaml
services:
  otel-collector:
    image: otel/opentelemetry-collector-contrib:${OTEL_COLLECTOR_VERSION}
    command: ["--config=/etc/otelcol-contrib/config.yaml"]
    volumes:
      - ./otel-collector.yaml:/etc/otelcol-contrib/config.yaml:ro
    ports:
      - "4317:4317"
      - "4318:4318"

  orders-api:
    build:
      context: ./app
    depends_on:
      - otel-collector
    environment:
      JAVA_TOOL_OPTIONS: "-javaagent:/otel/opentelemetry-javaagent.jar"
      OTEL_SERVICE_NAME: "orders-api"
      OTEL_RESOURCE_ATTRIBUTES: "service.version=1.0.0,deployment.environment.name=local"
      OTEL_EXPORTER_OTLP_ENDPOINT: "http://otel-collector:4317"
      OTEL_EXPORTER_OTLP_PROTOCOL: "grpc"
      OTEL_TRACES_EXPORTER: "otlp"
      OTEL_METRICS_EXPORTER: "otlp"
      OTEL_LOGS_EXPORTER: "otlp"
      OTEL_METRIC_EXPORT_INTERVAL: "10000"
    volumes:
      - ./opentelemetry-javaagent.jar:/otel/opentelemetry-javaagent.jar:ro
    ports:
      - "8080:8080"
~~~

Compose substitutes the version variable in the image tag from the `.env` file. Ensure the `OTEL_COLLECTOR_VERSION` value exists and matches the selected image.

The application connects to the `otel-collector` hostname within the Docker network; do not use `localhost:4317` inside the application container because `localhost` points to the application container itself.

`OTEL_EXPORTER_OTLP_ENDPOINT` uses the HTTP scheme to indicate a non-TLS gRPC connection in the lab. For production, use an appropriate TLS endpoint and verify the certificate. `OTEL_METRIC_EXPORT_INTERVAL` sets the metrics export interval to 10 seconds to make the lab easier to observe; this value is not a general recommendation for production.

## 5. Configuring the Spring Boot Application

The application requires Spring Web and the OpenTelemetry API. Example Maven dependency for the API:

~~~xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
</dependency>
~~~

Manage versions with the OpenTelemetry BOM or existing dependency management. Do not add an API version that diverges from the other OpenTelemetry components in the application.

The Java Agent automatically instruments the Spring Boot HTTP server when the framework/library version is supported. The agent also configures the OpenTelemetry SDK and exporters according to the environment variables in Compose.

Create a REST controller to test spans, metrics, and log records:

~~~java
package com.example.orders;

import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.logs.Severity;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.Context;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.trace.Tracer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

@RestController
@RequestMapping("/orders")
public class OrderController {
    private static final Logger APP_LOG =
        LoggerFactory.getLogger(OrderController.class);

    private static final Tracer TRACER =
        GlobalOpenTelemetry.getTracer("orders-api");

    private static final LongCounter LOOKUPS =
        GlobalOpenTelemetry.getMeter("orders-api")
            .counterBuilder("orders.lookup")
            .setDescription("Number of order lookup operations")
            .setUnit("{operation}")
            .build();

    private static final io.opentelemetry.api.logs.Logger OTEL_LOG =
        GlobalOpenTelemetry.get().getLogsBridge().get("orders-api");

    private static final AttributeKey<String> RESULT =
        AttributeKey.stringKey("result");

    @GetMapping("/{id}")
    public Map<String, String> getOrder(@PathVariable String id) {
        Span span = TRACER.spanBuilder("order.lookup")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.id", id);

            LOOKUPS.add(1, Attributes.of(RESULT, "success"));

            APP_LOG.info("Order lookup completed");

            OTEL_LOG.logRecordBuilder()
                .setSeverity(Severity.INFO)
                .setSeverityText("INFO")
                .setBody("order lookup completed")
                .setAttribute("order.id", id)
                .setContext(Context.current())
                .emit();

            return Map.of("id", id, "status", "found");
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            LOOKUPS.add(1, Attributes.of(RESULT, "error"));
            throw exception;
        } finally {
            span.end();
        }
    }

    @GetMapping("/{id}/fail")
    public Map<String, String> fail(@PathVariable String id) {
        throw new IllegalStateException("Simulated order failure: " + id);
    }
}
~~~

This code snippet illustrates the API. Ensure the OpenTelemetry API version in your dependencies includes the Logs API (`getLogsBridge`, `Severity`, and `LogRecordBuilder`) and is compatible with the selected Java Agent. If the agent or API version does not yet support the logs bridge, omit the `OTEL_LOG` section on the first pass, verify traces and metrics first, and then upgrade versions in sync or use a supported logging bridge.

The HTTP SERVER span is automatically created by the Java Agent. The `order.lookup` span is a child INTERNAL span because it is created while the server span is active. Both spans share the same Trace ID; the Parent Span ID of `order.lookup` points to the HTTP server span.

The `orders.lookup` metric uses the `result` attribute with only two values: `success` and `error`. Do not put order IDs or trace IDs into metric labels because they have high cardinality.

`APP_LOG` writes an application log via SLF4J. `OTEL_LOG` emits a LogRecord via the OpenTelemetry Logs API. These two logs may follow different collection paths; `APP_LOG` does not automatically become an OTLP logs signal unless an appropriate logging bridge or appender is configured.

## 6. Creating a Dockerfile for Spring Boot

Example simple Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/orders-api.jar /app/orders-api.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/orders-api.jar"]
~~~

The JVM picks up `JAVA_TOOL_OPTIONS` from Compose and automatically appends the `-javaagent` argument before running the application. If the image or entrypoint already has its own `JAVA_TOOL_OPTIONS`, merge the settings so you do not accidentally overwrite existing arguments.

Build the JAR file using the project's build process before running Compose, such as `./mvnw -DskipTests package` if the project has a Maven Wrapper. Ensure the artifact is located at `app/target/orders-api.jar` as referenced by the Dockerfile. This lab does not require committing build artifacts.

## 7. Verifying the Configuration Before Starting

From the lab directory, verify that the files exist:

- `.env` has the pinned Collector version.
- `opentelemetry-javaagent.jar` exists.
- `otel-collector.yaml` includes all three pipelines.
- `Dockerfile` points to the correct JAR filename.
- `docker-compose.yml` mounts the config and agent JAR properly.

Validate the Compose configuration:

~~~bash
docker compose config
~~~

This command displays the configuration after variable interpolation. Do not store the output in a public location if the configuration contains credentials. This lab does not currently use tokens, but when adding authentication, mask sensitive values.

## 8. Starting the Collector and Spring Boot

Start the Collector first to confirm the receiver is ready:

~~~bash
docker compose up -d otel-collector
~~~

Check the Collector status and logs:

~~~bash
docker compose ps
docker compose logs --tail=100 otel-collector
~~~

Once the Collector has started with a valid configuration, build and start the application:

~~~bash
docker compose up --build -d orders-api
~~~

Inspect the application's startup logs:

~~~bash
docker compose logs --tail=100 orders-api
~~~

Look for messages indicating that the Java Agent has been loaded and the Spring Boot application is ready. If the JVM exits before Spring Boot starts, check the agent JAR path, file read permissions, `JAVA_TOOL_OPTIONS` arguments, and JDK compatibility.

Inspect the Collector logs:

~~~bash
docker compose logs --tail=100 otel-collector
~~~

The Collector must start successfully with the receiver and pipeline configuration. `depends_on` in Compose only coordinates default startup order and does not guarantee that the receiver is ready to accept OTLP; therefore, the lab starts and checks the Collector before running the application. If the config is invalid, fix the configuration before sending test requests.

## 9. Sending Requests to Generate Traces

Send a successful request:

~~~bash
curl -i http://localhost:8080/orders/42
~~~

The expected HTTP result is 200, and the response contains the order id and the `found` status.

View the Collector logs:

~~~bash
docker compose logs --since=2m otel-collector
~~~

In the debug exporter output, look for the resource with `service.name` set to `orders-api` and the spans:

- The SERVER span created by HTTP instrumentation.
- The INTERNAL span named `order.lookup` created by the controller.
- The same Trace ID.
- `order.lookup` having a Parent Span ID equal to the Span ID of the SERVER span.
- The `order.id` attribute carrying the value from the test request.

HTTP span names and automatic attributes may vary depending on the instrumentation and framework versions. Verify semantics and span relationships rather than relying on an exact auto-generated name.

## 10. Verifying Metrics

Wait at least one metrics export cycle—around 10 seconds in this lab—and then read the Collector logs.

Find the metric:

~~~text
orders.lookup
~~~

Verify:

- The Resource has `service.name=orders-api`.
- The metric is a Sum/monotonic counter according to SDK aggregation.
- The `result` attribute has the value `success` for successful requests.
- The value increases when additional requests are sent.
- The metric is exported via the metrics pipeline, not merely appearing in application logs.

If you do not see the metric immediately, check the export interval, `OTEL_METRICS_EXPORTER`, the OTLP endpoint, and the Collector's metrics pipeline. Do not confuse a counter metric with a span attribute; they are two different telemetry data types.

## 11. Verifying the OpenTelemetry Logs Signal

The controller emits a LogRecord via the OpenTelemetry Logs API while the `order.lookup` span is active. In the debug exporter output, find the logs pipeline and the body:

~~~text
order lookup completed
~~~

Verify that the log record has Resource `service.name=orders-api`, the `order.id` attribute, and the trace context matching the trace being processed if the SDK/agent version supports correlation.

Distinguish the three outputs:

| Output | Where to inspect | Is it an OTLP logs signal? |
|---|---|---|
| APP_LOG via SLF4J | docker compose logs orders-api | Not automatically |
| Java Agent internal logs | stderr or application logging depending on agent mode | No |
| OTEL_LOG via Logs API | Collector debug exporter, logs pipeline | Yes |

If `APP_LOG` needs to be exported via OTLP, configure an OpenTelemetry logging appender/bridge compatible with the logging framework and version in use, or collect stdout/file logs with a log collector. Check the bridge configuration to avoid sending duplicate copies of the same log record across multiple pipelines.

## 12. Checking Trace Context and Span Relationships

Send multiple distinct requests:

~~~bash
curl http://localhost:8080/orders/42
curl http://localhost:8080/orders/43
~~~

Each normal request creates a separate trace. For each trace:

- The SERVER span is the HTTP entry point.
- `order.lookup` is a child span.
- The Trace ID remains unchanged across both spans in the same request.
- The Trace ID differs between two independent requests.
- `order.id` differs per request.

If two spans have different Trace IDs, check whether the span was created before the server Scope was activated or whether code created a root span outside the request context.

## 13. Testing the Error Path

Send a request that triggers an error:

~~~bash
curl -i http://localhost:8080/orders/42/fail
~~~

Spring Boot returns HTTP 500 by default if no custom exception handler is defined. The Java Agent instruments the HTTP server request; the server span should reflect the error outcome according to instrumentation and framework semantics.

In the example, the `fail` endpoint throws an exception before running custom span logic. If you want to test the business span recording an exception, add an error branch inside the `try` block of `order.lookup`, call `recordException` and `setStatus(ERROR)`, and confirm that the span ends in `finally`.

Do not record full request payloads or sensitive data in span events just to make tests easier to read.

## 14. Testing OTLP/HTTP Instead of gRPC

The Collector already exposes both gRPC 4317 and HTTP 4318. You can switch the application to OTLP/HTTP using this configuration:

~~~yaml
OTEL_EXPORTER_OTLP_ENDPOINT: "http://otel-collector:4318"
OTEL_EXPORTER_OTLP_PROTOCOL: "http/protobuf"
~~~

Use the exact protocol string supported by the exporter version. With OTLP/HTTP, the exporter constructs requests using the standard signal endpoints/paths. Do not point an HTTP endpoint to the gRPC port or vice versa.

Change only the protocol in a single test pass to make troubleshooting easier. After making the change, verify that the corresponding receiver is active and check the Collector logs to confirm whether requests arrive.

## 15. Checking Collector Endpoints with curl

Check whether the ports are published:

~~~bash
docker compose port otel-collector 4317
docker compose port otel-collector 4318
~~~

Published ports only confirm Docker port mapping; they do not prove that OTLP requests are valid or that pipelines are exporting.

Do not use a plain `curl` GET request to the gRPC port to conclude that the receiver is broken. gRPC requires an appropriate client and protocol. For OTLP/HTTP, requests must have a valid protobuf payload and content type; use the SDK exporter or an appropriate OTLP tool for testing.

## 16. Checking Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| JVM fails to start | Wrong agent JAR path or JDK incompatibility | Check mount, read permissions, and versions |
| Spring Boot runs but no spans appear | Agent not loaded or instrumentation disabled | Check JAVA_TOOL_OPTIONS and agent startup logs |
| Exporter connection refused | Endpoint uses localhost or Collector not listening | Use otel-collector hostname in Compose network |
| Collector reports unsupported protocol | Client and receiver use different protocols | Align grpc/4317 or http/protobuf/4318 |
| Traces present but no metrics | Metrics exporter disabled or export interval not reached | Check OTEL_METRICS_EXPORTER and interval |
| Application logs present but no logs signal | SLF4J not bridged to OTel Logs API | Use Logs API or an appropriate logging bridge |
| No log records from Logs API | Logs exporter unsupported or disabled | Check OTEL_LOGS_EXPORTER and API/agent compatibility |
| Child span becomes root span | Context not active when creating span | Create child inside the parent's Scope |
| No data seen in Collector | Sampling, exporter queue, or network error | Check agent diagnostics and Collector logs |
| Collector receives but does not export | Pipeline missing signal or exporter error | Check service.pipelines and exporter diagnostics |

## 17. Enabling Java Agent Debug Mode When Needed

When it is unclear whether the agent is loaded, temporarily enable debug mode:

~~~yaml
OTEL_JAVAAGENT_DEBUG: "true"
OTEL_JAVAAGENT_LOGGING: "simple"
~~~

Inspect the application container logs:

~~~bash
docker compose logs --since=5m orders-api
~~~

Debug mode helps diagnose agent loading, configuration, and instrumentation discovery. It is not the logs signal. Disable debug mode after troubleshooting because log volume can grow large and may contain sensitive configuration details that must be protected.

## 18. Replacing the Debug Exporter with a Backend in Production

The debug exporter prints all telemetry to the Collector logs. As data volume grows, this produces excessive log volume and is unsuitable for production.

In real deployments:

- Use OTLP exporters targeting trace, metrics, and log backends.
- Configure TLS or mTLS and authentication on every hop.
- Use appropriate batch, memory limiter, and sending queue processors/settings.
- Set retry budgets and timeouts.
- Monitor queues, exporter failures, and dropped telemetry.
- Apply sampling and cardinality controls.
- Restrict access permissions and set retention policies for observability data.

Do not run both the debug exporter and production exporters concurrently indefinitely without a clear reason; doing so can double network and storage costs.

## 19. Cleaning Up the Lab

Stop and remove the containers:

~~~bash
docker compose down
~~~

This command removes the containers and network created by Compose, but does not delete source files, configuration files, or the agent JAR in the lab directory. If you added named volumes, verify before using the volume-removal option because volumes may hold data you want to keep.

## 20. Lab Completion Checklist

- [ ] Java Agent JAR is mounted properly and loaded by the JVM.
- [ ] `service.name` and Resource attributes appear accurately.
- [ ] Collector starts with OTLP gRPC/HTTP receivers.
- [ ] Traces pipeline has receiver, processor, and exporter.
- [ ] Metrics pipeline has receiver, processor, and exporter.
- [ ] Logs pipeline has receiver, processor, and exporter.
- [ ] HTTP request automatically creates a SERVER span.
- [ ] `order.lookup` creates an INTERNAL child span.
- [ ] Trace ID and Parent Span ID are accurate.
- [ ] `orders.lookup` metric increments after requests.
- [ ] LogRecord from the OpenTelemetry Logs API reaches the Collector.
- [ ] Application logs, agent internal logs, and OTel logs signal are clearly distinguished.
- [ ] Error requests and exporter troubleshooting have been tested.
- [ ] Debug logging is disabled after investigation.
- [ ] Understood that plaintext/debug lab configs are for local testing only.

## 21. Conclusion

This lab connected Spring Boot, the OpenTelemetry Java Agent, and the Collector over OTLP. The Java Agent automatically creates spans for the HTTP server; the OpenTelemetry API adds a business span, a counter metric, and a log record. The Collector receives all three signals through separate pipelines, and the debug exporter makes it possible to inspect the Resource, span relationships, metric points, and log context.

When moving to production, replace the debug exporter with backends, enable TLS/authentication, and manage retries/queues, sampling, and cardinality. Test each signal and each hop of the export path individually. A successful HTTP request only proves that the application returned a response; the lab is complete only when the trace, metric, and log record arrive at the right pipelines with accurate context.
