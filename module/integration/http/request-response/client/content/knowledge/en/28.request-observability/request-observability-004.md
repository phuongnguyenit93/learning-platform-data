# Propagating `traceparent`, Correlation ID, and Context Across Calls

A `POST /api/orders` request enters Orders Service, calls Inventory to reserve stock and Payment to process payment, and receives a `503` from Inventory on the first call. If each service only logs “HTTP 503”, it is very hard to answer: which calls belong to the same user request, which branch was slow, which attempt failed, and whether context was lost when crossing to an asynchronous worker? **Distributed tracing** and **correlation IDs** stitch these events into a verifiable flow.

Within the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module — designing reliable HTTP clients for integration applications, from URIs/headers/methods/responses to authentication, timeouts, retries, connection management, error handling, observability, and testing abnormal networks — this lesson belongs to the **Request Observability** chapter and focuses on **propagating `traceparent`, correlation ID, and context across calls**. The emphasis is on **outbound HTTP client** behavior: linking the current span to the downstream span, preserving correlation IDs per contract, and diagnosing properly when async or retries occur.

> **Principle:** `traceparent` establishes tracing relationships; correlation ID is a contract-specific identifier; `tracestate` and `baggage` have distinct semantics. Never concatenate strings manually to build `traceparent`, never treat client-sent metadata as authorization, never let context drop across thread or reactive boundaries, and never write secrets or PII into traces or logs.

Hostnames like `orders.example` and `inventory.example`, IDs, and payloads are illustrative. Examples mainly apply to Java 17+/21, Spring Framework 6.1+/WebFlux, and the OpenTelemetry Java API; exact configuration depends on actual versions.

## 1. What Does an Orders → Inventory → Payment Flow Need to Observe?

~~~mermaid
sequenceDiagram
    participant U as API caller
    participant O as Orders
    participant I as Inventory
    participant P as Payment
    U->>O: POST /api/orders
    Note over O: SERVER span, trace T
    O->>I: GET /stocks, client span A, trace T
    Note over I: SERVER span, parent A
    I-->>O: 503
    O->>I: Retry GET, client span B, trace T
    Note over I: SERVER span, parent B
    I-->>O: 200
    O->>P: POST /payments, client span C, trace T
    Note over P: SERVER span, parent C
    P-->>O: 201
    O-->>U: 201
~~~

### 1.1. Three Different Questions

| Question | Mechanism | Expected outcome |
| --- | --- | --- |
| Do spans belong to the same distributed trace? | `trace-id` | Orders/Inventory/Payment share the same trace ID |
| Which span is the parent of the downstream span? | `parent-id` in `traceparent` | Inventory SERVER span has Orders CLIENT span as parent |
| Is this the same logical business operation? | `X-Correlation-ID` per contract | Logs across systems share the same correlation ID |

Trace IDs can support log/trace lookup. Correlation IDs can exist independently, especially with middleware lacking trace support, third-party partners, or customer support requests. Both values may be designed identically in one system, yet they **are not automatically synonymous**.

### 1.2. Signs That Context Broke

~~~text
Orders SERVER span: trace A
  + Inventory HTTP CLIENT span: trace A

Inventory SERVER span: trace B (new root)
  + Inventory DB span: trace B
~~~

The backend sees two separate traces and cannot reliably infer parent–child links from hostname and timestamps alone. Sharing a correlation ID in logs helps narrow the search, but does not replace extracting and injecting distributed trace context.

## 2. Trace, Span, `traceparent`, and Correlation ID

- **Trace**: directed graph of related operations within a workflow.
- **Span**: an operation with start/end timestamps, status, attributes, events, parent, or links.
- **Trace ID**: trace-wide identifier; in W3C v00 it is 16 bytes, 32 hex characters.
- **Span ID**: single-span identifier; 8 bytes, 16 hex characters.
- **Parent span**: the operation that triggered the current operation. Downstream spans attach to the graph via parent ID.
- **Span links**: link operations lacking a single parent–child relationship, such as batch/fan-in or messaging.
- **Correlation ID**: a stable identifier scoped to an agreed application/business boundary, not mandated by W3C.

~~~text
Trace T
Orders SERVER span S1
  + Inventory CLIENT attempt 1 span S2
       + Inventory SERVER span S3
  + Inventory CLIENT attempt 2 span S4
       + Inventory SERVER span S5
  + Payment CLIENT span S6
       + Payment SERVER span S7
~~~

All spans above share the **same trace ID**, yet have **distinct span IDs**. Never reuse one span ID across all hops.

### 2.1. Common IDs Table

| ID / header | Scope | Changes across hops? |
| --- | --- | --- |
| Trace ID | Distributed trace | Usually preserved when propagation works |
| Span ID | One span | Yes, one ID per span |
| Parent ID in outgoing `traceparent` | Span ID of current outbound operation | Yes, per client span |
| `X-Correlation-ID` | Logical operation | Usually preserved per contract |
| `X-Request-ID` if defined per hop | One HTTP request/hop | May change at every hop |
| Order ID / payment ID | Business resource | Not a tracing credential or ID |

Define the scope and ownership of every header clearly. Do not let one team treat `X-Request-ID` as workflow-wide while another regenerates it at every hop without a shared contract.

## 3. W3C Trace Context: `traceparent` Format

[W3C Trace Context](https://www.w3.org/TR/trace-context/) standardizes `traceparent` and `tracestate`:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendorname=opaque
~~~

### 3.1. Four Components of Version `00`

~~~text
traceparent = version - trace-id - parent-id - trace-flags
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
│  │                                │                │
│  │                                │                + flags
│  │                                + parent-id (16 hex)
│  + trace-id (32 hex)
+ version (2 hex)
~~~

| Field | Size | Illustrative value |
| --- | --- | --- |
| `version` | 2 hex | `00` |
| `trace-id` | 32 hex / 16 bytes, not all zeros | `4bf92f3577b34da6a3ce929d0e0e4736` |
| `parent-id` | 16 hex / 8 bytes, not all zeros | `00f067aa0ba902b7` |
| `trace-flags` | 2 hex | `01` (sampled bit enabled) |

For **version `00`**, the header has exactly **55 ASCII characters**, including three hyphens. `ff` is an invalid version. Future versions define forward-compatibility rules; do not replace a W3C-compliant SDK parser with a rigid single-version regex.

### 3.2. Preserve `trace-id`, Update `parent-id` for Each Client Span

Orders creates a CLIENT span to call Inventory; the propagator sends:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-7e64123af8a12345-01
~~~

Inventory extracts it and starts a **new** SERVER span sharing the same trace ID with remote parent span ID `7e64123af8a12345`. When Orders then calls Payment, the outgoing `parent-id` is normally the span ID of the **new Payment CLIENT span**, not the one used for Inventory.

### 3.3. The Sampling Flag Does Not Guarantee Export

`01` in the example indicates the sampled bit is on; `00` indicates it is off. This signals a sampling decision, not a guarantee that every span will appear in the backend. SDK samplers, collectors, exporters, storage policies, and trust boundaries also determine the outcome. Do not let an Internet client force unbounded trace ingestion simply by setting this flag.

### 3.4. Invalid `traceparent`

~~~http
traceparent: 00-00000000000000000000000000000000-00f067aa0ba902b7-01
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-0000000000000000-01
traceparent: not-a-traceparent
~~~

W3C requires ignoring an invalid `traceparent`. Inbound instrumentation may start a new root trace; **never turn a malformed tracing header into an authentication failure**, crash the business request, or patch it into a fabricated ID. Bound header length/count at the gateway and let a standard propagator parse it.

### 3.5. Header Names Are Case-Insensitive

Lowercase `traceparent` is recommended when sending; HTTP receivers must treat header names case-insensitively. Do not use header casing to classify callers as trusted or untrusted.

## 4. `tracestate`: Tracing Vendor Data

`tracestate` carries vendor-formatted metadata per W3C grammar to support vendors, sampling, and interoperability:

~~~http
tracestate: vendor1=stateA,vendor2=stateB
~~~

It is **not** a place for bearer tokens, user emails, raw request JSON, or arbitrary business data. Propagators update only the vendor's own entry and preserve eligible entries according to the specification's ordering and size rules. Never `split(",")` and reorder or overwrite arbitrarily.

When `traceparent` is invalid, handle `tracestate` consistently with W3C instead of keeping orphaned vendor metadata attached to a brand-new trace. When migrating between B3/Jaeger/W3C, configure a compatible propagator set and test that one inbound request does not spawn two root traces because different layers use different headers.

## 5. `baggage`: Separately Propagated Application Context

[W3C Baggage](https://www.w3.org/TR/baggage/) enables propagating metadata pairs in a separate header:

~~~http
baggage: feature-variant=control,region=apac
~~~

`baggage` is **independent** of `traceparent` and `tracestate`. It can carry non-sensitive metadata, yet must **never** be used for authorization, determining permitted tenants, or carrying credentials. At trust boundaries, callers can inject arbitrary values.

| Data | Should it go in baggage? | Reason |
| --- | --- | --- |
| Non-sensitive feature cohort | Allowed if policy permits | Helps workflow analysis |
| Coarse region `apac` | Allowed | Does not directly identify users |
| Email, phone, customer name | **No** | PII spreads easily across services |
| Bearer token, API key, cookie | **No** | Credential leakage |
| Payment card or full payload body | **No** | Sensitive data, oversized |
| User-supplied tenant ID | **Never** use as principal | Easily spoofed |
| Arbitrary HTTP headers | **No** by default | Injection, header bloat / metadata leak |

Bound the number of baggage entries, total bytes, and allowlisted keys. An SDK can propagate keys across every outbound call; when calling partners outside your trust domain, enforce a **strip/filter baggage** policy rather than scrubbing only `Authorization`. W3C Baggage specifies interoperability expectations, yet a service can enforce tighter security rules on what it generates and emits.

## 6. Correlation ID: Contract-Defined Identifier for a Logical Operation

There is no mandatory W3C format for `X-Correlation-ID`. Organizations may use `X-Request-ID`, `X-Correlation-ID`, or a custom convention. In this lesson:

~~~http
X-Correlation-ID: req-3f27a91e58
~~~

### 6.1. Correlation ID Lifecycle

1. **Inbound:** accept an ID from authorized callers per policy, checking format/length; generate a new one if absent or invalid.
2. **In-process:** store the ID in request/workflow context alongside logging context.
3. **Outbound:** forward the ID to dependencies whose contract accepts it.
4. **Retry:** keep the same ID across a logical operation; do not generate a fresh ID per attempt unless the contract specifies per-hop IDs.
5. **Response:** may echo the ID to support troubleshooting; never treat it as proof of caller authorization.
6. **Async/background:** pass the ID to workers or message metadata per policy so it is not lost after the HTTP request ends.

### 6.2. Validating Inbound Strings and Generating Internal IDs

Suppose the API allows ASCII `A–Z a–z 0–9 _ -` with length 1–64:

~~~java
import java.util.UUID;
import java.util.regex.Pattern;

public final class CorrelationIds {
    private static final Pattern SAFE =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private CorrelationIds() {}

    public static String select(String incoming) {
        if (incoming != null && SAFE.matcher(incoming).matches()) {
            return incoming;
        }
        return "req-" + UUID.randomUUID();
    }
}
~~~

This is an **application contract**, not a `traceparent` parser. If public inbound inputs are exposed to spoofing (an attacker reusing another user's ID to pollute logs), a stricter policy is **always generating a trusted internal correlation ID** while recording the validated incoming value separately as `externalRequestId`. If issued by a trusted ingress gateway, it may be accepted under an explicit trust policy. Never allow CR/LF/tab/control characters, to prevent log forging.

### 6.3. Do Not Turn a Correlation ID into a Trace ID

~~~text
X-Correlation-ID: req-3f27a91e58
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Both values have distinct syntax and purposes. To search logs by trace ID, extract `Span.current().getSpanContext().getTraceId()` or use the trace field populated by tracing/SLF4J instrumentation; do not alter correlation ID formatting. You can log **both** fields together for quick lookups.

### 6.4. Stable ID Across Retries

~~~text
Logical operation create-order
  correlationId = req-3f27a91e58
    + Inventory attempt 1: correlationId preserved, CLIENT span A
    + Inventory attempt 2: correlationId preserved, CLIENT span B
    + Payment attempt 1: correlationId preserved, CLIENT span C
~~~

To distinguish attempts, add low-cardinality attributes/events like `attempt=1/2` on the span. Never generate a new correlation ID per attempt, which hides that attempts belong to the same operation.

## 7. Propagation Model: Extract, Scope, Inject

~~~mermaid
flowchart LR
    A["HTTP inbound headers"] --> B["W3C extract"]
    B --> C["SERVER span + active context"]
    C --> D["HTTP CLIENT span"]
    D --> E["Propagator inject"]
    E --> F["HTTP outbound headers"]
    F --> G["Downstream extract"]
    G --> H["Downstream SERVER span"]
~~~

| Boundary | Required action | If wrong |
| --- | --- | --- |
| Inbound HTTP → server | Extract W3C, authenticate caller, select correlation ID | Every service starts a new root |
| Server span → business method | Keep span/context active | Method logs lack trace ID |
| Business → outbound HTTP | Start CLIENT span and inject headers | Downstream trace splits |
| Thread/Executor boundary | Capture and restore context with `Scope` | Parent lost on thread hop |
| Reactor/WebFlux boundary | Propagate context per subscription | Reads stale `ThreadLocal` from another thread |
| Retry/redirect | Separate logical operation and per-attempt spans | Only one attempt visible or wrong parent |
| Downstream ingress | Extract context and create SERVER span | Parent/trace ID mismatch |
| Export/log backend | Correlate trace IDs and spans | Correct headers yet traces never appear |

**Extract** pulls a distributed context from an inbound carrier; **inject** serializes the current context into an outbound carrier. APIs such as OpenTelemetry `TextMapPropagator` handle header grammar, formatting, and compatibility. Never copy inbound `traceparent` verbatim onto all outbound calls: that fails to set `parent-id` to the active **CLIENT span**.

### 7.1. Propagation Does Not Automatically Mean “Exported”

A valid `traceparent` can traverse the system even if sampling or the exporter records zero spans. Conversely, instrumentation can record internal spans locally yet fail to inject headers if the propagator/HTTP client is unconfigured. When debugging, check **three independent pieces of evidence**:

- Outbound request headers actually contain a valid `traceparent`.
- Downstream SERVER span carries the matching trace ID and parent span ID.
- SDK/collector/exporter has a working path to the backend under sampling and retention policies.

## 8. Trust Boundaries When Receiving Trace Headers

Inbound `traceparent`, `tracestate`, `baggage`, and `X-Correlation-ID` are **untrusted network inputs**, not trust signals. Passing HTTPS/mTLS validates transport identity under those controls—it does not verify that tracing metadata can grant privileges.

### 8.1. Illustrative Ingress Policies

~~~text
trusted service mesh ingress:
  Accept valid W3C propagation under size/grammar rules
  Honor or re-evaluate sampling based on local policy
  Accept approved correlation ID format
  Strip/allowlist baggage by trust domain

public internet ingress:
  Validate or regenerate correlation ID
  Parse W3C; reject malformed tracing context as tracing metadata
  May restart trace at trust boundary under security policy
  Do not use baggage as authenticated user identity
  Never copy arbitrary headers into logs
~~~

If policy intentionally restarts the trace at a boundary, you can record a **span link** or internal audit mapping to the external trace ID; never silently claim parent continuity was preserved. When restarting, downstream trace IDs differ intentionally and must be documented.

### 8.2. Attack Vectors and Defenses

| Data | Risk | Control |
| --- | --- | --- |
| Caller-chosen trace ID | Log correlation spoofing, cross-request linking | Trust policy, validation, rotate/restart when needed |
| Sampled flag | Sampling/storage cost abuse | Local/parent-based sampler policy and rate limits |
| Oversized `tracestate` | Header bloat / parser CPU | Header size limits + standards-compliant parser |
| Baggage with tokens/PII | Leakage to downstream vendors | Allowlist/strip on egress |
| Correlation ID with CR/LF | Log forging / header injection | Regex/length/canonical validation |
| Raw URL/query in spans | Secret exposure or high cardinality | Sanitization, route templates |
| Arbitrary remote span tags | High-cardinality metrics and log injection | SDK attribute limits, value filters |

Propagating trace context is **not** propagating `Authorization`, CSRF tokens, tenant ACLs, or user principals. All authorization and ownership checks remain the responsibility of auth layers and servers.

## 9. Prefer Supported Instrumentation Before Writing Custom Header Code

Three common approaches:

| Approach | When appropriate | Watch out for |
| --- | --- | --- |
| Spring Boot/Micrometer Tracing auto-config | Spring Boot apps with Actuator/tracing bridge | Inject auto-configured `RestClient.Builder`/`WebClient.Builder` |
| OpenTelemetry Java agent or library instrumentation | Mixed HTTP frameworks/clients, minimal boilerplate | Verify agent version, semconv, duplicate spans |
| Manual OpenTelemetry API | Custom clients, custom carriers, fine-grained control | Manually create CLIENT span, inject at right time, end span cleanly |

**Prefer supported instrumentation.** If you run the Java agent instrumenting `HttpClient` while also manually creating `SpanKind.CLIENT` and injecting headers, you can get duplicate client spans, overwritten tags, or confusing parent links. When auto-instrumentation is active, only add contract-defined correlation IDs and genuinely meaningful custom business spans.

### 9.1. Signs Auto-Instrumentation Is Working

- SERVER span created when request arrives at Orders.
- CLIENT span created when Orders calls Inventory.
- Outbound request carries W3C `traceparent`.
- Inventory creates a SERVER span with the same trace ID and remote parent matching the CLIENT span.
- Spans carry distinct `service.name` values.
- Logs correlate accurately without exposing sensitive data.

Seeing `X-Correlation-ID` on requests without a client span does not mean trace propagation is working.

## 10. JDK `HttpClient`: Manual OpenTelemetry Context Injection

JDK `java.net.http.HttpClient` does not automatically ensure trace propagation just because a request carries `Accept` or uses HTTP/2. Without a Java agent or library instrumentation, the application can create a CLIENT span and inject context via `OpenTelemetry.getPropagators().getTextMapPropagator()`.

### 10.1. Example Calling Inventory

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.regex.Pattern;

public final class TracedInventoryClient {
    private static final Pattern SKU =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private final HttpClient client;
    private final OpenTelemetry telemetry;
    private final Tracer tracer;

    public TracedInventoryClient(
            HttpClient client, OpenTelemetry telemetry) {
        this.client = client;
        this.telemetry = telemetry;
        this.tracer = telemetry.getTracer("orders.inventory-client");
    }

    public HttpResponse<String> getStock(
            String sku, String correlationId)
            throws IOException, InterruptedException {

        if (sku == null || !SKU.matcher(sku).matches()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (correlationId == null
                || !correlationId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid correlation ID");
        }

        URI uri = URI.create(
                "https://inventory.example/api/stocks/" + sku);

        Span span = tracer.spanBuilder("GET inventory stock")
                .setSpanKind(SpanKind.CLIENT)
                .startSpan();

        span.setAttribute("http.request.method", "GET");
        span.setAttribute("server.address", "inventory.example");

        try (Scope scope = span.makeCurrent()) {
            HttpRequest.Builder builder =
                    HttpRequest.newBuilder(uri)
                            .timeout(Duration.ofSeconds(3))
                            .GET();

            telemetry.getPropagators()
                    .getTextMapPropagator()
                    .inject(
                            Context.current(),
                            builder,
                            (carrier, key, value) ->
                                    carrier.setHeader(key, value));

            builder.setHeader(
                    "X-Correlation-ID", correlationId);

            HttpResponse<String> response = client.send(
                    builder.build(),
                    HttpResponse.BodyHandlers.ofString());

            span.setAttribute(
                    "http.response.status_code",
                    response.statusCode());
            if (response.statusCode() >= 400) {
                span.setStatus(StatusCode.ERROR);
            }
            return response;
        } catch (IOException | InterruptedException failure) {
            span.recordException(failure);
            span.setStatus(StatusCode.ERROR);
            if (failure instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            throw failure;
        } finally {
            span.end();
        }
    }
}
~~~

**Preconditions to run:** `OpenTelemetry` must have a configured SDK/tracer provider and a `TextMapPropagator` supporting W3C Trace Context; using a no-op API/propagator will not emit expected spans or headers. This sample creates **one span per `send` call** and uses `BodyHandlers.ofString` so the body is read before the method returns. Production clients still need TLS, redirect, timeout, response size, and URI allowlist controls.

### 10.2. Why Inject After Starting the Span?

~~~text
Inbound SERVER span made current
  ↓
start CLIENT span for GET Inventory
  ↓
makeCurrent(CLIENT span)
  ↓
propagator.inject(Context.current(), request builder)
  ↓
send HTTP request
  ↓
record status/error, end CLIENT span
~~~

If you inject **before** starting the CLIENT span, the outgoing `parent-id` points to Orders SERVER span instead of Inventory CLIENT span, omitting one level from the downstream hierarchy. Copying the inbound `traceparent` verbatim causes the same problem.

### 10.3. Do Not Overwrite Automatic Headers

If the OpenTelemetry Java agent already instruments JDK `HttpClient`, the manual code above can produce **duplicate spans** or inconsistent `traceparent` overwrites. Pick one owner for HTTP client instrumentation; when auto-instrumentation is active, call the client normally and only add `X-Correlation-ID` per business contract. Never add a second filter “just to be sure `traceparent` is there”.

### 10.4. For Streaming Bodies, Span End Timing Needs a Contract

`BodyHandlers.ofInputStream()` returns headers before the body is fully consumed. HTTP client instrumentation may end the span after headers or after partial/full body processing depending on implementation; [OpenTelemetry HTTP semconv](https://opentelemetry.io/docs/specs/semconv/http/http-spans/) permits this difference by contract. If you wrap a **manual business span** around the whole download, end it only when the body is read/closed or fails; do not force an “HTTP CLIENT span must wait until EOF” rule on every instrumented HTTP engine.

Always guarantee closing response bodies on both success and failure branches. A leaked HTTP connection causes pool starvation, and ending a span does not close sockets or streams.

## 11. Spring Boot: Using Auto-Configured `RestClient` and `WebClient`

In Spring Boot with tracing dependencies and `ObservationRegistry`/Micrometer Tracing wired to propagators, the least error-prone approach is injecting the Boot-configured `RestClient.Builder` or `WebClient.Builder`. Per [Spring Boot Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html), instantiating `RestClient`/`WebClient` outside configured builders can prevent automatic trace propagation.

### 11.1. `RestClient` from Injected Builder

~~~java
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public final class InventoryGateway {
    private final RestClient client;

    public InventoryGateway(RestClient.Builder builder) {
        this.client = builder
                .baseUrl("https://inventory.example")
                .build();
    }

    public StockDto readStock(
            String sku, String correlationId) {
        return client.get()
                .uri("/api/stocks/{sku}", sku)
                .header("X-Correlation-ID", correlationId)
                .retrieve()
                .body(StockDto.class);
    }
}
~~~

`StockDto` is an application DTO. Validate `sku` and `correlationId` before calling. `RestClient.Builder` here must actually be processed by Spring Boot tracing auto-configuration; having only Spring Framework dependencies without an `ObservationRegistry` or tracing bridge does not provide W3C propagation.

### 11.2. `WebClient` from Injected Builder

~~~java
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Component
public final class InventoryReactiveGateway {
    private final WebClient client;

    public InventoryReactiveGateway(WebClient.Builder builder) {
        this.client = builder
                .baseUrl("https://inventory.example")
                .build();
    }

    public Mono<StockDto> readStock(
            String sku, String correlationId) {
        return client.get()
                .uri("/api/stocks/{sku}", sku)
                .header("X-Correlation-ID", correlationId)
                .retrieve()
                .bodyToMono(StockDto.class);
    }
}
~~~

This is the client API pattern; to invoke `readStock` in a reactive pipeline, pass the request's `correlationId` consistently or read it from Reactor Context as shown later. **Never** rely on a mutable singleton `currentCorrelationId` field.

### 11.3. `ObservationRegistry` Differs from an Exporter

Spring Framework requires `ObservationRegistry` for `RestClient`/`WebClient` to create observations. Having observations **does not mean** traces are exported: end-to-end tracing requires a tracing handler/bridge, tracer SDK, propagator, exporter/collector, and proper sampling. Spring Boot supports auto-configured builders; when constructing clients manually, wire it explicitly:

~~~java
RestClient restClient = RestClient.builder()
        .observationRegistry(observationRegistry)
        .baseUrl("https://inventory.example")
        .build();

WebClient webClient = WebClient.builder()
        .observationRegistry(observationRegistry)
        .baseUrl("https://inventory.example")
        .build();
~~~

`observationRegistry` is a system-configured bean, not a fresh registry created per request. When using Boot's auto-configured builder, do not needlessly replace it with an unconfigured builder just to set `baseUrl`.

### 11.4. What Spring Does Not Automatically Do for You

- Does not automatically supply a contract-compliant `X-Correlation-ID` unless configured by the application.
- Does not turn user-supplied `baggage` into authorized data.
- Does not automatically preserve context across custom `Executor`s, thread pools, disabled Reactor bridges, or uninstrumented custom callbacks.
- Does not enforce outbound SSRF/redirect/TLS policies merely because tracing headers were injected.
- Does not guarantee backend ingestion if sampler or exporter configuration is wrong.

## 12. Passing Correlation IDs in Blocking `RestClient`

The easiest pattern to audit: pass `correlationId` into the method as an **explicit parameter** validated at ingress:

~~~java
StockDto readStock(String sku, String correlationId) {
    return client.get()
            .uri("/api/stocks/{sku}", sku)
            .header("X-Correlation-ID", correlationId)
            .retrieve()
            .body(StockDto.class);
}
~~~

When architecture calls for an interceptor attaching the ID automatically, ensure it reads from the **active request scope** rather than a global field. Illustrative structure:

~~~java
ClientHttpRequestInterceptor correlationInterceptor =
        (request, body, execution) -> {
            String id = CorrelationContext.requireCurrent();
            request.getHeaders().set("X-Correlation-ID", id);
            return execution.execute(request, body);
        };
~~~

`CorrelationContext.requireCurrent()` is an application-implemented blocking request-scope abstraction, **not a built-in Spring API**. If backed by `ThreadLocal`/MDC, restore/clear in `finally` and audit every thread handoff. Never trust `CorrelationContext` not to retain request A's ID when processing request B on a reused worker thread.

### 12.1. When Should You Avoid a Global Interceptor?

If a service calls multiple dependencies and only one is permitted to receive `X-Correlation-ID`, a global interceptor across all `RestClient`s can leak metadata to other hosts. Configure per-dependency clients with separate outbound policies or pass explicit headers per operation.

## 13. Spring WebFlux: Reactor Context Is Not `ThreadLocal`

In blocking Spring MVC, a request generally runs on one thread during a handling slice; MDC or OTel current context can live in a properly scoped `ThreadLocal`. With `WebClient`/Reactor, execution can switch threads across `publishOn`, `subscribeOn`, callbacks, and async schedulers. **Reactor Context is bound to the subscription**, not tied to any single thread.

### 13.1. Passing Correlation ID via Reactor Context

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveStockService {
    public static final String CORRELATION_KEY = "correlation.id";

    private final WebClient inventory;

    public ReactiveStockService(WebClient inventory) {
        this.inventory = inventory;
    }

    public Mono<StockDto> getStock(String sku) {
        return Mono.deferContextual(view -> {
            String correlationId = view.get(CORRELATION_KEY);
            return inventory.get()
                    .uri("/api/stocks/{sku}", sku)
                    .header("X-Correlation-ID", correlationId)
                    .retrieve()
                    .bodyToMono(StockDto.class);
        });
    }
}
~~~

Caller attaches the ID to the subscription:

~~~java
String id = CorrelationIds.select(inboundCorrelationId);
Mono<StockDto> operation = stockService.getStock("SKU-42")
        .contextWrite(ctx -> ctx.put(
                ReactiveStockService.CORRELATION_KEY, id));
~~~

When `operation` is subscribed to, `deferContextual` reads the ID from that specific subscription's Reactor Context. It is never stored in a field on the `ReactiveStockService` singleton. `view.get` throws if the key is missing—this is the example's **fail-closed policy**; production can use an ingress filter that generates the ID and populates context at the boundary.

### 13.2. A Common Event-Loop Anti-Pattern

~~~java
// Error-prone if MDC here does not belong to the active subscription.
String id = org.slf4j.MDC.get("correlationId");
return webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .header("X-Correlation-ID", id)
        .retrieve()
        .bodyToMono(StockDto.class);
~~~

If Reactor Context ↔ `ThreadLocal` bridging is not configured and tested, `MDC.get` can return `null` or another request's ID. Do not trust local tests running on a single thread. Use framework-supported context propagation or explicit Reactor Context.

### 13.3. Do Not Copy Every Context Value into HTTP Headers

Reactor Context may hold principals, security contexts, transaction metadata, logging values, and tracing contexts. Never serialize the entire Reactor Context into `baggage` or custom headers. Only inject **policy-approved headers**, and use a dedicated propagator for W3C tracing context.

## 14. Manual OpenTelemetry Injection on `WebClient` Without Auto-Instrumentation

Some applications customize HTTP instrumentation completely and call the OpenTelemetry API directly. In that case, you need the **subscription's current OpenTelemetry context**, not an arbitrary `Context.current()` call on a Reactor event loop.

### 14.1. Illustrative Filter Using Explicitly Attached Context

~~~java
import io.opentelemetry.context.propagation.TextMapPropagator;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import reactor.core.publisher.Mono;

public final class OTelWebClientFilters {
    public static final String OTEL_CONTEXT_KEY =
            "otel.context";

    private OTelWebClientFilters() {}

    public static ExchangeFilterFunction inject(
            TextMapPropagator propagator) {

        return (request, next) -> Mono.deferContextual(view -> {
            if (!view.hasKey(OTEL_CONTEXT_KEY)) {
                // Illustrative policy: do not guess parent context.
                return next.exchange(request);
            }

            io.opentelemetry.context.Context otelContext =
                    view.get(OTEL_CONTEXT_KEY);
            ClientRequest.Builder builder =
                    ClientRequest.from(request);

            builder.headers(headers ->
                    propagator.inject(
                            otelContext,
                            headers,
                            (carrier, key, value) ->
                                    carrier.set(key, value)));

            return next.exchange(builder.build());
        });
    }
}
~~~

Caller attaches the operation's context:

~~~java
io.opentelemetry.context.Context captured =
        io.opentelemetry.context.Context.current();

Mono<StockDto> call = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .bodyToMono(StockDto.class)
        .contextWrite(ctx -> ctx.put(
                OTelWebClientFilters.OTEL_CONTEXT_KEY,
                captured));
~~~

**Very important limitation:** this filter only **injects an already-supplied context**; it **does not create an HTTP CLIENT span**. If `captured` holds only the inbound SERVER span, outgoing headers will cite the SERVER span directly as parent, skipping the client span. For a complete trace, the request-owning instrumentation must start a CLIENT span per subscription/attempt, inject the **CLIENT span's** context, and end the span with the request lifecycle. In Spring Boot apps already using Micrometer/OTel instrumentation, **do not install this filter**, to avoid double injection; this example is strictly for custom instrumentation with clear owners and scopes.

### 14.2. Anti-Pattern: Starting a Span and Ending It Before Subscribe

~~~java
// WRONG for a lazy reactive pipeline:
Span span = tracer.spanBuilder("call inventory")
        .setSpanKind(SpanKind.CLIENT)
        .startSpan();
try (Scope scope = span.makeCurrent()) {
    return webClient.get()
            .uri("/api/stocks/{sku}", sku)
            .retrieve()
            .bodyToMono(StockDto.class);
} finally {
    span.end(); // May end before the HTTP request even begins!
}
~~~

Reactor publishers are usually **lazy**. This snippet only constructs the `Mono`, whereas HTTP I/O runs later on subscription—potentially on another thread. For custom spans, use instrumentation integrated with the Reactor subscription lifecycle, context propagation hooks, or operators like `usingWhen`/`doFinally` carefully reviewed to end at the right time and release resources. Never copy-paste blocking `try/finally` blocks around reactive construction.

### 14.3. When to Remove Manual Filters

- The Spring Boot builder already uses Micrometer Tracing and client observations.
- The OpenTelemetry Java agent already instruments the HTTP engine.
- Another library already injects W3C/B3 and manages client spans.
- The team has no tests covering span parents, cancellation, and retries.

In those cases, fix the existing instrumentation config instead of stacking a second propagator to mask the issue.

## 15. Thread Pools, `CompletableFuture`, and Context Loss Across Thread Switches

OpenTelemetry Java `Context.current()` typically binds to the **running thread's** scope. A `CompletableFuture.supplyAsync(...)` switching to a worker thread does not automatically carry every `ThreadLocal` from the caller. Even if logs retain correlation ID via an explicit parameter, tracing parent context can be lost without capture/restore.

### 15.1. Anti-Pattern

~~~java
// Parent trace may be lost in the thread pool:
CompletableFuture<StockDto> future =
        CompletableFuture.supplyAsync(() ->
                inventoryGateway.readStock(
                        sku, correlationId), executor);
~~~

If HTTP instrumentation builds a CLIENT span from `Context.current()` on the worker, it may see a root/invalid context and start a disconnected trace.

### 15.2. Capture Before Submitting, Restore Inside Worker

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

CompletableFuture<StockDto> fetchAsync(
        String sku,
        String correlationId,
        Executor executor) {

    Context captured = Context.current();
    return CompletableFuture.supplyAsync(() -> {
        try (Scope scope = captured.makeCurrent()) {
            return inventoryGateway.readStock(
                    sku, correlationId);
        }
    }, executor);
}
~~~

The context is captured **when submitting the task**, and `Scope` is closed in the worker once business code completes. Reusing the `Executor` must never bleed task A's context into task B. Passing `correlationId` explicitly is independent of OTel context; both must be maintained properly.

### 15.3. Executor Wrapper Propagating Context for All Tasks

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.Executor;

public final class ContextAwareExecutor implements Executor {
    private final Executor delegate;

    public ContextAwareExecutor(Executor delegate) {
        this.delegate = delegate;
    }

    @Override
    public void execute(Runnable task) {
        Context captured = Context.current();
        delegate.execute(() -> {
            try (Scope scope = captured.makeCurrent()) {
                task.run();
            }
        });
    }
}
~~~

This wrapper only propagates **OpenTelemetry Context**; it does not propagate custom MDC, Spring `SecurityContext`, request-scoped Spring beans, or transaction context. For frameworks offering `ContextSnapshot`, `TaskDecorator`, or managed executors, prefer framework lifecycle primitives when multiple context types are needed. Never accidentally capture a security principal to execute background tasks after permissions/request expiration without an authorization model.

### 15.4. Java Virtual Threads Do Not Auto-Propagate Across Every Boundary

Virtual threads are a scheduling mechanism, not a distributed tracing protocol across threads or processes. When spawning tasks or virtual threads from another context, you still need to understand library/framework capture/restore behavior. Virtual threads have their own `ThreadLocal` behavior, yet **do not turn caller `ThreadLocal` state into HTTP headers**. Test context propagation on both platform threads and virtual threads if your module supports both.

### 15.5. Scheduled and Background Jobs

A job running hours after an HTTP response finishes usually should not keep the original HTTP request's parent span open. Instead:

- Start a new trace for the background execution with a **span link** to the originating trace.
- Use a stable workflow/correlation ID for logs and job metadata.
- Pass message propagation headers through configured queue carriers instead of copying all HTTP request headers.
- Enforce TTL, access control, and privacy for stored job contexts.

Never hold a `Scope` or SERVER span open waiting for a scheduled job to finish.

## 16. MDC, Structured Logs, and Trace Correlation

Traces capture relationships and timing; logs capture concrete events. To search logs by both trace ID and correlation ID, **include both in structured logs**:

~~~json
{
  "timestamp": "2026-12-11T10:12:30Z",
  "level": "WARN",
  "service": "orders",
  "dependency": "inventory",
  "operation": "getStock",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "7e64123af8a12345",
  "correlation_id": "req-3f27a91e58",
  "attempt": 1,
  "http_status": 503,
  "message": "Inventory request failed temporarily"
}
~~~

Timestamps, services, and IDs are illustrative fixtures only. Never include `Authorization`, API keys, raw request bodies, full URLs with query tokens, or user-identifying data.

### 16.1. MDC with Blocking Request Scope

~~~java
import org.slf4j.MDC;

void executeWithCorrelation(
        String correlationId, Runnable operation) {

    String previous = MDC.get("correlation_id");
    try {
        MDC.put("correlation_id", correlationId);
        operation.run();
    } finally {
        if (previous == null) {
            MDC.remove("correlation_id");
        } else {
            MDC.put("correlation_id", previous);
        }
    }
}
~~~

Because thread pools reuse threads, always **restore/remove in `finally`**. MDC does not automatically traverse `CompletableFuture` or all Reactor signals. Tracing frameworks may populate `traceId`/`spanId` into MDC via a bridge; before writing a custom MDC filter, verify whether the bridge already handles it to avoid duplicate fields or scoping bugs.

### 16.2. What Appears in Downstream Logs?

When the correlation ID propagates properly, Inventory logs:

~~~json
{
  "service": "inventory",
  "correlation_id": "req-3f27a91e58",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "936c2a1e23c23452",
  "message": "Stock cache lookup completed"
}
~~~

Inventory's `span_id` **differs** from Orders' `span_id`, whereas `trace_id` and `correlation_id` can match. The downstream SERVER span has `parentSpanId` pointing to Orders' CLIENT span under standard tracing.

### 16.3. Trace ID Is a Lookup Key, Not a Metric Dimension

Never add `trace_id`, `correlation_id`, `order_id`, or raw paths to Prometheus/Micrometer metric labels—that causes **cardinality explosion**. Keep IDs in access-controlled structured logs and traces, and use finite-cardinality dependency, operation, status-group, and route-template dimensions in metrics.

## 17. Retries, Redirects, and Asynchronous Callbacks

When an HTTP client retries after a timeout, 503, or redirect, one logical API call can generate **multiple network attempts**.

### 17.1. One Correlation ID, Multiple Client Spans

~~~text
Orders SERVER span S1, trace T
  + Inventory HTTP attempt 1 CLIENT span S2: 503
  + Inventory HTTP attempt 2 CLIENT span S3: 200
  + Payment HTTP attempt 1 CLIENT span S4: 201

correlation ID = req-3f27a91e58 for all valid attempts
~~~

Per OpenTelemetry HTTP semantic conventions, instrumentation capable of observing each resend should emit **one CLIENT span per network attempt**, optionally attaching `http.request.resend_count` on resends. If the library does not expose per-attempt hooks, it may create a top-level operation span per published contract; never emit both a top-level HTTP client span and duplicate per-attempt HTTP spans due to double instrumentation.

### 17.2. Retries from a Background Scheduler

When a retry is scheduled after the HTTP request handler returns:

- Capture context before handing off to the scheduler if the retry belongs to the same logical request.
- Never rely on `ThreadLocal` state present when the scheduler runs to guess a parent.
- If a retry executes hours later as a separate job, consider a new root + span link rather than keeping parent scopes alive indefinitely.
- Update attempt count and deadline; do not arbitrarily splice retries into unrelated traces.

### 17.3. Redirects and Context Propagation

Redirects can change origin, path, and port. Trace headers and correlation IDs are also **metadata that can leak** if forwarded automatically to unfamiliar hosts. Only follow redirects permitted by outbound security policy; re-evaluate credential scope, baggage, and trace/correlation headers on **every hop**. For third-party destinations, decide explicitly whether to send `traceparent` or start a new trace, and whether to retain internal correlation IDs or switch to partner request IDs.

### 17.4. Timeout Does Not Mean Downstream Ignored the Request

If Orders times out after Inventory already committed, the client trace may record a network error while Inventory's SERVER span records success. This aids investigating **ambiguous outcomes**; never treat trace span status as proof of transaction commit or rollback. Retrying non-idempotent operations requires an idempotency key and separate reconciliation.

## 18. HTTP Response Bodies, Streaming, and Ending Spans

An HTTP client span usually starts before request bytes are sent and ends after response headers arrive or an error occurs, per instrumentation semantics. The end timestamp may or may not include body deserialization/streaming; **do not assume every client span covers the exact same portion of the request lifecycle**.

| Client API | When business method typically completes | Key note |
| --- | --- | --- |
| JDK `BodyHandlers.ofString` | After entire body is read as `String` | Works cleanly with manual span wrapping `send` |
| JDK `BodyHandlers.ofInputStream` | Headers + `InputStream` ready; body read later | Library client span has its own contract; business download span may wrap body |
| Spring `RestClient` `retrieve().body(Dto.class)` | After deserialization | Observation may cover the exchange through decoding |
| Spring `WebClient` `Mono<T>` | When publisher is subscribed and completes/errors/cancels | Scope ties to reactive lifecycle, not `Mono` creation |
| Streaming `Flux<DataBuffer>` | Multiple chunks; cancellation can be early | Do not end custom business span prematurely; release buffers |

An outbound `HTTP 200` log written when headers arrive **does not mean the download stream completed**. If business needs require both time-to-first-byte and time-to-last-byte, use two clearly defined metrics/spans/events instead of violating HTTP semantic conventions to cram everything into one span.

### 18.1. Close Responses on Every Branch

Forgetting to close streams exhausts connection pools, and telemetry may also lose end/error details. In blocking code, use `try-with-resources`; in reactive code, handle completion, error, cancellation, and `DataBuffer` release per client contract. Tracing does not automatically clean up resources.

## 19. Instrumentation Conventions: Attributes, Status, and Sampling

[OpenTelemetry Semantic Conventions for HTTP spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/) define core attributes and behaviors for HTTP CLIENT and SERVER spans. Old and new attribute names can coexist depending on agent/SDK versions; some clients adopt stable conventions only via opt-in. **Pick one consistent convention for your deployment** rather than querying a mix of old and new names without documenting it.

### 19.1. Useful Attributes

| Common new attribute | Example | Note |
| --- | --- | --- |
| `http.request.method` | `GET` | HTTP method, low cardinality |
| `server.address` | `inventory.example` | Validated destination host alias |
| `server.port` | `443` | Target server port |
| `url.scheme` | `https` | Scheme used |
| `http.response.status_code` | `503` | HTTP response status if received |
| `http.request.resend_count` | `1` | Resend count per HTTP resend semantics |
| `error.type` | `timeout` / exception type | Error category; never raw message |
| `network.protocol.version` | `2` | HTTP protocol version when known |

**Caution:** `url.full`/`url.query` or raw paths can expose access tokens, emails, order IDs, and PII. Semantic conventions classify full URLs as high cardinality. Never enable default capture of raw URLs, request/response bodies, `Cookie`, `Authorization`, or queries. Use route templates, dependency aliases, and operation names for low-cardinality tags/metrics.

### 19.2. Span Status Does Not Replace Business Status

HTTP 503, connect timeout, and TLS handshake failure must remain distinguishable. If the client receives status `503`, record the HTTP response code and client error classification. If transport fails before any response, there should be no `http.response.status_code`; record the appropriate exception/error type. Never set `http.response.status_code=0` as if it were a valid HTTP status.

Each tracing SDK/HTTP instrumentation follows its own status rules; follow HTTP semconv and your actual client error contract rather than marking every 3xx response as `ERROR`. Most importantly, **trace span status does not prove whether a business transaction committed or rolled back**.

### 19.3. Sampling and “Missing Traces”

~~~text
Inbound traceparent sampled=01
  -> SDK sampler may record
  -> Exporter may fail or batch
  -> Collector may sample/filter
  -> Backend applies retention
~~~

Even with valid request headers, a span may not show up in the backend due to samplers, OTLP endpoints, TLS, queues, exporter backlogs, or retention. When verifying propagation, use a local in-memory span exporter or test collector with a controlled sampling policy; never demand 100% production sampling just to verify wiring.

### 19.4. Service/Resource Identity

Each service needs a useful, stable `service.name` in its OpenTelemetry Resource:

~~~text
service.name = orders
service.name = inventory
service.name = payment
~~~

If every process defaults to `unknown_service:java`, traces may propagate properly yet the UI cannot distinguish services. Never use pod names, user IDs, or random request IDs as `service.name`; use logical service names alongside Resource attributes (environment/namespace/instance) per observability policy.

## 20. Header Propagation Through Gateways, Proxies, and Trust Domains

Trace headers traverse multiple intermediaries:

~~~text
Browser
  -> CDN / API gateway
  -> Orders (SERVER span)
  -> forward proxy / service mesh
  -> Inventory (SERVER span)
  -> message broker / background worker (optional)
~~~

A gateway or proxy may:

- Forward W3C headers per policy.
- Intentionally start a new trace at a security boundary.
- Create its own span and inject a new `traceparent` whose `parent-id` is that span.
- Drop unsupported propagation formats or oversized headers.
- Strip `baggage`/`tracestate` per privacy policy.
- Generate its own `X-Request-ID` or preserve correlation ID per contract.

**You cannot inspect the browser request alone** to conclude what Inventory received; check every hop. Header names are case-insensitive, and proxies may canonicalize, add, or merge values; tracing SDKs must parse grammar correctly.

### 20.1. B3, W3C, and Migration

A legacy service might speak `X-B3-TraceId`/`X-B3-SpanId` while a newer service speaks `traceparent`. You can configure composite propagators during migration, provided you define:

1. Which format wins if an inbound request contains both with conflicting values.
2. Which formats outbound calls emit to which dependencies.
3. Which tracing/agent layer creates client spans, preventing double instrumentation.
4. Security/privacy rules for legacy baggage/tracestate.
5. Tests proving traces do not split into two separate roots.

Do not rely on a DIY regex converting B3 → W3C; use spec-compliant propagators.

### 20.2. Outbound Policies May Block Tracing Headers

Calls from Orders to internal Inventory may send W3C trace context and approved correlation IDs. Calls to an external Payment provider may follow a policy sending only a provider request ID, suppressing internal baggage and correlation. When deploying filters:

- Define **per-dependency header policies**.
- Never forward raw `Authorization`, cookies, PII, or business IDs just for debugging.
- On cross-origin redirects, re-evaluate destination and headers; never follow unallowlisted redirects automatically.
- Write negative tests verifying external hosts outside policy **receive zero** internal tracing metadata.

Never write a global interceptor copying `request.getHeaders()` from inbound requests to every outbound call.

### 20.3. Do Trace IDs Crossing Organizations Carry Risk?

Trace IDs are generally not treated as secrets, yet they remain identifiers capable of correlating activity across organizations. If both parties share IDs, apply matching retention and logging policies. Only send third parties headers justified by operational need and clear contracts—never treat propagated context as a channel for sensitive data.

## 21. Diagnostic Playbook When Traces Break

Symptom: Orders logs show trace ID `T` while Inventory logs show trace ID `U`, even though the request came from Orders.

### 21.1. Inspect Four Layers

- **Layer 1 — Outbound headers:** Capture at a fake receiver or test proxy: is there one valid `traceparent` with proper size and grammar? Is `X-Correlation-ID` present per contract?
- **Layer 2 — Downstream extraction:** Is HTTP SERVER instrumentation enabled? Does it accept W3C? Did one side emit B3 while the other only reads W3C?
- **Layer 3 — In-process context:** Does the new span inherit the upstream parent? Did `Scope` get dropped across an `Executor`, Reactor context, callback, or queue?
- **Layer 4 — Export:** Are SDK/tracer provider, sampler, and collector/exporter working? Were spans exported yet filtered or expired by backend retention?

If Layer 1 is already broken, do not blame the tracing UI backend. If Layers 1, 2, and 3 pass yet spans are missing, focus on sampling, exporter, and collector.

### 21.2. Symptom Matrix

| Symptom | Common hypothesis | Evidence to check |
| --- | --- | --- |
| Outbound lacks `traceparent` | Uninstrumented, no-op propagator, no valid active span | HTTP capture + SDK config |
| Downstream starts new root | No extraction, W3C/B3 mismatch, invalid header | Raw headers + SERVER parent |
| Trace ID matches, parent span ID wrong | Injected before starting CLIENT span, copied inbound headers | Span relationships and `parent-id` |
| Logs lack `trace_id` while backend has spans | Logging bridge/MDC unconfigured | Structured log config + active span |
| Trace breaks after `CompletableFuture` | Context not captured/restored across thread hop | Worker thread trace span context |
| Trace breaks after `publishOn` | Missing Reactor/`ThreadLocal` bridge | Subscription Reactor Context |
| Trace breaks on retry | Different retry executor/context, wrapper creates root | Per-attempt traces |
| Duplicate HTTP client spans | Manual + agent/framework instrumentation both active | Span count per attempt |
| Headers present, no spans | Sampling/exporter/collector/retention | In-memory exporter / test collector |
| Correlation ID changes at hop 2 | Downstream ingress filter regenerates instead of preserving valid ID | Header capture + policy |
| User A's correlation ID appears on user B | `ThreadLocal`/MDC not restored/cleared | Multi-request concurrency tests |
| PII appears in `baggage` | Global propagator lacks egress filter | Negative privacy test |

### 21.3. Debug Target

A complete trace does not have to contain every internal micro-operation; sampling and instrumentation scope control granularity. However, in a **controlled test**, prove that:

- Orders CLIENT and Inventory SERVER share the **same trace ID**.
- Inventory SERVER has **parent span ID == Orders CLIENT span ID**.
- Correlation ID follows contract across both services.
- Invalid incoming headers neither crash the server nor bypass auth.
- Sampling/exporter behavior is tested independently of propagation.

## 22. Data Limits and Safe Operations

Tracing consumes CPU, memory, network, and storage. Logging full headers/bodies on every request or emitting thousands of spans per retry can turn observability itself into an outage.

### 22.1. Suggested Quotas and Policies

| Resource | Example policy | Why |
| --- | --- | --- |
| Inbound header length | HTTP gateway cap + W3C parser | Block oversized `traceparent`/`tracestate` |
| Correlation ID length | 1–64 ASCII chars in examples | Prevent header/log injection |
| Baggage key/value | Allowlist and max bytes/entries | Privacy + header bloat |
| Span attributes count/size | Explicit SDK limits | Prevent memory/cardinality blowup |
| Sampling | Parent-based / purposeful rates | Protect exporter/backend |
| HTTP client per-attempt spans | One per attempt where supported | Avoid duplicate spans |
| Trace/log retention | Based on sensitivity and compliance | Long-term data protection |
| Retry attempts/deadline | Bounded with backoff | Prevent retry/trace storms |
| Exporter queue/batch | Bounded with drop policy and metrics | Do not block requests on telemetry backlog |
| Correlation ID log fields | **Never use as metric label** | Bounded cardinality |

These are principles, not universal numbers across all organizations. Choose based on SLOs, capacity, and privacy, and monitor dropped spans.

### 22.2. Do Not Fail Business Requests Because the Exporter Failed

Normally, an exporter/collector failure should not fail a checkout request simply because telemetry could not ship. However, applications may require dedicated audit logging for regulated transactions; **an audit trail is not distributed tracing**. Design failure semantics for business, audit, and telemetry separately rather than conflating them in one exporter.

### 22.3. Do Not Capture Headers/Bodies by Default

The riskiest mistake when debugging “why are traces missing data?” is turning on full capture of `Authorization`, `Cookie`, `Set-Cookie`, request/response payloads, query tokens, or pre-signed URLs. Before enabling capture:

- Allowlist only strictly required headers.
- Redact secrets/PII before creating attributes.
- Bound data size and types.
- Review data residency, retention, and RBAC on the tracing backend.
- Maintain distinct dev/test/prod settings; never leave verbose capture on across production.

Distributed tracing is an observability tool, **not a raw archive of user payloads**.

## 23. Unit Testing W3C Propagation: Accurate Inject and Extract

When testing, separate:

- **Propagator unit test:** a known context serializes/parses into the exact `traceparent`.
- **HTTP client integration test:** actual requests carry headers to a fake server.
- **Distributed trace test:** client/server spans share real parent relationships with zero duplicates.

A regex unit test on strings cannot prove network propagation.

### 23.1. JUnit 5: Injecting a Fixed `SpanContext`

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.TraceFlags;
import io.opentelemetry.api.trace.TraceState;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.Context;
import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class TraceparentInjectTest {
    @Test
    void serializesValidW3cContext() {
        SpanContext spanContext = SpanContext.create(
                "4bf92f3577b34da6a3ce929d0e0e4736",
                "00f067aa0ba902b7",
                TraceFlags.getSampled(),
                TraceState.getDefault());

        Context context = Span.wrap(spanContext)
                .storeInContext(Context.root());

        Map<String, String> headers = new HashMap<>();
        W3CTraceContextPropagator.getInstance().inject(
                context,
                headers,
                (carrier, key, value) ->
                        carrier.put(key, value));

        assertEquals(
                "00-4bf92f3577b34da6a3ce929d0e0e4736-"
                        + "00f067aa0ba902b7-01",
                headers.get("traceparent"));
    }
}
~~~

This test uses the pure OpenTelemetry API and `W3CTraceContextPropagator`, needing no exporter to verify **header formatting**. In production, client context includes the tracing SDK and CLIENT span; this test does not prove a CLIENT span is auto-created.

### 23.2. JUnit 5: Extracting and Verifying Remote Parent

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import java.util.Map;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class TraceparentExtractTest {
    private static final TextMapGetter<Map<String, String>> GETTER =
            new TextMapGetter<>() {
                @Override
                public Iterable<String> keys(
                        Map<String, String> carrier) {
                    return carrier.keySet();
                }

                @Override
                public String get(
                        Map<String, String> carrier,
                        String key) {
                    return carrier.get(key);
                }
            };

    @Test
    void extractsIncomingRemoteContext() {
        Map<String, String> headers = Map.of(
                "traceparent",
                "00-4bf92f3577b34da6a3ce929d0e0e4736-"
                        + "00f067aa0ba902b7-01");

        Context extracted =
                W3CTraceContextPropagator.getInstance()
                        .extract(Context.root(), headers, GETTER);

        SpanContext remote =
                Span.fromContext(extracted).getSpanContext();
        assertTrue(remote.isValid());
        assertTrue(remote.isRemote());
        assertEquals(
                "4bf92f3577b34da6a3ce929d0e0e4736",
                remote.getTraceId());
        assertEquals("00f067aa0ba902b7",
                remote.getSpanId());
    }

    @Test
    void invalidTraceIdDoesNotCreateValidParent() {
        Map<String, String> headers = Map.of(
                "traceparent",
                "00-00000000000000000000000000000000-"
                        + "00f067aa0ba902b7-01");

        Context extracted =
                W3CTraceContextPropagator.getInstance()
                        .extract(Context.root(), headers, GETTER);

        assertFalse(Span.fromContext(extracted)
                .getSpanContext().isValid());
    }
}
~~~

The test carrier is a lowercase `Map`; real HTTP engines treat field names case-insensitively. To test uppercase or mixed-case headers, use a case-insensitive carrier/test getter reflecting HTTP semantics rather than blaming the W3C SDK for Java `Map.get` case sensitivity.

### 23.3. JUnit: Correlation ID Validation

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CorrelationIdsTest {
    @Test
    void acceptsApprovedIncomingValue() {
        assertEquals(
                "req-abcd_123",
                CorrelationIds.select("req-abcd_123"));
    }

    @Test
    void rejectsNewlineAndGeneratesSafeId() {
        String safe = CorrelationIds.select(
                "evil-id\r\nAuthorization: Bearer secret");

        assertNotEquals(
                "evil-id\r\nAuthorization: Bearer secret",
                safe);
        assertTrue(safe.matches("[A-Za-z0-9_-]{1,64}"));
    }

    @Test
    void generatesNewValueWhenHeaderMissing() {
        String a = CorrelationIds.select(null);
        String b = CorrelationIds.select(null);
        assertNotEquals(a, b);
    }
}
~~~

In Java source, `\r\n` creates actual CR and LF characters at runtime; tests must use true control characters, not literal backslashes with `r`/`n`. Header injection must be blocked before writing to HTTP requests, logs, or MDC.

## 24. HTTP Integration Test: Headers Actually Reach Downstream

With OkHttp MockWebServer 4.x or WireMock/Jetty, you can spin up a fake Inventory server in tests. No Internet or production downstream calls are needed to prove propagation.

### 24.1. JDK `HttpClient` Sending `traceparent` to `MockWebServer`

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.TraceFlags;
import io.opentelemetry.api.trace.TraceState;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.Context;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class JdkHttpPropagationIT {
    @Test
    void sendsTraceAndCorrelationHeaders() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("{\"available\":true}"));
            server.start();

            SpanContext sc = SpanContext.create(
                    "4bf92f3577b34da6a3ce929d0e0e4736",
                    "00f067aa0ba902b7",
                    TraceFlags.getSampled(),
                    TraceState.getDefault());

            Context parent = Span.wrap(sc)
                    .storeInContext(Context.root());

            HttpRequest.Builder builder = HttpRequest.newBuilder(
                    server.url("/stocks/SKU-42").uri())
                    .GET();

            W3CTraceContextPropagator.getInstance().inject(
                    parent, builder,
                    (carrier, key, value) ->
                            carrier.setHeader(key, value));
            builder.setHeader(
                    "X-Correlation-ID", "req-test-42");

            HttpResponse<String> response =
                    HttpClient.newHttpClient().send(
                            builder.build(),
                            HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            RecordedRequest observed =
                    server.takeRequest(3, TimeUnit.SECONDS);
            assertNotNull(observed);
            assertEquals(
                    "req-test-42",
                    observed.getHeader("X-Correlation-ID"));
            assertEquals(
                    "00-4bf92f3577b34da6a3ce929d0e0e4736-"
                            + "00f067aa0ba902b7-01",
                    observed.getHeader("traceparent"));
        }
    }
}
~~~

**Version note:** this snippet uses MockWebServer 4.x APIs, JUnit 5, and JDK `HttpClient`. If your MockWebServer version does not implement `AutoCloseable`, replace `try-with-resources` with `server.shutdown()` in `finally`. The test uses localhost HTTP strictly in a test network; **never** add arbitrary localhost HTTP ports to production allowlists just to run tests.

### 24.2. That Test Does Not Yet Prove Live Span Parent Relationships

The snippet above injects a static `SpanContext` and proves **HTTP header serialization**. It does not verify an SDK-created CLIENT span or a running downstream SERVER span; to prove end-to-end tracing:

1. Initialize a test SDK with explicit sampling and an in-memory exporter (or local collector).
2. Instrument Orders inbound SERVER span and outbound Inventory CLIENT span.
3. Run an Inventory server performing inbound W3C extraction and SERVER span creation.
4. Inspect exported spans after the entire publisher/exchange finishes.
5. Assert CLIENT span ID **equals** Inventory SERVER span's `parentSpanId`.
6. Assert Orders, Inventory CLIENT, and Inventory SERVER share the **same trace ID**.
7. Assert CLIENT span ID and SERVER span ID are **different**.
8. Assert correlation ID propagates with the logical operation without being mistaken for `trace-id`.

If the SDK sampler is not recording, do not conclude header propagation failed solely from an empty exporter; test headers and export independently.

### 24.3. Decisive End-to-End Assertions

~~~text
Orders SERVER:
  trace_id = T
  span_id  = O

Orders Inventory CLIENT:
  trace_id = T
  span_id  = C
  parent   = O

Inventory SERVER:
  trace_id = T
  span_id  = S
  parent   = C

Assertions:
  O != C
  C != S
  trace_id always T
  Inventory.SERVER.parentSpanId == Orders.CLIENT.spanId
~~~

Do not assert only matching trace IDs. If downstream SERVER has parent ID `O` instead of `C`, requests likely copied the server parent context directly and skipped the CLIENT span.

### 24.4. Reactive Context Tests Must Cross an Async Boundary

To expose hidden `ThreadLocal` bugs, test the WebClient flow with:

~~~java
Mono<StockDto> operation = service.getStock("SKU-42")
        .publishOn(Schedulers.parallel())
        .contextWrite(ctx -> ctx.put(
                ReactiveStockService.CORRELATION_KEY,
                "req-reactive-42"));
~~~

Assert the fake server receives `X-Correlation-ID: req-reactive-42`; run multiple concurrent requests carrying distinct IDs to confirm zero cross-talk. With Spring Boot auto-instrumentation, verify `traceparent` and span parent links as well. Tests executing entirely on a single event loop easily mask context-drop bugs.

### 24.5. Testing Executor Propagation

1. Start a valid parent span on the caller thread.
2. Submit two tasks via `ContextAwareExecutor`, each with its own context/correlation.
3. Inside each task, inspect `Span.current().getSpanContext().getTraceId()` against the expected ID.
4. Run another task without parent context to prove prior scopes were restored/cleared.
5. Assert task A's trace/correlation never leaks into task B.
6. Repeat under faults, cancellations, or exceptions to verify `try/finally` and `Scope.close()`.

`ContextAwareExecutor` in Section 15 only propagates OTel Context, so testing MDC correlation IDs requires an additional wrapper / Micrometer `ContextSnapshot` or passing correlation ID explicitly.

## 25. Fault Injection and Negative Test Matrix

To trust tracing in production, test not only happy paths but timeouts, retries, invalid headers, cancellations, and trust boundaries. Every test must measure **at the right boundary**; a mock filter cannot prove external proxies, SDKs, or exporters work.

| # | Scenario | Expected | Evidence |
| ---: | --- | --- | --- |
| 1 | Valid incoming W3C `traceparent` | SERVER span links to remote parent | Trace/span IDs in SDK test |
| 2 | Missing incoming `traceparent` | Server can start a new root trace | Valid root span, no crash |
| 3 | All-zero Trace ID | Invalid context ignored | SDK extracts invalid / new root |
| 4 | All-zero Parent ID | Invalid context ignored | No fake remote parent created |
| 5 | Malformed / too-short `traceparent` | Not blindly parsed; business proceeds per policy | Parser/result |
| 6 | `traceparent` with version `ff` | Invalid per W3C | Invalid / new trace |
| 7 | Mixed-case header names | HTTP receiver handles case-insensitively | Integration capture |
| 8 | `sampled=00` | Header can still propagate even without span export | Raw header + sampling test |
| 9 | Invalid/oversized `tracestate` | Sanitized/dropped per propagator/gateway | No leakage / no crash |
| 10 | Baggage containing email/token | Never crosses external trust boundary | Fake destination receives 0 sensitive baggage |
| 11 | Missing correlation ID | App generates a new ID per contract | Header + logs |
| 12 | Correlation ID containing CR/LF | Rejected/regenerated; no header/log injection | Negative validator |
| 13 | Correlation ID > 64 chars | Raw value rejected | Validator / fake downstream |
| 14 | Two concurrent distinct requests | No MDC/correlation cross-talk | Captured IDs per request |
| 15 | `RestClient` built with uninstrumented builder | May miss `traceparent` | Comparison vs. Boot-injected builder |
| 16 | `WebClient` `publishOn` switches threads | Reactor Context retains ID | Mock server headers |
| 17 | `CompletableFuture` via pool | OTel Context captured/restored | Child span parent |
| 18 | Pool worker runs task B after A | Context A is absent | Inspect trace + MDC |
| 19 | Logical call retries 503 | Per-attempt spans per instrumentation | Span graph and retry count |
| 20 | Retry runs on new scheduler | Does not start new root due to lost context | Span graph |
| 21 | Callback cancelled before response | Cleanup, no leaked scope/resources | Exporter + pool metrics |
| 22 | HTTP 200 headers, streaming body resets | Business download span fails, not marked file success | Body lifecycle logs |
| 23 | Redirect to unfamiliar hostname | Does not forward IDs/baggage/credentials against policy | Target B gets 0 requests or stripped headers |
| 24 | Inventory HTTP 429/503 | HTTP status recorded accurately | CLIENT span status attributes |
| 25 | Connect timeout with no HTTP response | Transport error recorded without fake status 0 | Error type/exception |
| 26 | TLS certificate mismatch | Fails closed; span records error when instrumented | TLS handshake test |
| 27 | Duplicate manual + Java agent | Detects two CLIENT spans | Span count per physical attempt |
| 28 | B3 inbound into W3C-only receiver | Detects propagation mismatch | Format capture / trace roots |
| 29 | Exporter network blocked | Business flow does not fail due to telemetry | SDK error metrics, HTTP result |
| 30 | Sampler set to 0% | Propagation tests still pass if headers are valid | Independent header tests |
| 31 | Wrong resource `service.name` | Trace UI struggles to distinguish service | Resource attributes |
| 32 | URL/query contains API key | Spans/logs do not expose secrets | Sanitization assertions |
| 33 | 1,000 unique IDs in metrics | Labels stay bounded in cardinality | Series count |
| 34 | Service mesh intentionally restarts trace | Intentional trace break / link per policy | Gateway contract/test |
| 35 | Background job hours later | Does not hold SERVER span open indefinitely | Span links and job correlation |

### 25.1. Special Behavior of Retries and Timeouts

On attempt 1, the Orders CLIENT span may end with `timeout` while the Inventory SERVER span continues and ends with `200`. This is **not necessarily a propagation bug**; cancellation and commit timestamps differ between sides. Verify application semantics using idempotency/side-effect policies rather than guessing from trace topology alone.

### 25.2. When the Exporter Is Unavailable

Simulate an unreachable collector or full SDK exporter queue. Expect the HTTP client to continue fulfilling responses within business SLAs; telemetry failures appear in internal metrics/logs. Never make the telemetry collector a synchronous dependency of every HTTP request unless architecture explicitly mandates a dedicated audit requirement.

### 25.3. Security Tests Must Assert Non-Transmission

For a third party B disallowed from receiving baggage:

1. Seed context with test baggage like `feature-variant=control` plus a **fake** test value classified as sensitive.
2. Call dependency B against a fake server.
3. Assert `baggage` is stripped or reduced strictly to approved keys.
4. Assert Orders' `Authorization` header is never forwarded by tracing/correlation interceptors.
5. Assert logs and span attributes contain none of the test secret.

A test proving `baggage` arrives at internal Inventory **does not prove** egress toward B is safe.

## 26. Lab Exercise: Linking a Distributed Trace Across Three Services

**Prompt:** Orders Service receives an order creation request, calls Inventory via HTTP client, and calls Payment. Inventory may return 503 on the first attempt; Orders retries per policy. Operators must be able to look up both the **trace graph** and **correlated logs by correlation ID**, without leaking baggage or credentials externally.

### 26.1. Acceptance Targets

~~~text
Client -> Orders -> Inventory attempt 1 (503)
                 -> Inventory attempt 2 (200)
                 -> Payment attempt 1 (201)

Orders/Inventory/Payment spans share trace ID T.
Each CLIENT network attempt has its own span ID where instrumentation supports it.
Downstream SERVER span parent IDs match corresponding CLIENT span IDs.
X-Correlation-ID stays stable for this logical operation.
No raw credentials/PII leave through tracing headers.
~~~

### 26.2. Illustrative Configuration

A lab-defined policy example:

~~~yaml
observability:
  serviceName: orders
  tracePropagation:
    formats:
      - w3c-tracecontext
    sampledRequestPolicy: parent-based
  correlation:
    inboundHeader: X-Correlation-ID
    maxLength: 64
    invalidInput: generate-new
    echoToCaller: true
  outbound:
    inventory:
      emitTraceContext: true
      emitCorrelationId: true
      baggageAllowlist:
        - feature-variant
    payment:
      emitTraceContext: false
      emitCorrelationId: false
      baggageAllowlist: []
  logs:
    fields:
      - trace_id
      - span_id
      - correlation_id
      - dependency
      - operation
      - attempt
~~~

These are **not** standard Spring Boot or OpenTelemetry properties. Learners map them into per-dependency filters/policies and configure the corresponding SDKs/propagators. Payment here is **an example of a partner barred from receiving trace metadata**; in another architecture, W3C tracing might be allowed by contract, though always verified first.

### 26.3. Stage A — Bootstrap Tracing

1. Pick one instrumentation owner: Spring Boot/Micrometer auto-config **or** OpenTelemetry Java agent **or** manual SDK—do not stack overlapping layers on the same HTTP client.
2. Configure `service.name` for Orders/Inventory/Payment.
3. Configure W3C propagator and SDK exporter/test collector.
4. Confirm inbound Orders SERVER span creation.
5. Confirm outbound Inventory CLIENT span creation and downstream Inventory SERVER span receiving the right remote parent.
6. Use deterministic test sampling; avoid relying on production samplers.

**Evidence:** graph shows valid parent–child spans with zero duplicate client spans.

### 26.4. Stage B — Valid Correlation ID

1. Inbound request with `X-Correlation-ID: req-demo-42` is validated.
2. Orders attaches the ID to request context and structured logs.
3. Orders propagates the ID to Inventory.
4. Inventory preserves the ID and logs it under the same field.
5. Inbound request without an ID → generates a fresh ID.
6. Request containing CR/LF or oversized value → raw input rejected.
7. Confirm two concurrent requests never mix correlation IDs.

**Evidence:** searching logs by ID returns the exact operation and all corresponding hops, free of control characters or tokens.

### 26.5. Stage C — Thread Pools and Reactor

- Call Inventory from `CompletableFuture` and compare span parents before and after adding `ContextAwareExecutor`.
- Call Inventory from a WebFlux pipeline with `publishOn`/`subscribeOn`; use Reactor Context/bridging instead of arbitrary MDC reads.
- Cancel a request mid-flight; verify scopes/`ThreadLocal`s restore cleanly without leaking IDs to subsequent tasks.
- If using virtual threads, add dedicated tests for task spawning and context capture.

**Evidence:** the span graph does not split into new roots across schedulers; logs never mix request IDs across threads.

### 26.6. Stage D — Retries and Failures

1. Inventory mock returns `503` on attempt 1, `200` on attempt 2.
2. With per-attempt instrumentation, assert two distinct CLIENT spans and two SERVER spans sharing the same trace ID.
3. Correlation ID stays identical across both HTTP exchanges.
4. Inject connect timeout on another attempt; assert the client span records a transport error without a fake HTTP status code.
5. Simulate server commit followed by client timeout; distinguish telemetry from business outcome.
6. Use bounded retries/deadlines rather than infinite retries just to inspect traces.

**Evidence:** graph depicts each attempt cleanly; metrics record attempts and failures accurately.

### 26.7. Stage E — Trust Boundary Security

1. Attach test baggage such as `feature-variant=control`.
2. Internal Inventory receives this key when permitted by policy.
3. Mock Payment receives zero baggage/correlation/tracing headers if prohibited by the example contract.
4. Add a synthetic test secret to incoming baggage; confirm it never propagates to Payment.
5. Confirm log sanitizers never write raw `Authorization`/Cookie/query values.
6. Test redirecting to an unfamiliar host: outbound policy rejects or strips headers per contract, leaking zero credentials.

**Evidence:** fake receiver records and logs show **zero leaks**.

### 26.8. Acceptance Report Template

| Item | Expected | Result |
| --- | --- | --- |
| Valid inbound W3C `traceparent` | Extracted and SERVER span created | PASS/FAIL |
| Invalid inbound W3C `traceparent` | Ignored / new trace started per policy | PASS/FAIL |
| Orders CLIENT -> Inventory SERVER parent link | Matching span IDs | PASS/FAIL |
| Trace ID across Orders/Inventory | Unchanged | PASS/FAIL |
| Per-attempt spans on retry | Matches network attempts | PASS/FAIL |
| Valid correlation ID | Stable across logical operation | PASS/FAIL |
| Correlation ID CR/LF/oversized | Rejected/regenerated | PASS/FAIL |
| `CompletableFuture`/Executor | No lost parent | PASS/FAIL |
| WebFlux thread switches | Context bound to subscription | PASS/FAIL |
| MDC cleanup | Zero cross-request ID bleed | PASS/FAIL |
| Payment baggage egress policy | Zero prohibited metadata | PASS/FAIL |
| Header capture vs. exporter | Separated into two layers | PASS/FAIL |
| 0% sampling | Does not falsely fail propagation checks | PASS/FAIL |
| No duplicate HTTP spans | Single instrumentation owner | PASS/FAIL |
| HTTP 503/timeout error typing | Accurate attributes | PASS/FAIL |
| Metadata redaction | Zero secrets/PII | PASS/FAIL |
| Logs carry `trace_id`/`correlation_id` | Searchable correlation | PASS/FAIL |
| Collector unreachable | Business request follows policy | PASS/FAIL |

**Passing criteria:** concrete evidence of both **HTTP headers actually injected** and **downstream spans having accurate parent links**; correlation ID stays stable across the logical operation; context never drops across async/reactive hops; privacy/egress policies remain intact. A pretty trace UI screenshot without negative tests and egress checks does not prove production safety.

## 27. Anti-Patterns and Code Review Checklist

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Copying inbound `traceparent` verbatim to outbound | `parent-id` is not current CLIENT span | Inject via W3C propagator after starting CLIENT span |
| Concatenating trace ID strings with random UUIDs | Invalid `traceparent`, broken trace | Let SDK generate span IDs and format headers |
| Only creating `X-Correlation-ID` and calling it tracing | No distributed span topology | Add instrumentation + W3C propagation |
| Assuming correlation ID must equal trace ID | Breaks legacy contracts/logical IDs | Define both scopes distinctly |
| Reusing one span ID across all downstreams | Broken parent hierarchy | Each span gets its own span ID |
| Calling `Context.current()` on an arbitrary Reactor event loop | Sees root or wrong context | Tested Reactor Context/bridging |
| Creating `Mono` inside a `Scope` then ending span immediately | Span ends before subscribe/network I/O | Instrument reactive lifecycle |
| Calling `CompletableFuture.supplyAsync` without capturing scope | Worker starts new root trace | Capture/restore OTel Context |
| Setting MDC in a thread pool without clearing | Request A leaks ID to Request B | Restore/remove in `finally` |
| Storing `currentCorrelationId` in a global mutable field | Data race, cross-tenant leak | Request-scoped / explicit context |
| Using `RestClient.create` in Boot with tracing enabled | May miss observation/propagation | Auto-configured builder |
| Using `WebClient.create` without registry/bridge | Missing span propagation | Use configured builder |
| Running Java agent and manual HTTP client spans together | Duplicate spans, overhead, wrong parents | Single instrumentation owner |
| Sending `tracestate` without a valid `traceparent` | Orphaned metadata, hard to parse | W3C-compliant propagator |
| Rejecting all unknown trace versions with custom parser | Breaks forward compatibility | W3C-aware propagator |
| Reading `sampled=01` as “guaranteed export” | Misdiagnoses sampler/collector | Check headers/SDK/export separately |
| Trusting `baggage.tenant` for authorization | Caller can spoof privileges | Independent authenticated principal |
| Putting user email or token into baggage | PII/secret leaks across services | Baggage allowlist/strip |
| Forwarding all inbound headers via `RestClient` interceptor | Leaks credentials/PII/traces | Per-dependency egress policy |
| Letting cross-origin redirects keep baggage/correlation | Leaks metadata to strange hosts | Revalidate per hop and scope |
| Not validating Internet-supplied correlation IDs | CRLF/log injection/spoofing | Validate/regenerate at ingress |
| Using raw correlation/trace IDs as metric labels | Cardinality explosion | Keep IDs in logs/traces; bound metric labels |
| Capturing full request/response bodies on every span | Memory/storage/PII risk | Off by default + redaction + limits |
| Setting `http.response.status_code=0` on connect timeout | Violates HTTP semantics | Error type/exception; status only when received |
| Treating CLIENT span ending at headers as file download complete | Wrong stream completion signal | Dedicated business stream span/metric |
| Not closing streaming responses | Pool leak despite ended trace | Resource lifecycle / `try-finally` |
| Keeping a single span ID across retries | Hides attempts, violates semconv | Per-attempt instrumentation where supported |
| Starting a new root trace on every retry needlessly | Trace fragmentation | Propagate context onto retry scheduler |
| Keeping a SERVER span open across a multi-hour job | Overlong span, stale context | New trace / span link + workflow ID |
| Sending context to third parties without a contract | Privacy/correlation leak | Per-dependency allowlist |
| Treating trace span Error as proof of DB rollback | Wrong business outcome | Idempotency / transaction readback |
| Test only asserts `traceparent` exists | Fails to verify parent link | CLIENT span ID ↔ SERVER parent ID |
| Empty exporter in test ⇒ concluding headers not sent | Sampler/collector may drop | Test carrier independently |
| Single-request single-thread test only | Misses context bleed | Concurrency/thread-switch tests |
| Setting `service.name` to random pod/request ID | Fragments service graph | Stable logical service name |

### 27.1. Outbound Client Checklist

- [ ] A single tool owns HTTP client instrumentation.
- [ ] CLIENT span is created on HTTP calls with the right span kind.
- [ ] W3C propagator injects when context holds the current CLIENT span.
- [ ] `traceparent`/`tracestate` are handled by the SDK, never hand-concatenated.
- [ ] Correlation ID is validated and scoped to the logical operation.
- [ ] No global mutable field stores current ID or context.
- [ ] Spring Boot uses auto-configured `RestClient.Builder`/`WebClient.Builder` for automatic tracing.
- [ ] Context is restored across `Executor`/`CompletableFuture`/Reactor without cross-request bleed.
- [ ] HTTP status/error attributes contain no fake codes or raw exception secrets.
- [ ] Retries emit per-attempt spans when supported by client instrumentation.
- [ ] Redirect/baggage/correlation headers are governed by egress trust policy.
- [ ] Never log raw URI queries, bodies, auth headers, or cookies.
- [ ] Streaming responses are closed/released without mistaking headers for EOF.
- [ ] Tests cover HTTP header capture, span relationships, and fault cases.

### 27.2. Downstream Server / Gateway Checklist

- [ ] Valid inbound W3C `traceparent` is extracted.
- [ ] Malformed/oversized trace headers are handled without crashing or bypassing auth.
- [ ] SERVER span attaches the remote parent when trust policy permits.
- [ ] `service.name` and tracer provider/exporter are configured.
- [ ] `tracestate`/`baggage` are filtered at trust boundaries.
- [ ] Authenticated principal comes from auth layer, never from baggage or trace IDs.
- [ ] Valid inbound correlation IDs are preserved rather than regenerated when required by contract.
- [ ] MDC/correlation state is restored/cleared after each HTTP request.
- [ ] CORS/HTTP gateway permits tracing/correlation headers per API contract if browsers send them.
- [ ] Log schema contains `trace_id`/`span_id`/`correlation_id` without leaking secrets.
- [ ] Sampling/export pipeline is verified independently of propagation.
- [ ] Tests prove zero duplicate spans, leaks, or context bleed.

## 28. Self-Check Questions

1. What does a distributed trace answer that a correlation ID in logs cannot?
2. How do Trace ID, Span ID, and Parent Span ID differ?
3. When are span links more suitable than parent–child relationships?
4. Why should Orders, Inventory, and Payment not reuse one single Span ID?
5. Which HTTP headers does W3C Trace Context standardize?
6. What are the four components of `traceparent` version `00`?
7. How many bytes and hex characters does a version `00` `trace-id` have?
8. How many bytes and hex characters does a version `00` `parent-id` have?
9. Why is an all-zero Trace ID or Parent ID invalid?
10. Is version `ff` valid for `traceparent`?
11. How many total ASCII characters does `traceparent` version `00` have?
12. When Orders creates a new CLIENT span to call Inventory, how do `trace-id` and `parent-id` change?
13. Should the Inventory SERVER span reuse the Orders CLIENT span ID?
14. Why is copying inbound `traceparent` verbatim to outbound wrong when instrumenting a client span?
15. Does the sampled bit in `trace-flags` guarantee the span appears in the backend?
16. What symptoms can occur with a valid `traceparent` and a 0% sampler?
17. What metadata does `tracestate` serve, and why should it never carry `Authorization`?
18. How does `baggage` differ from Trace Context?
19. When baggage holds user email or tokens, how must it be handled before outbound calls?
20. Is there a W3C requirement that `X-Correlation-ID` must equal Trace ID?
21. How should a correlation ID behave across retries of one logical operation?
22. When might `X-Request-ID` differ from `X-Correlation-ID`?
23. What risks arise if an Internet caller sends CR/LF in a correlation ID?
24. Why does knowing `traceparent`/correlation ID grant no resource modification privileges?
25. When might an API gateway intentionally restart a trace at a trust boundary?
26. In OpenTelemetry, how do `extract` and `inject` differ?
27. Why use `TextMapPropagator` instead of building `traceparent` manually?
28. With manual JDK `HttpClient` tracing, should the CLIENT span start before or after `inject`?
29. What does `Scope.makeCurrent()` do, and why must it be closed?
30. What happens when using the OpenTelemetry API without a real SDK/tracer provider?
31. Why can running both a Java agent and manual CLIENT spans for the same HTTP request cause duplicate spans?
32. In Spring Boot, why should you inject `RestClient.Builder` rather than building a raw client?
33. Does having `ObservationRegistry` without a tracing bridge/exporter ensure end-to-end tracing?
34. Does Spring `WebClient` resolve context when building `Mono` or when subscribing?
35. Why can calling `Context.current()` on an arbitrary Reactor event loop return the wrong context?
36. How do `Mono.deferContextual` and `contextWrite` preserve correlation IDs?
37. Does putting OTel Context in Reactor Context automatically create an HTTP CLIENT span?
38. Why is a manual header-injecting `WebClient` filter not complete HTTP instrumentation?
39. Why can wrapping `try/finally` around `Mono` creation end a span too early?
40. When switching to `CompletableFuture.supplyAsync`, why can the trace split?
41. Which context type does `ContextAwareExecutor` in this lesson propagate?
42. When using `ThreadLocal`/MDC in a thread pool, why restore/remove in `finally`?
43. Do virtual threads automatically turn caller context into HTTP tracing headers?
44. For a background job running hours later, when should you use a span link instead of keeping the HTTP SERVER span open?
45. Which fields should structured logs include to correlate traces and correlation IDs?
46. Why should `trace_id` and `correlation_id` never be metric labels?
47. How do `http.request.method` and `http.response.status_code` differ?
48. Why should you not set `http.response.status_code=0` on a connection timeout?
49. How many CLIENT spans can an HTTP 503 retry produce when instrumentation supports per-attempt spans?
50. What problems does `http.request.resend_count` help analyze?
51. Does a client timeout prove the downstream did not commit the transaction?
52. When redirecting to another host, which headers and boundaries must be re-evaluated?
53. Must an HTTP CLIENT span wait until EOF of a streaming body before ending?
54. If a CLIENT span ends while the response `InputStream` stays open, what can happen to the connection pool?
55. When debugging a broken trace, why inspect raw outbound headers before debugging the exporter?
56. Which span's ID must downstream SERVER `parentSpanId` match?
57. Why does sharing the same Trace ID not prove parent relationships are right?
58. What does a trace-header injection unit test prove, and what does it leave unproven?
59. What does a `MockWebServer` header test prove, and what does it leave unproven about SDK spans?
60. Why must concurrent requests be tested to catch context bleed?
61. If upstream sends B3 headers while downstream accepts only W3C, what happens?
62. When the exporter/collector is unreachable, how should business requests normally behave?
63. Why must propagation tests stay independent of sampling and retention?
64. What privacy risks appear when capturing all `Authorization`/Cookie/query/body data on spans?
65. How do you prove requests to a Payment provider do not leak Orders' baggage?
66. If correlation ID drops on one hop while `traceparent` stays intact, what happens to log search?
67. If correlation ID stays intact while `traceparent` breaks, what problem appears in the trace graph?
68. What evidence of trace IDs, span IDs, correlation IDs, and negative tests must an end-to-end rollout provide?

## 29. Official References

- [W3C Trace Context Recommendation](https://www.w3.org/TR/trace-context/): syntax and handling of `traceparent`/`tracestate`, versioning, `trace-id`/`parent-id`, and trace flags.
- [W3C Baggage](https://www.w3.org/TR/baggage/): format and propagation limits, security/privacy considerations for application metadata.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): cross-service context, tracing/baggage, and trust boundaries.
- [OpenTelemetry — Java SDK Configuration](https://opentelemetry.io/docs/languages/java/configuration/): propagators, samplers, resources, exporters, and configuration.
- [OpenTelemetry — Java Manual Instrumentation](https://opentelemetry.io/docs/languages/java/instrumentation/): spans, scopes, attributes, status, and OpenTelemetry API.
- [OpenTelemetry — HTTP Span Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): CLIENT/SERVER spans, HTTP attributes, resend attempts, span duration, and error semantics.
- [OpenTelemetry — Specification: Context](https://opentelemetry.io/docs/specs/otel/context/): context management, scope, and propagation concepts.
- [OpenTelemetry — TextMapPropagator API (Java)](https://javadoc.io/doc/io.opentelemetry/opentelemetry-context/latest/io/opentelemetry/context/propagation/TextMapPropagator.html): `inject`/`extract` and carrier setter/getter.
- [OpenTelemetry Java API — Trace](https://javadoc.io/doc/io.opentelemetry/opentelemetry-api/latest/io/opentelemetry/api/trace/package-summary.html): Span/SpanContext/SpanKind/TraceFlags APIs.
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): `RestClient`/`WebClient` observations, `ObservationRegistry`, and HTTP client instrumentation.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Spring Boot tracing autoconfiguration and using `RestClient`/`WebClient` builders.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive HTTP client request/response lifecycle.
- [Project Reactor — Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html): Reactor Context, `deferContextual`/`contextWrite`, and subscription context.
- [Micrometer — Context Propagation](https://docs.micrometer.io/context-propagation/reference/): Reactor Context/`ThreadLocal` bridging, `ContextSnapshot`, and `ThreadLocalAccessor` concepts.
- [JDK 21 — java.net.http.HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): request header setters used when injecting W3C context.
- [JDK 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP `send`/`sendAsync`, response bodies, and connection behavior.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP header field handling, methods, status codes, and semantics.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): HTTP API security, authentication/authorization, and untrusted input.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): log sanitization, PII/credentials, injection, and observability logging controls.

**Conclusion:** A reliable HTTP client must **propagate W3C tracing context accurately**, not merely copy `traceparent` across headers. Each network attempt receives an appropriate CLIENT span where instrumentation supports it; downstream services start SERVER spans sharing the same trace ID and pointing `parent-id` to that CLIENT span. Correlation IDs are a **logical-operation contract** that must be validated, kept stable across calls and retries, and bounded at trust boundaries. Across `CompletableFuture`, thread pools, and WebFlux/Reactor, context must be captured/restored or attached to the subscription rather than relying unconditionally on `ThreadLocal`. Finally, tests must prove both **headers arrive accurately** and **parent links hold across spans**, independent of sampling/exporting—and never turn trace headers, baggage, or correlation IDs into authentication or data-leak channels.
