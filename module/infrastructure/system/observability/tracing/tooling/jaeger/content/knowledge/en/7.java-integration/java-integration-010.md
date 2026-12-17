# Avoiding Duplicate Spans When Combining Agents, Libraries, and Framework Integrations

In Java applications, traces can be generated automatically by the OpenTelemetry Java agent, by framework integration libraries such as the Spring Boot starter, by a bridge from Micrometer Tracing, or by manually written instrumentation code. Each mechanism is useful within its proper scope. If multiple mechanisms instrument the same entry point or call simultaneously, Jaeger may display overlapping spans, making a single request appear processed multiple times and skewing timing analysis.

Jaeger v2 ingests traces via OpenTelemetry/OTLP and stores and queries spans. Jaeger does not generate duplicate spans itself; most cases stem from how the Java application initializes the SDK, installs instrumentation, or configures multiple export paths. To achieve clean traces, assign a single owner responsible for instrumenting each technical boundary, distinguish automatic spans from business spans, and verify data on both the application and Jaeger sides.

## 1. Layers Capable of Creating Spans in a Java Application

A Java application often has multiple instrumentation layers:

| Mechanism | Commonly Instrumented Scope | Example Spans |
|---|---|---|
| OpenTelemetry Java agent | Servlet, Spring MVC, HTTP clients, JDBC, messaging, and many popular libraries | `GET /orders/{id}`, HTTP calls, JDBC queries |
| OpenTelemetry Spring Boot starter or framework integration | SDK and instrumentation integration tailored to Spring Boot/frameworks | Server requests, client requests, starter-supported components |
| Micrometer Tracing or tracing bridges | HTTP server/client, messaging, and integration points managed by Micrometer/framework | Spans for requests or downstream calls |
| OpenTelemetry API in application code | Business workflows or domain-specific operations | `order.validate`, `inventory.reserve` |
| Legacy tracing libraries or OpenTracing bridges | Integration points still using legacy APIs | Spans from legacy libraries or instrumentations |

These layers can coexist, but they should not share responsibility for the exact same operation. For instance, if the Java agent already creates a server span for a Spring MVC request, and another framework integration also creates a server span for that same request, the trace may show two nearly identical spans. Business code can still create a child span describing an order validation step, because that represents a distinct unit of work from the HTTP server span.

## 2. How Can Duplicate Spans Appear?

Two situations must be distinguished.

**Overlapping instrumentation** happens when two independent mechanisms both create spans for one operation. For example, the agent creates a `GET /orders/{id}` span while framework instrumentation also creates a server span for the same request. The two spans typically have different span IDs, the same trace ID, and may nest in a parent-child relationship.

**Duplicate export** happens when the exact same span is sent to Jaeger over multiple export paths or resent under retry/queue conditions. This case can create two records sharing the same trace ID and span ID, depending on exporter and storage semantics. This is different from two instrumentations generating two separate spans.

| Indicator | Overlapping Instrumentation | Duplicate Export |
|---|---|---|
| Span ID | Usually different | May be identical because the exact same span was sent twice |
| Trace ID | Usually the same | Identical |
| Name and duration | Usually similar or overlapping | Usually identical because it is the same span |
| Parent-child relationship | Can introduce an extra span layer | Does not necessarily alter span hierarchy |
| Where to inspect | Java agent, starter, framework, bridge, and manual code | SDK provider, span processor, exporter, retries, and pipeline |

Do not conclude spans are duplicates based solely on name. A valid request can produce multiple spans with the same name when calling multiple dependencies or performing retries. Compare trace ID, span ID, parent span ID, kind, attributes, and timing.

## 3. Example of Overlapping Instrumentation

Suppose a Spring Boot service launches with the OpenTelemetry Java agent. The agent automatically instruments servlet/Spring MVC to create server spans and JDBC to create database client spans. At the same time, the application includes another tracing starter that also instruments server requests.

The trace might appear as follows:

```text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736

orders-api: GET /orders/{id}                 [SERVER, agent]
  orders-api: GET /orders/{id}               [SERVER, framework integration]
    orders-api: order.load                   [INTERNAL, application]
      orders-db: SELECT orders               [CLIENT, JDBC instrumentation]
```

The first two server spans may represent the exact same HTTP request. Keeping both adds an extra layer to the Jaeger waterfall that does not reflect an independent processing step. Meanwhile, `order.load` is a business span and the JDBC span is a downstream operation; both are valid child spans.

Expected diagram when only one server instrumentation is active:

```mermaid
flowchart TD
    A[HTTP request] --> B[Server span: GET /orders/{id}]
    B --> C[Business span: order.load]
    C --> D[JDBC client span]
```

The goal is maintaining one span representing each technical boundary while adding business spans when you need visibility into what the application does inside a request.

## 4. Selecting One Owner per Instrumentation Layer

Before configuring, map out the application's instrumentation layers:

| Layer | Question to Answer | Common Decision |
|---|---|---|
| SDK/provider | Which component initializes the OpenTelemetry SDK and registers the global instance? | Only one owner manages the SDK/global provider |
| HTTP server/framework | Which component creates the server span? | Pick either agent or framework integration per stack |
| HTTP client | Which component creates the client span? | Pick one instrumentation per client library |
| JDBC/database | Are the agent, datasource instrumentation, or manual code creating spans? | Avoid instrumenting the same JDBC call twice |
| Messaging | Which agent, framework, or listener wrapper creates producer/consumer spans? | Keep one mechanism per publish/consume boundary |
| Business logic | Which domain steps require observation? | Create manual spans with distinct names and attributes |
| Export | How many span processors/exporters send the same trace to Jaeger? | One default export path, or multiple intentional controlled paths |

A straightforward deployment pattern is using the Java agent for most popular libraries and the OpenTelemetry API inside the application for business spans. If a framework starter or Micrometer Tracing already owns instrumenting a layer, disable the corresponding instrumentation in the agent. For apps needing granular control, you can use the SDK/starter with selected instrumentations enabled and omit the agent if it would recreate the same spans.

You do not strictly have to use only one library across the entire application. What must be avoided is two libraries instrumenting the same processing point or registering competing global SDK/export paths unintentionally. Every layer must have clear ownership boundaries.

## 5. Configuring the Java Agent to Avoid Duplicate Instrumentation

The OpenTelemetry Java agent lets you enable/disable instrumentations by name. Instrumentation names depend on the library and agent version; look up the exact names in the configuration list of the agent version in use.

For example, if another framework integration already creates server spans for Spring MVC, you can disable the agent's Spring MVC instrumentation:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://jaeger:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.instrumentation.spring-webmvc.enabled=false \
  -jar orders-api.jar
```

This example disables only the instrumentation named `spring-webmvc`. If the agent still creates server spans at another layer such as servlet or embedded server, inspect actual traces and the instrumentation list to verify whether overlap remains. Do not disable a broader instrumentation if it provides necessary spans for other routes.

You can disable by default and selectively re-enable:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.instrumentation.common.default-enabled=false \
  -Dotel.instrumentation.jdbc.enabled=true \
  -Dotel.instrumentation.apache-httpclient.enabled=true \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://jaeger:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -jar orders-api.jar
```

This is an opt-in approach: enable only needed instrumentations verified not to be duplicated by another layer. Verify exact instrumentation names and configurability for your agent version. Disabling an agent instrumentation does not remove spans already created by starters or manual code.

## 6. When Using Spring Boot Starter or Micrometer Tracing

Spring Boot can integrate tracing via Micrometer Tracing and its corresponding bridge; OpenTelemetry also provides a Spring Boot starter to configure the SDK and matching integrations. When combining these components with the Java agent, explicitly check:

- Which component creates the OpenTelemetry SDK and global tracer provider.
- Which component instruments inbound HTTP requests.
- Which component instruments RestClient, WebClient, Apache HttpClient, or other HTTP clients.
- Which component instruments JDBC, messaging, and listeners.
- Which component exports spans to the OTLP endpoint.

Do not rely merely on the application starting cleanly. Two tracing systems may both create spans yet export from two different providers; context propagation between them can break or produce two traces per request.

Example configuration principle: if choosing the Java agent as owner of HTTP and JDBC instrumentation, do not enable another framework tracing integration that recreates the same spans. If choosing Spring Boot/Micrometer as owner of HTTP, disable the corresponding HTTP instrumentation in the agent and verify context is shared via OpenTelemetry API/bridge. Specific property names for starters, Micrometer, and the agent can differ; consult version-specific documentation rather than assuming one property applies everywhere.

## 7. Creating Manual Spans Without Repeating Auto Spans

Manual spans add value when describing business steps unknown to automatic instrumentation, such as inventory checks, price calculation, or policy decisions. Before creating a span, ask whether that operation is already auto-instrumented. If so, only create a new span when representing a distinct sub-unit of work with its own significance.

Java example using the OpenTelemetry API:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class OrderService {
    private final Tracer tracer;

    public OrderService() {
        this.tracer = GlobalOpenTelemetry.getTracer("com.example.orders");
    }

    public Order validate(Order order) {
        Span span = tracer.spanBuilder("order.validate")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.type", order.type());
            return validateRules(order);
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

This is an illustrative example; the tracer is obtained once when initializing the service, not recreated per request. In applications using dependency injection, inject `Tracer` from the configured OpenTelemetry instance. `GlobalOpenTelemetry.getTracer` fetches the tracer from the global instance established by the agent or SDK; do not construct a standalone SDK inside every service class.

`makeCurrent()` puts the current span in context for the `Scope`; child spans created within that scope inherit the parent context. `span.end()` must be called exactly once even when exceptions occur. Avoid manually creating another `SERVER` span around a controller if server instrumentation is already active; business spans should usually be `INTERNAL` with names distinct from the HTTP operation.

## 8. Avoiding Unintended Dual SDKs/Global Providers or Dual Export Paths

The OpenTelemetry API provides a unified entry point to the tracer. The Java agent normally installs the SDK and configures the exporter in-process. If the application simultaneously initializes another SDK or a framework starter tries to register a second global provider, conflicts, global registration warnings, inconsistent context, or data flowing down two pipelines may occur.

Check:

- How many places call `OpenTelemetrySdk.builder().build()` or register a global instance?
- How many SpanProcessors are registered, and which exporter does each send to?
- Are both an OTLP exporter and a legacy Jaeger exporter configured to send to the same backend?
- Are both a Collector sidecar/gateway and the application exporting directly to Jaeger, causing data to travel two paths?
- Is an OpenTracing/Micrometer bridge initialized more than once?

A single SDK can intentionally have multiple exporters, for instance sending to two backends serving different goals. However, if two exporters write the same spans into the same Jaeger storage, operators may see duplicate records. Define fan-out goals clearly and assess impacts on cost, security, and queries.

With Jaeger v2, the standard integration path is OTLP export from the Java agent or SDK to Jaeger/Collector. Avoid keeping a legacy Jaeger exporter and an OTLP exporter running in parallel pointing to the same backend simply because both happen to work. Pick one primary delivery path and verify span counts at the receiver/storage.

## 9. Identifying Duplicate Spans in the Jaeger UI

When a trace looks unusually tall or the same operation appears multiple times, open the trace and inspect individual spans:

1. **Trace ID:** do the spans belong to the same request or are they two independent traces?
2. **Span ID:** do two records share the same span ID or are they two distinct spans created by two instrumentations?
3. **Parent span ID:** is a server span nested inside another server span for the exact same endpoint?
4. **Span kind:** are both spans `SERVER` for the same request, or is one `INTERNAL` representing business work?
5. **Operation name and attributes:** are name, HTTP method, route, status code, and service identity nearly identical?
6. **Timestamp and duration:** do timings overlap closely or does one span wrap almost the entire duration of the other?
7. **Resource attributes:** are there two different `service.name` or `service.version` values from two SDKs/providers?

A `SERVER → INTERNAL → CLIENT` structure is usually expected: the request enters the service, executes business logic, then calls downstream. A `SERVER → SERVER` structure with two spans having the same route, HTTP method, and nearly identical durations warrants checking whether two instrumentations both create server spans.

If two records share the exact same span ID, investigate the export path and retries. If span IDs differ while content and timing overlap, investigate instrumentation. Do not delete spans in the Jaeger UI to treat the symptom; fix the source creating or sending the spans.

## 10. Minimal Verification Configuration

To verify instrumentation, create a simple test endpoint and send a single request. For example, when using the Java agent as the owner for HTTP server and JDBC:

```bash
java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://jaeger:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.instrumentation.spring-webmvc.enabled=true \
  -Dotel.instrumentation.jdbc.enabled=true \
  -jar orders-api.jar
```

On the first run, do not add framework tracing starters or manual code instrumenting the same HTTP requests and JDBC calls. Confirm the trace has one server span, matching client spans, and the right service name. Next, add one `INTERNAL` business span to verify child span creation.

If framework integration must own server instrumentation, enable it and disable the corresponding agent instrumentation. Resend a single request and compare span count, span kind, parent-child links, and duration. Verify the Jaeger receiver receives a single export stream; if a sidecar Collector exists, confirm the application sends only to the intended endpoint.

A verification check can use the following criteria:

| Criterion | Expected Outcome |
|---|---|
| One incoming HTTP request | One server span representing the request |
| One manually instrumented business step | One child internal span with a clear domain name |
| One JDBC query | One client/database span when JDBC instrumentation is enabled |
| Trace context | Spans belong to the same trace with proper parents |
| Export | Spans appear once in the Jaeger backend via the chosen path |
| Resource | `service.name` and `service.version` are consistent |

## 11. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Two server spans for one request | Java agent and framework starter both instrumenting HTTP server | Pick one owner; disable overlapping instrumentation in agent or starter |
| Two client spans for one HTTP call | Agent and HTTP client interceptor both creating spans | Keep only one instrumentation for that client library |
| Two nested JDBC spans for one query | Agent JDBC and datasource instrumentation both active | Inspect agent JDBC, datasource proxies, and tracing bridges |
| Same span ID repeated | Two exporters or retries writing the same span to storage | Inspect SpanProcessor, exporter, retries, and Collector pipeline |
| Two trace IDs for the same request | Two SDKs/providers or broken context propagation | Use one global context; verify bridge and header inject/extract |
| Manual span becomes a root span | No active context or parent span not made current | Use `Scope`; verify context before starting child spans |
| Business span repeated on retry | Each attempt instrumented identically without indicating attempt | Name/attribute the attempt or model each try as a separate child span |
| Service appears as two services in Jaeger | Two providers set different `service.name` or skewed resources | Standardize resource attributes and configuration source |

## 12. Best Practices

- Inventory instrumentation by layer before enabling the Java agent, starter, or bridge.
- Assign one owner to create server/client spans per framework or library.
- Use the Java agent for common instrumentation and the OpenTelemetry API for business steps if that model fits.
- Do not wrap an already auto-instrumented operation in manual spans unless the manual span represents a different unit of work.
- Initialize only one SDK/global provider; let modules share the OpenTelemetry API and context.
- Choose one default OTLP export path to Jaeger v2; configure multiple exporters only with a clear fan-out goal.
- Use accurate `SpanKind`: `SERVER` for incoming requests, `CLIENT` for outbound calls, and `INTERNAL` for internal processing.
- Keep `service.name`, `service.version`, and environment consistent across agent, starter, and SDK.
- When disabling instrumentation, use the exact name and property of your agent version; re-test all affected routes and dependencies.
- Compare trace ID, span ID, parent span ID, kind, and duration before concluding spans are duplicates.
- Monitor created span counts, export failures, retries, and dropped spans in SDK/Collector to detect issues before data reaches Jaeger.

## 13. Summary

Duplicate spans in Java applications typically originate from overlapping instrumentation or the same span being exported over multiple paths. The Java agent, Spring Boot/framework starters, Micrometer Tracing, bridges, and manual OpenTelemetry code can all participate, provided ownership is clearly divided for server spans, client spans, database spans, and business spans.

Select one owner per instrumentation point, disable overlapping instrumentation using the exact agent/starter property names, maintain one consistent SDK/global context, and control exporters. In Jaeger, distinguish two spans with different span IDs from a single span sent twice by inspecting trace ID, span ID, parent, kind, attributes, and timestamps. A clean trace has one span per technical boundary and business spans added in the right places, making request analysis clear without extra noise.
