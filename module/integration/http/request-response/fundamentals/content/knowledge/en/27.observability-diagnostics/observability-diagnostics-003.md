# `traceparent` and Propagating Observability Context Across Services

A single user request can traverse a browser, CDN, API gateway, Java service, and database before an HTTP response comes back. In a multi-service architecture, a log line like `GET /v1/orders/42 500 2300ms` does not tell you **where those 2.3 seconds went** or whether the error originated at the gateway, the order service, or a downstream HTTP call. Distributed tracing connects these activities through a **trace context** propagated across hops.

W3C Trace Context defines the HTTP fields `traceparent` and `tracestate`, enabling one component to **inject** context when sending a request and the next component to **extract** it upon receipt. Crucially: **propagating the same trace ID does not mean copying the same span ID**, does not guarantee every span was collected, and certainly does not prove the request was authenticated.

This lesson belongs to the **Observability and Diagnostics** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module teaches the HTTP request–response journey via URL, method, status code, headers, body, protocol versions, and connections, with hands-on practice reading messages, analyzing caching, redirects, content negotiation, and transport errors for accurate client–server semantics. This lesson dives into **`traceparent`, cross-service observability context propagation, trust boundaries, and testing span relationships**, rather than just generating an ID string and printing it to logs.

After this lesson, you will be able to:

- Explain trace ID, span ID, parent span ID, trace flags, and how they differ from request ID and correlation ID.
- Parse `traceparent` version `00` syntax accurately and recognize valid vs. invalid values.
- Describe the **extract → start server span → start client span → inject** cycle across HTTP.
- Distinguish `tracestate` from W3C Baggage, avoiding secrets and authorization claims in telemetry headers.
- Propagate context across Java `HttpClient`, Spring MVC, and asynchronous boundaries using OpenTelemetry API/instrumentation.
- Understand how HTTP/1.1, HTTP/2, HTTP/3, redirects, retries, caching, timeouts, and transport failures affect observability.
- Choose parent–child vs. span links properly across queues, fan-out/fan-in, and delayed workers.
- Test propagation end-to-end, investigate split traces, handle sampling/dropped spans, and enforce privacy/cardinality limits.

## 1. What Problem Does Observability Context Solve?

Suppose a system executes:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant O as Order Service
    participant P as Payment Service
    participant D as Database
    C->>G: POST /v1/orders
    G->>O: POST /internal/orders
    O->>P: POST /authorize
    P->>D: Query payment record
    D-->>P: Result
    P-->>O: 200 OK
    O-->>G: 201 Created
    G-->>C: 201 Created
```

Each hop may write independent logs. One logical request generates **multiple HTTP messages**, and the gateway may even retry upstream. Grepping `201` or timestamps cannot reliably identify which lines belong to a specific journey when thousands of concurrent requests run at once.

Trace context captures:

1. **Trace ID:** identifies a set of related spans.
2. **Span ID:** identifies a specific operation.
3. **Parent context:** captures causality and where a new span originated.
4. **Trace flags:** conveys signals such as the sampled bit between components.
5. **`tracestate`:** vendor-specific tracing metadata under the W3C spec.

### 1.1. One Trace Is Not One HTTP Request

Example:

```text
Trace: checkout HTTP interaction
  gateway HTTP SERVER span
    order HTTP CLIENT span
      order HTTP SERVER span
        payment HTTP CLIENT span
          payment HTTP SERVER span
            database CLIENT span
```

A single **logical trace** can span multiple HTTP requests and non-HTTP operations. Conversely, a single HTTP request may execute without a complete trace if instrumentation or sampling is inactive.

### 1.2. Same Trace ID, Distinct Span IDs

Suppose `trace_id=T`; both the gateway span and payment span belong to trace T, yet **must not share the same span ID**. Two different operations need two distinct span IDs. Constructing the trace tree also requires parent and link metadata; grouping by trace ID alone does not show which service called which.

### 1.3. Logs, Metrics, and Traces Complement Each Other

| Data | Answers best | Does not prove on its own |
|---|---|---|
| **Access logs** | Which request, method/route, status, bytes, duration at one observer? | Exact parent–child relationships across services without IDs. |
| **Metrics** | Request rate, error rate, latency percentiles, byte throughput? | Full timeline of an individual request. |
| **Traces** | Which operations were involved, across which hops, which spans were slow/errored? | That all requests were recorded under sampling/drops. |
| **Business events** | Was the order/file/payment created, verified, or committed? | That the HTTP response delivered the full body to the client. |

Do not stuff raw request/response bodies into traces just to "capture everything." Route templates, statuses, timings, error codes, and bounded IDs are far more useful and much safer.

## 2. Distinguishing Trace ID, Span ID, Request ID, and Correlation ID

These names often appear together in a structured log, yet they are not synonymous.

| Identifier | Granularity | Who sets it? | Purpose |
|---|---|---|---|
| **Trace ID** | Distributed trace | Tracing system/SDK, or valid caller context per policy. | Groups spans of the same trace. |
| **Span ID** | One operation | Tracing SDK. | Identifies an individual span. |
| **Parent span ID** | Span relationship | Caller context or parent span. | Links parent–child hierarchy. |
| **Request ID** | One HTTP request or gateway interaction | Gateway/server per contract. | Access log lookup, support tickets. |
| **Correlation ID** | Workflow or logical operation | Application per business contract. | Ties together multiple requests, retries, messages/jobs. |
| **Idempotency key** | Side-effecting operation needing deduplication | Client/server per API contract. | Prevents duplicate processing per policy. |
| **Business ID** | Order/file/payment/resource | Domain/database. | Identifies a business resource. |

### 2.1. Example of IDs Coexisting in One Request

```json
{
  "request_id": "gw-2026-91",
  "correlation_id": "checkout-472",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "method": "POST",
  "route": "/v1/orders",
  "status": 201
}
```

This is an **illustrative application log schema**. Request ID and correlation ID do not have to follow W3C format, whereas trace ID/span ID must conform when carried in `traceparent` version `00`.

### 2.2. Why Not Use Request ID as Trace ID?

`X-Request-ID` is a **convention**, not a universal HTTP standard. A gateway-generated request ID might be a hyphenated UUID, an arbitrary string, or a custom format. W3C `trace-id` in version `00` requires **32 hex characters**. Copying a request ID into a trace ID without checking format/entropy/collision rules produces invalid contexts or merges unrelated traces.

A gateway may also assign **one request ID** to an inbound client request while creating **two HTTP client spans** when retrying across two upstreams. Thus request ID cannot replace span ID.

### 2.3. Correlation ID Can Outlive Trace ID When Needed

A `checkout-472` workflow might start with an HTTP `POST` and finish sending an email via a queue ten minutes later. You can carry the correlation ID across both stages while starting a new trace for the async job linked back to the producer context. Never keep an HTTP server span open for minutes just to "keep the same trace."

### 2.4. Trace Context Is Unrelated to Authorization

An attacker who knows a trace ID or mimics a support ticket's request ID still **has no permission** to view an order or file. Trace IDs are telemetry identifiers, not session tokens, signatures, or proof of an authenticated tenant. Access decisions must rely independently on authentication, object-level authorization, and business policy.

## 3. Reading `traceparent` Version `00` Syntax

Per W3C Trace Context, the `traceparent` header value for version `00` has the form:

```text
traceparent: 00-<trace-id>-<parent-id>-<trace-flags>
```

Example:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

```

| Component | How long? | Example | Key version `00` rules |
|---|---:|---|---|
| `version` | 2 hex | `00` | Version `00`; `ff` is reserved as invalid. |
| `trace-id` | 32 hex = 16 bytes | `4bf92f3577b34da6a3ce929d0e0e4736` | Lowercase hex, **cannot be all-zero**. |
| `parent-id` | 16 hex = 8 bytes | `00f067aa0ba902b7` | Lowercase hex, **cannot be all-zero**. |
| `trace-flags` | 2 hex = 1 byte | `01` | Bit flags; sampled bit is the least significant bit. |

Total length of a standard version `00` header value is:

\[
2 + 1 + 32 + 1 + 16 + 1 + 2 = 55\ \text{characters}.
\]

This count of 55 excludes the field name `traceparent:` and HTTP/1.1 CRLF.

### 3.1. Why Is the Field Called `parent-id`?

It is the **span ID of the caller's context** that the caller offers as parent to the remote side. When the receiver starts a **new server span**, that span must get a **new span ID** with its parent pointing to the extracted context—never copying the incoming `parent-id` as its own ID.

### 3.2. Lowercase Hex in the Header, Not Necessarily in Every UI

`traceparent` version `00` specifies lowercase hex for those components. SDKs or log UIs may render IDs differently for search; when transmitting **in an HTTP field**, use a compliant propagator rather than crafting headers from hyphenated UUIDs.

### 3.3. Hyphens Are Part of the Syntax

The value:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

contains exactly three `-` characters separating four fields. Values like `00:trace:parent:01` or a missing parent field violate version `00` syntax.

### 3.4. Trace ID Cannot Be All-Zero

```text
00-00000000000000000000000000000000-00f067aa0ba902b7-01
```

is invalid because the trace ID is all zeros. Likewise invalid is an all-zero parent ID `0000000000000000`. SDKs often use an invalid `SpanContext` with all-zero IDs as an **internal sentinel**; it must never be treated as valid context to inject onto HTTP.

### 3.5. What Does `trace-flags=01` Mean?

In version `00`, the sampled flag is the **least significant bit**:

```text
trace-flags: 00 → sampled bit not set
trace-flags: 01 → sampled bit set
trace-flags: 03 → sampled bit still set (other bits handled per spec)
```

Always **test the bit**, rather than treating "only `01` is sampled" and everything else as false. Use the SDK to read flags and never assign custom meanings to undefined bits.

**Sampled does not mean HTTP succeeded.** A sampled trace may contain a `500`, and an unsampled trace may correspond to a clean `200`. Nor does the sampled bit guarantee the telemetry collector/backend actually retained all spans.

### 3.6. Handling Unsupported Versions

Do not assume future versions share the exact same syntax and semantics as `00`. W3C defines forward-compatibility and version-handling rules; specifically `ff` is invalid. **Use a maintained propagator** rather than hard-coding a `split("-")` parser that reads four segments on arbitrary values.

## 4. Validating `traceparent` and Handling Malformed Values

An HTTP client can craft arbitrary `traceparent` values. Tracing middleware must **parse untrusted input**: the header may be missing, wrong-length, non-hex, all-zero, or altered by a proxy.

### 4.1. Version `00` Format Matrix

| Illustrative value | Valid? | Reason |
|---|---|---|
| `00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01` | Yes | Valid version, length, hex, and non-zero IDs. |
| `00-00000000000000000000000000000000-00f067aa0ba902b7-01` | No | All-zero trace ID. |
| `00-4bf92f3577b34da6a3ce929d0e0e4736-0000000000000000-01` | No | All-zero parent ID. |
| `00-not-a-trace-id-00f067aa0ba902b7-01` | No | Invalid trace ID format/length. |
| `ff-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01` | No | Version `ff` is reserved. |
| `00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7` | No | Missing trace flags. |
| `00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-zz` | No | Non-hex trace flags. |

These illustrate **version `00` rules**. Alongside trace context parsing, HTTP servers enforce **header syntax**, request-line, and max-header-size rules. Malformed HTTP fields may be rejected by the HTTP parser before tracing middleware runs.

### 4.2. An Invalid Tracing Header Does Not Mean an Invalid Business Request

A `GET /v1/orders/42` request can be completely valid in method, URL, and permissions even if the caller sent an invalid `traceparent`. Tracing instrumentation typically **ignores the bad remote context** and starts a new root trace if needed; no HTTP rule requires returning `400 Bad Request` solely because a telemetry header failed to parse.

However, requests with dangerous framing/header syntax or oversized headers may still be rejected by the HTTP parser/gateway under general policy. **Separate HTTP protocol errors from telemetry payload errors.**

### 4.3. Duplicate Values and Parser Boundaries

A proxy may receive multiple header lines with the same name or unusual comma-separated values. Do not blindly "pick the first" or concatenate values hoping the parser accepts them. Duplicate handling must follow HTTP field parsing rules, W3C specs, and SDK/ingress policies. When context cannot be verified, **never use it for authorization or audit identity**.

### 4.4. Do Not Copy Raw Headers Unchecked into Logs

Incoming `traceparent` strings can be client-controlled. If logging full raw headers, cap length and escape properly; for regular tracing, log **validated `trace_id`/`span_id`** from the SDK instead. You do not need to dump `tracestate` or `baggage` into access logs to correlate requests.

### 4.5. Do Not Automatically Trust a Validly Formatted Trace ID

Valid syntax only proves **the string conforms to format**. It does not prove the sender created the context honestly, belongs to a given tenant, or ensured uniqueness. A caller can **intentionally reuse a valid trace ID** across requests; observability backends still need independent tenant isolation and access controls.

## 5. How `traceparent`, `tracestate`, and `baggage` Differ

These three HTTP fields often appear together, yet belong to two related specifications with distinct roles:

| Field | Specification | Primary function | May it act as credentials? |
|---|---|---|---|
| `traceparent` | W3C Trace Context | Carries version, trace ID, parent ID, flags. | **No**. |
| `tracestate` | W3C Trace Context | Carries vendor-specific tracing state within spec syntax/limits. | **No**. |
| `baggage` | W3C Baggage | Propagates key/value context between services. | **No**. |

### 5.1. HTTP Request Example with All Three Fields

```http
GET /v1/orders/42 HTTP/1.1
Host: api.example.test
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=opaque-context
baggage: deployment.region=ap-southeast-1,experiment.group=control

```

This illustrates **structure**; `vendor` and the baggage keys are illustrative, not mandatory conventions. A request carrying `traceparent` alone can still establish and propagate remote parent context; the other two fields do not always have to be present.

### 5.2. `tracestate` Is Not for Business Payloads

`tracestate` holds entries for tracing providers—such as synchronizing sampling or trace-system state. The spec defines **syntax rules, entry/length limits, and update/eviction ordering**. Use a tested SDK/propagator rather than emitting unbounded custom entries.

Never place emails, order payloads, bearer tokens, or passwords in `tracestate`. Accompanying a trace does not make it a secure data channel.

### 5.3. Baggage Is Helpful, Yet Easy to Leak

For example, `baggage: experiment.group=control` can inform downstream services of an experiment bucket when permitted by contract. Yet because baggage propagates across hops, seemingly internal keys can reach third-party endpoints whenever an HTTP client injects all active propagators.

Only propagate **allowlisted keys**, cap sizes, exclude PII and secrets, and enforce **strip/recreate** policies at public-internet or cross-tenant boundaries.

### 5.4. Never Use Baggage Instead of Authenticated Identity

Wrong:

```http
baggage: tenant.id=admin,plan=premium
```

Clients can forge this header directly. Servers must never grant document access, paid quotas, or privileged routes based on such values. Auth context must come from verified credentials and server-side policy, never telemetry context.

### 5.5. Difference Between Propagation and Log Enrichment

A `baggage` key is not automatically exported as a span attribute or log field; that depends on instrumentation and configuration. Similarly, propagating `traceparent` cleanly does not automatically insert trace IDs into application logs. You need a dedicated **log correlation integration** (e.g., an MDC bridge), with redaction still enforced.

### 5.6. Header Size Is a Real Operational Constraint

HTTP ingresses enforce limits on total header fields and individual field sizes; oversized tracing contexts or baggage can trigger `431 Request Header Fields Too Large` or proxy rejections. Good designs **never stuff full objects or debug dumps into baggage**. When headers grow too large, trim propagated context and inspect the rejecting hop instead of raising limits indefinitely.

## 6. Standard Flow: Extract → Server Span → Client Span → Inject

Tracing over HTTP is not "copying the inbound `traceparent` string to outbound requests." For accurate span trees, each component must keep track of its **current span** when calling the next step.

### 6.1. Overview Diagram

```mermaid
sequenceDiagram
    participant C as HTTP Caller
    participant A as Service A
    participant B as Service B
    C->>A: traceparent (caller span X)
    Note over A: Extract remote context X
    Note over A: Start SERVER span Y, parent X
    Note over A: Start CLIENT span Z, child Y
    A->>B: traceparent (client span Z)
    Note over B: Extract remote context Z
    Note over B: Start SERVER span W, parent Z
    B-->>A: HTTP response
    A-->>C: HTTP response
```

All spans X/Y/Z/W **can share the same trace ID** when context continues validly, yet **each span has its own span ID**. The request to A carries X's span ID as `parent-id`; the request to B carries Z's span ID as `parent-id`.

### 6.2. Step 1 — Caller Injects Current Context

When Service A calls B, HTTP client instrumentation should:

1. Start a `CLIENT` span for the outbound call when appropriate.
2. Make that span the **current context** in the call scope.
3. Use the W3C propagator to inject trace context into HTTP headers.
4. Send the request.
5. Record response status/exceptions on the client span and end it promptly.

If Service A grabs only the **trace ID** and sets headers manually, it risks breaking parent relationships, flags, or `tracestate`. Let the propagator library encode headers.

### 6.3. Step 2 — Callee Extracts Remote Context

Service B receives the request and instrumentation:

1. Reads `traceparent` and `tracestate` via the carrier getter.
2. Validates per spec.
3. Creates a valid remote parent context if accepted by trust policy.
4. Starts a new `SERVER` span with that remote parent context.
5. Makes the server span current while handlers and downstream calls run.
6. Ends the server span at the **right request lifecycle boundary**, including async/streaming where framework-supported.

Malformed context may be discarded and replaced by a new root span per policy. **Never reuse the inbound `parent-id` as B's own span ID.**

### 6.4. Step 3 — Loggers Read Active Context, Not Perform Propagation

Structured logs can read validated `trace_id` and `span_id` from the active span alongside a gateway request ID. However, the logger **never injects outbound HTTP headers**. MDC enriches logs; it does not replace W3C propagators.

### 6.5. Step 4 — When There Is No Current Context

A scheduled task unaffiliated with any request can start a **new root span**. If code calls `GlobalOpenTelemetry` without an initialized SDK/propagators, instrumentation may act as a no-op or yield invalid context. Filling logs with empty or all-zero `traceparent` values is not the answer; configure the SDK/agent and add tests.

### 6.6. Why Test End-to-End?

Logs can contain a trace ID **even when the span tree is broken** if:

- The gateway forwards raw headers without starting a client span.
- A service starts a new root span despite valid remote context.
- Outbound client auto-instrumentation is active alongside duplicate manual spans.
- Async threads drop current context.
- A proxy strips `traceparent`.
- A producer publishes a message without injecting context, causing the consumer to start a new trace.

Tests must verify **parent–child IDs, span kinds, and trace ID propagation**, not merely grep for a shared ID string across log lines.

## 7. Java OpenTelemetry: Propagating `traceparent` with `HttpClient`

In Java, `io.opentelemetry.api` and `io.opentelemetry.context` manage spans and context. Popular HTTP clients can be auto-instrumented by the Java agent or framework integrations. **Write manual inject/extract code only for uninstrumented transports or controlled custom integrations.**

### 7.1. Reading Current Trace ID and Span ID

Example in Java 17+ with OpenTelemetry API dependency:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

public final class TraceContextInfo {
    private TraceContextInfo() {}

    public static void printCurrentIds() {
        SpanContext spanContext =
                Span.current().getSpanContext();

        if (spanContext.isValid()) {
            System.out.println("trace_id="
                    + spanContext.getTraceId());
            System.out.println("span_id="
                    + spanContext.getSpanId());
            System.out.println("sampled="
                    + spanContext.isSampled());
        } else {
            System.out.println("trace_context=absent");
        }
    }
}
```

`Span.current()` reads the span **in the currently active context scope**; it does not mean the process holds a single shared trace. Without a matching SDK or instrumentation, the span context may be invalid/no-op. Never print all-zero trace IDs to logs just to "populate fields."

### 7.2. Creating a Business Span in the Proper Scope

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class PaymentValidation {
    private static final Tracer TRACER =
            GlobalOpenTelemetry.getTracer("example.payment");

    public static void validate() {
        Span span = TRACER.spanBuilder("payment.validate")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();
        try (Scope scope = span.makeCurrent()) {
            checkBusinessRules();
        } catch (RuntimeException ex) {
            span.recordException(ex);
            span.setStatus(StatusCode.ERROR);
            throw ex;
        } finally {
            span.end();
        }
    }

    private static void checkBusinessRules() {
        // Illustrative: invoke real domain validation here.
    }
}
```

Key reminders:

- `spanBuilder` creates a bounded operation name—never put raw URLs or PII in span names.
- `makeCurrent()` binds the span to the active context so child operations attach to the right parent.
- `Scope.close()` must execute even on errors to avoid leaking context to other tasks.
- `span.end()` marks operation completion, not returning an HTTP status.
- Never start a second HTTP `SERVER` span if the Java agent already instruments inbound HTTP requests.

### 7.3. Injecting `traceparent` into Java `HttpClient`

The snippet below assumes **OpenTelemetry SDK and W3C propagator are configured**, and `HttpClient` lacks auto-instrumentation:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public final class InventoryHttpClient {
    private static final Tracer TRACER =
            GlobalOpenTelemetry.getTracer("example.order-service");

    private static final TextMapSetter<HttpRequest.Builder> SETTER =
            (builder, key, value) -> builder.header(key, value);

    public static int checkInventory() throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        Span span = TRACER.spanBuilder("GET inventory")
                .setSpanKind(SpanKind.CLIENT)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            HttpRequest.Builder builder = HttpRequest.newBuilder(
                    URI.create("https://inventory.example.test/v1/stock"))
                    .GET();

            GlobalOpenTelemetry.getPropagators()
                    .getTextMapPropagator()
                    .inject(Context.current(), builder, SETTER);

            HttpResponse<Void> response = client.send(
                    builder.build(),
                    HttpResponse.BodyHandlers.discarding());

            span.setAttribute(
                    "http.response.status_code", response.statusCode());
            return response.statusCode();
        } catch (Exception ex) {
            span.recordException(ex);
            span.setStatus(StatusCode.ERROR);
            throw ex;
        } finally {
            span.end();
        }
    }
}
```

**Assumptions and limitations of this example:** `inventory.example.test` is an illustrative address, not a live service. Credentials, timeouts, retries, TLS trust/redirect policies, and HTTP semantic error mapping are omitted. Importing only the API without configuring an SDK/propagator means `inject` may **not emit `traceparent`**; compiling does not prove propagation works.

`TextMapSetter` adds whichever fields the active propagators dictate—e.g., `traceparent`/`tracestate` and `baggage` if configured. **Never allow baggage with secrets to be sent to third-party hosts.**

### 7.4. Why Must Injection Happen Inside the Client Span's Scope?

In the snippet, `span.makeCurrent()` runs **before `inject`**, so `Context.current()` holds the **client span**. If you inject before starting the span, the outbound `parent-id` points to the older parent operation, and the trace tree misrepresents which client span made the HTTP call.

Never manually overwrite `parent-id` in the header string with random text after the propagator builds it. Let the SDK manage span context.

### 7.5. Do Not Mix Manual Injection with HTTP Auto-Instrumentation

If the OpenTelemetry Java agent or Spring client instrumentation already creates a client span and injects headers, adding the code above manually can:

- Create duplicate client spans for one outbound request.
- Emit two `traceparent` headers or overwrite context incorrectly.
- Corrupt or confuse parent relationships.
- Double-count metrics/span events.

Pick **one instrumented path**, then test real requests and inspect the trace tree in your backend. Manual spans for **business operations** remain useful even when HTTP is auto-instrumented.

## 8. Java Servlet and Spring MVC: Server-Side Context Extraction

Servers must read trace headers before starting a server span. With Spring Boot/Micrometer/OTel Java agent, HTTP server instrumentation handles this automatically. Use the example below only when **building custom middleware in an uninstrumented environment**.

### 8.1. `TextMapGetter` to Extract from `HttpServletRequest`

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;
import jakarta.servlet.http.HttpServletRequest;
import java.util.Collections;

public final class ServletTraceExample {
    private static final Tracer TRACER =
            GlobalOpenTelemetry.getTracer("example.http-server");

    private static final TextMapGetter<HttpServletRequest> GETTER =
            new TextMapGetter<>() {
                @Override
                public Iterable<String> keys(HttpServletRequest request) {
                    return Collections.list(request.getHeaderNames());
                }

                @Override
                public String get(
                        HttpServletRequest request, String key) {
                    return request.getHeader(key);
                }
            };

    public static void handle(
            HttpServletRequest request, Runnable operation) {
        Context parent = GlobalOpenTelemetry.getPropagators()
                .getTextMapPropagator()
                .extract(Context.current(), request, GETTER);

        Span serverSpan = TRACER.spanBuilder("HTTP request")
                .setParent(parent)
                .setSpanKind(SpanKind.SERVER)
                .startSpan();

        try (Scope scope = serverSpan.makeCurrent()) {
            operation.run();
        } finally {
            serverSpan.end();
        }
    }
}
```

This illustrates **extraction and server span creation**, not a full Servlet Filter: it does not record HTTP status, exceptions, route templates, async completion, or response streaming. `TextMapGetter` returns a single value when multiple header lines exist; production code should follow SDK and HTTP header-parsing rules rather than handling duplicates ambiguously.

Above all, **never run this alongside a Java agent that auto-creates server spans**. Let the framework's HTTP instrumentation manage request lifecycles and exception/error dispatches.

### 8.2. When Incoming Context Is Invalid

The propagator discards invalid remote parent contexts. When the server starts a new span, it becomes a root span in the current context per policy rather than linking to `trace-id=0`. Whether the request succeeds or returns `400`, `401`, or `403` depends on HTTP/auth/business logic, never on an attacker's trace ID.

### 8.3. Spring Boot Micrometer/OTel Integration

An **illustrative** config for Spring Boot versions supporting Micrometer Tracing:

```yaml
management:
  tracing:
    sampling:
      probability: 0.10
```

`0.10` is a **sample head-sampling policy**, not a universal default or required setting. Actually creating/exporting spans also requires compatible dependencies, tracing bridge/exporter, resource/service naming, and collector endpoints for your **exact Spring Boot version**. This snippet **does not configure collector endpoints, proxies, or W3C propagation by itself**.

Verify:

1. Is HTTP server instrumentation active?
2. Are HTTP client frameworks (`RestClient`, `WebClient`, `HttpClient`, etc.) instrumented properly?
3. Is remote `traceparent` extracted and outbound context injected?
4. Does the tracing bridge insert trace/span IDs into logs?
5. Are sampling, collectors, and exporters receiving spans?
6. Do async/streaming endpoints end spans at the right lifecycle point?

### 8.4. OpenTelemetry Java Agent Reduces Manual Code

A compatible Java environment can run with:

```text
-javaagent:/path/to/opentelemetry-javaagent.jar
OTEL_SERVICE_NAME=order-service
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-collector.example.test
```

This is an **illustrative configuration template**, not a single runnable shell command; real deployments set JVM arguments and environment variables per runtime. Install a compatible agent, secure the collector endpoint with transport/auth controls, consult your version's docs, and avoid overlapping instrumentation pipelines.

### 8.5. An HTTP `SERVER` Span May Outlive the Controller Return

Controller:

```java
@GetMapping("/v1/files/{id}/download")
ResponseEntity<StreamingResponseBody> download(@PathVariable String id) {
    StreamingResponseBody body = output -> {
        // Stream file bytes to output buffer-by-buffer...
    };
    return ResponseEntity.ok().body(body);
}
```

This is an **abbreviated snippet**, assuming imports and storage/authorization logic live elsewhere. With asynchronous streaming, the method returns before the final byte is sent; the tracing framework must track the **async lifecycle** per implementation. Never close every server span when the Java handler returns and label it end-to-end download time.

### 8.6. MDC and Log Correlation Differ from Propagation

In Java, logging MDC typically stores key/value pairs per thread. A log pattern can emit `traceId`/`spanId` if an instrumentation bridge is configured. However:

- `MDC.put("traceId", ...)` **does not inject `traceparent`** into outbound HTTP requests.
- `MDC` can be lost when execution switches to another executor or Reactor scheduler.
- Forgetting to clear MDC can cause request B's logs to carry request A's trace ID.
- A valid trace ID in MDC does not guarantee the backend saved the span under sampling.

Minimal scoping example for a request ID:

```java
import org.slf4j.MDC;

String requestId = trustedRequestId;
MDC.put("request_id", requestId);
try {
    handleBusinessRequest();
} finally {
    MDC.remove("request_id");
}
```

`trustedRequestId` and `handleBusinessRequest()` are placeholders representing application logic, not standalone compilable code. Use framework-managed context or structured logging integrations in production.

### 8.7. Pick Clearly Scoped Logging Fields

Example:

```json
{
  "observer": "order-service",
  "event": "http.request.completed",
  "request_id": "ord-71",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "b7ad6b7169203331",
  "method": "POST",
  "route": "/internal/orders",
  "status": 201,
  "duration_ms": 72.4
}
```

Structured logs can add response outcome, **actually measured** byte counts, and normalized error types. Never dump raw `traceparent`, full request bodies, or tokens "for safety"—validated IDs already satisfy normal correlation needs.

## 9. Thread Pools, `CompletableFuture`, Reactor, and Async Boundaries

Trace context relies on a **current context** concept. In Java, most APIs bind scopes to the active thread, while asynchronous work hops across threads. Thus synchronous HTTP propagation **is not enough** to preserve traces across `@Async`, `CompletableFuture`, Reactor, or callbacks.

### 9.1. Example That Easily Drops Context

```java
executor.submit(() -> {
    // May execute on a different worker thread.
    TraceContextInfo.printCurrentIds();
});
```

Without a context-aware executor or instrumentation, the lambda sees an invalid `SpanContext` even though the HTTP handler caller holds an active span. Seeing the old request ID logged from a captured variable **does not prove** distributed trace context propagated.

### 9.2. Capturing and Restoring Context Properly

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Context captured = Context.current();
executor.submit(() -> {
    try (Scope scope = captured.makeCurrent()) {
        TraceContextInfo.printCurrentIds();
        // Perform related work.
    }
});
```

Here `executor` is an application-created executor and `TraceContextInfo` is from the earlier example. Principles:

- Capture the exact context **at submission time**.
- Make it current inside the callback/worker.
- Close `Scope` in `finally` or `try-with-resources`.
- Never allow task A's context to leak into task B on the same pooled thread.

If your SDK/instrumentation already propagates context automatically, avoid adding manual wrappers that conflict with scope management. Verify with integration tests on the real runtime.

### 9.3. When a Task Outlives the HTTP Request

A background job running after the HTTP request finishes may need:

- Workflow correlation ID.
- A new span for the job.
- A parent or span link back to the initiating context where appropriate.
- Separate queue delay and job outcome metrics.

Never hold an HTTP `SERVER` span open for hours just so a background task shares a trace ID. Span lifecycles represent HTTP work; workflow lifecycles are modeled separately.

### 9.4. Reactor/WebFlux Has Its Own Context Mechanism

Project Reactor uses **Reactor Context**, structured differently from ThreadLocal. A `Flux` can switch schedulers repeatedly, dropping ThreadLocal/MDC context without a bridge. In Spring WebFlux:

- Use version-compatible Micrometer Context Propagation / OpenTelemetry integrations.
- Never assume every operator copies MDC automatically.
- Avoid static global `currentTraceId` fields.
- Check cancellation/error handlers and when spans close.
- For streaming `Flux<DataBuffer>`, never buffer the entire response just to log a trace ID.

### 9.5. Virtual Threads Do Not Eliminate Context Propagation

Virtual threads change how blocking I/O maps to concurrency, yet handing work to another task/thread still requires proper propagation. Never treat ThreadLocal/MDC as a system-wide global; test on your exact framework and JDK version.

## 10. Propagating Context Through Message Brokers and Using Span Links

An HTTP request may publish a message after an order commits, and the message may sit in a broker for minutes before a worker processes it. W3C `traceparent` originated as an HTTP header, yet the same **trace context semantics** can be encoded into message headers/properties via appropriate instrumentation—tailored to Kafka, RabbitMQ, SQS, or your specific broker's carrier.

### 10.1. A Message Carrying Trace Context

```text
topic: orders.created
message_id: evt-55
properties:
  correlation_id: checkout-472
  traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-cd11a142c4b38152-01
payload: { "orderReference": "redacted" }
```

This is an **illustrative schema**, not a universal mandatory format across brokers. Never copy raw HTTP `Authorization` headers or bearer tokens into message metadata "for completeness."

### 10.2. Producer Injects into the Message Carrier

When creating a `PRODUCER` span, the application can inject the active context into **message properties** before publishing. The consumer extracts context from properties and either opens a `CONSUMER` span with that parent or starts a new trace/span with a link per the causal model.

Java example using `Map<String, String>` as carrier:

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.util.HashMap;
import java.util.Map;

Map<String, String> properties = new HashMap<>();
TextMapSetter<Map<String, String>> setter =
        (carrier, key, value) -> carrier.put(key, value);

GlobalOpenTelemetry.getPropagators()
        .getTextMapPropagator()
        .inject(Context.current(), properties, setter);

// Map properties to the broker's actual headers/properties.
```

This assumes current context holds a valid span and a propagator is configured. It **does not create a producer span**, publish the message, or enforce a baggage allowlist; a full integration handles those.

### 10.3. Consumer Extracts from Message Properties

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;
import java.util.Map;

TextMapGetter<Map<String, String>> getter =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier.keySet();
            }

            @Override
            public String get(
                    Map<String, String> carrier, String key) {
                return carrier.get(key);
            }
        };

Context parent = GlobalOpenTelemetry.getPropagators()
        .getTextMapPropagator()
        .extract(Context.root(), properties, getter);

Tracer tracer =
        GlobalOpenTelemetry.getTracer("example.notification");
Span consumer = tracer.spanBuilder("orders.created process")
        .setSpanKind(SpanKind.CONSUMER)
        .setParent(parent)
        .startSpan();
try (Scope scope = consumer.makeCurrent()) {
    // Perform idempotent processing; log event ID and attempt.
} finally {
    consumer.end();
}
```

This is a **method-body snippet** assuming `properties` was populated from message headers as shown earlier, not a standalone Java file. Messaging semantic conventions may recommend **span links** instead of a parent depending on processing pattern. Choose parent vs. link by causal semantics rather than treating one snippet as universal across brokers/batches.

### 10.4. Parent–Child vs. Span Link

**Parent–child** fits when an operation clearly has one direct parent—such as an HTTP client span calling an HTTP server span, or single-message handling with remote parent per contract.

**Span link** fits when an operation has multiple sources or no single direct parent—such as a batch consumer processing messages from multiple traces, or separating delayed work into its own trace. A span typically has **at most one parent**, yet can carry many links to span contexts.

```mermaid
flowchart LR
    A["Producer span A"] --> C["Consumer A"]
    B["Producer span B"] --> D["Consumer B"]
    C -. "span link" .-> E["Batch processing span"]
    D -. "span link" .-> E
```

Never merge 100 messages from different users into one trace solely for convenience; doing so risks **cross-tenant correlation** and oversized traces.

### 10.5. Fan-Out and Retries Require Distinct Span IDs

An `OrderCreated` event may reach notification, analytics, and inventory workers. Each consumer execution should get its own span while sharing event ID and correlation ID. If a message is redelivered three times, log `delivery_attempt` or attempt IDs to pinpoint which attempt failed—never reuse one span ID across all three.

Nor does trace context **replace** consumer idempotency. Messages can be delivered more than once; business logic must enforce transactional/deduplication guarantees independently.

### 10.6. Queue Delay Differs from HTTP Latency

Suppose HTTP POST returns `202 Accepted` in 80 ms, the broker holds the event for 90 seconds, and the worker processes it in 40 ms. Looking only at the 80 ms HTTP span and 40 ms worker span **misses the 90-second wait**. Track enqueue timestamps, queue latency metrics, retry/dead-letter events, and correlation IDs to explain the full workflow.

### 10.7. Context Propagation Does Not Guarantee Message Integrity

If an event is altered, truncated, duplicated, or reordered, `traceparent` neither detects nor fixes it. Use message checksums/signatures, broker guarantees, and sequence/idempotency policies where required. Trace context provides **observability**, not authenticity, integrity, or exactly-once delivery.

## 11. How Trace Context Travels with HTTP/1.1, HTTP/2, and HTTP/3

`traceparent` is an **HTTP field** scoped to a request, independent of whether bytes travel as an HTTP/1.1 message body, HTTP/2 DATA frames, or HTTP/3 QUIC streams.

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Request metadata | Request line, headers. | Pseudo-headers, HPACK. | Pseudo-headers, QPACK. |
| `traceparent` | Normal header field. | HTTP field, lowercase on wire. | HTTP field, lowercase on wire. |
| Response body | Message body with framing, possibly chunked. | DATA frames on stream. | DATA frames on QUIC stream. |
| Trace span | Per HTTP operation/instrumentation. | Same. | Same. |
| Errors | Connection reset/TLS/framing. | Stream reset/connection error. | QUIC stream/connection error. |

One HTTP/2 connection can carry many concurrent requests; **each request has its own trace context**. Never use TCP connection ID or HTTP/2 stream ID as a trace ID. Likewise, DATA frame counts or chunk sizes do not dictate span counts.

### 11.1. Request Method, Route, and HTTP Status Still Matter

Two requests can share the same parent trace context yet behave very differently:

```text
POST /v1/orders    → 201 Created
GET  /v1/orders/42 → 200 OK
```

Trace context links them causally if related. To investigate APIs, you also need `http.request.method`, route template, final status, duration, observer, and error/transfer outcome. **Never use raw URLs with query tokens** as span names or metric labels; use route templates like `/v1/orders/{id}` when known to the router.

### 11.2. `100 Continue` Is an Informational Response

An upload may send:

```http
POST /v1/uploads HTTP/1.1
Host: api.example.test
Expect: 100-continue
Content-Type: application/octet-stream
Content-Length: 1048576
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

```

The server may emit `100 Continue` followed by `201 Created` or reject early with a final status. In traces and access summaries, the HTTP outcome should reflect the **final response status**—never treat `100` as upload success. `traceparent` does not alter `Expect`/response-body semantics.

### 11.3. Redirects Create New Requests and Host Boundaries

```text
GET /downloads/latest         → 302 Location: /downloads/v8
GET /downloads/v8             → 200 application/octet-stream
```

These are **two HTTP requests**, even though the user clicked once. Client instrumentation may open a span per request; a logical correlation ID may persist per contract. When redirecting **to an external origin**, HTTP clients must enforce strict header-forwarding policies: never send bearer tokens, cookies, or secret-bearing baggage to untrusted hosts, and avoid accidentally linking traces across trust boundaries.

### 11.4. Retries Create Distinct Attempts

A gateway may try origin A, time out, and then try origin B. One client request can produce **multiple HTTP client spans**, each with its own status/duration/error, while the gateway's inbound request ID remains unchanged.

```mermaid
flowchart TD
    G["Gateway SERVER span"] --> A["HTTP CLIENT attempt 1"]
    G --> B["HTTP CLIENT attempt 2"]
    A --> C["Origin A timeout"]
    B --> D["Origin B 200 OK"]
```

Never reuse **one span ID for two attempts** and overwrite its status. Retrying `POST`/`PATCH` with side effects requires its own idempotency/deadline strategy; tracing does not make retries safe.

### 11.5. Cache Hits May Have No Origin Span

A CDN returns `200 OK` from cache, or `304 Not Modified` after revalidation per HTTP caching semantics. When served at the edge, the origin **need not receive any request** and thus produces no origin HTTP span. Inspect cache outcome and edge request ID; do not declare a "lost trace" just because an uncalled service has no span.

`304` carries no response content, so never count the cached representation's size as bytes sent on that response.

### 11.6. Gateway `504` vs. Origin `200`

Suppose:

```text
gateway: trace_id=T, status=504, duration=2.0s
origin:  trace_id=T, status=200, duration=3.2s
```

`T` is an **illustrative symbol**, not a wire W3C trace ID. The gateway had a 2-second deadline and stopped waiting before the origin completed. Two spans/logs in the same trace can validly report different statuses due to **different observers and deadlines**. Inspect gateway timeouts, origin spans, downstream dependencies, and timestamps instead of forcing statuses to match.

### 11.7. Committed Response Followed by Stream Interruption

The server sends `200` or `206 Partial Content` headers and the connection drops mid-body. At that point, the final status cannot validly change to `500` on the wire. Traces/logs might record:

```text
http.response.status_code=206
transfer.outcome=client_disconnected
response_body_bytes_sent=partial
```

`transfer.outcome` is an **illustrative internal field**, not a guaranteed OpenTelemetry semantic attribute. `response_body_bytes_sent=partial` is also an illustrative placeholder rather than a byte count; real telemetry should log **measured bytes** or null/absent if unmeasured. `Content-Range` and integrity checks are still needed to confirm complete delivery.

### 11.8. No Final HTTP Response

DNS failures, TLS handshake failures, or pre-header resets can leave the client with **no final HTTP status at all**. A client span may be marked as a transport error while the server has no span because the request never arrived. Never fabricate `500` in logs just because the request failed; record a separate network/transport outcome.

## 12. Trust Boundaries: Do Not Let Telemetry Headers Bypass Authorization

W3C `traceparent` is designed for interoperability across systems, not sender authentication. Public clients can choose arbitrary trace IDs, parent IDs, flags, and baggage. A tracing system accepting remote parent context must never treat **every attached field as trustworthy**.

### 12.1. What Can Be Spoofed

```http
GET /v1/files/private HTTP/1.1
Host: api.example.test
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=crafted
baggage: tenant.id=admin,plan=enterprise
X-Request-ID: support-admin-case

```

All of these headers can be forged by the caller. Servers **must not** grant permissions for `tenant.id=admin`, bypass quotas for `plan=enterprise`, allow trace-backend access just because a caller knows a trace ID, or treat `X-Request-ID` as authentication proof.

### 12.2. What Should Ingress Policy Decide?

| Decision | Example policy | Rationale |
|---|---|---|
| Accept remote trace ID? | Validate, continue, or start a new trace at public boundary. | Prevents trace spoofing and tenant mixing. |
| Forward `tracestate`? | Per SDK and vendor trust policy. | Avoids junk data and excess overhead. |
| Forward `baggage`? | Allowlist keys, strip PII/secrets. | Baggage propagates across multiple services. |
| Where are request IDs created? | Trusted gateway creates internal ID; external ID logged separately if validated. | Prevents log injection and ambiguity. |
| Who controls sampling? | Trusted SDK/collector config. | Stops strangers from forcing excessive span storage. |
| When is tenant context attached? | Post-auth from verified identity source. | Never use caller-supplied baggage for ACLs. |

**No single policy fits every deployment.** A controlled internal mesh may accept remote parents from trusted upstreams, whereas a multi-tenant public edge may start fresh traces and link external requests via carefully validated correlation IDs.

### 12.3. Tracing Headers Are Not Secrets, Yet Can Still Be Sensitive

A trace ID can help infer related activities or locate logs if a search backend is loosely protected. Never expose trace IDs via unauthenticated public endpoints like `/admin/traces/{traceId}`. Observability backends need independent **RBAC, tenant isolation, retention, and auditing**.

### 12.4. Never Put Credentials in Baggage

Avoid:

```http
baggage: authorization=Bearer-secret,session.id=private-session
```

If propagators send baggage to a third-party service, secrets leak. Use only vetted keys, cap byte sizes, enforce trust boundaries, and perform security/compliance reviews.

### 12.5. Avoid Raw URLs, Filenames, and User IDs in Span Names

Good direction:

```text
GET /v1/files/{id}/download
POST /v1/orders
```

Risky:

```text
GET /v1/files/alice@example.test/private-report.pdf?token=SECRET
```

Raw URLs can contain PII/tokens and high cardinality. Use route templates provided by the router; unmatched requests can use a bounded `unmatched` value or omit the attribute rather than emitting unbounded raw paths.

### 12.6. Log Injection and Duplicate Headers

If a client sends `X-Request-ID` with embedded newlines, naive string concatenation can forge log entries. Generate bounded IDs, validate/escape inputs, and use structured logging. HTTP servers/proxies must also cap header sizes and handle duplicate headers per standards to avoid parser desync.

### 12.7. Span Links Do Not Override Cross-Tenant Authorization

A link from tenant A's trace to tenant B's span **does not authorize viewing tenant B's data**. Tracing backends must partition and redact data by tenant, service, and security controls.

### 12.8. Sampling Abuse

Callers can flood requests with the sampled bit set. If SDKs/collectors **blindly trust** that flag, tracing costs can spike. Balance trusted parent sampling, tail/head sampling, and edge quotas rather than honoring every sampling flag from the Internet.

## 13. Sampling: Having `traceparent` Does Not Guarantee a Trace in the Backend

At hundreds of thousands of HTTP requests per second, exporting 100% of spans, events, and attributes can exhaust quotas, bandwidth, and storage. Sampling selects which traces/spans to capture, so you must **distinguish the wire sampled flag from actual telemetry pipeline outcomes**.

### 13.1. Head Sampling

Head samplers decide early when a trace starts or arrives:

- Cuts overhead directly at the SDK.
- Easy to apply a percentage ratio to root traces.
- Can **miss rare errors occurring later**, because the outcome is unknown at the start.

An OpenTelemetry SDK/agent environment might set:

```text
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.1
```

This is an **OpenTelemetry-style configuration snippet**, not a complete command or universal ratio recommendation. `parentbased_traceidratio` combines parent decisions with a root ratio per sampler rules; verify exact support in your SDK/agent version. For public callers, decide separately whether to honor remote parent sampled flags.

### 13.2. Tail Sampling

Tail samplers decide after the collector observes spans/events for a window:

- Can prioritize error or high-latency traces.
- Requires collector buffering/aggregation, consuming RAM and CPU.
- Can drop or split spans if the collector receives incomplete data, overloads, or decides before a long workflow finishes.

Tail sampling cannot fix cases where **Service B never received `traceparent`** or **a worker started an unlinked trace**. It only selects from data already instrumented and exported.

### 13.3. Parent-Based Sampling

When trace context propagates, child operations reference the parent's sampled decision to reduce broken traces from mismatched samplers. Still, **nothing guarantees every service retains every span** across exporter drops, network outages, collector restarts, backend retention limits, or differing sampling policies.

Never tell users to turn on `trace-flags=01` to "guarantee support"; that is a **client-supplied hint**, not a right to capture full telemetry.

### 13.4. Logs Have a Trace ID, Yet the Tracing UI Shows No Trace

A log shows:

```text
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
span_id=b7ad6b7169203331
sampled=false
```

This is a valid context whose span was not exported due to sampling—or `sampled=true` where the exporter queue overflowed. The UI missing the trace **does not prove the log is fake**; inspect service versions, sampler configs, exporter errors, collector dropped-span metrics, and retention.

### 13.5. Do Not Use Sampled Traces as Exact HTTP Request Counts

If a day sees 1,000,000 GETs at 1% sampling, the backend holds roughly 10,000 traces—fewer if drops occur. Never use `count(traces)` as exact RPS or error rate. Use properly collected **HTTP counters/histograms** broken down by method, route template, and status groups.

### 13.6. Cardinality Cost of Trace IDs

Never place `trace_id`, `span_id`, `request_id`, raw URL, or user ID into Prometheus labels. Nearly every request would spawn new labels multiplied across histogram buckets. Traces and logs belong to individual ID lookups; metrics require bounded labels such as:

```text
service.name=order-service
method=POST
route=/v1/orders
status_class=2xx
```

These names are an **illustrative schema**; when using OpenTelemetry semantic conventions, follow exact key names for your instrumentation version.

### 13.7. Monitor the Telemetry Pipeline Itself

Key operational signals:

| Metric / symptom | Question to investigate |
|---|---|
| Exporter dropped spans | Are queues, collectors, or network dropping spans? |
| Collector memory/CPU | Are tail sampling or attribute cardinality too high? |
| Traces missing parents | Which hop lost context? |
| Logs have trace ID without spans | Sampling, exporter, or retention? |
| Missing trace context rate on HTTP client spans | Is outbound instrumentation working? |
| Growing baggage/header sizes | Is uncontrolled metadata propagating? |
| Request latency rises after enabling tracing | Synchronous/blocking exporter or excessive spans? |

Observability should aid diagnostics, never disable request handling when an exporter fails. Use bounded buffers, timeouts, and pipeline error metrics.

## 14. Diagnosing Common Propagation Failures

### 14.1. Symptom → Cause → Verification Matrix

| Symptom | Common causes | How to verify |
|---|---|---|
| Gateway logs trace ID, origin does not | Proxy did not forward, WAF blocked, cache hit, missing instrumentation. | Inspect edge logs, outbound headers, cache outcome, origin access logs. |
| Gateway trace A, origin trace B | Invalid/stripped inbound header, mismatched propagators, or trust policy reset trace. | Compare `traceparent` before/after hop and W3C/B3 config. |
| Same trace ID, disconnected spans | Client did not create span, injected in wrong scope, wrong parent-id. | Check parent span ID and active span at inject time. |
| Caller and callee share identical span ID | Code copied inbound `parent-id` as receiver span ID. | Let SDK mint new span IDs; fix custom middleware. |
| Logs have trace ID, trace UI empty | Unsampled/dropped/expired/tenant scope mismatch. | Check sampled flag, SDK exporter/collector, and permissions. |
| Invalid `traceparent` triggers server 500 | Middleware parser fails unsafely on malformed input. | Use SDK propagator; add negative tests. |
| Request B's MDC logs carry A's ID | Forgot to clear scope in thread pool. | Check `try/finally`, async dispatches, and logging bridge. |
| `CompletableFuture` loses trace context | Failed to capture/restore context on submit. | Use context-aware executor or official integration. |
| Reactor pipeline has trace ID early, loses it mid-stream | Missing scheduler/context bridge. | Reactor Context/Micrometer/OTel integration. |
| Broker has event ID without trace | Producer omitted inject, consumer omitted extract, or policy starts new trace. | Message headers/properties, links, and correlation ID. |
| Multiple consumer spans lack shared parent | Fan-out, batching, links, or sampling. | Compare event IDs, parent/link relations, and batch semantics. |
| Gateway `504` while origin `200` | Different deadlines/observers. | Trace waterfall, proxy timings, request IDs. |
| Only edge span for `403`/`413` | WAF/ingress blocked before origin. | Do not look for an origin span when request never arrived. |
| Cache hit has edge span, no origin span | CDN served from cache. | Verify `cache-status` and response source. |
| `200` response, truncated client download | Stream reset after headers. | Byte counts and transfer outcome, not just trace ID. |
| Trace headers rejected with `431` | Baggage/`tracestate` exceeded ingress limits. | Check allowed keys/byte limits; trim context. |
| Trace shows duplicate client spans per request | Overlapping auto + manual instrumentation. | Check agent vs framework instrumentation. |
| Request IDs leak across tenants | Untrusted external header used as global correlation ID. | Ingress validation, tenant isolation, scoping. |
| PII appears in tracing backend | Raw URI/headers/body/baggage exported. | Redaction, allowlists, retention, access controls. |
| HTTP p95 rises when tracing enabled | Too many spans, blocking exporter, lock contention. | Sampling, async exporter, overhead profiling. |

### 14.2. Step-by-Step Investigation Procedure

1. **Pick a specific request**: public support ID or log record with redacted timestamp/route.
2. Confirm which hops actually received it: client, CDN, gateway, origin, downstream.
3. Record **observer, method, route, final status, duration** at each hop without assuming identical statuses.
4. Inspect inbound `traceparent` in a controlled test: valid version/length/hex/non-zero?
5. Check whether the gateway continues remote context or starts a new trace per trust policy.
6. Verify an HTTP client span is created and **current** before injecting outbound headers.
7. Verify the callee extracts and creates a **new server span ID** whose parent matches the caller context.
8. For async/queues, inspect Context propagation, message properties, and span links.
9. Check samplers, exporter dropped-spans, collector health, retention, and tenant search scope.
10. Separate **lost telemetry** from **HTTP/transport/business failures**, and fix at the right layer.

### 14.3. Example: Investigating a Gateway Timeout

```text
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
gateway SERVER span: 2.0s, status=504
gateway CLIENT span: 2.0s, timeout calling origin
origin SERVER span: 3.3s, handler completed later
origin database span: 3.0s
```

Traces reveal the database span dominated **in this example**, though you must still check clock sync, span overlap, and real errors. If origin logged `200` while gateway logged `504`, never alter trace IDs to match statuses: those are two hops with different deadlines.

### 14.4. Example: Tracing Across an HTTP Redirect

```text
GET /downloads/latest    → 302
GET /downloads/v8        → 200
```

Never treat a `302` as a completed download. When a client follows redirects automatically, tracing may produce two request operations or different span shapes depending on the library. Inspect the final URL and cross-origin propagation rules to avoid leaking credentials or sensitive baggage to external hosts.

### 14.5. Example: Split Trace Across a Worker

```text
order-api: trace_id=A; event_id=evt-55; correlation_id=checkout-472
worker:    trace_id=B; event_id=evt-55; correlation_id=checkout-472
```

A/B are **symbols**, not wire IDs. Inspect producer message properties and consumer propagators; if a fresh trace is intentional, connect via a **span link** or workflow correlation ID. Never rewrite worker trace IDs in log strings after spans have already closed.

## 15. Hands-On Practice and End-to-End Propagation Test Matrix

To test `traceparent` properly, verify **headers sent over real HTTP** and the resulting span tree, not just a unit test checking that a string has 55 characters.

### 15.1. Sending `traceparent` with `curl`

Assuming a test endpoint at `http://localhost:8080/v1/orders/42`:

```bash
curl --http1.1 --silent --show-error \
  --dump-header - \
  --output ./probe.body \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  'http://localhost:8080/v1/orders/42'
```

This is a **sample command**, not a claim the endpoint is running. Verify final HTTP status, whether a server span was created, whether trace ID was preserved per policy, whether the server span ID **differs** from the inbound parent ID, and whether downstream client spans inject current context properly.

Never reuse this static trace ID for production traffic, or unrelated requests will collide. In tests, a fixed vector helps validate the parser.

### 15.2. Testing a Malformed Header with a Valid Business Request

```bash
curl --http1.1 -D - -o ./invalid-probe.body \
  -H 'traceparent: 00-00000000000000000000000000000000-00f067aa0ba902b7-01' \
  'http://localhost:8080/health'
```

With an all-zero trace ID, tracing middleware must not treat it as a valid remote parent. The endpoint may return `200` or another status per its contract/auth; W3C does not mandate `400` merely for an invalid tracing header.

### 15.3. Testing Sampled Flags

Send two test requests with different trace IDs and `trace-flags=00` vs `01`. Verify the parser reads the sampled bit properly, server sampling policy continues or overrides the inbound decision as designed, logs still record request IDs per policy, and understand why the backend may lack spans when unsampled or dropped. **Never judge header syntax solely by whether the UI displays a trace.**

### 15.4. Unit Testing the W3C Propagator

JUnit 5 example with OpenTelemetry API:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import java.util.Map;
import org.junit.jupiter.api.Test;

class TraceparentParsingTest {
    private static final TextMapGetter<Map<String, String>> GETTER =
            new TextMapGetter<>() {
                @Override
                public Iterable<String> keys(Map<String, String> m) {
                    return m.keySet();
                }

                @Override
                public String get(Map<String, String> m, String key) {
                    return m.get(key);
                }
            };

    @Test
    void extractsValidContext() {
        var headers = Map.of(
            "traceparent",
            "00-4bf92f3577b34da6a3ce929d0e0e4736"
                + "-00f067aa0ba902b7-01");

        Context context = W3CTraceContextPropagator
                .getInstance()
                .extract(Context.root(), headers, GETTER);
        SpanContext sc = Span.fromContext(context).getSpanContext();

        assertTrue(sc.isValid());
        assertEquals(
            "4bf92f3577b34da6a3ce929d0e0e4736",
            sc.getTraceId());
        assertTrue(sc.isSampled());
    }
}
```

This test requires compatible JUnit and OpenTelemetry API dependencies. It only verifies `extract` on one valid header, **not HTTP server/client spans**. Add tests for all-zero IDs, wrong lengths, invalid hex, parent relationships, and async propagation. Code is illustrative only and was not executed in this step.

### 15.5. Testing Distinct Caller and Callee Span IDs

Fixture:

```text
inbound trace-id  = 4bf92f3577b34da6a3ce929d0e0e4736
inbound parent-id = 00f067aa0ba902b7
server span-id    = b7ad6b7169203331
```

Expectation: the server span keeps the trace ID when continued, creates a new span ID, and sets its parent to the incoming context. When the server calls downstream, **outbound `parent-id` must match the active client span**, not a static service-wide ID.

### 15.6. Testing Across Gateway, Origin, and Downstream

```mermaid
flowchart LR
    C["Test HTTP client"] --> G["Gateway"]
    G --> O["Order service"]
    O --> P["Payment test service"]
    G --> T["Test trace collector"]
    O --> T
    P --> T
```

Test checklist: the gateway emits a request ID per contract, W3C context extracts/injects accurately, no duplicate HTTP client/server spans appear, route names use templates, HTTP statuses match each observer, and spans export/appear under test sampling settings.

### 15.7. Testing Against Context Leaks in Thread Pools

Send request A with trace ID A and request B with trace ID B, running async tasks on a reusable thread pool. Task A must observe A, task B must observe B, and once scopes close, an independent background task must never observe leftover trace IDs A or B. Check for **MDC leaks** too.

### 15.8. Testing Broker Propagation and Span Links

Verify the producer injects context into message properties, the consumer extracts it, starts a `CONSUMER` span with parent or link per model, retries produce distinct processing spans, and batches link multiple inputs cleanly. Confirm baggage carries no tokens/PII and never leaks across tenant boundaries.

### 15.9. HTTP Scenario Test Matrix

| Case | Outcome to observe |
|---|---|
| CDN cache HIT | Origin needs no span if it never received the request. |
| Gateway retries twice | Two distinct upstream attempts/spans, not summed as two user requests. |
| `302` to external origin | Cross-origin headers/credentials obey policy. |
| Gateway `504`, origin `200` | Distinct observers and deadlines recorded accurately. |
| TLS handshake failure | Likely no HTTP final status or server span. |
| Truncated `206` stream | Status committed; transfer-incomplete logged where observable. |
| Malformed `traceparent` | Invalid parent ignored; no crash or auth bypass. |
| Exporter/collector overload | HTTP service keeps serving; telemetry drop metrics increment. |
| Gateway `401`/`403` | Edge span/log exists; no origin span expected. |
| Spring async streaming | Span completes at true lifecycle end, not handler return = last byte. |
| Multiple `tracestate`/`baggage` values | Compliant propagator/ingress limits reject policy violations. |

### 15.10. Fields to Correlate Across Every Hop

```text
observer / service / environment
http.method / route_template / final_status
request_id / correlation_id
trace_id / span_id / parent_span_id
span_kind / sampled_flag
duration_scope / duration
transport_outcome / error_type
```

Only temporarily inspect sanitized raw inbound/outbound tracing headers in controlled test environments. In production, validated IDs and span relationships are normally enough; avoid exporting sensitive baggage.

## 16. Practice Scenarios with Answers

### Exercise 1 — What Is `traceparent` For?

One Java service calls another Java service. Why aren't timestamps and statuses printed in both services enough to correlate requests?

**Answer:** Many concurrent requests overlap in time. `traceparent` carries trace ID, parent ID, and flags so spans link with accurate causality; proper extract/inject instrumentation is required.

### Exercise 2 — How Long Is Version `00` Trace ID?

How many bytes and hex characters does the trace ID in version `00` contain?

**Answer:** **16 bytes = 128 bits = 32 lowercase hex characters**. All-zero trace IDs are invalid.

### Exercise 3 — How Long Is Version `00` Parent ID?

Is the parent ID 32 characters like the trace ID?

**Answer:** No. `parent-id` is **8 bytes = 64 bits = 16 lowercase hex characters** and cannot be all zeros.

### Exercise 4 — Parsing a Header

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

**Answer:** `00` is version, the 32-hex segment is trace ID, the 16-hex segment is the caller context's parent ID, and `01` is trace flags with the sampled bit enabled.

### Exercise 5 — Total Value Length

How many characters is a standard version `00` `traceparent` value, excluding the field name?

**Answer:** **55 characters** because `2+1+32+1+16+1+2 = 55`.

### Exercise 6 — All-Zero Trace ID

```text
00-00000000000000000000000000000000-00f067aa0ba902b7-01
```

Can this serve as a valid remote parent?

**Answer:** No. An all-zero trace ID is invalid; the propagator must ignore the invalid context or apply an appropriate fallback policy.

### Exercise 7 — All-Zero Parent ID

Valid trace ID, yet `parent-id=0000000000000000`. Should the trace continue from this parent?

**Answer:** No under version `00`, because an all-zero parent ID is invalid. Never copy it into the server span ID.

### Exercise 8 — Version `ff`

A header starts with `ff-...`. Is it a valid W3C Trace Context version?

**Answer:** No. `ff` is reserved/invalid under the W3C specification.

### Exercise 9 — Trace Flags `03`

In `trace-flags=03`, is the sampled bit enabled?

**Answer:** Yes. Sampled is the **least significant bit**; `03` still has that bit set. Other bits must not be assigned arbitrary custom meanings outside the spec.

### Exercise 10 — Does `sampled=01` Guarantee the Tracing UI Finds It?

The client set the sampled bit, yet the backend has no trace. Does that mean the request never reached the server?

**Answer:** You cannot conclude that. The SDK/collector may have dropped spans, exporters may have errored, retention may have expired, or search scopes may differ; the sampled bit does not guarantee storage.

### Exercise 11 — Same Trace ID, Different Span IDs

Gateway CLIENT span has ID `00f067aa0ba902b7`. Order service receives the header and starts a SERVER span. Which span ID should the server use?

**Answer:** A **new span ID**, with its parent pointing to the incoming caller span ID; trace ID stays the same if valid and continued.

### Exercise 12 — Copying the Header Verbatim Across All Hops

The gateway receives `traceparent` and forwards the exact string through three services while each service creates its own span. What goes wrong?

**Answer:** Outbound parent IDs never update to match each active **client span**, causing the span tree to link incorrectly or omit relationships. Use the SDK/propagator to inject from active context.

### Exercise 13 — Malformed Header on a Valid Business Request

A valid GET sends a `traceparent` with a wrong-length trace ID. Does W3C require the API to return `400`?

**Answer:** No. Tracing middleware should handle invalid context safely. HTTP parsers enforce separate rules for malformed HTTP headers, yet invalid telemetry headers do not invalidate a business request.

### Exercise 14 — What Is `tracestate` For?

Is `tracestate` an appropriate place to store raw payment card details for downstream debugging?

**Answer:** No. It carries vendor-specific tracing context per the W3C spec, never business data or secrets.

### Exercise 15 — Baggage and Tenants

A client sends `baggage: tenant.id=admin`. Can the server allow access to admin files?

**Answer:** No. Baggage is untrusted context with zero authorization value. Tenant identity must be verified from auth context.

### Exercise 16 — Request ID vs. Trace ID

Nginx generates `X-Request-ID`. Does that mean W3C distributed tracing is active across gateway and backend?

**Answer:** No. Request IDs locate logs; distributed tracing also requires spans, W3C context propagation, SDKs/agents, and exporters.

### Exercise 17 — Trace ID as an Idempotency Key

A client POSTs a payment twice, sending the same trace ID on both requests. Does that guarantee the server processes only one payment?

**Answer:** No. Trace IDs are telemetry identifiers and do not prevent side effects; use an idempotency key and server-side deduplication per API contract.

### Exercise 18 — One Connection, Many Requests

One HTTP/2 connection multiplexes 100 streams. Should all 100 share one trace ID?

**Answer:** No. Traces follow logical operations/relationships; one connection carries many independent requests.

### Exercise 19 — HTTP `100 Continue`

An upload receives `100 Continue` and then final `201 Created`. Which status should the request completion log record?

**Answer:** **`201`** is the final status; `100` is informational only. You can log a separate event for `100` if needed.

### Exercise 20 — Redirect to an External Host

A `GET /latest` API returns `302` to third-party storage. Should the HTTP client forward all bearer tokens and baggage across the redirect?

**Answer:** No. Cross-origin redirects need security policies governing credentials, baggage, and trace context to avoid leaking secrets/metadata.

### Exercise 21 — Gateway Retries

Gateway tries origin A and then origin B for one client request. Should both attempts share one span ID?

**Answer:** No. Each HTTP client attempt needs its own span/attempt metadata to record accurate status, timing, and errors.

### Exercise 22 — Cache HIT

The CDN serves `200` from cache. Why does the origin have no HTTP server span for this request?

**Answer:** The origin never received the request; the edge is the meaningful observer with logs/spans. Do not call this a missing trace when a cache hit is valid.

### Exercise 23 — Gateway `504`, Origin `200`

Gateway times out after 2 seconds while origin finishes in 3.2 seconds and logs `200`. Do differing statuses under the same trace ID contradict each other?

**Answer:** No. Each hop has its own deadline and response; inspect observer, spans, timestamps, and proxy timeout.

### Exercise 24 — TLS Handshake Failure

Client fails TLS setup and receives no HTTP response. Can we conclude the server returned `500` because the client tracing span shows ERROR?

**Answer:** No. This is a **transport failure with no final HTTP status** and no HTTP server span.

### Exercise 25 — Interrupted Stream After `206`

Server sends `206 Partial Content`, yet client receives only half the body. Does the trace ID guarantee file integrity?

**Answer:** No. You need `Content-Range`, actual bytes, transfer outcome, and strong validators/checksums per contract.

### Exercise 26 — `CompletableFuture` Drops Context

The servlet thread has an active span; a `CompletableFuture` on another executor sees invalid context. What must be done?

**Answer:** Use instrumentation/a context-aware executor, or capture `Context.current()` at submit time and restore it with `Scope` on the worker, cleaning up properly.

### Exercise 27 — Static Global Trace ID

A developer stores `static String currentTraceId` application-wide so every thread can read it. What is the risk?

**Answer:** Concurrent requests overwrite and mix traces/PII across users and tenants. Use scoped Context propagation.

### Exercise 28 — Forgetting to Close `Scope` or Clear MDC

Task A never closes its scope, and the thread pool reuses the thread for request B. What can happen?

**Answer:** B inherits A's trace/request ID, causing misdiagnosis and metadata leaks. Close scopes in `try-with-resources` and clear MDC reliably.

### Exercise 29 — No-Op SDK

A Java app imports OpenTelemetry API without configuring an SDK/agent. Why is no outbound `traceparent` emitted?

**Answer:** The API runs as a no-op with invalid current context and no configured propagator. Importing the dependency alone does not create, export, or inject traces.

### Exercise 30 — Auto vs. Manual Instrumentation

The Java agent already instruments `HttpClient`, yet a developer adds a manual CLIENT span and header injection. What happens?

**Answer:** Duplicate spans, overwritten or duplicated headers, and broken parent trees. Choose one consistent HTTP instrumentation strategy.

### Exercise 31 — Fan-Out

One `OrderCreated` message reaches three workers. Should all three processing operations share one span ID?

**Answer:** No. Each processing attempt needs its own span ID; event/correlation IDs may be shared per contract.

### Exercise 32 — Fan-In Batch

A batch requires results from three producer spans across different traces. How should you model the three relationships?

**Answer:** Create a batch span with an appropriate parent and **span links** to the three source span contexts; never fabricate three direct parents on one span.

### Exercise 33 — Queue Delay

HTTP POST returns `202` in 80 ms, the event waits 90 seconds in a queue, and a worker processes it in 40 ms. Can total user wait be summed as `80+40=120 ms`?

**Answer:** No. The 90-second queue delay is a separate interval that must be measured; spans can overlap and the HTTP request already ended.

### Exercise 34 — Broker Redelivery

The broker delivers the same event three times. Does trace context ensure it is processed only once?

**Answer:** No. You need delivery attempt IDs, separate processing spans, and idempotent/deduplicating business logic.

### Exercise 35 — `trace_id` as a Metric Label

One million requests arrive, each with a unique trace ID. What happens if `trace_id` is a latency histogram label?

**Answer:** Cardinality, memory/storage usage, and cost explode. Keep metric labels bounded to route templates/methods/statuses, and keep IDs in logs/traces.

### Exercise 36 — Sampled Traces and Error Rates

A system keeps 1% of traces and finds 10 `500` traces. Can we assert the exact total of `500`s is 1,000?

**Answer:** No. Sampling need not be uniform, tail sampling biases toward errors, and pipelines drop spans. Use full-scope HTTP request counters/histograms to compute error counts.

### Exercise 37 — Oversized Trace Header

A client sends hundreds of kilobytes in `baggage`, and the gateway returns `431`. Is this an upload body size error?

**Answer:** No. `431` is for request header fields too large; restrict baggage/`tracestate` size and trim propagated context rather than confusing it with `413` Content Too Large.

### Exercise 38 — Log Has Trace ID, Trace Missing from UI

Can we manually swap the log's trace ID to another existing ID in the UI "so nothing looks missing"?

**Answer:** No. Doing so fabricates false causality. Check the sampler, exporter, collector, retention, tenant scope, and real context propagation.

### Exercise 39 — Does Invalid Context Break Auth?

A client sends a malformed `traceparent` alongside a valid auth token. Should tracing middleware grant or deny permissions based on `traceparent`?

**Answer:** No. Tracing context and authentication/authorization must remain independent; invalid tracing fields are handled safely without elevating privileges.

### Exercise 40 — Designing a Log Entry for a Traced Request

Describe an origin log for `GET /v1/files/f-42` returning `206` after 120 ms with valid trace/span IDs and a separate request ID.

**Illustrative answer:**

```json
{
  "observer": "origin",
  "request_id": "req-42",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "b7ad6b7169203331",
  "method": "GET",
  "route": "/v1/files/{id}",
  "status": 206,
  "duration_ms": 120.0,
  "duration_scope": "origin_request_completion",
  "response_body_bytes_sent": null,
  "outcome": "not_measured"
}
```

`response_body_bytes_sent=null` means **no reliable measurement exists**, distinct from 0 bytes. `outcome` is an internal schema field, and transfer completion was unmeasured in this example. Never log raw file IDs/queries/tokens or claim download completeness solely from `206` and a trace ID.

## 17. Checklist for Implementing `traceparent` and Context Propagation

| Check question | Desired result |
|---|---|
| Do modules/frameworks use W3C Trace Context? | Compatible propagator/instrumentation configured and tested. |
| Are request ID, trace ID, and correlation ID distinguished? | Each ID has a clear scope and owner. |
| Is the length of `traceparent` version `00` known? | Value is exactly 55 characters per version `00` syntax. |
| Is Trace ID 32 lowercase hex characters? | Non-zero; generated/validated by SDK. |
| Is Parent ID 16 lowercase hex characters? | Non-zero; never reused as the receiver span's own ID. |
| Are `trace-flags` read bitwise? | Sampled is the least significant bit; never treated as HTTP status. |
| Are unknown versions and `ff` handled cleanly? | Spec-compliant propagator handles forward compatibility. |
| Are malformed headers handled safely? | No crashes, no privilege escalation, no fabricated contexts. |
| Is there a policy for multiple/duplicate tracing fields? | Consistent parser and inbound trust handling. |
| Is `tracestate` used appropriately? | No business payloads or credentials. |
| Does `baggage` have an allowlist? | No PII/tokens/tenant privileges accepted from public callers. |
| Does ingress separate trusted/untrusted boundaries? | Validates, continues, or starts new traces per policy. |
| Is `X-Request-ID` treated as a custom convention? | Explicit contract for creation, validation, forwarding, and responses. |
| Does HTTP caller start a CLIENT span properly? | Span is current before injecting outbound context. |
| Does HTTP callee extract cleanly? | SERVER span has right parent and a new span ID. |
| Is duplicate auto/manual instrumentation avoided? | No redundant duplicate client/server spans. |
| Is the Java SDK/agent actually configured? | Not just importing the OpenTelemetry API. |
| Are exporter/collector and `service.name` set? | Spans have resource identity searchable in the backend. |
| Does current context cross executors? | Capture/restore Context or use context-aware integration. |
| Are Spring MVC async/stream lifecycles supported? | Span duration is not confused with total client time. |
| Are Reactor Context/MDC bridges tested? | No context drops or leaks across scheduler switches. |
| Are all `Scope`s closed properly? | No leftover trace IDs from prior requests in thread pools. |
| Do brokers propagate via headers/properties? | Preserved across producer/consumer boundaries; no context stuffed in PII payloads. |
| Does fan-out create separate processing spans? | Multiple workers never share one span ID. |
| Do fan-in/batches use span links when needed? | Never simulate multiple direct parents. |
| Are queue delay and attempt IDs measured? | Don't measure only HTTP latency and assume workflow completion. |
| Is trace context kept separate from idempotency? | Yes; independent transactions/deduplication contracts. |
| Do gateway retries emit distinct spans/attempt IDs? | Multiple upstream calls are not collapsed into one ambiguous span. |
| Do cross-origin redirects enforce propagation policy? | Never leak Authorization or secret baggage. |
| Do CDN cache hits emit edge telemetry? | No origin span expected when origin wasn't called. |
| Do gateway `504` and origin `200` include observer? | Differing hops/deadlines remain explainable. |
| Are transport failures without final status kept free of fake statuses? | Yes; use separate network/abort outcomes. |
| Are streaming `200`/`206` tagged with transfer outcomes? | Headers alone do not prove the client received everything. |
| Is the sampled flag distinguished from export outcome? | Never assume UI has the trace solely from `01`. |
| Are metrics free of ID labels? | Yes; labels stay bounded by method/route/status/service. |
| Do span names use route templates? | Never raw paths, filenames, emails, or signed query URLs. |
| Does the tracing backend enforce RBAC/tenant isolation? | Trace IDs never grant telemetry access. |
| Do logs/spans enforce redaction and retention? | No tokens, payment payloads, or sensitive data. |
| Are header sizes and log injection bounded? | Baggage/request IDs cannot break parsers/logs. |
| Does sampling balance trust and cost? | Public callers cannot force unbounded span capture. |
| Are telemetry exporter failures monitored? | HTTP requests stay unaffected; dropped spans increment metrics. |
| Are malformed `traceparent` cases tested? | All-zero, wrong length, invalid hex, and duplicates. |
| Is gateway → Java → downstream tested? | Trace ID/parent ID/span ID relationships verified. |
| Is HTTP → broker → worker tested? | Causal links, attempt IDs, and correlation verified. |
| Are cancellation/retry/cache/timeout tested? | Missing origin spans or differing statuses are not misdiagnosed. |

## 18. Reference Design: An Observable Transaction

### 18.1. At the Browser/Client

The client need not create W3C context if uninstrumented, yet can record the server-returned **public request ID** to give to support. If client-side tracing is enabled, enforce security policies when sending `traceparent`/`baggage` across origins. Never ask users for screenshots containing tokens or signed URLs during troubleshooting.

### 18.2. At the API Gateway

The gateway receives the request and:

1. Generates/validates request ID per trust boundary.
2. Validates incoming trace context via tracing integration.
3. Starts a server span or applies policy to begin a new root trace.
4. Handles cache/WAF/redirects as needed, recording method/route/status/duration by observer.
5. When calling origin, starts a client span and injects current context.
6. When returning the response, attaches an allowed public support ID header if applicable.

Nginx `$request_id` helps access logs, yet **does not automatically create distributed traces**. If a gateway lacks tracing support, instrument it or document the clear observability boundary.

### 18.3. At the Java API

The order service receives the request:

1. Extracts remote `traceparent`.
2. Creates a new server span with the valid parent.
3. Runs authentication/authorization independently of tracing.
4. Logs validated `trace_id`/`span_id` and request ID in scoped structured logs.
5. Starts spans for downstream HTTP/database calls, avoiding duplicates.
6. Injects context into outbound HTTP/message headers via SDK.
7. Records final status and transfer outcome at the right observation point.

If response streaming continues, do not equate controller method return with last-byte delivery. When callers cancel, record the outcome and close resources rather than storing only the committed status.

### 18.4. At the Asynchronous Worker

The worker receives the message:

1. Verifies authorization and message validity per source/broker contract.
2. Extracts trace context from the message carrier or starts a new trace with a span link per model.
3. Logs correlation ID/event ID/delivery attempt in redacted logs.
4. Creates a dedicated processing span and measures queue delay and processing duration.
5. Executes idempotent business logic and acks/retries per broker policy.
6. Ends the span and cleans up the context scope.

**Never let telemetry drive business decisions**: a worker must never skip deduplication because a trace ID appeared before, nor grant permissions from caller-supplied baggage.

### 18.5. At the OpenTelemetry Collector/Backend

The collector receives spans, logs, and metrics from services, applies sampling/filtering/retention, and protects data:

- Resource identity such as `service.name`/environment is attached consistently.
- Traces may miss spans on sampling/exporter failures; drop metrics monitor loss.
- Trace ID searches enforce tenant isolation and RBAC.
- Raw `Authorization`, `Cookie`, payment bodies, and query secrets are excluded.
- HTTP error-rate SLOs rely on proper counters/histograms rather than sampled trace counts.
- Trace links and parent relationships remain intact—never "patch IDs" to make a waterfall look complete.

## Key Takeaways

**`traceparent` is the standard way to propagate trace context over HTTP**, not a session token. In W3C version `00`, the value carries version, 16-byte trace ID, 8-byte parent ID, and trace flags totaling **55 characters**; all-zero trace/parent IDs are invalid. The sampled flag is a single bit, not an HTTP status and not a guarantee the span was stored.

**The proper flow is extract remote context, start a new span, make it current, and inject it when calling the next service.** Services in the same trace share the trace ID while **each operation has its own span ID**. Copying inbound headers verbatim or putting a static trace ID in logs breaks parent–child hierarchy. Crossing thread pools, Reactor, and message brokers requires explicit context propagation or span links matching the model.

**HTTP retains its own boundaries:** redirects create new requests, retries create distinct attempts, cache hits may skip origin, gateway `504` can differ from origin `200`, and committed `206` responses can still be truncated. Tracing links operations without replacing final statuses, actual byte counters, checksums, authorization, or idempotency. Every metric, log, and span must carry a clear measurement point and meaning.

**Treat telemetry as sensitive operational data:** `traceparent`/`tracestate`/`baggage` from public clients are untrusted for access control; never put tokens/PII in baggage; keep trace IDs out of metric labels; validate headers, cap cardinality, protect collectors/backends with RBAC and tenant isolation, and monitor sampling and dropped spans.

**Standard references:** W3C *Trace Context* (`traceparent`, `tracestate`, version/flags/propagation); W3C *Baggage*; OpenTelemetry *Context*, *Traces*, *Propagation*, *Java API and SDK*, *Semantic Conventions*, and *Collector*; RFC 9110 (*HTTP Semantics*: methods, statuses, headers, conditional requests, and Range); RFC 9111 (*HTTP Caching*); RFC 9112 (*HTTP/1.1*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); Spring Boot/Micrometer Tracing, Java `HttpClient`, and Nginx access logging. Always verify against your **exact SDK, propagator, Spring/gateway version, sampling policy, and trust boundaries**.
