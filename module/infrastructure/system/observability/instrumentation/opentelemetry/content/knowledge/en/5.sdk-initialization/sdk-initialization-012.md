# Verifying the First Telemetry Data at the Receiver

After configuring OpenTelemetry (OTel) in a Java/Spring Boot application and starting the Collector, the next step is proving telemetry actually travels all the way from the application to the receiver. A JVM starting cleanly or the Collector opening an OTLP port does not prove the application has sent data. You must execute an instrumented operation, send a request, observe data at the receiver/exporter, and verify its identifying fields.

This lesson focuses on the first verification pass: using the OpenTelemetry Collector as an OTLP receiver and the debug exporter to print received telemetry to logs. This check isolates three commonly confused situations: the application has not produced telemetry, the application failed to deliver data, or the Collector received data but the pipeline did not export it to the inspection target.

## Prerequisites for a Meaningful Verification

Before sending a request, confirm four prerequisites:

| Prerequisite | Required Evidence |
| --- | --- |
| Application has instrumentation | Java agent is loaded or OTel SDK is initialized; the test action exercises an instrumented component. |
| Application knows the destination | OTLP endpoint, protocol, and port match the Collector receiver. |
| Collector has a receiving pipeline | Corresponding pipeline declares receiver, processor, and exporter. |
| Received data is observable | Debug exporter is configured and Collector logs are readable. |

An HTTP request produces a span only if the HTTP server/framework is instrumented. If the application manages its own SDK without creating manual spans and without server instrumentation, the request can succeed normally with no trace emitted. Therefore, before debugging the network, identify which exact operation is expected to emit telemetry.

## Configuring the Collector as a Test Receiver

Locally, the Collector can receive OTLP over gRPC on port `4317` or HTTP on port `4318`. The example configuration below opens both protocols, batches data, and prints details of received signals:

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

Each pipeline has three stages: receiver ingests data, processor transforms/batches it, and exporter forwards it. Declaring a `traces` pipeline does not create traces; it only enables the Collector to accept traces shipped by applications. Likewise, `metrics` and `logs` pipelines are ready to ingest those signals, yet the application still needs matching instrumentation and exporters.

With Docker Compose, bind the ports to the development host's loopback address:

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

Set `OTEL_COLLECTOR_VERSION` in an `.env` file to a selected and explicitly pinned Collector tag. The `contrib` image is used in this example because the configuration relies on components shipped in that distribution. When changing images or versions, verify that the receiver and exporter remain available.

Start the Collector and tail its logs:

```bash
docker compose up -d
docker compose logs -f otel-collector
```

At startup, Collector logs show the process starting and receivers being configured. That only proves the Collector is ready; proof that data arrived appears only after telemetry is sent and the debug exporter prints the received payload.

## Configuring the Application to Target the Right Endpoint

If the application runs directly on the host machine, you can use the Java agent with OTLP/gRPC:

```bash
export OTEL_SERVICE_NAME=order-service
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=development
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_TRACES_EXPORTER=otlp

java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -jar target/order-service.jar
```

The agent and JAR paths must match your environment. If the application and Collector run in the same Docker Compose network, use the service hostname, such as `http://otel-collector:4317`; `localhost` inside an application container points back to the application container itself.

If using OTLP/HTTP, configure the corresponding protocol and the Collector's HTTP endpoint, typically port `4318`. Never send gRPC to an HTTP receiver or vice versa. With a shared HTTP endpoint, exporters can append per-signal paths automatically; if configuring signal-specific endpoints, check the exact OTLP path expected by your exporter.

If the application manages its own SDK, set the endpoint on the exporter in SDK code or via autoconfiguration. Java SDK example:

```java
OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://localhost:4317")
        .build();
```

Do not set endpoints on both the agent and a separate SDK simultaneously without an intentional architectural reason. Pick a single SDK/exporter owner per process to avoid duplicate shipping or confusion over telemetry provenance.

## Generating an Observable Request

With the Java agent, a supported Spring MVC endpoint normally creates a server span when receiving an HTTP request. You can call an existing test endpoint or create a probe endpoint that does not alter business data:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class TelemetryProbeController {

    @GetMapping("/demo/otel")
    public String probe() {
        return "OpenTelemetry probe";
    }
}
```

Invoke the endpoint:

```bash
curl -i http://localhost:8080/demo/otel
```

If server instrumentation is active, the agent creates a span for the request to that endpoint. If using a manual SDK without Spring MVC/Servlet instrumentation, that controller will not create an OTel span on its own. In that case, wrap the operation in a manual span or add server instrumentation before testing.

A verification run should trigger an identifiable request while Collector logs are being watched. Then look for the new trace record in the debug exporter output instead of relying solely on an HTTP `200 OK` response: a successful response proves the application handled the request, not that telemetry was exported.

## Reading Data in the Debug Exporter

When receiving a trace, the debug exporter prints output structured similarly to the following (IDs and timestamps are illustrative):

```text
ResourceSpans
  Resource
    service.name: "order-service"
    service.namespace: "commerce"
  ScopeSpans
    Scope
      Name: "io.opentelemetry..."
    Span
      Name: "GET /demo/otel"
      SpanContext
        TraceID: 4bf92f3577b34da6a3ce929d0e0e4736
        SpanID: 00f067aa0ba902b7
      Kind: Server
      Status: Unset
```

Exact log formatting varies by Collector and exporter version, but verify these meaningful fields:

- **Resource:** `service.name` identifies the service; `service.namespace`, `service.version`, and `deployment.environment.name` add scope and environment if configured.
- **Instrumentation scope:** name of the library or component that created the telemetry.
- **Span name:** name of the observed operation, such as an HTTP request or business operation.
- **Trace ID and Span ID:** identifiers for the trace and span; the span ID should be a valid non-empty value.
- **Kind and Status:** span kind and outcome status matching the emitted data.
- **Attributes and Events:** attributes or events recorded by instrumentation.

If multiple spans belong to one trace, correlate the Trace ID and parent relationships to confirm they belong to the same execution flow. If only a single server span appears, that may be expected for a simple endpoint that calls no downstream dependencies. If the endpoint makes HTTP client or JDBC calls, inspect instrumentation for those libraries and context propagation settings.

## Verifying Each Signal

### Traces

This is the easiest signal to verify on the first request. Send an HTTP request, look for `ResourceSpans` in Collector logs, and verify the Resource, span name, trace ID, and span ID. If the application executes child operations, check parent-child relationships and context propagation.

### Metrics

Having a metrics pipeline on the Collector does not mean the application emits metrics. The application needs a metric reader/exporter in the SDK or metric instrumentation from a compatible agent/bridge. Trigger an operation that increments a metric, then look for `ResourceMetrics` and the metric name in debug output. Verify the instrument type, value, and attributes; specifically avoid labels with user IDs or order codes that drive unbounded cardinality.

### Logs

A logs pipeline likewise requires a configured log source. Java applications typically use SLF4J with Logback or Log4j; exporting logs via OTel depends on your chosen bridge, appender, agent, or Logs API. Once configured, look for `ResourceLogs`, body, severity, and trace context fields if present. Do not assume application logs export automatically just because the Collector defines a logs pipeline.

## End-to-End Verification Summary

A short checklist helps confirm data reached the receiver:

| Question | Expected Result |
| --- | --- |
| Did the Collector start and open the receiver with the expected protocol/port? | Startup logs succeed with no port-binding errors. |
| Did the request hit an instrumented component? | Application responded and expected operation ran. |
| Did the debug exporter print new telemetry after the request? | Corresponding `ResourceSpans`, `ResourceMetrics`, or `ResourceLogs` appeared. |
| Does the Resource identify the right service? | `service.name` and configured attributes hold expected values. |
| Is the span identifiable? | Operation name, Trace ID, Span ID, and span kind match. |
| Was data exported only once? | No unexpected duplicate records from overlapping pipelines. |

If only traces need checking initially, finish verifying the trace path first. Once you confirm a span at the receiver, expand step by step to metrics and logs so each signal can be diagnosed independently if errors arise.

## Troubleshooting When the Collector Shows No Telemetry

| Symptom | Possibilities to Check | Resolution |
| --- | --- | --- |
| Collector runs but prints no new output | No span created, agent not attached, or SDK lacks active providers. | Verify `-javaagent` is actually on the JVM command; inspect SDK/providers and invoke an instrumented operation. |
| Application reports connection refused | Collector not running, wrong hostname/port, or port not published. | Check Collector logs, port mappings, and address reachable from the application's network. |
| Protocol error or unexpected HTTP status | OTLP/gRPC and OTLP/HTTP mismatched. | Match protocol to the corresponding receiver and endpoint. |
| Collector receives traces but no metrics/logs | Missing metric reader/exporter or log bridge in the application. | Verify each SDK pipeline and signal source individually. |
| Output appears delayed | Batch processor or batch span processor is buffering data. | Wait for batch flush; in tests, close SDK or flush before ending. |
| Span shows a default service name | Resource misconfigured or configuration not applied. | Check `OTEL_SERVICE_NAME`, resource attributes, and SDK initialization order. |
| Duplicate spans appear | Agent and SDK/starter both instrument an operation or multiple export paths exist. | Establish one SDK owner and remove overlapping instrumentation/exporters. |

When isolating problems, check in order from application to receiver: did the operation create a span; does the exporter point to the right endpoint/protocol; did the Collector receive the request; does the pipeline include the debug exporter. Working step by step avoids changing multiple layers at once and obscuring the root cause.

## Distinguishing Receiver, Exporter, and Backend

During the first verification check, the Collector acts as an OTLP receiver and the debug exporter acts as the inspection output. A receiver only ingests telemetry; processors transform or filter data; exporters send data outward. Backends store and query data at operational scale.

Seeing spans in the debug exporter proves the application shipped data to the Collector and the pipeline processed it up to the debug exporter. It does not prove the production backend received, persisted, or indexed the data. When switching to a real backend, additionally verify the backend exporter endpoint, authentication, TLS, retries, queues, retention limits, and query visibility.

Enable the debug exporter only in test environments. Detailed output can contain URLs, business attributes, or sensitive details. Do not leave verbose telemetry logging enabled in production; swap in the production exporter and apply data-filtering policies before exporting.

## Completion Criteria for the First Verification

You can consider the initial trace path working once a known request runs through the application, the Collector receives a new trace batch, and the debug exporter prints the expected Resource and a span with a valid name and identifiers. When extending verification to metrics or logs, each signal should have corresponding proof in Collector output.

After verifying, document the endpoint, protocol, Resource, and test procedure in the team's deployment workflow. Before moving to shared environments, replace the debug exporter with an appropriate backend exporter and configure TLS/authentication, sampling, and data filtering. With verified evidence that data reaches the receiver, the team can move on to instrumenting business operations, testing cross-service propagation, and building dashboards and alerts on the collected telemetry.
