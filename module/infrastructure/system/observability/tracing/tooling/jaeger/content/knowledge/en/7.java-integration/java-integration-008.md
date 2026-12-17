# Inspecting HTTP Traces, Database Access, and Service Calls from a Java Application

To observe a Java application with Jaeger v2, you must create spans for key operations, send spans over OpenTelemetry Protocol (OTLP), and ensure trace context propagates across HTTP calls. For applications using Spring Boot, Jakarta Servlet, HTTP clients, or JDBC, the fastest approach is usually attaching the OpenTelemetry Java agent to automatically instrument supported libraries. When you need to describe custom business steps, you can add manual spans using the OpenTelemetry API.

Once data reaches Jaeger, the trace view reveals which services an HTTP request traversed, how long database queries took, and whether calls to dependent services failed or were slow. Verification should follow the entire flow: the application creates spans, the exporter sends OTLP, Jaeger v2 receives and stores spans, and Jaeger Query retrieves the trace.

## 1. Java and Jaeger v2 Integration Architecture

Jaeger v2 ingests traces via an OpenTelemetry Collector pipeline. A Java application can use the Java agent or SDK to create spans, then send OTLP/gRPC or OTLP/HTTP to the Jaeger receiver.

```text
HTTP client / browser
        |
        v
Java application (Spring Boot / Servlet)
  OpenTelemetry Java agent or SDK
        |
        +-- HTTP server span
        +-- JDBC client span
        +-- HTTP client span
        +-- custom business span
        |
        | OTLP/gRPC :4317 or OTLP/HTTP :4318
        v
Jaeger v2 - OTLP receiver
        |
  traces pipeline: processors -> storage exporter
        |
        v
Trace storage -> Jaeger Query -> Jaeger UI
```

Ports `4317` and `4318` are common defaults for OTLP/gRPC and OTLP/HTTP. Actual ports depend on Jaeger configuration and how ports are exposed in Docker/Kubernetes. Applications running inside the same container network or cluster usually must use internal service DNS rather than the host machine's `localhost`.

In a typical request, HTTP server instrumentation creates a span for the incoming request. When application code calls a repository via JDBC or invokes another service via an HTTP client, instrumentation can create child spans. When trace context propagates properly, these spans share the same trace ID and clear parent-child relationships. Jaeger renders them in a single trace so operations teams can follow processing time.

## 2. Choosing the Java Agent or OpenTelemetry SDK

Both integration approaches serve different purposes:

| Integration Approach | Suitable When | Characteristics |
|---|---|---|
| OpenTelemetry Java agent | You want to instrument HTTP frameworks, JDBC, and common libraries with minimal code changes | The agent attaches to the JVM at startup and automatically creates spans for supported libraries |
| OpenTelemetry SDK/API | You need granular control over span creation, exporter configuration, or instrumenting custom components | The application initializes the SDK and can add spans in business code |
| Agent combined with API | You need automatic library instrumentation along with spans for business steps | The agent provides the OpenTelemetry runtime; application code adds custom spans |

For an existing Java application, start with the agent to verify HTTP, JDBC, and HTTP client paths. Then add manual spans for business steps not automatically described by libraries, such as order validation, pricing calculation, or credit-limit decisions.

Auto-instrumentation capability depends on the Java agent version, library versions, and instrumentation configuration. Cross-check the supported libraries list for your exact agent version; do not assume every JDBC driver, HTTP client, or framework creates spans automatically.

## 3. Configuring Jaeger v2 to Receive Traces from Java

Before running the application, verify that Jaeger v2 has an OTLP receiver and traces pipeline. Receiver section example:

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
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

This is an illustrative pipeline excerpt; a complete configuration must declare the Jaeger storage exporter, backend, and Query all pointing to the same storage. Components must be present in the running Jaeger v2 binary. If Jaeger fails to open ports or reports component errors, inspect the actual configuration and startup logs before troubleshooting the Java application.

When Jaeger runs on the host and Java runs directly on the host, the local endpoint is typically `localhost:4318` for OTLP/HTTP. If Java runs inside a container on the same network as Jaeger, the endpoint should use the service/container name, such as `jaeger:4318`. In Kubernetes, applications typically send to the Jaeger receiver's ClusterIP Service, such as `jaeger-collector.observability.svc.cluster.local:4318` if the Service and namespace are named accordingly.

## 4. Attaching the OpenTelemetry Java Agent to the Application

Download the OpenTelemetry Java agent from the official releases page and pin a tested version. Place the agent file at a path readable by the Java process. Avoid downloading `latest` on every production startup because the agent version can change independently of the application.

Run the application JAR with `-javaagent` and configure resource and OTLP exporter:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://localhost:4318 \
  -Dotel.exporter.otlp.protocol=http/protobuf \
  -jar orders-api.jar
```

The `otel.*` properties are system properties supported by the Java agent. Corresponding environment variables can be used in containers or deployment platforms:

```bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar orders-api.jar
```

With OTLP/HTTP, the base endpoint `http://localhost:4318` is normally used by the SDK/agent to build per-signal endpoints, including `/v1/traces`. You can configure a trace-specific endpoint if needed, following the path-appending rules of your agent version. With OTLP/gRPC, use the gRPC endpoint on port `4317` and the appropriate protocol; do not pass an HTTP URL to a gRPC client.

Set `OTEL_SERVICE_NAME` to a stable name, such as `orders-api`, `inventory-api`, or `payment-api`. You can add resource attributes:

```bash
export OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=dev,service.version=1.4.0
```

Do not put pod UIDs, request IDs, or personal data into `service.name`. Resource attributes describe the service and environment generating telemetry; they allow filtering traces by service, version, and environment.

### Confirming the Agent Is Loaded

At JVM startup, inspect the Java agent logs. Depending on logging configuration, the agent typically logs version details, enabled instrumentations, and configuration/exporter errors. If no agent logs appear, verify the `-javaagent` path is correct, the JAR file exists, and the JVM has read permissions. If the agent starts but produces no spans, check whether the library is in the supported instrumentation list and whether it was disabled by configuration.

## 5. Tracking Incoming HTTP Requests to a Java Application

HTTP server instrumentation typically creates a server span when a request enters a supported framework, such as Spring MVC, Spring WebFlux, or Jakarta Servlet depending on agent version. The span can record method, route, status code, and request duration.

Example of an API request:

```text
Trace: GET /orders/42
|
+-- orders-api : GET /orders/{orderId}     [SERVER]
    |
    +-- orders-api : SELECT orders         [CLIENT / JDBC]
    |
    +-- inventory-api : GET /stock/{sku}   [CLIENT]
```

Actual operation names depend on the framework and instrumentation. When a route template is available, prefer a stable route like `/orders/{orderId}` over a URL with concrete IDs. Stable route names reduce cardinality and make searching by operation easier for operators.

To verify HTTP server spans:

1. Start the application with the agent and `service.name` configured.
2. Send a request to an application endpoint, such as `GET /orders/42`.
3. Open the Jaeger UI, select the `orders-api` service and the time window covering the request.
4. Open the trace and locate the server span corresponding to the route.
5. Inspect method, route, status code, duration, and span status.

If the request fails, check the span status and any exception event recorded by instrumentation. Not every business error returns HTTP 5xx; an application might return HTTP 200 with a failed business outcome. In that case, add controlled attributes or business spans to represent the appropriate state.

## 6. Tracking Database Access via JDBC

The OpenTelemetry Java agent can instrument JDBC to create client spans for SQL operations executed through supported drivers. Database spans help identify how long the application waits on the database, operation types, and certain DBMS or statement metadata depending on instrumentation version.

Example trace when loading an order:

```text
orders-api : GET /orders/{orderId}      [SERVER]
  |
  +-- orders-api : SELECT orders        [CLIENT / JDBC]
  |
  +-- orders-api : SELECT order_items  [CLIENT / JDBC]
```

In Jaeger, select the request's server span and inspect child spans representing database operations. Compare each span's duration against total request time to determine if the database dominates execution time. When multiple sequential queries run, total duration grows significantly; when operations run in parallel, do not mechanically sum their durations.

Steps to verify JDBC:

1. Confirm the application uses a JDBC driver and connection pool compatible with instrumentation.
2. Send a request performing read or write database operations.
3. Find the request's trace in Jaeger.
4. Open the database child span and check operation, duration, status, and available attributes.
5. Correlate span duration with query logs or database metrics if deeper root-cause analysis is needed.

Not all database operations appear as JDBC spans. If the application uses an unsupported driver, accesses data via a proprietary protocol, or executes queries through an uninstrumented library, matching instrumentation or manual spans around the operation may be required.

### Protecting SQL Data

SQL statements and database attributes can contain table names, column names, or sensitive values if instrumentation is configured to capture too much detail. Do not enable full statement or bind-parameter capture in production without assessing data exposure risks. Use sanitization/redaction options supported by your instrumentation version, restrict trace access, and never place passwords, tokens, or personal data in span attributes.

## 7. Tracking HTTP Calls to Other Services

HTTP client instrumentation can create client spans when the application calls another service through a supported library, such as certain versions of Java HTTP Client, Apache HttpClient, or OkHttp. Client spans typically record method, server/peer, normalized route or URL, and call duration.

Example call flow between two services:

```text
Trace: GET /orders/42
|
+-- orders-api : GET /orders/{orderId}          [SERVER]
    |
    +-- orders-api : GET /stock/{sku}           [CLIENT]
        |
        +-- inventory-api : GET /stock/{sku}    [SERVER]
```

When both services are instrumented and propagation works, `inventory-api`'s server span sits in the same trace under `orders-api`'s client span. If `inventory-api` is uninstrumented, the trace still contains the client span in `orders-api`, but lacks the corresponding server span from the target service.

To verify service calls:

1. Enable the agent on both the calling service and the receiving service.
2. Set distinct, stable `OTEL_SERVICE_NAME` values for each service.
3. Send a request to the first service to trigger the downstream HTTP call.
4. Search for traces by the first service and open the waterfall view.
5. Confirm the client span and target service's server span share the same trace ID.
6. Compare client and server durations to distinguish processing time in the target service from network latency or client-side queuing.

Avoid embedding auth tokens, sensitive query strings, or personal data in URLs/attributes unnecessarily. Check URL sanitization and header capture mechanisms of your instrumentation before enabling custom header collection.

## 8. Trace Context Propagation Between Java Services

OpenTelemetry uses context propagation to carry trace IDs and span IDs across process boundaries. With W3C Trace Context, the standard header is `traceparent` and optionally `tracestate`. The Java agent typically instruments supported HTTP frameworks/clients to inject context into outgoing requests and extract context from incoming requests.

An illustrative `traceparent` header:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

It contains version, trace ID, parent span ID, and trace flags. Applications do not need to construct this header manually when the agent or SDK manages propagation. Manually overwriting the header can split traces or create broken relationships.

If legacy systems use B3, configure compatible propagators at integration points. Every service along a call path must understand the header format sent by its predecessor. If a gateway only forwards B3 while a Java service only reads W3C Trace Context, the trace ID can change at that boundary. When investigating, inspect actual headers and each service's propagator configuration.

Common causes of broken trace context:

- HTTP client or server is not instrumented by the agent.
- A service builds a new request manually without propagating context.
- Middleware strips or overwrites `traceparent`/B3 headers.
- Services use incompatible propagators.
- Async executors or message consumers fail to propagate context across thread/message boundaries.
- Sampling or processors drop spans on one branch of the trace.

For asynchronous tasks, use compatible instrumentation or context propagation APIs for executors, messaging clients, and consumers. Spawning a new span on another thread does not automatically make it a child of the preceding HTTP span unless context is forwarded.

## 9. Adding Manual Business Spans

Auto-instrumentation captures library behavior, but lacks full business semantics. You can use the OpenTelemetry API to create spans for significant steps like `orders.validate` or `payment.authorize`.

The application needs the `opentelemetry-api` dependency. Use the OpenTelemetry BOM to keep artifact versions aligned:

```xml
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
</dependencies>
```

`${otel.version}` is a placeholder that must be set to a selected and tested OpenTelemetry Java version. When using the Java agent, the agent provides the OpenTelemetry runtime for the application; the API dependency allows source code to compile against tracing classes.

Example creating a custom span:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class OrderValidator {
    private static final Tracer TRACER =
        GlobalOpenTelemetry.getTracer("com.example.orders");

    public void validate(Order order) {
        Span span = TRACER.spanBuilder("orders.validate")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.type", order.type());
            // Perform business validation here.
            validateRules(order);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }

    private void validateRules(Order order) {
        // Order validation logic.
    }
}
```

This example assumes the `Order` class has a `type()` method and the application has initialized an OpenTelemetry runtime, such as via the Java agent. `makeCurrent()` places the current span into context so child spans created within that scope link properly. `finally` ensures the span ends even when logic throws an exception.

Only add attributes valuable for investigation. Do not log entire objects, emails, card numbers, tokens, or sensitive data. Span names should remain stable and describe the action without embedding order IDs or dynamic values.

## 10. How to Read Java Traces in Jaeger

After sending requests, open the Jaeger UI and select the application's service. When opening a trace, use the waterfall view to read from the request's server span down to child spans:

| Span | Questions to Answer |
|---|---|
| HTTP server span | Which request was handled, what were the route/status, and how long did it take overall? |
| JDBC client span | Which query took the most time or reported an error? |
| HTTP client span | Which service did the application call, how long did the call take, and did it fail? |
| Target service HTTP server span | Did the receiving service handle the request in the same trace? |
| Custom business span | Which business step consumed time or threw an exception? |

For example, if `orders-api`'s server span lasts 900 ms, the JDBC span takes 80 ms, and the HTTP client span to `inventory-api` takes 700 ms, most time was spent in the downstream call or waiting around it. Open the target service's span to examine its server span and children. If the target service only took 100 ms, the gap may lie in networking, queues, retries, or client-side delays; correlate metrics and logs before concluding.

When reviewing a trace, confirm:

- All spans belonging to the request share the same trace ID.
- Parent-child relationships match the call flow.
- Service names distinguish each application.
- Operations/routes are not fragmented by dynamic IDs.
- Status and exception events reflect real errors.
- Span durations align with timestamps and when the request was reproduced.

## 11. Sampling, Flushing, and Application Lifecycle

If Jaeger does not show traces, sampling may be the cause. Head sampling in the SDK/agent decides early whether to record a trace. If a trace is dropped before export, Jaeger cannot query it. Check the sampler configuration, sampling rate, and sampling flags in the trace context.

In applications using the manual SDK, ensure spans are ended and the SDK shuts down cleanly when the app stops to flush buffered data in the batch processor. With the Java agent, the agent manages exporter lifecycle; the application should shut down the JVM gracefully so shutdown hooks have a chance to flush. Using `kill -9` or abruptly killing containers can lose buffered data.

For high-traffic applications, the batch processor reduces export overhead but can introduce slight delay before traces appear. During testing, wait briefly after a request before searching again. If the exporter encounters network errors or Jaeger is overloaded, inspect agent logs and Collector receiver/exporter metrics.

## 12. Diagnosing Missing HTTP, JDBC, or Downstream Spans

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Java service not visible in Jaeger | Agent not loaded, wrong OTLP endpoint, receiver inactive, or sampling dropped trace | Check agent logs, `OTEL_SERVICE_NAME`, endpoint/protocol, receiver, and sampling |
| Service present but no HTTP server span | Framework or version not instrumented, or instrumentation disabled | Verify framework is in supported list and check instrumentation config |
| Server span present but no JDBC span | Unsupported driver/connection path, JDBC instrumentation disabled, or operation bypasses JDBC | Check driver, libraries, and agent logs; test a simple JDBC query |
| JDBC span present without expected SQL attributes | Sanitization, capture config, or different semantic conventions | Open span details and inspect actual attributes; do not assume legacy key names |
| HTTP client span present without downstream server span | Target service uninstrumented or did not receive trace context | Check agent on target service and `traceparent`/B3 headers |
| Each service creates a separate trace | Propagation lost or incompatible propagators | Compare trace IDs, middleware, and propagator settings |
| Trace appears incomplete | Sampling, async context propagation, or processor filters | Check sampler, executor/message instrumentation, and Collector pipeline |
| Traces appear delayed or intermittently | Batch/exporter buffer, network errors, overloaded Collector, or slow storage | Check agent logs, accepted/refused/sent/failed spans, and backend health |
| Search finds trace without expected operation | Actual span name differs from expected route or instrumentation lacks route template | Open span, inspect actual name and attributes; normalize operation if needed |

Sequential verification steps:

1. Confirm the Java agent or SDK starts cleanly and creates spans.
2. Check `service.name`, OTLP endpoint, and protocol.
3. Confirm the Jaeger receiver accepts spans and the pipeline exporter writes successfully.
4. Search traces using a sufficiently wide time window and remove extra filters.
5. If a specific span type is missing, check instrumentation for the corresponding framework, JDBC driver, or HTTP client.
6. If downstream services are missing, verify trace context propagation and sampling.
7. Correlate spans with application and dependency logs/metrics to pinpoint root causes.

## 13. End-to-End Hands-On Exercise

Perform in a local environment with Jaeger v2 receiving OTLP:

1. Start Jaeger v2 and verify the OTLP/HTTP receiver is reachable at `localhost:4318`.
2. Attach the OpenTelemetry Java agent to a Spring Boot or Jakarta Servlet application with an HTTP endpoint.
3. Set `OTEL_SERVICE_NAME=orders-api`, OTLP endpoint, and `http/protobuf` protocol.
4. Send a request to an order-reading endpoint to trigger an HTTP server span and JDBC operations.
5. If the application calls `inventory-api`, enable the agent on that service and send a cross-service request.
6. Find the `orders-api` service in the Jaeger UI, open the trace, and confirm HTTP server, JDBC, and HTTP client spans.
7. Verify whether `inventory-api`'s server span shares the same trace ID.
8. Add a custom span `orders.validate`, resend the request, and confirm the span appears in the proper position in the waterfall.
9. Trigger a controlled failing request, verify span status/exception events, and correlate with application logs.

The exercise succeeds when Jaeger displays the HTTP trace from Java, database spans for instrumented JDBC calls, linked client/server spans across service calls, and custom spans inside the same trace. If a span type does not appear, note the framework, driver, HTTP client, and agent version to verify support before modifying the Jaeger pipeline.

## References

- [OpenTelemetry Java - Getting Started](https://opentelemetry.io/docs/languages/java/getting-started/)
- [OpenTelemetry Java Agent](https://opentelemetry.io/docs/zero-code/java/agent/)
- [OpenTelemetry Java - Instrumentation](https://opentelemetry.io/docs/languages/java/instrumentation/)
- [OpenTelemetry - Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [Jaeger - Getting Started](https://www.jaegertracing.io/docs/latest/getting-started/)
