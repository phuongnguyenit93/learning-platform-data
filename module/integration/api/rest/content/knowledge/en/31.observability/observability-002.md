# Structured Logging for Requests, Responses, and Errors

> **Chapter:** Observability  
> **Module:** **INTEGRATION_API_REST** — learning to design REST APIs by resource, URI, HTTP method, and status; clarifying data contracts, pagination, caching, idempotency, OpenAPI, authentication, authorization, and error handling, with practical implementation in Java/Spring or equivalent technologies.
>
> **Principle:** Every HTTP handling pass must leave searchable, correlatable evidence that is **truthful about the processing outcome**, without leaking secrets. Structured logging is one part of system observability; it does not replace metrics, tracing, or testing.

## 1. The Problem: A Request Fails Without Explaining Why

Suppose the frontend sends:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: 8032e886-585f-475e-8dc0-8adf7c0f6875
Content-Type: application/json

{"sku":"SKU-1008","quantity":2}
```

The API returns:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
X-Request-ID: 8c5f1789-7d59-46ef-83a1-6e43db6d45e6

{
  "type": "https://api.example.test/problems/dependency-unavailable",
  "title": "Unable to process order right now",
  "status": 503,
  "requestId": "8c5f1789-7d59-46ef-83a1-6e43db6d45e6"
}
```

If the log only contains:

```text
Error while creating order
```

then the on-call engineer does not know which request failed, which upstream broke, whether the 503 happened before or after writing to the DB, how long processing took, or whether a retry could create a duplicate order. Nor should you "add context" by dumping raw `Authorization` headers, the order JSON, and stack traces containing customer data.

Instead, a structured log event might look like:

```json
{
  "@timestamp": "2026-11-18T14:32:11.421Z",
  "level": "INFO",
  "service.name": "orders-api",
  "service.version": "2.8.1",
  "deployment.environment": "production",
  "event.name": "http.server.request.completed",
  "request.id": "8c5f1789-7d59-46ef-83a1-6e43db6d45e6",
  "trace.id": "d8eaa2bb6ccf4f04a3452ab118cdf711",
  "span.id": "3d57ac035c1bb5e7",
  "http.request.method": "POST",
  "http.route": "/v1/orders",
  "http.response.status_code": 503,
  "duration_ms": 187,
  "outcome": "failure",
  "error.code": "DEPENDENCY_UNAVAILABLE"
}
```

This is a **sample schema chosen by the API team**; not every encoder automatically emits these exact field names. SDK/collector versions often use `traceId`/`spanId` or map to OpenTelemetry conventions; standardize within your pipeline so queries stay consistent.

After this lesson, learners can:

1. Distinguish free-text logs from schema-driven event logs; define fields for requests, responses, and errors.
2. Design `requestId`, `traceId`, `spanId`, event names, and error codes to link a request across controllers, security filters, downstreams, and workers.
3. Log accurate HTTP method, route template, status, and duration—including `401`, `403`, `404`, `429`, `5xx`—and understand async/streaming cases where status is not yet settled.
4. Emit JSON logs with Java/Spring Boot using controlled SLF4J/MDC, `@RestControllerAdvice`, and Problem Details.
5. Test log completeness, secret redaction, emission counts, performance, and privacy boundaries.

## 2. What Is Structured Logging?

Free-text log:

```text
2026-11-18 21:32:11 ERROR Failed request POST /v1/orders in 187ms: user=alice, error=timeout
```

Structured log:

```json
{
  "timestamp": "2026-11-18T14:32:11.421Z",
  "severity": "ERROR",
  "service": "orders-api",
  "event": "http.server.exception",
  "route": "/v1/orders",
  "method": "POST",
  "elapsed_ms": 187,
  "request_id": "8c5f1789-7d59-46ef-83a1-6e43db6d45e6",
  "error_type": "UpstreamTimeoutException",
  "error_code": "DEPENDENCY_TIMEOUT"
}
```

Structured logging turns information into **typed key–value pairs with consistent semantics**. The backend writes JSON or the logging framework ships attributed events to a collector; search tools can filter `route=/v1/orders`, group by `error_code`, compare durations, link traces, and build dashboards.

### 2.1. What Makes a Schema Useful?

- **Stable:** the same meaning uses the same field name across services—e.g., `duration_ms` is always elapsed time in milliseconds.
- **Typed:** status is an integer, duration is numeric, timestamp is ISO 8601 UTC—never a string in one event and a number in another.
- **Contextual:** includes service, environment, route, method, and request ID or trace ID.
- **Classified:** includes event name, outcome, and error code; never force machines to parse prose inside `message`.
- **Bounded:** fields belong to an allowlist, strings have sensible max lengths, and raw requests/bodies are never copied verbatim.
- **Lifecycle-managed:** defines retention, viewer access controls, policy-based deletion/masking, and incident-investigation procedures.

**Structured logging does not mean logging everything.** Stuffing an entire JSON body into a `payload` field is technically a JSON log, yet it wastes storage, leaks PII, creates high cardinality, and can breach collector limits.

### 2.2. Logs, Metrics, and Traces Complement Each Other

| Signal | Answers Best | Example |
|---|---|---|
| **Logs** | What specific event occurred, and for what exact reason? | Request `req-123` was rejected due to `ORDER_NOT_OWNED`. |
| **Metrics** | What are overall rates, trends, and latency? | Requests/s, 5xx ratio, p95 duration. |
| **Traces** | Where was time spent across steps and services? | API 50 ms, DB 20 ms, payment 350 ms. |

Do not create metric labels from `request.id`/`orderId`/`userId`: cardinality will explode. Metrics use bounded dimensions like route template, status class, and method. Logs and traces are queried by specific identifiers under appropriate access controls.

## 3. Designing Three Event Types: Request, Response, and Error

There is no single mandatory schema. You can adopt OpenTelemetry Semantic Conventions, Elastic Common Schema, or an internal standard; what matters is that it is **agreed upon, documented, and tested**. Below is a reference contract.

### 3.1. Minimum Log Field Table

| Field | Type | Example | Rule |
|---|---|---|---|
| `@timestamp` | UTC timestamp string | `2026-11-18T14:32:11.421Z` | When the event occurred. |
| `level` | enum | `INFO`, `WARN`, `ERROR` | Based on severity, not mechanically on HTTP status. |
| `service.name` | configured string | `orders-api` | Deployment/service name, never client-supplied. |
| `service.version` | build string | `2.8.1` | Links logs to the deployed release. |
| `deployment.environment` | enum | `production` | Must not contain secret configuration. |
| `event.name` | bounded string | `http.server.request.completed` | Event identifier for queries and alerts. |
| `request.id` | valid ID string | UUID | Correlates HTTP request across logs and responses. |
| `trace.id`/`span.id` | trace-format string | 32/16 hex chars | Present when tracing instrumentation is configured. |
| `http.request.method` | string | `GET`, `POST` | Received method; handle unknown methods safely. |
| `http.route` | route pattern | `/v1/orders/{id}` | Never use raw URI containing IDs or query strings. |
| `http.response.status_code` | integer | `201`, `404`, `503` | **Log only once status is actually determined.** |
| `duration_ms` | number | `187` | Measure elapsed time with a monotonic clock. |
| `outcome` | enum | `success`, `rejected`, `failure`, `unknown` | Classify per contract, not inferred from `message`. |
| `error.code` | bounded app code | `DEPENDENCY_TIMEOUT` | Kept stable across releases. |
| `error.type` | error class/kind | `UpstreamTimeoutException` | Do not put raw user messages here. |

Optional fields when genuinely needed: `http.request.body.size` (byte count, not body), `network.protocol.name`, classified client category, downstream service, retry attempt, **hashed/HMAC** idempotency fingerprint, checked record count, and non-PII random job ID. Do not force every request to carry every field; events should distinguish non-applicable fields from fields lost due to instrumentation failure.

### 3.2. When Should Inbound Requests Be Logged?

An application may emit `http.server.request.started` upon arrival to observe long-running in-flight requests:

```json
{
  "event.name": "http.server.request.started",
  "request.id": "req-123",
  "http.request.method": "GET",
  "http.route": "unmatched",
  "service.name": "orders-api"
}
```

**Note:** The route template may not yet be matched by the framework at ingress time; logging `http.route=unmatched` or omitting the field is more honest than logging raw `/v1/orders/ord-1001?token=...`. In high-volume systems, emitting both start and completion events doubles event volume unnecessarily; you can track in-flight work with a metric and emit **one completion event** per request.

### 3.3. Response/Completion Event

When the HTTP pipeline finishes and the status is known, log one completion event:

```json
{
  "event.name": "http.server.request.completed",
  "request.id": "req-123",
  "http.request.method": "GET",
  "http.route": "/v1/orders/{id}",
  "http.response.status_code": 200,
  "duration_ms": 32,
  "outcome": "success",
  "response.body.bytes": 527
}
```

Include `response.body.bytes` only if the server measures actual written bytes; the `Content-Length` header does not always match bytes transmitted, especially with streaming, chunking, or compression. If not measured, **do not fabricate 0**.

**One completion event per request** makes counting and debugging reliable. However, some frameworks trigger `ERROR` dispatch, `ASYNC` dispatch, or duplicate filters; placing logging in the wrong hook can double-count requests. For long polling, streaming, or client disconnects, define whether "completed" means server logic finished or the response actually flushed/closed—never claim `200` reached the client merely because the status was set.

### 3.4. Error Event and Problem Details

Error events should classify the **error category** and **recoverability**, not copy every exception message:

```json
{
  "event.name": "http.server.exception",
  "level": "ERROR",
  "request.id": "8c5f1789-7d59-46ef-83a1-6e43db6d45e6",
  "http.route": "/v1/orders",
  "error.code": "PAYMENT_PROVIDER_TIMEOUT",
  "error.type": "PaymentProviderTimeoutException",
  "dependency.name": "payment-api",
  "retryable": true
}
```

Client responses use Problem Details (RFC 9457), omitting Java class names and stack traces:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: 8c5f1789-7d59-46ef-83a1-6e43db6d45e6

{
  "type": "https://api.example.test/problems/dependency-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "requestId": "8c5f1789-7d59-46ef-83a1-6e43db6d45e6"
}
```

Support engineers can look up the `requestId` in logs. **A request ID is not an authentication credential or a secret granting access**; always enforce authorization when querying logs, jobs, or error details. Never log full payment responses or card data just to "debug a 503."

## 4. Request ID, Trace ID, Span ID: Similarities and Differences

### 4.1. Three Identifiers for Three Scopes

| ID | Scope | Creation / Propagation |
|---|---|---|
| `request.id` | One HTTP invocation at the edge or one customer-supportable transaction per policy. | Generated by API/gateway; returned to client via `X-Request-ID` if needed. |
| `trace.id` | A call chain across services participating in one distributed trace. | Created/read by tracing instrumentation via W3C Trace Context when trusted. |
| `span.id` | One sub-operation within a trace (HTTP server, DB, upstream call). | Tracing instrumentation. |
| `job.id` | Asynchronous work resource that may live for hours. | Persisted by job service, tenant-checked on query. |

Do not conflate `Idempotency-Key` with a request ID: the same POST intent retried three times produces three request IDs while sharing **one idempotency key**. Do not log the raw key if it could enable inference or replay attacks; log a controlled fingerprint or simply `idempotency.replayed=true`.

`traceparent` is a W3C standard header for propagating traces; managed by instrumentation, it carries version, trace ID, span ID, and trace flags. Never parse it ad hoc and treat every client-sent `traceparent` as trustworthy identity evidence. A system may continue valid trace context on public requests, but it must enforce a trust/sampling policy and never treat arbitrary `baggage` as permissions or authoritative data.

### 4.2. Flow Across Two Services

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as orders-api
    participant P as payment-api
    participant L as Log collector
    B->>A: POST /v1/orders
    A->>A: requestId=R1, traceId=T1
    A->>P: HTTP + propagated trace context
    P->>P: spanId=S2, dependency work
    P-->>A: 503 / timeout
    A->>L: exception event (T1, R1)
    A->>L: completion event (T1, R1, 503)
    A-->>B: 503 + X-Request-ID=R1
```

When Micrometer Tracing/OpenTelemetry is configured, logs within spans of the same trace share `traceId` while having distinct `spanId` values. Request ID `R1` remains valuable for customer support even when the trace is dropped by sampling or the collector is unavailable.

### 4.3. Request ID Sources Must Be Controlled

A client can send:

```http
X-Request-ID: hello%0AERROR%20fake-log
```

Never copy this value verbatim into logs or responses. Two strategies exist:

1. **Generate a fresh UUID/ULID at the gateway/API** regardless of caller headers; if upstream correlation is needed, store trusted sources separately.
2. **Accept incoming IDs only from a trusted gateway**, validating format, length, character set, and spoofing resistance; otherwise generate a new ID.

Later in this lesson, the Spring code generates a **fresh UUID** per request, which is straightforward to govern and prevents caller-driven log injection or collisions. In production with multiple gateways, define clearly **who owns ID generation** and avoid unintended duplicate identifiers.

## 5. Privacy and Security Boundaries When Logging

Logging centralizes data, so a "log as much as possible" design quickly turns into a high-risk store of sensitive information.

### 5.1. Do Not Log These by Default

| Source | Examples to Avoid | Replace With |
|---|---|---|
| Headers | `Authorization`, `Cookie`, `Set-Cookie`, API keys, session IDs | `auth.type=Bearer`, `auth.result=invalid` if needed—never raw tokens. |
| Query string | `?token=...`, `?email=...`, `?code=...` | `http.route` and allowlisted parameter names if genuinely useful. |
| Request/response body | Passwords, payment details, addresses, phone numbers, profile data | Byte size, schema version, item count, standardized error code. |
| Raw URL | `/users/alice@example.com/orders/...` | `/users/{userId}/orders/{id}`. |
| Stack trace / exception | Exception messages with SQL, tokens, or provider bodies | `error.code` and `error.type`; stack traces only in protected sinks after review. |
| User, tenant, IP | Email, personal IDs, full IP | Classification or pseudonymized/HMAC ID with clear purpose and access control. |
| Baggage / tracing attributes | Client-supplied arbitrary strings | Allowlist; never treat as trusted data. |
| Uploaded files | Sensitive filenames/paths, upload contents | Verified file type, byte count, scan result, opaque object ID. |

Masking a few keywords with regex after serializing a whole body **is not enough**. A JSON body may have `accessToken`, `access_token`, `secret`, nested fields, escaped strings, or binary payloads; string filters can miss patterns or corrupt data. The safe approach is to **allowlist fields up front** and log only intentionally designed metadata.

### 5.2. Log Injection and Client-Controlled Input

Suppose a client sends a `User-Agent` containing newlines or specially crafted HTML/JSON. Never concatenate single-line text like:

```java
// Anti-pattern: allows newline injection, leaks secrets, and breaks formatting.
log.info("Request: " + request.getRequestURI()
    + ", Authorization: " + request.getHeader("Authorization"));
```

A structured encoder escapes control characters inside JSON **values**, yet you still must cap lengths and omit unneeded fields. Never turn `userAgent`, `path`, `userId`, or `orderId` into metric labels; classify untrusted log fields carefully to avoid unbounded storage growth.

### 5.3. Stack Traces and Sensitivity

Stack traces are invaluable when debugging tricky 5xx failures. However, exception messages from DB or HTTP libraries can carry SQL parameters, tokenized URLs, or partner response bodies. Practices:

- Emit structured error events with **stable codes** (`error.code`) across all environments.
- Write stack traces only to sinks with restricted permissions/retention and scrubbed sensitive messages; consider sampling repeated errors.
- Include exception causes only under an established exception-scrubbing policy; never echo causes into Problem Details.
- Log **once at the authoritative error-handling layer**, rather than having controller, service, gateway, and advice all dump stack traces for the same failure.

If 404 is a normal contract outcome, do not log every 404 as `ERROR` with a stack trace. When 404 rates spike anomalously, metrics and alerts determine whether it indicates scanning abuse or a broken deployment.

## 6. Logging at the Right Moment in the HTTP Lifecycle

An HTTP request traverses multiple layers:

```mermaid
flowchart TD
    R[HTTP ingress/gateway] --> F[Correlation & request logging filter]
    F --> S[Security filters: authn/authz/CSRF]
    S --> M[DispatcherServlet & handler mapping]
    M --> C[Controller]
    C --> B[Service/DB/downstream]
    B --> E[Exception handler or normal return]
    E --> X[Response serialization]
    X --> F2[Completion event + status/duration]
    F2 --> O[HTTP client]
```

Where you instrument determines what you can observe:

- **Logging in the controller:** misses 401/403 from security filters, 404s matching no handler, and parse errors before method invocation.
- **Logging in the service:** has business context but does not yet know the final HTTP status, and risks duplicate transaction logs.
- **Edge Servlet filter:** sees most requests reaching the app and can log method, response status, and HTTP duration; must handle async/error dispatches, filter ordering, and uncommitted responses.
- **Gateway/ingress:** sees requests before the app, gateway-generated statuses, and network metadata; may differ from internal service statuses.
- **HTTP client instrumentation:** logs outbound calls with sanitized route/host, latency, and dependency status; avoids logging raw URLs, queries, or credential headers.

### 6.1. Do Not Log a False 200 on Unhandled Exceptions

A naive filter:

```java
try {
    chain.doFilter(request, response);
} finally {
    log.info("status={}", response.getStatus());
}
```

can log the default `status=200` if an exception escapes and the container **has not yet** changed the status to 500. This is a serious observability bug: dashboards report success while the client receives 500.

For exceptions **handled by `@RestControllerAdvice`**, the filter resumes normally and sees the updated status, accurately logging 500/503. When an exception **escapes the filter chain**, mark `outcome=unhandled` instead of asserting an unknown status; capture final status at the container, ingress, or appropriate error-dispatch hook.

### 6.2. Async, Streaming, and Client Disconnects

- `Callable`, `DeferredResult`, or Servlet async can cause `doFilter` to return **before** the response finishes.
- `SseEmitter`, streaming responses, and file downloads hold connections open; `status=200` when headers are set does not prove the client received all bytes.
- Background workers processing after `202 Accepted` are **separate jobs**; log `job.accepted`, `job.started`, and `job.failed/succeeded` linked by job ID and appropriate trace/link context.
- Client disconnects can raise `IOException` while streaming; log at an appropriate level without confusing them with business 500 bugs.
- In WebFlux/Reactive apps, do not rely on Servlet-style thread-local MDC persisting across schedulers; use Reactor Context and compatible tracing instrumentation.

The lab below illustrates a filter for **synchronous Servlet requests**. For async or streaming endpoints, extend it with `AsyncListener`/container hooks or lifecycle-aware instrumentation and verify in tests. Never cite a synchronous example as proof that streamed responses were delivered completely.

## 7. Spring Boot Practice: Emitting JSON Logs and Correlation

Examples assume **Java 17+**, **Spring Boot 3.4+**, Spring MVC/Servlet, SLF4J 2, and Logback. On Boot 3.0–3.3, JSON encoder/Logback configuration differs and must be adapted. The sample targets synchronous APIs; jobs/async require dedicated lifecycle logging.

### 7.1. Configuring Format and Service Identity

In Spring Boot 3.4+, built-in structured logging can be enabled:

```yaml
spring:
  application:
    name: orders-api

logging:
  structured:
    format:
      console: logstash
  level:
    root: INFO
    example.orders: INFO
```

This emits JSON to stdout; your deployment environment (container runtime, collector, log backend) must parse it and enforce timestamps, retention, access control, and redaction. Exact key names and emitted attributes depend on the actual SLF4J/Logback formatter/encoder configuration. **Inspect the actual JSON output**—never assume every `addKeyValue` lands at the root unmodified.

On Boot 3.0–3.3, use a compatible JSON encoder instead of `logging.structured.format.console`; do not paste that property and assume structured logging is active when the formatter ignores it.

### 7.2. Filter Generating Request ID and Completion Event

`OncePerRequestFilter` using the SLF4J fluent key–value API (2.x). The code touches only allowlisted metadata—never reading bodies or raw paths/queries:

```java
package example.orders.observability;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.servlet.HandlerMapping;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public final class RequestCompletionLogFilter extends OncePerRequestFilter {
    public static final String REQUEST_ID_ATTR = "observability.requestId";
    private static final Logger LOG =
        LoggerFactory.getLogger(RequestCompletionLogFilter.class);

    @Override
    protected void doFilterInternal(HttpServletRequest request,
                                    HttpServletResponse response,
                                    FilterChain chain)
            throws ServletException, IOException {

        long startNanos = System.nanoTime();
        String requestId = UUID.randomUUID().toString();
        request.setAttribute(REQUEST_ID_ATTR, requestId);
        response.setHeader("X-Request-ID", requestId);
        MDC.put("requestId", requestId);

        boolean returnedNormally = false;
        try {
            chain.doFilter(request, response);
            returnedNormally = true;
        } finally {
            try {
                if (!request.isAsyncStarted()) {
                    long durationMs = TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - startNanos);

                    Object routeAttr = request.getAttribute(
                        HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
                    String route = routeAttr instanceof String value
                        ? value : "unmatched";

                    var event = LOG.atInfo()
                        .addKeyValue("event.name",
                            "http.server.request.completed")
                        .addKeyValue("request.id", requestId)
                        .addKeyValue("http.request.method", request.getMethod())
                        .addKeyValue("http.route", route)
                        .addKeyValue("duration_ms", durationMs);

                    if (returnedNormally) {
                        int status = response.getStatus();
                        String outcome = status >= 500 ? "failure"
                            : status >= 400 ? "rejected" : "success";
                        event.addKeyValue("http.response.status_code", status)
                             .addKeyValue("outcome", outcome);
                    } else {
                        // Container may not have switched default 200 to 500 yet.
                        event.addKeyValue("outcome", "unhandled");
                    }
                    event.log("HTTP request processing finished");
                }
            } finally {
                MDC.remove("requestId");
            }
        }
    }
}
```

**Design rationale:**

1. **`System.nanoTime()`** measures monotonic elapsed time; the JSON logger supplies the wall-clock timestamp on the log event, avoiding negative or jumping durations from `System.currentTimeMillis()` clock adjustments.
2. **Server-generated UUID** avoids trusting client-supplied `X-Request-ID`. Returning `X-Request-ID` in the response lets support correlate customer reports. If an upstream gateway generates trusted IDs, align on one policy so you do not create two disconnected identifiers.
3. **`MDC.put`/`remove`** binds context to the thread during synchronous handling; `remove` inside `finally` is critical because servlet threads are pooled and reused. Never call `MDC.clear()` indiscriminately, as that can wipe trace context or other frameworks' data.
4. **`HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE`** retrieves `/v1/orders/{id}` once MVC matches a handler. When security blocks a request before MVC, the route may be `unmatched`—an intentional privacy trade-off; if exact routes are needed for 401s, obtain them via controlled gateway or security-route mapping.
5. **`returnedNormally`** does not imply 2xx: `@RestControllerAdvice` or `SecurityFilter` can emit 4xx/5xx and return normally. When an exception escapes the chain, the sample avoids logging a bogus status.
6. **`response.getStatus()`** is meaningful when the response completes synchronously within the filter chain; for async or streaming requests the sample **skips the completion event** because the exchange is not finished yet. Add `AsyncListener` or appropriate instrumentation, or async requests will lack completion logs.
7. SLF4J `addKeyValue` attaches **structured key–value attributes**; a JSON encoder must be configured to serialize them. With a plain-text formatter, output may remain unstructured text.

In multi-filter setups, verify `@Order` and dispatcher types so each request emits one event; do not assume `OncePerRequestFilter` prevents duplicate logs across redispatches by name alone. To observe full async outcomes, attach `AsyncListener#onComplete`, `onTimeout`, `onError`, and `onStartAsync`; since callbacks run on different threads, pass fields explicitly or via tracing context rather than relying on stale MDC.

### 7.3. Error Handler: Problem Details and Error Codes

Create a domain exception with a stable code. Never embed request bodies or upstream payloads in exception messages:

```java
package example.orders.api;

public final class PaymentProviderUnavailable extends RuntimeException {
    public PaymentProviderUnavailable() {
        super("payment_provider_unavailable");
    }
}
```

Handle it in `@RestControllerAdvice`; one exception maps to HTTP `503` and one classified error event:

```java
package example.orders.api;

import example.orders.observability.RequestCompletionLogFilter;
import jakarta.servlet.http.HttpServletRequest;
import java.net.URI;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OrderErrorAdvice {
    private static final Logger LOG =
        LoggerFactory.getLogger(OrderErrorAdvice.class);

    @ExceptionHandler(PaymentProviderUnavailable.class)
    ResponseEntity<ProblemDetail> unavailable(
            PaymentProviderUnavailable ex,
            HttpServletRequest request) {

        Object attr = request.getAttribute(
            RequestCompletionLogFilter.REQUEST_ID_ATTR);
        String requestId = attr instanceof String s ? s : "unavailable";

        LOG.atError()
            .addKeyValue("event.name", "http.server.exception")
            .addKeyValue("request.id", requestId)
            .addKeyValue("error.code", "DEPENDENCY_UNAVAILABLE")
            .addKeyValue("error.type", ex.getClass().getSimpleName())
            .addKeyValue("dependency.name", "payment-api")
            .log("Dependency request failed");

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Unable to process order right now");
        problem.setTitle("Dependent service unavailable");
        problem.setType(URI.create(
            "https://api.example.test/problems/dependency-unavailable"));
        problem.setProperty("requestId", requestId);

        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .cacheControl(CacheControl.noStore())
            .body(problem);
    }
}
```

The filter logs the **completion event** with status 503; the advice logs **one error event** with the cause code, capturing two distinct kinds of information. If infrastructure already has a centralized 5xx handler, log errors at **one** authoritative layer to avoid duplicates in every service method.

This is a **targeted exception handler**, not a catch-all `Exception` handler turning everything into 500/503. Production APIs must preserve semantics for `400` validation, `401` authentication, `403` authorization, `404` missing resources, `409` idempotency/concurrency, and `429` rate limits, as well as errors raised in gateways or security filters outside MVC—not everything passes through `@RestControllerAdvice`.

### 7.4. Proportionate Logging for 4xx Errors

Several situations do not warrant stack traces:

| Case | Response | Recommended Logging |
|---|---|---|
| Missing/expired token | `401` | Completion event plus bounded security reason code if needed; never log token. |
| Token present, missing scope | `403` | Completion event; optionally an access-controlled security audit event. |
| Resource not found | `404` | Completion event at INFO; avoid ERROR log spam. |
| Malformed JSON body | `400` | Validation failure code; never log bodies containing PII. |
| Idempotency key conflict | `409` | Contract/business code; never log raw key. |
| Rate limit exceeded | `429` | Completion event and metric counter; sample/throttle logs under flood. |
| DB/downstream unavailable | `503` | Completion + error event with classified cause. |
| Unexpected programming bug | `500` | Error event with protected stack trace, alerted by rate. |

Do not treat a client's `4xx` as a server incident by default. For `403` caused by **object-level authorization**, logs must never reveal another owner or tenant to someone not authorized to read that data.

### 7.5. Correlating with Micrometer Tracing/OpenTelemetry

To link logs with distributed traces, use Micrometer Tracing with the OpenTelemetry bridge managed by Spring Boot dependency versions:

```kotlin
// build.gradle.kts (Spring Boot Gradle plugin and dependency management)
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
```

Example configuration:

```yaml
management:
  tracing:
    sampling:
      probability: 0.10
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
```

When properly configured, logs inside an active span receive `traceId`/`spanId` via MDC; JSON field names depend on your encoder. A 10% sampling rate is an **example**, not a universal default; tune it to volume and debugging needs. Even if a trace is dropped by sampling or not exported, the request ID still remains in logs. Never populate MDC `traceId` manually from an arbitrary header; use the tracer/propagator to validate format and manage context.

**Outbound observability:** HTTP client instrumentation creates spans for dependency calls, while application structured logs should record business decisions or error codes when needed. For OAuth Bearer tokens or cookies, never log raw request/response bodies or headers from downstreams. When using `WebClient`, `CompletableFuture`, or `@Async`, propagate trace context via the proper scheduler/executor hooks; manual MDC copying is error-prone and leaks across threads.

### 7.6. Logging Large or Streamed Responses

Never register `ContentCachingRequestWrapper`/`ContentCachingResponseWrapper` globally just to "log bodies"; wrappers copy large payloads, spike RAM, break streaming, and require `copyBodyToResponse()` so clients still receive data. If payload debugging is unavoidable on a single endpoint:

- Enable temporarily via a feature flag in a controlled environment or scope.
- Log only allowlisted fields, cap byte/record counts, and never buffer large bodies.
- Exclude file uploads, tokens, passwords, payment data, and personal responses.
- Turn it off when the debug window expires and purge data per retention rules.
- Add tests verifying clients still receive the **exact** response body, status, and headers.

For uploads, downloads, and SSE, log metadata instead: `bytes_read`, `bytes_written`, verified `file_type`, `duration_ms`, `stream.outcome`, and `client_disconnected` rather than bodies. If measuring bytes with a wrapper, measure **actual** bytes rather than trusting `Content-Length`.

## 8. Logging Across Services, Retries, and Async Jobs

### 8.1. Outbound HTTP Clients

A service calling `inventory-api` should emit classified outbound logs:

```json
{
  "event.name": "http.client.request.completed",
  "service.name": "orders-api",
  "dependency.name": "inventory-api",
  "http.request.method": "GET",
  "http.route": "/v1/stock/{sku}",
  "http.response.status_code": 504,
  "duration_ms": 801,
  "attempt": 2,
  "error.code": "UPSTREAM_TIMEOUT",
  "request.id": "req-123"
}
```

Never put raw URLs with `?api_key=...` or sensitive SKUs into `http.route`. When clients retry, distinguish **each attempt** from the **logical operation** so you can see why one inbound request triggered five outbound calls; attempt-level logs may need sampling under heavy retries.

In the OpenAPI/REST contract, timeouts, `429`, `503`, and `Retry-After` govern retry behavior. Logging helps analyze retry amplification but does not enforce idempotency. State-changing POSTs require idempotency keys and transactions to prevent duplicate side effects after timeouts.

### 8.2. Long-Running Jobs and Separating HTTP Requests from Tasks

`POST /v1/report-jobs` returns `202 Accepted` after durably enqueuing work. The HTTP request emits a completion event:

```json
{
  "event.name": "http.server.request.completed",
  "http.route": "/v1/report-jobs",
  "http.response.status_code": 202,
  "request.id": "req-123",
  "job.id": "job-72e4",
  "outcome": "success"
}
```

Later, the worker logs separately:

```json
{
  "event.name": "job.failed",
  "job.id": "job-72e4",
  "job.type": "ORDERS_EXPORT",
  "attempt": 3,
  "duration_ms": 72000,
  "error.code": "EXPORT_STORAGE_UNAVAILABLE",
  "outcome": "failure"
}
```

Do not retroactively rewrite the `202` log as an error just because the job later failed; `202` truthfully reflects **work accepted**, not guaranteed completion. Link the job to the originating request via `job.id` or an appropriate trace link/context; the job status endpoint must enforce authentication and tenant authorization—never treat a job ID from logs as permission to read data.

### 8.3. Multi-Instance Applications

Each replica writes stdout JSON and a collector ships it to centralized storage; record `service.instance.id`/pod if available, but do not rely solely on hostnames for correlation. Never use an in-memory queue as the only store for critical logs because a crash loses events. Security and compliance audits require durability guarantees; **application logs are normally best-effort** and must not serve as an immutable audit ledger or primary system of record.

If the collector disconnects, enforce bounded buffers and backpressure so the logging pipeline neither exhausts heap/disk nor blocks all requests. Clearly distinguish fail-safe modes for mandatory audit records from best-effort application debug logs.

## 9. Bringing Logging Under Automated Test

Testing HTTP status codes and JSON bodies alone does not prove logs are usable for diagnostics. Conversely, grepping logs for `"error"` proves neither schema compliance nor security. Test at the proper layers.

### 9.1. Testing Request IDs at the HTTP Boundary

Assume the app registers `RequestCompletionLogFilter` and exposes a public test endpoint `GET /v1/health`. Using Spring Boot + MockMvc:

```java
package example.orders.observability;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class RequestIdIntegrationTest {
    @Autowired MockMvc mvc;

    @Test
    void generatesDistinctIdsAndReturnsOneToCaller() throws Exception {
        var first = mvc.perform(get("/v1/health")).andReturn();
        var second = mvc.perform(get("/v1/health")).andReturn();

        String a = first.getResponse().getHeader("X-Request-ID");
        String b = second.getResponse().getHeader("X-Request-ID");

        assertThat(a).isNotBlank();
        assertThat(b).isNotBlank().isNotEqualTo(a);
        assertThat(a).matches(
            "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}");
    }
}
```

This test verifies the header and ID generation; it does not assert that JSON logs contain all fields. When Spring Security is active, configure `/v1/health` as public or supply a valid test principal. Verify completion events separately using a Logback `ListAppender`/test appender or captured stdout JSON: parse each line with Jackson, inspect `event.name`/`request.id`/`http.response.status_code`, and match against the HTTP response. Locate **events by request ID** rather than relying on fragile log ordering across the application context.

### 9.2. Testing Error Mapping and Leak Prevention

Create a service fixture that throws `PaymentProviderUnavailable` and invoke `POST /v1/orders`. Verify:

1. The HTTP response is `503` with `application/problem+json` and no stack trace, token, or upstream body.
2. `X-Request-ID` equals `requestId` in Problem Details.
3. Exactly one `http.server.request.completed` event has `status_code=503` and `duration_ms>=0`; one `http.server.exception` event has `error.code=DEPENDENCY_UNAVAILABLE`.
4. No log contains raw `Authorization`, `Cookie`, request/response bodies, or queries with secrets.
5. `401`/`403` rejections from the security filter **also** emit completion events rather than logging `200`.
6. Validation `400` and missing-resource `404` are logged at their configured level/policy without automatic ERROR stack traces.

Conceptual assertion example (requires a test appender storing parsed key-value events):

```java
// Pseudocode: events are records parsed from the JSON formatter output.
// Assert status matches the real HTTP response, matching request.id to avoid cross-test noise.
var complete = events.stream()
    .filter(e -> "http.server.request.completed".equals(e.name()))
    .filter(e -> expectedRequestId.equals(e.requestId()))
    .findFirst().orElseThrow();

assertThat(complete.statusCode()).isEqualTo(503);
assertThat(complete.durationMs()).isGreaterThanOrEqualTo(0);
assertThat(events).noneMatch(e -> e.serialized().contains("Bearer secret"));
```

This is illustrative pseudocode, **not a Jackson/Logback API**. In real code, use `ListAppender<ILoggingEvent>` or captured JSON output to inspect events and assert schema/encoder behavior for your actual library versions.

### 9.3. Commonly Missed Edge Cases to Test

| Scenario | Must Prove |
|---|---|
| 200, 201, 204 | One completion event per request; no body logged. |
| 400 invalid JSON | Filter logs actual status; does not save raw JSON. |
| 401 missing/expired JWT | Security filter still observed; Bearer token never logged. |
| 403 scope/owner/tenant | Does not reveal owner/tenant of the denied object. |
| 404 missing resource / unmatched route | Route contains no raw ID or secret query params. |
| 409 idempotency conflict | Does not log raw idempotency key or duplicate side effects. |
| 429 from gateway | Gateway logs carry status and correlation; app may not see the request. |
| 500 exception before status is set | Does not log fake `status=200`; container/gateway logs final status. |
| 503 from downstream timeout | Error code, dependency name, and duration accurate; no partner body logged. |
| Async `Callable`/`DeferredResult` | Completion logged when async finishes, not when filter returns early. |
| Streaming/SSE/files | Lifecycle/measured bytes logged, client disconnect handled; no full-body buffering. |
| Retries / duplicate requests | Distinguishes request ID from idempotency key and attempt number. |
| Headers/queries with newlines | JSON encoder escapes control chars; dangerous fields excluded. |
| High load | Logging does not block requests or exceed disk/collector quotas. |
| Reused thread pool | MDC request ID cleaned up, never leaks to the next request. |
| Request across 3 services | Trace context links hops; IDs and versions suffice for lookup. |

### 9.4. Load Testing and Pipeline Observability

Generate mixed load: fast `GET`s, business `POST`s, `401` floods, `429`s, dependency timeouts, uploads, and background jobs. Compare p95 latency, CPU, log bytes per request, collector throughput, drop rate, and ingestion lag **before and after** enabling JSON logging. Even structured events incur serialization, I/O, and storage costs.

Keep logging-pipeline SLOs separate from API SLOs: **API error rates** do not necessarily rise when a collector breaks, yet losing logs blinds incident response. Verify logging behavior when the backend is unavailable: bounded buffers, sensible sampling backoff, priority retention for error/security events, and alerts on drop rates.

## 10. Querying, Retention, and Dashboards

### 10.1. Finding a Failed Request

A user sends `X-Request-ID=req-123` to support. Illustrative log query (pseudo filter DSL):

```text
service.name = "orders-api"
AND request.id = "req-123"
ORDER BY @timestamp ASC
```

Ideally this returns the completion event, optional error event, outbound dependency events, and trace ID to open the trace. Do not grant support blanket access to every tenant's logs unnecessarily; enforce access control, access auditing, and purpose-limited data extraction.

### 10.2. Useful Dashboards

- HTTP `5xx`/`4xx` rates by `http.route` and `service.version`.
- `p95`/`p99` request duration from metrics/traces; if computed from logs, account for sampling and drops.
- Top `error.code` values, which dependency triggers the most `503`s, and timeout rates.
- `401`/`403`/`429` rates by route/security policy within privacy limits.
- Dropped log counts, ingestion lag, daily log volume, and collector saturation.
- Percentage of requests with `request.id` and `trace.id`; correlation coverage after deploys.
- Whether error spikes coincide with `service.version` or gateway configuration changes.

**Cardinality:** `route=/v1/orders/{id}` beats `/v1/orders/ord-1001` for aggregation. Error codes should come from a bounded enum; never group dashboards by raw exception messages since every message can vary.

### 10.3. Retention and Leak Prevention

- Tier retention: short for debug logs, investigation-scoped for application logs, policy-mandated for security audits. Never keep all logs forever by default.
- Encrypt transport to collectors and storage at rest per environment, restricting viewers with IAM/RBAC.
- Enforce deletion/minimization policies and mask or pseudonymize user identifiers if genuinely required, evaluating re-identification risk.
- Separate high-durability/compliance audit logs from application debug logs and business DB records.
- Alert if the logging pipeline starts emitting `Authorization`, `Cookie`, or non-allowlisted identifiers.
- Never change the logging contract without updating dashboards, alerts, and downstream queries.

## 11. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
|---|---|---|
| `log.info("request: {}", request)` | `toString()` may omit details or leak secrets; hard to parse. | Allowlisted fields only in a fixed JSON schema. |
| Logging raw URI/query | Leaks IDs/tokens and blows up cardinality. | Route template + correlation ID. |
| Logging `Authorization`/cookies/bodies | Exposes credentials/PII in the log backend. | Omit by default; log event type and error code. |
| Logging every 4xx as ERROR + stack | Noise, cost, and hides real server bugs. | INFO completion; error/security audit per policy. |
| Logging stack traces at every layer | One fault repeats 5–10 stacks, cluttering analysis. | One authoritative handler logs scrubbed causes. |
| Using `Date.now()`/wall clock for elapsed time | Clock sync jumps can yield negative or skewed durations. | `System.nanoTime()` / monotonic timer. |
| Filter `finally` logs 200 on unhandled exceptions | Dashboards falsely show success. | Log `outcome=unhandled`; log status only when known. |
| Completing log right after `doFilter` for async | Logs prematurely or misses final status. | `AsyncListener` / lifecycle hooks / tracing. |
| Forgetting to clear MDC | Leaks request IDs across pooled threads/requests. | `remove` in `finally` plus proper context propagation. |
| Trusting arbitrary client `X-Request-ID` | Log injection, spoofed correlation, oversized IDs. | Generate server-side or validate from trusted gateway. |
| Matching routes by raw path | Every order/user becomes a separate "endpoint." | Framework route template with safe fallback. |
| JSON is just a string inside `message` | Collector struggles to index/query fields. | Structured encoder verified against real output. |
| Enabling global body capture | OOMs, breaks streaming, leaks PII. | Metadata-only logging and TTL-bound debug allowlists. |
| Logging "per retry" without `attempt` | Cannot tell retry storms from logical requests. | Include `attempt`, trace/span, and logical operation ID. |
| Treating logs as the primary ledger | Logs can drop when collectors fail. | Use DB/outbox/audit ledger for mandatory records. |

## 12. Practice Exercises

### Exercise 1 — Event Schema Design

Design log schemas for `GET /v1/orders/{id}`, `POST /v1/orders`, and `POST /v1/report-jobs`. For each endpoint, define required and optional fields, `outcome` enum values, status, error codes, request/trace IDs, version, route, duration, and strictly forbidden data. Explain why `orderId` and full `?filter=...` strings must not become metric labels.

**Expected output:** at least three valid JSON events, a table describing field/type/meaning, and a masking rule set.

### Exercise 2 — Investigating a 503 Request

A client receives `503` and `X-Request-ID=req-501`. Logs show:

```text
http.server.request.completed: req-501, POST /v1/orders, 503, 987ms
http.client.request.completed: req-501, payment-api, 504, 900ms
http.server.exception: req-501, PAYMENT_PROVIDER_TIMEOUT
```

Reconstruct the timeline, distinguish provider timeout from invalid client input, design the returned Problem Details payload, and explain why you **must not** send raw exception or payment bodies to the client. Add an idempotent retry policy for POST to prevent duplicate orders.

### Exercise 3 — Fixing a Logging Filter

Given:

```java
try {
    chain.doFilter(req, res);
} finally {
    log.info("uri={}, token={}, status={}",
        req.getRequestURI(),
        req.getHeader("Authorization"),
        res.getStatus());
}
```

Identify at least **six** defects: raw URL, leaked credential, potentially bogus status, missing duration, missing route template, missing request ID, async lifecycle bug, duplicate dispatch risk, and lack of structured format. Rewrite it using the filter from Section 7, and add tests for 200, 401, unhandled exceptions, and reused thread-pool requests.

### Exercise 4 — Verifying the JSON Formatter

Enable JSON logging for your Spring Boot version. Send two requests with distinct request IDs and statuses. Capture stdout or use a test appender, parse each line as JSON, and assert exact **field types** (integer status, numeric duration), routes free of IDs/raw queries, request ID matching the response, and absence of tokens. Explain how to detect if `addKeyValue` attributes are omitted by the encoder.

### Exercise 5 — Async and Background Jobs

Design `POST /v1/report-jobs` returning `202`, where the worker fails after 30 seconds and the client polls `GET /v1/report-jobs/{id}`. Write at least four events spanning the HTTP and job lifecycles, describe how `job.id` links them, and explain why the initial `202` status **does not change to `500`** after the job fails. For streaming responses, identify the final logging hook and how client disconnects are distinguished.

### Exercise 6 — Privacy and Storage Policy

A team wants to log full request/response bodies to debug payment errors. Counter with a threat model and propose an alternative schema: endpoint template, operation ID, field count, payload byte size, error code, dependency status, and request ID. Specify retention, IAM/RBAC, automated token-leak checks, cost/quotas, and a TTL-limited debug toggle.

### Self-Check Questions

1. Why can a JSON log containing the entire body in a `payload` field still be an unsafe design?
2. How do `request.id` and `trace.id` compare and differ in scope?
3. Why log route templates instead of raw URIs containing IDs?
4. If `chain.doFilter` throws before the container updates the status, what goes wrong if the filter logs 200?
5. Can `@RestControllerAdvice` handle every error from Spring Security or the gateway?
6. Why must `MDC.remove()` sit inside `finally`?
7. How does `202 Accepted` on a job-creation request relate to a subsequent `job.failed` event?
8. Should every `401` log an ERROR stack trace? When is a separate audit event warranted?
9. Does `Content-Length` prove how many response bytes were actually transmitted?
10. Why might a client supply a request ID while the server must not trust it unconditionally?
11. Does structured logging replace metrics and distributed tracing?
12. How do you test that the encoder emits JSON matching the schema rather than only checking the log message text?

**Evaluation criteria:** A successful design emits events usable for incident investigation; maintains accurate correlation and HTTP status; leaks no credentials or PII; handles 4xx/5xx/async properly; controls logging cost; and includes automated tests.

## 13. Pre-Production Checklist

- [ ] Event schema is versioned; field names and types are consistent across services.
- [ ] Request ID is returned to clients and correlated in logs; trace context propagates via trusted instrumentation.
- [ ] Completion events log HTTP method, route template, status **only when determined**, and monotonic duration.
- [ ] Errors have bounded codes/types; HTTP Problem Details return safe messages and request IDs.
- [ ] Security 401/403, validation 400, rate-limit 429, and 5xx errors are observed at the right layers.
- [ ] No logging of `Authorization`/`Cookie`/`Set-Cookie`, secrets, raw bodies, or raw URIs/queries containing tokens.
- [ ] Exception stacks are not logged repeatedly; stack messages are protected from PII/tokens.
- [ ] No metric labels created from request IDs, user IDs, order IDs, or free-form messages.
- [ ] MDC is cleaned up; async, reactive, and streaming lifecycles have dedicated hooks and tests.
- [ ] JSON encoder is tested on real output; correlation across gateway and downstreams is queryable.
- [ ] Tested across 2xx/4xx/5xx, exceptions before status commit, retries, and client disconnects.
- [ ] Log byte limits, sampling/throttling, drop monitoring, and ingestion-lag alerts are in place.
- [ ] Retention, encryption, RBAC/access auditing, and deletion mechanisms are defined.
- [ ] Dashboards and alerts query by route/status/error code rather than parsing text messages.

## 14. Conclusion and References

In REST APIs, structured logging answers **which request, where, with what HTTP status, how long it took, and what category of failure occurred**. Capturing the HTTP lifecycle accurately, correlating via request and trace IDs, and excluding credentials/PII matter just as much as writing JSON. Test logging alongside security filters, exception handling, distributed calls, async execution, and large payloads; otherwise logs may look tidy while misrepresenting reality.

Useful reference documentation:

- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — standard attribute and event names for HTTP and tracing.
- [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/) — log records, severity, resources, and trace correlation.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — `traceparent`, `tracestate`, and context propagation.
- [SLF4J Manual](https://www.slf4j.org/manual.html) — fluent logging, key–value pairs, and MDC.
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html) — logging configuration and structured logging by version.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — Micrometer Tracing, metrics, and instrumentation.
- [Spring Framework — Servlet Filters](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html) — `OncePerRequestFilter` and filter request handling.
- [Spring Framework — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html) — `ProblemDetail` and exception handling.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status/method semantics and responses.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — HTTP error response format.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — events, log injection, excluded data, and operational security.
