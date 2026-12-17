# Logging Trace ID and Span ID and Looking Them Up in Jaeger

When a Java request errors or exhibits unusual latency, application logs typically show messages and stack traces, whereas Jaeger reveals the request's path across services. When logs include `trace_id` and `span_id`, operators can jump from a log line directly to the corresponding trace, inspect related spans, and pinpoint the service or operation requiring investigation.

With Jaeger v2, Java applications usually use the OpenTelemetry SDK or OpenTelemetry Java agent to create spans and export via OTLP. Jaeger ingests, processes, and stores traces; the Query Service supplies data to the UI and API. Writing trace IDs into logs happens inside the application and logging framework. Jaeger does not alter application logs to inject these fields on its own.

## 1. What Do Trace ID and Span ID Mean in Logs?

The Trace ID identifies an entire trace. All spans belonging to the same trace share one trace ID. The Span ID identifies a specific operation within the trace; every span has its own span ID. When one service calls another, the child span keeps the same trace ID but gets a new span ID and a parent span ID pointing to its parent span.

| Field | Meaning | Typical Displayed Length |
|---|---|---|
| `trace_id` | Identifies the entire trace | 32 hexadecimal characters (16 bytes) |
| `span_id` | Identifies a specific span | 16 hexadecimal characters (8 bytes) |
| `trace_flags` | Status flags in trace context, including sampled flag | 2 hexadecimal characters in W3C representation |

Example log line with correlation fields:

```text
2026-12-08 10:15:20.450 INFO  trace_id=4bf92f3577b34da6a3ce929d0e0e4736 span_id=00f067aa0ba902b7 trace_flags=01 OrderController - Received request to fetch order
```

From this log line, `trace_id` helps find the entire trace. `span_id` pinpoints the span associated with the log inside the trace, such as the HTTP handling span in `OrderController`. If logs contain only span ID without trace ID, finding the trace is harder because trace ID is the primary key identifying the full trace.

Trace ID and span ID are not authentication secrets or confidential data. However, logs may contain sensitive business details in messages and other fields; apply corresponding log protection policies.

## 2. Correlation Flow Between Java, Logs, and Jaeger

```text
HTTP request / message
        |
        v
Java application
  OpenTelemetry Java agent or SDK
        |
        +--> Create span and trace context
        |        |
        |        +--> Logback / Log4j2 MDC
        |                 |
        |                 +--> Logs with trace_id, span_id
        |                          |
        |                          v
        |                    Log backend / search
        |
        +--> OTLP exporter
                  |
                  v
             Jaeger v2
       receiver -> pipeline -> storage
                  |
                  v
            Query Service / UI
                  ^
                  |
         Look up by trace_id
```

Both log and trace streams originate from the same context inside the application but typically flow to two different backends. The log backend stores log lines; Jaeger stores spans. Having the exact same `trace_id` in both systems establishes the link allowing operators to pivot seamlessly between them.

## 3. Configuring the OpenTelemetry Java Agent

The OpenTelemetry Java agent automatically instruments many popular Java frameworks, creates spans, and propagates context across supported libraries. For supported logging frameworks, the agent can populate trace context fields into MDC so Logback or Log4j2 patterns can read them.

Example launching the application with the Java agent:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.exporter.otlp.endpoint=http://jaeger-collector:4317 \
  -jar order-service.jar
```

Corresponding values can be passed via environment variables:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector:4317
```

The hostname and port in the example must match the Jaeger v2 OTLP receiver reachable from the application container. In Kubernetes, substitute actual Service DNS and namespace. `4317` normally uses OTLP/gRPC; if using OTLP/HTTP, configure the exporter and receiver for the matching HTTP endpoint.

### How Is MDC Populated?

With a supported Java agent version and logging instrumentation, the active span's trace context is placed into MDC while logs are emitted. Common keys are:

- `trace_id`
- `span_id`
- `trace_flags`

MDC (Mapped Diagnostic Context) is a contextual storage area used by logging frameworks to attach extra fields to log events. Logger patterns can read these keys without passing the trace ID into every logger call.

Exact behavior depends on the agent version, logging framework, and enabled instrumentation. If keys are empty, check agent startup logs, Logback/Log4j2 versions, and the corresponding MDC instrumentation. Do not assume every logger or every logging setup receives these fields automatically.

## 4. Displaying Trace Context in Logback

For applications using Logback, add MDC keys to the pattern. Example in `logback-spring.xml`:

```xml
<configuration>
  <appender name="CONSOLE" class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>%d{ISO8601} %-5level trace_id=%X{trace_id} span_id=%X{span_id} trace_flags=%X{trace_flags} [%thread] %logger{36} - %msg%n</pattern>
    </encoder>
  </appender>

  <root level="INFO">
    <appender-ref ref="CONSOLE" />
  </root>
</configuration>
```

`%X{trace_id}` reads the `trace_id` value from MDC; `%X{span_id}` and `%X{trace_flags}` read the other two fields. When no span is active, these fields may be empty. That is normal for logs emitted outside a request or outside a traced context.

If the application outputs JSON logs, configure the encoder to emit MDC entries as separate JSON fields rather than only concatenating strings into the message. Example structured log event:

```json
{
  "timestamp": "2026-12-08T10:15:20.450Z",
  "level": "INFO",
  "service": "order-service",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "trace_flags": "01",
  "message": "Received request to fetch order"
}
```

The JSON format above merely illustrates the desired structure. The concrete encoder must be configured to serialize MDC keys as top-level fields matching your log backend schema. Avoid embedding the entire MDC as a single string if the search system needs to filter directly by `trace_id`.

## 5. Displaying Trace Context in Log4j2

With Log4j2, MDC/Thread Context can be read using the `%X{key}` pattern. Example in `log4j2.xml`:

```xml
<Configuration status="WARN">
  <Appenders>
    <Console name="Console" target="SYSTEM_OUT">
      <PatternLayout
        pattern="%d{ISO8601} %-5p trace_id=%X{trace_id} span_id=%X{span_id} trace_flags=%X{trace_flags} [%t] %c - %m%n" />
    </Console>
  </Appenders>
  <Loggers>
    <Root level="info">
      <AppenderRef ref="Console" />
    </Root>
  </Loggers>
</Configuration>
```

Key names must match the instrumentation populating Thread Context. Some agent versions use separate instrumentation for Log4j2 or context data; check documentation for your exact agent and framework versions. If the application uses multiple logging frameworks or bridges, avoid overlapping configurations that cause duplicate logs or lost MDC.

## 6. When Using Only the OpenTelemetry SDK Without the Java Agent

If the application initializes the OpenTelemetry SDK manually, creating spans and exporting OTLP does not automatically guarantee logging frameworks have MDC keys populated. Choose one of two approaches:

- Use a compatible logging instrumentation or bridge to inject trace context into MDC.
- Log the trace ID and span ID directly from `Span.current()` at locations needing correlation.

Example logging directly with SLF4J and the OpenTelemetry API:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class OrderService {
    private static final Logger log = LoggerFactory.getLogger(OrderService.class);

    public void loadOrder(String orderId) {
        SpanContext context = Span.current().getSpanContext();
        if (context.isValid()) {
            log.info("Loading order orderId={} trace_id={} span_id={}",
                orderId, context.getTraceId(), context.getSpanId());
        } else {
            log.info("Loading order orderId={}", orderId);
        }
    }
}
```

This snippet reads the active context at log emission time. If code runs outside a span, `Span.current()` may return an invalid span with no IDs to log. Do not fabricate fake trace IDs to fill empty fields; preserve the true semantics of the data.

### Placing a Span in the Current Context

With manual instrumentation, place the span into context during execution so `Span.current()` and logging bridges can read it:

```java
Span span = tracer.spanBuilder("load-order").startSpan();
try (Scope scope = span.makeCurrent()) {
    log.info("Starting order load");
    // Perform business operation within the span.
} catch (RuntimeException e) {
    span.recordException(e);
    span.setStatus(StatusCode.ERROR);
    throw e;
} finally {
    span.end();
}
```

The example requires importing `Scope` and `StatusCode` from the OpenTelemetry API. `makeCurrent()` binds the span to the current context for the `try` scope; when exiting the scope, the previous context is restored. `span.end()` closes the span after the operation finishes. If you create a span without making it current, logs inside the block will not see that span via `Span.current()`.

## 7. MDC, Thread Pools, and Asynchronous Processing

MDC is typically bound to the executing thread. In Java applications, requests may cross executors, `CompletableFuture`, schedulers, or reactive pipelines. If trace context is not propagated across asynchronous boundaries, logs on other threads may miss trace IDs or carry stale context.

The OpenTelemetry Java agent instruments several common concurrency libraries and frameworks to propagate context automatically. Coverage depends on version and library. For custom executors or callbacks, you may need to wrap tasks with the current context:

```java
Context context = Context.current();
executor.execute(context.wrap(() -> {
    log.info("Processing background task");
    processMessage();
}));
```

This example uses `io.opentelemetry.context.Context`. Context is captured where the task is created and activated while the task runs. If a task is scheduled from a place with no active span, the captured context will likewise lack the needed span.

Do not leave MDC populated on thread pool threads after a request finishes. If managing MDC manually, always restore or clear values in `finally` so reused threads do not leak a prior request's trace ID onto subsequent requests. With the agent and automatic bridges, avoid adding manual MDC manipulation unless clearly justified and verified not to overwrite values.

### Example of Lost Context Bug

```java
executor.execute(() -> {
    log.info("Background processing"); // May lose trace context from the calling request.
});
```

If the task runs on another thread without context propagation, MDC fields may be empty. In that case, the original trace may still be stored in Jaeger, but the background log line cannot be correlated to it. Fix context propagation rather than assigning a new trace ID to the log.

## 8. Finding a Trace in Jaeger from a Log Line

When the log backend returns a line with `trace_id`, copy the full 32-character hexadecimal value. Then:

1. Open the Jaeger UI for the corresponding environment, cluster, and storage backend.
2. Use the search-by-Trace-ID field if supported by your deployed UI version; otherwise, use the Query API or service/time-range filters to find the trace.
3. Open the trace and verify the trace ID matches the value in the log.
4. Locate the span with the matching `span_id` to identify which operation emitted the log.
5. Review parent/child spans, service, operation, timestamps, status, and attributes to understand request context.

The Jaeger Query API typically provides an endpoint to fetch a trace by ID:

```bash
curl -sS \
  http://localhost:16686/api/traces/4bf92f3577b34da6a3ce929d0e0e4736
```

Paths, base paths, and authentication requirements depend on your Jaeger v2 deployment. If the query service sits behind a gateway or uses TLS, adjust the URL and supply appropriate authentication. Never send real tokens in examples or save tokens into shell history.

Trace ID is the key to retrieve the full trace; span ID correlates the log to a specific span in the response. If the API returns the trace but lacks the span ID from the log, the log may have been emitted outside the span or after the span already ended. Review logging timing and context propagation.

## 9. Finding Log Lines by Trace ID in Logging Systems

When logs are shipped to Elasticsearch, Loki, OpenSearch, or other log platforms, parse `trace_id` into a dedicated field for exact matching. Avoid leaving the ID solely inside an unstructured message if the system needs field-level filtering.

Conceptual query example:

```text
trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
```

In Elasticsearch/OpenSearch, a keyword field fits exact matching. In Loki, JSON or logfmt can be parsed into fields/labels depending on design; avoid turning every trace ID into a high-cardinality label if doing so inflates index costs. Keeping trace IDs in structured content/fields for query-time filtering is usually preferable depending on log architecture.

A typical troubleshooting workflow:

- Search error logs by service, time range, and log level.
- Extract `trace_id` from the critical log line.
- Query all logs sharing that `trace_id` to reconstruct the event sequence.
- Open that trace in Jaeger to inspect span timelines and service relationships.
- Match `span_id` to see which span owns each log.
- Return to the log backend to inspect stack traces and details unsuitable for span attributes.

## 10. How Sampling Affects Log and Trace Correlation

Logs and traces have different storage lifecycles. An application may emit logs even when a trace is not sampled. In that case, logs still contain a valid trace ID, yet Jaeger has no matching trace to open.

Example:

- The SDK creates a trace context and decides not to sample the trace via the head sampler.
- The logging framework still writes logs with `trace_id` and `span_id` while context is active.
- The OTLP exporter does not send dropped spans.
- Jaeger has no trace data for the Query Service to return.

Conversely, a trace may be stored while the log backend has expired its retention or the log pipeline failed. Therefore, you cannot conclude trace data was lost just because logs are missing, nor can you conclude a trace was saved simply because logs contain a trace ID.

The `trace_flags` field in logs helps reveal the sampled flag at log emission time. It is a supporting signal, not proof that the full trace was successfully persisted. Tail sampling at a collector can make decisions after receiving spans; the flag inside context at log time does not necessarily reflect the tail sampler's final outcome.

## 11. Causes of Empty or Mismatched Trace IDs / Span IDs

| Symptom | Causes to Check |
|---|---|
| Both `trace_id` and `span_id` are empty | Log emitted outside a span, MDC instrumentation disabled/unsupported, or SDK uninitialized |
| Trace ID present in logs but not found in Jaeger | Trace unsampled, export failed, processor dropped data, storage error, or retention expired |
| Trace ID changes between two services | `traceparent` header lost/overwritten or receiver failed to extract context |
| Background logs have no IDs | Context not propagated across executor, callback, or message consumer |
| Logs show IDs from a previous request | Manual MDC not cleared or thread context leaked |
| Trace exists in Jaeger but log's span ID is missing | Log occurred outside span, span ID captured from another context, or logger ran after context changed |
| JSON log has ID in message text but no field | Encoder did not serialize MDC into structured fields |

When diagnosing, check sequentially: Java agent/SDK, active span, logging instrumentation, context propagation, sampling, OTLP export, and finally Query Service/storage. Never treat a single empty log field as sole proof that the application is not producing traces.

## 12. End-to-End Practice with a Java Application

Suppose a Spring Boot application named `order-service` uses Logback and runs on the same network as Jaeger v2. The goal is sending a request, finding its logs, and opening the trace.

### Step 1: Configure the Java Agent and OTLP

Launch the application with the downloaded Java agent and appropriate OTLP endpoint:

```bash
OTEL_SERVICE_NAME=order-service \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector:4317 \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar order-service.jar
```

Ensure Jaeger v2 has an OTLP/gRPC receiver on port `4317`, Service DNS `jaeger-collector` resolves from the app, and the trace storage pipeline is active.

### Step 2: Configure Logback

Add `%X{trace_id}` and `%X{span_id}` to the pattern as shown in the Logback section. Restart the application and send a test request.

### Step 3: Verify Logs Contain Context

Inspect application logs and verify the fields are non-empty while handling the request. If empty, check agent instrumentation, Logback version, pattern syntax, and whether a span is actually active at the log site.

### Step 4: Look Up in Jaeger

Copy `trace_id` from the log, open the Jaeger UI, and search by trace ID. If the UI lacks direct ID lookup, call the Query API by trace ID or search by service and time range. Open the trace and find the span whose `span_id` matches the log.

### Step 5: Correlate Logs and Timeline

Compare log timestamps against span start/end times. A log can occur midway through a span; it does not have to match the start time. Inspect parent spans, child spans, and status to see which services the request hit, where errors occurred, and which operation incurred latency.

### Step 6: Check When a Trace Is Not Found

Verify the sampled flag, SDK export, OTLP receiver, processors, storage exporter, and retention. If the trace was not saved due to sampling, log correlation may still exist even though the corresponding trace cannot be opened in Jaeger.

## 13. Recommendations for Putting Log Correlation into Production

- Use an OpenTelemetry Java agent or logging bridge tested against your running Logback/Log4j2 version.
- Standardize field names `trace_id`, `span_id`, and `trace_flags` across applications for consistent log searching.
- Prefer structured logging so fields can be filtered accurately rather than concatenating IDs into message strings.
- Ensure context propagation across executors, `CompletableFuture`, message consumers, and reactive pipelines.
- If manipulating MDC manually, always restore values in `finally` to prevent context leaks across requests on thread pools.
- Align sampling, log retention, and trace retention policies intentionally; an ID in a log does not guarantee the trace still exists.
- Restrict access to logs and traces; avoid writing tokens, personal data, or sensitive payloads into spans/logs unnecessarily.
- Monitor the percentage of logs carrying correlation fields and the rate of found traces to catch configuration drift.
- Check version compatibility across the agent, SDK, logging frameworks, and Jaeger Query API during upgrades.

Logging trace IDs and span IDs establishes a direct link between Java application events and distributed traces. Let OpenTelemetry context supply the IDs, use MDC or structured logging to emit them, and then use trace IDs to query Jaeger and span IDs to pinpoint specific operations. Understanding the boundaries of sampling, context propagation, and retention enables operations teams to move consistently from error logs to trace timelines and diagnose incidents faster.
