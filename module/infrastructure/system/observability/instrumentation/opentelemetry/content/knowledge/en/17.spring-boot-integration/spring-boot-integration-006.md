# Instrumenting HTTP Server and HTTP Client in the Application

A `GET /orders/{orderId}` request entering a Spring Boot application may call an inventory service, a payment service, and a database. To understand the entire journey, both sides of HTTP communication must be measured: the server span describes the request the application receives, while the client span describes the call the application sends out. HTTP metrics supplement this with request counts, durations, and active requests to track trends at scale.

The OpenTelemetry Java Agent can automatically instrument supported server frameworks and HTTP client libraries. Once the agent creates server/client spans and metrics, application code only needs to add business spans at boundaries with domain-specific meaning. Re-instrumenting the exact same HTTP request or call manually can result in duplicate spans in traces and double-counted metrics.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, HTTP integration connects traces, metrics, and logs with unified context across Java/Spring Boot services. This lesson focuses on server/client measurement, semantic conventions, propagation, error handling, and verifying actual telemetry.

## 1. Two Sides of an HTTP Interaction

A request between two services produces two perspectives:

- **Server span** on the receiving service describes processing time for the incoming request, matched route, method, and response status.
- **Client span** on the calling service describes the outbound HTTP call, destination, method, status, and connection or response errors.

For example, `checkout-api` receives a request from a browser and then calls `inventory-api`:

```mermaid
sequenceDiagram
    participant U as Browser
    participant C as checkout-api
    participant I as inventory-api
    U->>C: GET /orders/123
    Note over C: SERVER span
    C->>I: GET /inventory/sku-9
    Note over C: CLIENT span
    Note over I: SERVER span
    I-->>C: 200 OK
    C-->>U: 200 OK
```

In the trace, the client span of `checkout-api` is typically a child of the server span handling the request. The server span of `inventory-api` continues from the trace context injected into the request. The Trace ID is preserved end-to-end; each span has its own span ID.

## 2. Java Agent Automatically Measures HTTP Server in Spring Boot

When the Java Agent is loaded via `-javaagent`, compatible instrumentations can automatically create server spans for HTTP requests. In Spring Boot, the instrumentation path depends on the stack in use:

- Spring MVC typically runs on a Servlet container such as Tomcat or Jetty; Servlet and related framework instrumentations can create the server span.
- Spring WebFlux has a reactive pipeline; corresponding WebFlux/Reactor Netty instrumentations can create the server span and propagate context across publishers.
- Embedded servers and framework versions must fall within the compatibility list of the deployed Java Agent release.

Example startup command:

```bash
OTEL_SERVICE_NAME=orders-api \
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317 \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar application.jar
```

The controller can remain pure business code:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{orderId}")
    public OrderView getOrder(@PathVariable String orderId) {
        return orderService.findOrder(orderId);
    }
}
```

When server instrumentation is active, requests entering the controller receive a server span without manually creating a server span inside the controller. Inspect traces to confirm the span is created exactly once and has `SpanKind.SERVER`.

## 3. Route Template Matters More Than Concrete URL

Server instrumentation should record the route template such as `/orders/{orderId}` instead of the actual path `/orders/123`. Route templates group requests for the same endpoint and keep cardinality low.

Common HTTP attributes:

| Attribute | Meaning | Example |
|---|---|---|
| `http.request.method` | HTTP method | `GET`, `POST` |
| `http.route` | Route template matched by the framework | `/orders/{orderId}` |
| `http.response.status_code` | HTTP status code | `200`, `404`, `503` |
| `url.scheme` | Request scheme | `http`, `https` |
| `server.address` | Server/peer address in context | `inventory-api` |
| `server.port` | Server/peer port | `8080` |
| `network.protocol.version` | Network protocol version | `1.1`, `2` |
| `error.type` | Normalized error category on failure | `TimeoutException` |

Do not use full URLs or paths containing dynamic IDs as metric dimensions or span names. Values like `/orders/123` and `/orders/124` create numerous distinct series for the same endpoint. For requests that do not match a route, instrumentation may omit `http.route`; do not manually populate raw paths into this attribute.

## 4. HTTP Server Metrics

HTTP semantic conventions define metrics to observe request traffic and duration. Common metrics include:

| Metric | Common instrument/unit | Meaning |
|---|---|---|
| `http.server.request.duration` | Histogram, seconds (`s`) | Distribution of server request handling duration |
| `http.server.active_requests` | UpDownCounter, `{request}` | Number of requests currently in flight |
| `http.server.request.body.size` | Histogram, bytes (`By`) | Request body size if supported and collected |
| `http.server.response.body.size` | Histogram, bytes (`By`) | Response body size if supported and collected |

`http.server.request.duration` is useful for latency percentiles and SLOs. `http.server.active_requests` reflects concurrent load. Body sizes can be helpful when investigating large payloads, though overhead and privacy should be considered.

HTTP metrics can be emitted automatically by instrumentation. Exact names and support levels depend on the Java Agent version, semantic conventions, and instrumentation settings. Before creating custom metrics with the same names, inspect exported data to avoid duplicate recording.

## 5. Measuring HTTP Client in the Application

When an application calls another service, client instrumentation can create a `SpanKind.CLIENT` span, inject trace context, and record HTTP client metrics. The Java Agent supports many popular HTTP libraries, though the exact list varies by agent and client library version.

Common stacks in Spring Boot:

- `RestTemplate` and `RestClient` in Spring Framework.
- `WebClient` in Spring WebFlux.
- Reactor Netty HTTP client.
- JDK `HttpClient`.
- Apache HttpClient or other agent-supported client libraries.

Check compatibility documentation for your exact Java Agent and library versions. If a client is unsupported or instrumentation is disabled, use a suitable integration or instrument manually at the client boundary.

Example using `RestTemplate`:

```java
import java.time.Duration;

import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

@Configuration
public class HttpClientConfiguration {
    @Bean
    RestTemplate restTemplate(RestTemplateBuilder builder) {
        return builder
                .setConnectTimeout(Duration.ofSeconds(2))
                .setReadTimeout(Duration.ofSeconds(5))
                .build();
    }
}

@Service
public class InventoryClient {
    private final RestTemplate restTemplate;

    public InventoryClient(RestTemplate restTemplate) {
        this.restTemplate = restTemplate;
    }

    public InventoryItem findItem(String sku) {
        return restTemplate.getForObject(
                "http://inventory-api/items/{sku}",
                InventoryItem.class,
                sku);
    }
}
```

If `RestTemplate` and its version are instrumented by the agent, the call above automatically gets a client span and propagation. Do not add an interceptor that creates a second client span before verifying whether the agent already creates one.

With `WebClient`, configure the Spring-managed builder so customizers/integrations have the opportunity to apply:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class ReactiveHttpClientConfiguration {
    @Bean
    WebClient inventoryWebClient(WebClient.Builder builder) {
        return builder
                .baseUrl("http://inventory-api")
                .build();
    }
}
```

```java
public Mono<InventoryItem> findItem(String sku) {
    return inventoryWebClient.get()
            .uri("/items/{sku}", sku)
            .retrieve()
            .bodyToMono(InventoryItem.class);
}
```

When `WebClient`/Reactor Netty and the agent version are supported, client spans and context propagation are created automatically across the reactive pipeline. Do not manually hold a `Scope` around a `Mono`; if a separate business span is needed, tie the span lifecycle to subscription and terminal signals as covered in the asynchronous section.

## 6. HTTP Client Metrics

HTTP client metrics help distinguish dependency latency from overall request latency:

| Metric | Common instrument/unit | Meaning |
|---|---|---|
| `http.client.request.duration` | Histogram, seconds (`s`) | Distribution of HTTP client call duration |
| `http.client.request.body.size` | Histogram, bytes (`By`) | Outbound request body size if supported |
| `http.client.response.body.size` | Histogram, bytes (`By`) | Inbound response body size if supported |
| `http.client.open_connections` | Instrument per version semantic convention | Number of open client connections if provided by the library |

Body size and connection metrics may not be emitted by every client instrumentation. `http.client.request.duration` is the key metric for tracking dependency latency. When end-to-end requests are slow, compare server duration with client durations to determine whether time is spent in the application or downstream.

Do not simply sum the client durations of multiple dependencies and treat that as total request time. Calls may execute in parallel or nested; the sum of client span durations can exceed the actual request duration.

## 7. Semantic Conventions Align Measurement Across Services

Semantic conventions standardize span names, metrics, attributes, and their meanings. When services follow the same conventions, dashboards can group by method, route, status, and peer without needing to know each team's custom naming.

Key rules:

- Use `http.request.method` for the HTTP method.
- Use `http.route` for the server-side route template.
- Use `http.response.status_code` for the response status when known.
- Use `server.address` and `server.port` to describe the peer as appropriate in context.
- Use low-cardinality `error.type` to categorize failures.
- Use seconds as the unit for duration and bytes for body size.
- Do not invent custom attributes that duplicate existing semantic conventions.

Metric and attribute names can evolve across semantic convention or instrumentation versions. When upgrading the Java Agent, review migration notes and actual emitted data before modifying dashboards/alerts.

## 8. W3C Trace Context Connects Server and Client Spans

When a server receives a request containing `traceparent`, server instrumentation extracts the remote context and creates the server span as a child of the upstream span. When the application calls downstream, client instrumentation injects the current context into outbound HTTP headers.

With W3C Trace Context, common headers are:

- `traceparent`: trace ID, parent span ID, and trace flags.
- `tracestate`: optional vendor state.
- `baggage`: additional metadata if configured.

Example propagator configuration:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

In a trace spanning three services:

```mermaid
flowchart TD
    A[API Gateway server span] --> B[orders-api server span]
    B --> C[orders-api client span]
    C --> D[inventory-api server span]
    D --> E[inventory-api client span]
    E --> F[warehouse-api server span]
```

The Trace ID is preserved end-to-end, while the parent span ID updates at each hop. If a service fails to extract or inject context, the trace splits into disconnected segments. If headers are stripped or overwritten by a proxy, inspect each HTTP boundary.

Do not pass trace IDs in custom business headers when W3C propagation is already configured. Nor should trace headers be used for authentication or authorization; external clients can send these headers themselves.

## 9. Adding Business Spans Without Duplicating HTTP Spans

HTTP server/client spans describe communication. They do not necessarily explain internal business steps. You can create `INTERNAL` spans for work such as order validation, pricing calculation, or applying inventory policies.

Example with synchronous processing in Spring MVC:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final Tracer tracer = GlobalOpenTelemetry.getTracer(
            "com.example.orders", "1.0.0");
    private final InventoryClient inventoryClient;

    public OrderService(InventoryClient inventoryClient) {
        this.inventoryClient = inventoryClient;
    }

    public OrderView findOrder(String orderId) {
        Span span = tracer.spanBuilder("order.lookup")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            Order order = loadOrder(orderId);
            InventoryItem item = inventoryClient.findItem(order.sku());
            return OrderView.from(order, item);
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

In the example, the server span created by HTTP instrumentation remains the parent of `order.lookup`. The `RestTemplate` call instrumented by the agent creates a client span inside the business span. Each span has a distinct responsibility: the server span measures the request, the business span measures the lookup operation, and the client span measures the inventory call.

`GlobalOpenTelemetry` retrieves the API instance initialized by the agent. If the application uses the Spring Boot OpenTelemetry starter/SDK autoconfiguration instead of the agent, inject `OpenTelemetry` or `Tracer` from the bean provided by that integration; do not create a second SDK just to obtain a tracer.

Do not manually create an additional `SERVER` span in the controller if server instrumentation is already active. Similarly, do not manually create a client span around a library already instrumented by the agent, unless automatic instrumentation was intentionally disabled.

## 10. When Is Manual HTTP Instrumentation Needed?

Consider manual instrumentation only when:

- The HTTP server/client library is unsupported by the agent.
- Automatic instrumentation is intentionally disabled.
- An internal wrapper hides the HTTP boundary from the agent.
- Additional semantics not provided by automatic instrumentation are needed, without recreating the same span.

When manual instrumentation is necessary, handle both spans and propagation properly:

1. Server: extract context from request headers before creating the server span.
2. Client: create the client span from the current context and inject context into outbound headers.
3. Use `SpanKind.SERVER` or `SpanKind.CLIENT` accordingly.
4. Record method, route/peer, status, and error attributes per semantic conventions.
5. End the span along every completion/error/cancellation path.
6. Ensure context is activated for the scope of execution and restored afterward.

Do not create spans while omitting inject/extract. Otherwise traces will have spans that fail to connect across process boundaries. With WebFlux, mind context propagation across Reactor and schedulers; do not hold a `Scope` across an entire asynchronous publisher.

## 11. HTTP Status Codes and Exceptions

Not every non-2xx response indicates a system error. For example, `404` may be a valid outcome when querying a nonexistent resource; `400` may be a validation rejection under the API contract. Setting span status should follow HTTP semantic conventions and the actual semantics of the operation.

Practical rules:

- Server spans are typically marked `ERROR` for 5xx responses.
- Client spans are typically marked `ERROR` when receiving 4xx or 5xx responses per semantic conventions.
- Unhandled exceptions causing an operation to fail should be recorded with an exception event and `ERROR` status.
- Redirects or expected business responses are not automatically errors.
- If a fallback recovers successfully, the attempt span may error while the overall business span can still succeed.

When the agent already records status and exceptions per conventions, avoid duplicating the same data with custom code. If the application catches exceptions and returns a controlled response, verify that the server span reflects the final response accurately.

## 12. Timeouts, Retries, and Cancellation on HTTP Clients

HTTP clients can fail due to DNS, connection refused, TLS handshake, timeout, reset, or error responses. These cases should be distinguishable via span status, `error.type`, exception events, and client metrics.

Timeouts should be configured explicitly for connect, response/read, and total operation time. Never let clients wait indefinitely. For retries:

- Each HTTP attempt may produce its own client span if the library and instrumentation represent individual attempts.
- A business span wrapping the retry describes the final outcome.
- Record attempt count using a bounded attribute or event; do not place dynamic IDs in span names.
- If a retry ultimately succeeds, do not mark the overall business span `ERROR` solely because an earlier attempt failed.

With `WebClient`/WebFlux, cancellation can occur when the client disconnects or a publisher is canceled. Do not assume every cancellation is an HTTP failure; inspect terminal signals and request semantics.

## 13. Protecting Data in HTTP Telemetry

HTTP instrumentation may record method, route, status, peer, and certain URL attributes. Control header and body capture carefully:

- Do not capture `Authorization`, `Cookie`, `Set-Cookie`, API keys, or session tokens.
- Do not include sensitive query parameters in URL attributes.
- Do not use raw paths containing user IDs/order IDs as metric dimensions.
- Only capture headers on an allowlist that has undergone data classification.
- Do not log entire request/response bodies just for debugging without redaction.
- Do not copy baggage from untrusted clients into logs or metrics without validation.

If correlation by request ID is needed, use an approved attribute and consider cardinality; do not replace the trace ID with a request ID.

## 14. Verifying Server and Client Instrumentation

After enabling the agent, send a request through the application and inspect the trace in the backend:

1. Is there exactly one server span for the incoming request?
2. Does the server span have `SpanKind.SERVER`, method, route template, and appropriate status?
3. Does every downstream HTTP call have a corresponding client span?
4. Does the client span have `SpanKind.CLIENT`, peer address/port, and response status?
5. Is the Trace ID preserved across outbound requests and downstream server spans?
6. Does the parent span ID accurately reflect the hierarchy across server, business, and client spans?
7. Are `http.server.request.duration` and `http.client.request.duration` metrics present?
8. Do metrics use seconds as the unit and attributes with reasonable cardinality?
9. Are failed, timed-out, and retried requests represented accurately across attempts and the end-to-end operation?
10. Are any spans or metrics duplicated due to manual instrumentation?

For Spring MVC, test both a synchronous request and an error response. For WebFlux, test requests with `publishOn`/`subscribeOn`, cancellation, and downstream `WebClient` calls. For client libraries, test success, timeout, and HTTP error responses.

## 15. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| No server span | Agent not loaded or server/framework unsupported | Check agent startup, version, and instrumentation compatibility |
| Server span present but client span missing | HTTP client library not instrumented or disabled | Check client type, dependencies, and agent configuration |
| Two server spans for one request | Agent and manual filter both creating spans | Choose one owner for server spans |
| Two client spans for one call | Agent and manual interceptor both instrumenting | Remove duplicate instrumentation |
| Trace split downstream | `traceparent` not injected/extracted or proxy stripping headers | Inspect propagators and headers at each hop |
| High route cardinality | Recording raw path instead of route template | Use normalized `http.route` |
| Latency metric doubled | Multiple instrumentations or export paths recording | Compare Resource, scope, metric stream, and pipeline |
| Server 4xx reported as internal error | Conflating validation rejection with server failure | Check HTTP semantic conventions and response semantics |
| WebFlux loses context after scheduler switch | Reactor/OTel context bridge inactive | Check agent integration and context propagation |
| Logs not correlated with HTTP span | Context not activated in callbacks or async tasks | Check propagation and logging integration |

## 16. Deployment Workflow for Spring Boot

1. Identify the server stack: Spring MVC/Servlet or Spring WebFlux/Reactor Netty.
2. List actual HTTP clients: `RestTemplate`, `RestClient`, `WebClient`, JDK, or third-party clients.
3. Verify the exact Java Agent version provides compatible instrumentation.
4. Enable the agent and configure `service.name`, OTLP endpoint, protocol, and propagators.
5. Send a test request and confirm the server span appears once.
6. Call downstream and confirm the client span and trace context propagation.
7. Verify HTTP server/client metrics against semantic conventions.
8. Add custom business spans only for business steps not yet represented.
9. Handle status, exceptions, timeouts, retries, and cancellation based on actual outcomes.
10. Check route cardinality, sensitive headers, and duplicate instrumentation.
11. Verify data at the Collector and backend before broad rollout.

In `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, HTTP server spans show how requests enter the application; HTTP client spans show which services the application depends on and how long it waits; HTTP metrics show traffic and latency distributions over time. When the Java Agent instruments the Spring Boot stack accurately, semantic conventions are applied consistently, and propagation carries trace context across every hop, operations teams can trace requests across services without recreating existing spans.
