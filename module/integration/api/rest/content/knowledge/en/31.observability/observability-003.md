# Correlation ID, Trace ID, and Context Propagation over HTTP

A user reports: "I called `POST /v1/orders` at 10:03, the app returned `504 Gateway Timeout`, yet the order later appeared anyway." In a multi-service architecture, a request can traverse an API gateway, `orders-api`, `inventory-api`, `payment-api`, databases, and a message broker. If each component logs under its own isolated identifier, engineers struggle to prove which records belong to **the same invocation** or which step consumed the time.

A **Correlation ID** links related events under a shared identifier. A **Trace ID** identifies a distributed trace while a **Span ID** identifies each unit of work inside that trace; components propagate context over HTTP so tracing tools assemble steps into a dependency and timing graph. Together they address different facets of the same observability problem.

This lesson belongs to the **Observability** chapter of module `INTEGRATION_API_REST`, where we design REST APIs around resources, URIs, HTTP methods, and status codes, combined with error handling, pagination, caching, idempotency, authentication, authorization, and Java/Spring testing. The running example is `orders-api` calling `inventory-api` over HTTP when a user creates an order. The goal is not merely printing a UUID into logs, but establishing a **context-propagation contract with trust boundaries** that preserves linkage across gateways, async tasks, and dependencies.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish `X-Request-ID`/`X-Correlation-ID`, `trace-id`, `span-id`, `traceparent`, `tracestate`, `baggage`, and `Idempotency-Key`.
2. Follow a REST request across a gateway and at least two services using headers, structured logs, and distributed spans.
3. Understand W3C Trace Context structure, parent–child relationships, rules for choosing or generating new trace IDs, and the difference between sampling and context creation.
4. Configure Java/Spring Boot + Micrometer Tracing/OpenTelemetry to automatically propagate `traceparent` via instrumented HTTP clients and log correlation IDs safely.
5. Protect data and context from spoofing, log injection, leaks via `baggage`/`tracestate`, cross-tenant exposure, and high-cardinality metrics.
6. Write HTTP, MockMvc, and integration tests covering response headers, MDC cleanup, trace propagation, async execution, and error responses.

## 2. Different Identifiers Answer Different Questions

Suppose an order-creation request calls inventory and pricing, then retries inventory once:

| Identifier / Concept | Question It Answers | Scope & Lifecycle | Standard or Convention? |
|---|---|---|---|
| **Correlation ID** | Which logs/events belong to the same transaction or request to reconcile? | Per system convention: one HTTP request, workflow, or business transaction | Usually a **custom header**, e.g., `X-Correlation-ID` |
| **Request ID** | Which specific HTTP call at this edge was this? | Usually one ingress request; retries may receive new request IDs | Usually a **custom header**, e.g., `X-Request-ID` |
| **Trace ID** | Which spans belong to the same distributed trace? | Entire trace, spanning services and branches | W3C Trace Context: 16-byte `trace-id` |
| **Span ID** | Which specific instrumented work unit is this? | One span—e.g., HTTP server, HTTP client, JDBC query | W3C Trace Context: 8-byte `parent-id` in `traceparent` |
| **Trace flags** | Are there special sampling or debug hints? | Part of trace context, forwarded across hops | W3C trace flags; does not replace authorization |
| **Idempotency-Key** | Do two mutating requests share the same intent to prevent duplicates? | Governed by API contract and server idempotency TTL | Application contract; **never** conflate with correlation/trace ID |
| **Business ID** (order ID, payment ID) | Which domain resource is affected? | Resource lifecycle | Domain identifier; requires authorization checks on lookup |

Do not force **one ID to do everything**. When a client retries a `POST` after a timeout, the system may record **two request IDs** and **two trace IDs** sharing one `Idempotency-Key`, both tied to a single `orderId`. Some systems keep one correlation ID across retries or background events for workflow reconciliation. Your contract must state each ID's meaning and relationships explicitly.

```mermaid
flowchart LR
    C[Client request] --> G[Gateway]
    G --> O[orders-api]
    O --> I[inventory-api]
    O --> P[pricing-api]
    I --> D[(Inventory DB)]
    O --> Q[(Orders DB)]
    T[One trace ID] -.-> G
    T -.-> O
    T -.-> I
    T -.-> P
    E[Correlation ID for support] -.-> G
    E -.-> O
    E -.-> I
```

A trace ID is not a business "transaction ID." Traces can be sampled out, lose spans on collector failures, or split at system boundaries; correlation IDs in logs provide backup lookup. Conversely, a shared correlation ID alone reveals neither parent–child structure nor the critical path, so it cannot replace distributed tracing.

### Example Structured Log Using These IDs

```json
{
  "timestamp": "2026-11-18T03:03:12.541Z",
  "level": "ERROR",
  "service": "orders-api",
  "route": "POST /v1/orders",
  "status": 504,
  "correlationId": "d71c102a-e92f-4c1b-8f83-669046b18f80",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "errorCode": "INVENTORY_TIMEOUT",
  "durationMs": 835
}
```

These fields are illustrative, not a mandatory schema for every logger. `route` should be a normalized template rather than a URI containing tokens or PII. Never log `Authorization`, `Cookie`, full query strings, or order payloads just for tracing. `traceId`/`spanId` open the trace; `correlationId` enables support lookup when no trace was stored.

## 3. HTTP Contract for Correlation IDs

No single HTTP correlation header is interpreted identically by every gateway and framework. Two common names are `X-Request-ID` and `X-Correlation-ID`. Pick **one name and one clear meaning**, document it in OpenAPI and across gateways/services, and avoid inventing different names in every layer.

Assume this system contract:

- `X-Correlation-ID` is a canonical 36-character UUID v4; the public gateway generates a fresh one for every new request and returns it to the client.
- `X-Request-ID` (if used) applies per HTTP attempt and is never reused as a business ID.
- Internal services accept correlation IDs forwarded by a **trusted gateway/upstream** over authenticated connections, include them in logs, and propagate them downstream.
- If the header is missing or malformed at a managed boundary, apply a defined policy: generate a fresh ID with warning telemetry, or reject per internal API rules. Never blindly turn a megabyte-sized header value into a metric label or log field.

Example public API call:

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Type: application/json
Idempotency-Key: idem-20261118-42

{"items":[{"sku":"SKU-42","quantity":1}]}
```

The gateway attaches the correlation ID internally and on the final response:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_731
Content-Type: application/json
X-Correlation-ID: d71c102a-e92f-4c1b-8f83-669046b18f80
Cache-Control: no-store

{"id":"ord_731","status":"PENDING"}
```

Clients can cite the correlation ID when reporting issues to support, yet the API must never allow anyone holding only that ID to read logs or data belonging to another tenant. A correlation ID **is neither a credential** nor proof of ownership. For **cross-origin** web apps, JavaScript can read `X-Correlation-ID` only if the API exposes it via `Access-Control-Expose-Headers: X-Correlation-ID` alongside an appropriate CORS origin/credentials policy.

`4xx/5xx` error responses should also include the correlation ID—even errors produced by authentication filters, rate limiters, or the gateway—so users can report an ID without sending access tokens or full request dumps.

### 3.1. Generating IDs and Preventing Public Spoofing

A client might send `X-Correlation-ID: admin-login` or a string with newline characters to pollute logs. Format and length validation prevents malformed values, **not untrusted header sources**. Two models exist:

1. **Ingress generates and overwrites** any correlation ID arriving from the Internet (simpler, easier to govern): callers cannot dictate internal log IDs. If client-supplied IDs are needed for support mapping, validate and store them separately as `clientRequestId` under explicit data rules.
2. **Ingress accepts client-proposed IDs** for cross-team debugging, enforcing format/length validation, rate limits, separate trust labels, and never treating the ID as lookup authorization. Attach an independent `ingressRequestId` to retain an unspoofable audit anchor.

Internally, trust the header only from proxies or services authenticated via service identity, mTLS, or network controls. Never trust a string simply because the header starts with `X-` or because the request carries a valid user JWT. Guard against case variants, duplicate headers, whitespace, and delimiters handled inconsistently between gateway and app.

## 4. W3C Trace Context: `traceparent` and `tracestate`

W3C Trace Context defines how one hop transmits **trace context** to the next over HTTP via two primary headers: `traceparent` and `tracestate`.

### 4.1. Structure of `traceparent`

Version `00` format:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
             │  │                                │                │
             │  └── trace-id: 32 hex             │                └─ flags: 2 hex
             │                                   └────────────────── parent-id: 16 hex
             └── version: 2 hex
```

Under format `00`:

| Field | Size & Requirements | Meaning |
|---|---|---|
| `version` | 2 hex digits, e.g., `00` | Format version. Parsers must follow the standard's version/compatibility rules |
| `trace-id` | 32 lowercase hex chars; **must not be all zeros** | Trace identifier, 16 bytes |
| `parent-id` | 16 lowercase hex chars; **must not be all zeros** | Span ID of the caller emitting the header, 8 bytes |
| `trace-flags` | 2 hex chars | Sampling bit used by instrumentation; never an access-control decision |

On the request to `inventory-api`, `parent-id` is the span ID of `orders-api`'s **HTTP client span** when client instrumentation creates one. When inventory creates its server span, it adopts this context as remote parent, preserves `trace-id`, and assigns a **new span ID** for its own work. Never reuse a single span ID across all services.

Example:

```http
GET /internal/v1/availability?sku=SKU-42 HTTP/1.1
Host: inventory.internal.example
Accept: application/json
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendora=opaque-state
X-Correlation-ID: d71c102a-e92f-4c1b-8f83-669046b18f80
```

`tracestate` carries vendor- or system-specific tracing metadata subject to the spec's syntax and size limits. It is **not** meant for access tokens, usernames, emails, or arbitrary business payloads. If absent or empty, `traceparent` still conveys trace context; instrumentation handles it per spec. Avoid hand-parsing or string-concatenating `traceparent` when a tracing library is installed.

### 4.2. Baggage Differs from Trace Context

W3C **Baggage** propagates contextual key–value pairs across service boundaries using a separate `baggage` header, without replacing `traceparent` or `tracestate`. In a **controlled** environment it might hold a public segment such as `release_channel=beta`. However, baggage easily propagates farther than intended—including to partner APIs if client instrumentation forwards headers automatically.

**Never place in baggage:** JWTs, API keys, session IDs, emails, phone numbers, addresses, order payloads, sensitive customer IDs, or unapproved tenant IDs. Allowlist keys, cap sizes, scope propagation/TTL, strip unnecessary baggage before third-party calls, and pass tenant context for **authorization** via dedicated authentication/authorization mechanisms rather than client-controlled baggage.

### 4.3. Sampling Is Not Loss of Context

The sampling bit in `trace-flags` expresses a sampling hint/decision. Instrumentation can preserve trace context and log `traceId` even when it **does not export every span** to the collector. Sampling policies may vary at ingress, by route type, or at the collector. Missing spans in a trace do not prove a step never executed; unsampled requests can still carry correlation IDs for log search.

Never use `trace-flags` to toggle debug mode, bypass authentication, or enable sensitive payload capture at a client's request. A remote caller can send `traceparent` with the sampled flag set; protect tracing costs via your own trust policy and sampling budget.

## 5. Propagating Context Across an HTTP Chain: One Trace, Many Spans

For a successful request, components typically generate spans as follows:

```text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736

gateway SERVER span                          [0.................450 ms]
  └─ orders-api SERVER span                    [20.............430 ms]
       ├─ orders-api CLIENT -> inventory      [35.....240 ms]
       │    └─ inventory-api SERVER span        [45...230 ms]
       │         └─ inventory DB span           [55..180 ms]
       ├─ orders-api CLIENT -> pricing         [245...325 ms]
       │    └─ pricing-api SERVER span           [255..315 ms]
       └─ orders DB span                       [335..405 ms]
```

This is an illustrative timeline, not a rigid span shape enforced across all instrumentation. Individual services may add internal spans or nest them differently depending on the HTTP framework and tracing library. **Ordering and parent relationships** matter more than identical span names everywhere.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser/client
    participant G as Gateway
    participant O as orders-api
    participant I as inventory-api
    participant P as pricing-api
    B->>G: POST /v1/orders + JWT
    G->>G: Generate/validate ID; start server span
    G->>O: HTTP + X-Correlation-ID + traceparent
    O->>O: Start server span (remote parent)
    O->>I: GET /availability + new traceparent
    I->>I: Server span, same trace ID
    I-->>O: 200 availability
    O->>P: GET /price + new traceparent
    P-->>O: 200 price
    O-->>G: 201 Created + Location
    G-->>B: 201 Created + X-Correlation-ID
```

The two calls `orders-api → inventory-api` and `orders-api → pricing-api` usually have **different `parent-id` values** because they originate from two distinct HTTP client spans. The `trace-id` stays constant so the collector stitches them into one trace. If the gateway starts a fresh trace on arrival, the edge is the trace root; if an external caller sends valid trace context, the gateway can either continue it or start a new internal trace depending on its trust policy. Both options must be chosen deliberately.

### 5.1. Per-Hop HTTP Contract

| Hop | Inbound Headers | Required Action | Forwarded Headers |
|---|---|---|---|
| Public client → gateway | Possible untrusted `traceparent`, `X-Correlation-ID` | Authenticate caller, validate headers, limit or replace context per trust policy | Trusted correlation ID + SDK-issued valid trace context |
| Gateway → orders-api | Trusted correlation ID and W3C context | Start HTTP server span, bind log context for processing scope | Active context for subsequent client spans |
| Orders → inventory | Active tracing scope | HTTP client instrumentation injects `traceparent` and filtered `tracestate`/`baggage` | Same trace ID, `parent-id` = client span ID |
| Inventory → DB | Active server span context | JDBC/DB instrumentation creates child span (if enabled) | Never inject `traceparent` into raw SQL strings |
| Orders → pricing (retry) | Same parent request | Each HTTP attempt gets its own client span; record attempt number | Do not reset trace ID merely because of retry |
| Orders → event/job | Async boundary trace/baggage policy | Per domain needs: propagate child context or create span link via supported carrier | Do not assume HTTP headers cross brokers automatically |

Propagation works over HTTP/1.1 or HTTP/2; HTTP header names are case-insensitive. Reverse proxies can strip, normalize, or overwrite headers, so inspect raw wire headers end-to-end. If gRPC is involved, gRPC metadata and deadline propagation follow a different contract; do not conflate deadlines with `traceparent`.

### 5.2. Context Across Timeouts, Retries, Redirects, and Failures

- **Timeouts / 504:** the caller can time out before the callee finishes. The trace may show the caller span ending in error while the callee span continues; logs need correlation IDs to reconcile "orphaned" work. `traceparent` neither propagates deadlines nor cancels work.
- **Retries:** one inbound HTTP request can produce multiple client spans/attempts within the same trace; never assume "one trace contains at most one inventory call." Record status, retry count, and idempotency key per policy to analyze duplicate side effects.
- **Redirects:** an HTTP client following a redirect to another origin must not accidentally leak baggage, correlation IDs, `Authorization`, or sensitive `tracestate` to third parties; enforce redirect and cross-origin header stripping on clients and gateways.
- **CORS:** browsers reading `X-Correlation-ID` require `Access-Control-Expose-Headers`. Manually sending `traceparent` from browser JS can trigger CORS preflight depending on request construction, so let the tracing SDK/instrumentation manage it rather than loosening CORS blindly for arbitrary tracing headers.
- **Caching:** cached responses can bypass business handlers; server traces differ between cache misses and cache hits. Response correlation IDs must be set **per request**, never served from a cached response generated for another user. For sensitive data, respect `Cache-Control`, `Vary`, and cache keys.

## 6. Context Propagation Must Not Weaken Security Boundaries

Propagated trace context is **externally influenced input traversing multiple systems**. It is not authentication and can carry data requiring protection.

| Risk | Failure Pattern | Mitigation |
|---|---|---|
| Spoofed correlation ID | Client injects another transaction's ID or weird log strings | Generate at edge; validate length/format; separate public ID from internal audit ID |
| Oversized/duplicate/invalid headers | Caller sends malformed `traceparent`/`tracestate`/`baggage` | Use standard propagators, enforce gateway limits, reject/ignore per policy—no lax custom parsers |
| Log injection | Client input concatenated into single-line text logs | Structured JSON logging, input sanitization, never log raw headers |
| PII leaks via `baggage`/`tracestate` | Putting email, tenant secrets, JWTs, or tokens in baggage | Allowlist keys and retention; strip before partner calls; never authorize via baggage |
| Forged sampled flag | Client forces collector to store every span | Enforce edge sampling and rate budgets; never treat sampled flag as a trusted command |
| Mistaking trace ID for authorization | `/debug/traces/{id}` readable by anyone knowing the ID | Enforce AuthN/AuthZ and tenant isolation on log/tracing backends |
| Metrics cardinality | Attaching `traceId`, `orderId`, or full URL as a label | Use only bounded route/method/status/service/dependency labels |
| Middleware bypass | Exception/auth filters respond before correlation ID is set | Order filters early in chain and test 401/403/5xx |
| Tenant crossing | Two tenants share a correlation/trace ID | Log/trace queries must filter by permissions; ID does not prove tenant |

**Trace IDs and correlation IDs are generally not secrets**, yet they provide pointers to operational records. Restrict access to observability systems, enforce retention, audit queries, and redact sensitive values. Never place raw JWTs, session cookies, emails, request bodies, card numbers, or sensitive values in span attributes; an SDK might export them outside the internal network.

**Trace context from the Internet** supports two valid strategies:

1. **Continue external trace:** use a standard W3C propagator to parse the remote parent after validation, linking partner/mobile/web traces end-to-end. Enforce sampling controls, trust boundaries, data residency, and awareness of caller-chosen trace IDs.
2. **Start a trusted trace at the edge:** discard the Internet-supplied remote parent and start an internal root trace; if business needs call for linking to the client trace, record a controlled link (e.g., an OTel Span Link) instead of trusting the remote parent. Suitable for strict trust boundaries.

Neither "always trust" nor "always reject" fits every system. The invariant is: **never use trace context to grant permissions**, never let callers dictate collection budgets, and never leak sensitive data outward.

### 6.1. Correlation ID vs. Idempotency-Key and Error Contract

Suppose the frontend sends `POST /v1/payments`, the backend commits, and the client times out. The client retries with the same `Idempotency-Key`. Each HTTP attempt can carry a new correlation ID and trace ID, yet **the backend must rely on its idempotency store** (scoped by tenant/caller and request fingerprint) to prevent charging twice. Using correlation IDs for deduplication would let callers alter semantics via a logging header with unclear TTL and ownership.

The error contract returns a non-sensitive public correlation ID:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store
X-Correlation-ID: d71c102a-e92f-4c1b-8f83-669046b18f80

{
  "type": "https://api.example.com/problems/dependency-timeout",
  "title": "Dependency timed out",
  "status": 504,
  "detail": "The order operation could not be confirmed in time"
}
```

`504` fits when a gateway component does not receive an upstream response in time. `401`/`403` still govern authentication/authorization, `429` rate limits, and `503` temporary service unavailability. Correlation IDs must resolve in gateway and service logs **without exposing internal addresses, stack traces, or access tokens** in Problem Details.

## 7. Spring Boot, Micrometer Tracing, and OpenTelemetry

In Spring Boot 3.x, the observability stack uses **Micrometer Observation/Tracing** to create/record spans and **OpenTelemetry** for context and export. Exact APIs and libraries depend on version. The examples assume Spring Boot 3.2+ with Spring-managed `RestClient.Builder`, Actuator, and the tracing bridge. When changing versions, consult that version's docs and inspect actual outbound wire headers.

### 7.1. Dependencies and Configuration

Gradle Kotlin DSL example (illustrative dependencies only; no build is run here):

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
```

In a Boot app managed via BOM/dependency management, avoid pinning incompatible library versions manually. With the OpenTelemetry tracing bridge and OTLP/HTTP, illustrative config:

```yaml
spring:
  application:
    name: orders-api

management:
  tracing:
    sampling:
      probability: 0.10
  otlp:
    tracing:
      endpoint: http://otel-collector.internal:4318/v1/traces

logging:
  pattern:
    level: "%5p [${spring.application.name:application},traceId=%X{traceId:-},spanId=%X{spanId:-},correlationId=%X{correlationId:-}]"
```

`probability: 0.10` is an illustrative 10% sampling rate, **not** a recommended default. Use high enough sampling during propagation tests; size production sampling for RPS, cost, and SLOs. Port 4318 and path `/v1/traces` illustrate an internal collector's OTLP/HTTP endpoint; configure TLS, exporter auth, and actual URLs per deployment. OTLP/gRPC uses a different protocol and configuration.

Micrometer Tracing can place `traceId`/`spanId` into MDC while a span is active so the log pattern renders them. However, configuring the log pattern alone **neither creates traces** nor preserves MDC across threads. Enable and verify the tracing bridge, `ObservationRegistry`, exporter, and actual HTTP server/client instrumentation.

### 7.2. Servlet Filter for Correlation IDs

The example below manages **correlation IDs** only, leaving `traceparent` parsing/injection to the tracing SDK. On public ingress, `app.observability.trust-internal-correlation-id=false` (default) generates a fresh v4 UUID and ignores Internet-supplied values. On internal services reachable only through a trusted gateway that overwrites external headers, you may enable `true` once direct external access is blocked.

```java
package com.example.orders.observability;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.Enumeration;
import java.util.UUID;
import java.util.regex.Pattern;
import org.slf4j.MDC;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public final class CorrelationIdFilter extends OncePerRequestFilter {
    public static final String HEADER = "X-Correlation-ID";
    public static final String ATTRIBUTE = "correlationId";
    private static final Pattern UUID_V4 = Pattern.compile(
            "^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-" +
            "[89ab][0-9a-f]{3}-[0-9a-f]{12}$");

    private final boolean trustInternalCorrelationId;

    public CorrelationIdFilter(
            @Value("${app.observability.trust-internal-correlation-id:false}")
            boolean trustInternalCorrelationId) {
        this.trustInternalCorrelationId = trustInternalCorrelationId;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String id = trustInternalCorrelationId
                ? readTrustedId(request) : null;
        if (id == null) {
            id = UUID.randomUUID().toString();
        }

        String previous = MDC.get(ATTRIBUTE);
        MDC.put(ATTRIBUTE, id);
        request.setAttribute(ATTRIBUTE, id);
        response.setHeader(HEADER, id);
        try {
            chain.doFilter(request, response);
        } finally {
            // Thread pools reuse threads; avoid leaking IDs across requests.
            if (previous == null) {
                MDC.remove(ATTRIBUTE);
            } else {
                MDC.put(ATTRIBUTE, previous);
            }
        }
    }

    private static String readTrustedId(HttpServletRequest request) {
        Enumeration<String> values = request.getHeaders(HEADER);
        if (!values.hasMoreElements()) {
            return null;
        }
        String first = values.nextElement();
        // Duplicate headers or invalid format:
        // do not treat as a trusted correlation ID.
        if (values.hasMoreElements() ||
                !UUID_V4.matcher(first).matches()) {
            return null;
        }
        return first;
    }
}
```

**Operational constraints and requirements:**

1. `@Order(Ordered.HIGHEST_PRECEDENCE)` places the filter early in the Servlet chain so Security `401`/`403` errors also receive correlation IDs. If the gateway emits errors itself, the gateway must generate/attach the ID too. Test actual filter ordering with your full configuration rather than relying solely on annotations.
2. `trust-internal-correlation-id` is a deployment setting, **not a request parameter**. Never enable it on a public API even if callers send valid JWTs. Enable only when network controls and service identity genuinely authenticate the upstream sender.
3. `UUID.randomUUID()` produces UUID v4; the regex matches canonical lowercase v4. If your contract uses ULIDs or hex IDs, update the contract and validation together.
4. `MDC` is restored in `finally`. For `@Async`, Servlet async dispatch, Reactor, and custom executors, add explicit context propagation; one thread's MDC **does not automatically travel** to another thread.
5. Calling `response.setHeader` before `chain.doFilter` ensures headers are present on responses produced inside the pipeline including errors; responses from preceding proxies/filters or aborted connections still require end-to-end verification. Never use this ID as a credential or authorization check.

### 7.3. Outbound HTTP: Auto-Propagating `traceparent`, Explicitly Forwarding Correlation ID

On Spring Boot 3.2+, inject Spring's `RestClient.Builder` so the builder participates in auto-configured observations. When Micrometer Tracing and a propagator are configured properly, HTTP instrumentation creates client spans and injects `traceparent` automatically. Do not construct `RestClient` or JDK `HttpClient` manually and **assume** Spring instruments it.

```java
package com.example.orders.integration;

import org.slf4j.MDC;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class InventoryClientConfiguration {
    @Bean
    RestClient inventoryRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://inventory.internal.example")
                .requestInterceptor((request, body, execution) -> {
                    String id = MDC.get("correlationId");
                    if (id != null) {
                        request.getHeaders().set(
                                "X-Correlation-ID", id);
                    }
                    // Active trace context is injected separately by the SDK.
                    return execution.execute(request, body);
                })
                .build();
    }
}
```

Service call example:

```java
package com.example.orders.integration;

import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

record Availability(boolean available, int units) {}

@Service
public final class InventoryGateway {
    private final RestClient inventoryRestClient;

    public InventoryGateway(RestClient inventoryRestClient) {
        this.inventoryRestClient = inventoryRestClient;
    }

    public Availability availability(String sku) {
        // SKU is validated/encoded; base URL is server-configured.
        // User/tenant authorization happens in the service beforehand.
        return inventoryRestClient.get()
                .uri(uriBuilder -> uriBuilder
                        .path("/v1/availability")
                        .queryParam("sku", sku)
                        .build())
                .retrieve()
                .body(Availability.class);
    }
}
```

This interceptor reads `MDC.get("correlationId")` at execution time. That fits **synchronous** servlet calls where MDC scope is active; in async tasks or Reactive pipelines, propagate context explicitly before invoking the client rather than storing IDs in static/global variables. Never blindly forward public `Authorization` headers downstream unless an OAuth/token-exchange contract requires it; trace and correlation headers do not grant access.

**Verify actual behavior:** inbound `orders-api` records a server span; outbound request carries `traceparent` with the same trace ID and the HTTP client span's ID, plus `X-Correlation-ID`; `inventory-api` creates a server span with the right remote parent. If missing, inspect Spring's `RestClient.Builder`, `ObservationRegistry`, tracing bridge/propagator, active scope, interceptor order, and proxies. Because sampling governs span export, do not rely solely on trace visibility in the UI as proof of propagation.

### 7.4. Recording Business Events on the Current Span

To annotate an inventory check, attach low-cardinality tags/events to the current span rather than recreating HTTP server spans already managed by instrumentation:

```java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import org.springframework.stereotype.Service;

@Service
class OrderTraceEvents {
    private final Tracer tracer;

    OrderTraceEvents(Tracer tracer) {
        this.tracer = tracer;
    }

    void markInventoryResult(String outcome) {
        Span span = tracer.currentSpan();
        if (span != null) {
            // outcome comes from a bounded set: "available", "missing", "timeout".
            span.tag("inventory.outcome", outcome);
            span.event("inventory.checked");
        }
    }
}
```

Never place raw order IDs, SKUs, emails, or tokens in span names or tags without an explicit policy and reason. If internal tracing needs search by business ID, enforce access restrictions, retention limits, and cost reviews; never turn business IDs into unbounded metric labels.

### 7.5. Correlation IDs in CORS Responses

When a cross-origin SPA needs to read the correlation ID in the browser:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Expose-Headers: X-Correlation-ID, Location
Vary: Origin
```

`Access-Control-Expose-Headers` declares **response headers** readable by JavaScript; `Access-Control-Allow-Headers` controls **request headers** in preflight and does not replace it. When the gateway **generates** correlation IDs, the frontend does not need to send `X-Correlation-ID` from JS. CORS never replaces JWTs, scopes, or per-order/tenant authorization.

## 8. Propagating Context Across Async/Reactive Code and Message Queues

A common observability gap occurs when the HTTP server span has the right trace ID, yet logs inside `@Async` or `CompletableFuture.supplyAsync` lack `traceId`/`correlationId`. Cause: **MDC and the active span typically live in an execution context** such as `ThreadLocal`, while work jumps to another thread or Reactor scheduler. Copying just a correlation ID string is not equivalent to propagating full tracing context.

### 8.1. Spring Task Executor with Context Propagation

Spring Framework 6.1+ provides `ContextPropagatingTaskDecorator` (built on Micrometer Context Propagation) to capture and restore registered contexts on task submission:

```java
package com.example.orders.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class ExecutorConfiguration {
    @Bean(name = "applicationTaskExecutor")
    ThreadPoolTaskExecutor applicationTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("orders-worker-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

Requirements: `io.micrometer:context-propagation` must be on the classpath and compatible `ThreadLocalAccessor`/tracing context accessors must be registered. The decorator **captures context at submission time** and restores it during execution, yet you must test that both custom `correlationId` in MDC and the active span arrive intact: accessors do not automatically guard arbitrary custom data. Also verify post-task cleanup so reused pool threads never leak IDs when scopes close improperly.

Never retain whole request objects or full `SecurityContext` instances in queues merely to preserve correlation IDs. For long-running background jobs, pass minimal required metadata on the message/job and authenticate worker permissions separately.

### 8.2. WebFlux / Reactor

In a Reactive pipeline, one request can hop across threads repeatedly. Calling `MDC.put` in a controller and expecting every downstream `map`/`flatMap` to see it is unreliable. Prefer **Reactor Context** paired with automatic context propagation (per your Micrometer/Spring version), and use Spring-configured `WebClient.Builder` so HTTP client instrumentation injects trace context. Framework propagators and scopes manage trace context; for custom correlation IDs, explicitly standardize whether they live in Reactor Context, Observation/Context registry, or an explicit carrier.

Logical flow:

```text
Instrumented HTTP request -> Reactor Context holds trace context
  -> reactive service
     -> WebClient GET inventory (instrumented)
     -> WebClient GET pricing (instrumented)
  -> response

Avoid:
  MDC.put("traceId", incomingHeader);
  publishOn(otherScheduler); // assuming ThreadLocal still survives
```

Test sampling, cancellation, context propagation, and MDC log correlation under concurrent load across multiple schedulers and parallelism levels. When using `CompletableFuture` with a custom `ExecutorService` or virtual threads, configure propagation explicitly rather than assuming another executor's decorator applies.

### 8.3. Event-Driven Workflows Are No Longer a Single HTTP Chain

After `POST /v1/orders`, the system may publish `OrderCreated` to Kafka/RabbitMQ and a worker may process it 30 minutes later. Never hold a synchronous parent span open for 30 minutes just to force "one long trace." Two meaningful options exist:

| Link Style | When Appropriate | Required Action |
|---|---|---|
| **Parent–child context** | Short tasks running nearly immediately as part of one request while context remains meaningful | Propagate trace context via message headers/protocol carrier using a propagator |
| **Span Link / workflow correlation** | Long queues, fan-out/fan-in, batches, or independent events | Start a new trace for the job; connect via Span Links and correlation/workflow IDs |

With message queues, instrument producers/consumers or encode a carrier via the tracing library. HTTP `traceparent` **does not appear automatically** in message headers; explicit propagation is required. Event bodies should carry only needed business IDs—never user access tokens or secrets so workers could "resume" an old request's security context. Jobs must enforce their own owner/tenant, quotas, idempotency, and business deadlines.

### 8.4. Context Across Retries and Fallbacks

When `orders-api` retries inventory:

- Each attempt can emit its own client span within the current trace.
- Retry logs should share the correlation ID alongside attempt number, outcome, and delay—never turning attempt numbers or trace IDs into **arbitrary metric label values**.
- Cache fallbacks should record the response source (e.g., `source=cache`) via a bounded tag and enforce authorization and cache policies; trace IDs never bypass tenant checks.
- If the caller times out or disconnects, downstream services may still commit. Trace/span timing reveals partial execution paths; use an idempotency store and business audit logs to verify actual domain state.

## 9. Designing Logs, Metrics, and Traces That Work in Incidents

The three observability signals reinforce each other:

| Signal | Primary Role | Role of Identifiers |
|---|---|---|
| **Logs** | Detailed events, business decisions, failure reasons, audits | `correlationId` fetches related lines; `traceId`/`spanId` link to traces |
| **Metrics** | Aggregate RPS, latency, error rates, saturation, SLOs, alerts | **Never** put correlation/trace IDs in metric labels; use exemplars if supported |
| **Traces** | Execution path, timings, parent–child structure, critical path | `traceId` groups spans; `spanId`/parent define relationships |

Suggested metrics for `orders-api`:

| Metric / Measurement | Recommended Dimensions | Why |
|---|---|---|
| `http.server.requests` (timer; export name varies by backend) | `method`, `uri` template, `status`, `outcome` | Track traffic, error rates, p95/p99 per endpoint |
| `http.client.requests` | `client.name`, method, uri template, status | Distinguish slow inventory from slow pricing |
| `orders.created.total` | Bounded channel or outcome | Track business results without exposing order IDs |
| `dependency.timeout.total` | `dependency`, `phase` (connect/read/overall), `result` | Identify which hop timed out |
| `thread.pool.queue.wait` / `connection.pool.pending` | Configured pool/dependency | Detect saturation and queueing |
| `trace.export.failures` | Exporter/collector, bounded error group | Detect lost tracing telemetry |

`uri` must be a template like `/v1/orders/{id}`, **never** an unbounded path like `/v1/orders/ord_42`. Never put `traceId`, `spanId`, correlation IDs, user IDs, JWT `sub`, arbitrary IPs, raw request URLs, or session IDs into metric labels: distinct series explode, exhausting memory, inflating cost, and risking data leaks. **Exemplars** can attach a sample trace ID to a metric observation on backends that support them, without turning trace IDs into standard time-series labels.

### 9.1. Structured Logging and MDC

An inventory timeout log should look like:

```json
{
  "timestamp": "2026-11-18T03:03:12.541Z",
  "level": "WARN",
  "service": "orders-api",
  "event": "dependency.timeout",
  "route": "POST /v1/orders",
  "dependency": "inventory-api",
  "attempt": 2,
  "elapsedMs": 230,
  "correlationId": "d71c102a-e92f-4c1b-8f83-669046b18f80",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7"
}
```

Never log raw `Authorization`, cookies, webhook secrets, full bodies, or private infrastructure hostnames just for debugging. If business IDs are retained for audit, enforce retention, masking, and access controls; searchable IDs are sensitive operational data, not public disclosures. Log **errors by phase and bounded result code**; avoid dumping stack traces at ERROR on every retry timeout if that floods logs and buries critical signals.

### 9.2. Trace Sampling and Incompleteness

Collectors/backends may omit traces due to head sampling, tail sampling, rate limits, or exporter errors. When support provides a correlation ID and no trace appears:

1. Search **gateway/access logs** by correlation ID and timestamp window.
2. Grab the logged `traceId` for that request and check if the collector retained it.
3. Check sampler, collector, exporter health, and retention; never conclude "the request never reached `orders-api`" merely because the tracing UI is empty.
4. Use status, route, dependency, retry count, and job/order IDs from **role-protected audit records** to reconstruct the business path when traces are incomplete.

Never use sampling policies as an excuse to skip mandatory audit requirements. Business audits have dedicated durability, retention, and authorization rules; tracing diagnoses performance and distributed relationships rather than serving as sole proof of transactions.

### 9.3. SLO and Alerting Guidance

For an order-creation API, alert on **HTTP error rate, p95/p99 latency, saturation, and SLO burn rate**. For instance, when 5xx rises alongside `inventory-api` p99, use traces to confirm the critical path. The count of new correlation IDs is not an error signal; millions of valid requests produce millions of IDs.

Monitor **observability pipeline health**: collector queues, dropped spans, exporter errors, log ingestion lag, and metric cardinality. Even when tracing drops data, the application must continue operating safely; instrumentation must never stall or fail business requests when the observability backend goes down.

## 10. Testing Correlation IDs and Propagation

Testing only "the response returns a UUID" checks just the HTTP edge; guaranteeing continuous distributed traces requires testing inbound context extraction, outbound injection, log cleanup, and async propagation.

### 10.1. Testing the Filter with MockMvc

Using `CorrelationIdFilter` from Section 7, you can test the servlet logic alone without enabling JWT or exporters:

```java
package com.example.orders.observability;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

class CorrelationIdFilterTest {
    private MockMvc mvc;

    @RestController
    static class ProbeController {
        @GetMapping("/probe")
        String probe() {
            return MDC.get("correlationId");
        }
    }

    @BeforeEach
    void setup() {
        // false: public ingress always generates a fresh ID, ignoring incoming IDs.
        mvc = MockMvcBuilders.standaloneSetup(new ProbeController())
                .addFilters(new CorrelationIdFilter(false))
                .build();
    }

    @Test
    void generatesOneIdVisibleInResponseAndWithinRequest()
            throws Exception {
        var result = mvc.perform(get("/probe"))
                .andExpect(status().isOk())
                .andReturn();

        String id = result.getResponse()
                .getHeader("X-Correlation-ID");
        assertNotNull(id);
        assertEquals(36, id.length());
        assertEquals(id, result.getResponse().getContentAsString());
        assertNull(MDC.get("correlationId")); // no leak after request
    }

    @Test
    void ignoresClientSuppliedIdAtPublicIngress() throws Exception {
        String forged = "11111111-1111-4111-8111-111111111111";
        var result = mvc.perform(get("/probe")
                        .header("X-Correlation-ID", forged))
                .andExpect(status().isOk())
                .andReturn();

        assertNotEquals(forged, result.getResponse()
                .getHeader("X-Correlation-ID"));
    }
}
```

Add separate tests with `new CorrelationIdFilter(true)` for internal ingress: a valid UUID v4 is preserved, while invalid or duplicate headers are discarded/regenerated per contract. Also test `401/403` through the **real Spring Security filter chain** and `500` from exception handlers to ensure error responses carry the header; standalone MockMvc does not verify filter ordering with proxies or security. If the test thread already held an MDC value beforehand, the filter must restore that prior value instead of unconditionally clearing it.

### 10.2. Validating `traceparent` Structure

Example regex checking **version 00** format in tests:

```java
import java.util.regex.Pattern;

private static final Pattern V00_TRACEPARENT = Pattern.compile(
        "^00-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})$");

// String outbound = capturedRequest.getHeader("traceparent");
// assertTrue(V00_TRACEPARENT.matcher(outbound).matches());
// assertFalse(traceId.equals("00000000000000000000000000000000"));
// assertFalse(parentId.equals("0000000000000000"));
```

A test regex neither replaces the tracing SDK's W3C parser nor covers future versions. What you must assert is not "two hops have the **exact same `traceparent` string**," because `parent-id` properly changes on the client span; instead verify:

- Same **trace ID** across the SDK-accepted inbound request and outbound HTTP call.
- **Distinct span IDs** per hop; the callee's server span has the caller's client span as its parent.
- Invalid or all-zero headers follow propagator policy without throwing client-visible exceptions or inflating metric cardinality.
- `baggage`/`tracestate` contain only allowed keys and are never sent to domains outside the allowlist; do not assert exact element ordering when the spec allows reordering.
- Sampling turned off can leave the exporter empty; use an appropriate test sampling configuration instead of guessing from a collector UI.

### 10.3. Integration Testing with a Mock Downstream and Tracing Exporter

Run `orders-api` on a real HTTP server, mock `inventory-api` using MockWebServer/WireMock, and attach a test tracing backend or OpenTelemetry in-memory exporter (matching your project's libraries). Verify the sequence:

```text
Test client
  -> orders-api: GET /v1/orders/ord_42, valid traceparent per trust policy
  -> inventory-api mock: captures traceparent + X-Correlation-ID
  <- inventory mock returns 200 application/json
  <- orders-api returns contract-compliant status/headers/body

Assertions:
  A. Correlation ID from gateway/ingress is preserved to inventory.
  B. Outbound trace ID matches the active trace in orders-api.
  C. Outbound parent-id differs from the inbound server span ID.
  D. Collector receives server/client spans with accurate parent–child links.
  E. No user JWT, PII, or sensitive baggage is sent in URLs.
```

Assertion C verifies specific span types and relationships, not a blanket claim that two manual context reads always differ; with an instrumented HTTP client, each client span receives its own ID. Testing *real* tracing requires asserting B/C/D against captured context and exported spans—never assume it works merely because `micrometer-tracing-bridge-otel` is on the classpath.

### 10.4. Regression Matrix to Execute

| Scenario | Setup | Passing Criteria |
|---|---|---|
| Successful request | Valid `GET`/`POST` via ingress | Response has correlation ID, logs share it, spans link properly |
| Authentication failure | Missing token or invalid JWT | `401 + WWW-Authenticate`, response still carries correlation ID at the serving layer |
| Authorization failure | Insufficient scope/tenant | `403` or `404` per policy; no cross-tenant log/trace exposure |
| Validation error | Malformed JSON or contract 422 | Correlation ID appears in error response and structured log |
| Gateway timeout | Slow downstream mock, 504 | Trace pinpoints slow dependency; caller/callee may finish at different times |
| Forged inbound header | Client sends fake UUID, long string, or duplicate headers | Edge overwrites or rejects per policy; raw value never logged |
| Invalid `traceparent` | Version 00 wrong length or all-zero ID | SDK handles safely without granting privileges or throwing client errors |
| Concurrency | Parallel requests on thread pool | MDC/trace IDs never bleed across requests |
| Async | Submit `@Async`/executor then log/call downstream | Required context propagates and cleans up when task finishes |
| Reactive | `WebFlux` switches schedulers repeatedly | Spans stay continuous; does not rely on unpropagated ThreadLocal MDC |
| Retry | Inventory fails then retries | Correlation stays tied to request; attempt spans link validly |
| Broker/event | Delayed job queue processing | Context, Span Link, or workflow ID connects per policy |
| Low sampling | Collector stores only a subset of traces | Correlation ID still locates logs; never conclude requests vanished |
| Third-party call | Redirect or outbound call to external origin | Internal baggage/secrets are not forwarded indiscriminately |

## 11. Operations: Tracing a Failed Request from Its Correlation ID

Suppose the frontend gives support:

```text
Endpoint: POST /v1/orders
HTTP: 504
Time: 2026-11-18T03:03:12Z
X-Correlation-ID: d71c102a-e92f-4c1b-8f83-669046b18f80
Order ID: none received in response
```

Investigation workflow without asking the user for their JWT or cookies:

1. **Query gateway access logs** by correlation ID and timestamp window. Confirm route, HTTP method/status, duration, upstream target from the service catalog, and logged request/trace ID—without printing sensitive request bodies.
2. **Extract the trace ID from gateway logs** (if present) and open the trace in the backend. If missing, check sampling, retention, collector exports, and clock skew, and pull logs sharing the correlation ID.
3. **Inspect the span tree:** did `orders-api`'s HTTP server span take 800 ms? Did the client span to inventory time out? Were there two retry attempts? Where are DB or queue waits?
4. **Cross-check business audit/idempotency:** since `POST` may have committed after the caller timed out, look up the transaction/order by idempotency key under proper tenant authorization. Never assume `504` guarantees no order was created.
5. **Verify access boundaries:** never use a correlation/trace ID to let support read another tenant's logs. Log/trace queries require RBAC, masking, and auditing.
6. **Classify root cause:** slow dependency, retry storm, gateway timeout budget smaller than service budget, context dropped at async boundary, broken exporter, or cached response leaking an old ID. Fix the cause and add a regression test.

If the trace shows `gateway → orders-api` with trace ID A while `orders-api → inventory-api` starts trace ID B, check in order: does the HTTP client use a Spring-injected builder or OTel instrumentation; is the active span lost across a thread switch; does a proxy strip `traceparent`; is the child service accidentally starting a fresh root trace? Never "fix" this with `MDC.put("traceId", inboundHeader)`: **printing a string in logs does not create real distributed trace linkage**.

### 11.1. Runbook When IDs Repeat or Cross Tenants

When two unrelated requests record the same `correlationId`:

- Check whether the gateway generates a new ID per request or preserves Internet-supplied values.
- Check for static variables, mutable singletons, or uncleaned `ThreadLocal`/MDC on thread pools.
- Check whether batch jobs intentionally share a workflow ID while lacking per-request/attempt IDs.
- Check whether a CDN cached and replayed the `X-Correlation-ID` header from an earlier request.
- Check whether log aggregation merges labels/metadata across deployments sharing a service name.

If there is evidence that another tenant's data leaked into logs or traces, trigger security incident response: restrict access, determine time range and scope, audit retention/exporters, and strip sensitive fields from instrumentation. Merely "renaming the trace ID" does not undo an exposure.

### 11.2. Documenting the Header in OpenAPI

The response correlation ID is part of the **public HTTP contract** whenever frontends or support depend on it. Document it in OpenAPI:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      operationId: createOrder
      responses:
        "201":
          description: Order created
          headers:
            X-Correlation-ID:
              description: Opaque support correlation ID generated at ingress
              schema:
                type: string
                format: uuid
            Location:
              description: URI of created order
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
        "401":
          description: Missing or invalid bearer token
          headers:
            X-Correlation-ID:
              schema:
                type: string
                format: uuid
        "504":
          description: Required upstream dependency timed out
          headers:
            X-Correlation-ID:
              schema:
                type: string
                format: uuid
          content:
            application/problem+json:
              schema:
                type: object
```

This is an **abbreviated** snippet highlighting response headers; production specs also require full schemas, security schemes, examples, and remaining status codes. Never require callers to supply `traceparent` to use the API; tracing must remain non-blocking instrumentation rather than a business prerequisite. If an API accepts client-proposed correlation IDs, document validation/trust rules and never promise it acts as a lookup key for personal data.

## 12. Practice Exercises

### Exercise 1 — Distinguishing IDs in a Retried Transaction

A client sends `POST /v1/orders`; the first request times out, so the client retries with the same `Idempotency-Key`. Attempt 1 gets request ID `req-A` and trace ID `trace-A`; attempt 2 gets `req-B` and `trace-B`. Both map to order `ord_731`.

Task: build a table mapping request ID, correlation ID, trace ID, span ID, order ID, and idempotency key. Explain which IDs can change across HTTP attempts, which prevents duplicate writes, and which serve investigation only.

*Check hint:* request/trace IDs usually differ; correlation ID may be per attempt or per workflow depending on contract; `Idempotency-Key` governs deduplication alongside server scope/TTL; order ID is the business resource; span ID differs per work unit.

### Exercise 2 — Reading `traceparent` and Spotting Errors

Given three headers:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
traceparent: 00-00000000000000000000000000000000-00f067aa0ba902b7-01
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-0000000000000000-00
```

Task: identify which header is valid under version `00`; explain each field and why all-zero `trace-id` and `parent-id` are forbidden; and state which fields stay unchanged and which change when inventory starts a server span and orders starts its next client span.

*Check hint:* the first header is syntactically valid; the other two have prohibited all-zero IDs. Trace ID stays constant across hops; the next outbound HTTP request's `parent-id` must match the sender's client span ID rather than copying the incoming header verbatim across hops.

### Exercise 3 — Completing the Spring Filter and Tests

Using `CorrelationIdFilter` from Section 7, write `MockMvc` tests for public ingress, trusted ingress, missing header, forged UUID, duplicate headers, concurrent requests, and service exceptions. Verify `MDC` retains no ID from the previous request.

*Acceptance criteria:* public ingress generates a fresh UUID v4; trusted ingress keeps only a single valid UUID v4; responses include the header; no log injection or cross-request bleed occurs; `401/403/500` carry the ID when passing through the filter.

### Exercise 4 — Debugging a Broken Trace in an HTTP Client

`orders-api` uses Spring MVC and shows `traceId` in inbound logs. A dependency call uses `HttpClient.newHttpClient()` and downstream logs show an unrelated `traceId`. Identify probable causes, propose a fix, and outline an integration test.

*Check hint:* a manually created JDK `HttpClient` is not necessarily instrumented by Micrometer; use Spring-managed `RestClient.Builder`/`WebClient.Builder` or instrument the JDK client with an appropriate OpenTelemetry agent/API. The test must capture wire `traceparent` headers and verify trace ID and parent linkage rather than checking only MDC strings.

### Exercise 5 — Protecting Baggage and Metric Cardinality

A developer attaches `baggage: email=user@example.com,tenant=tenant-42` to all outbound calls and adds `traceId` as a label on Prometheus metric `http_requests_total`. Assess the risks, propose fixes, and explain how to preserve debuggability.

*Check hint:* sensitive data can leak externally across privacy/tenant boundaries; the metric explodes to millions of series; allowlist non-PII baggage, carry tenant identity in authenticated authorization context, keep metric labels bounded to route/status, and use logs/traces or controlled exemplars for per-request lookup.

### Exercise 6 — Propagating Context Across Async and Queues

After `POST /v1/report-jobs`, the API returns `202`, enqueues a job, and a worker completes it minutes later. Currently worker logs lack correlation IDs and the worker starts an unlinked root trace.

Task: design context propagation for the queue, retention, and access controls; explain when to use parent–child vs. Span Link, and how to let users poll `jobId` safely.

*Check hint:* pass a validated message carrier or job metadata with proper propagation and Span Links for long async work; treat `jobId`/owner/tenant as access-controlled business data; never hold synchronous spans open for minutes or embed user JWTs in job payloads.

### Exercise 7 — Investigating a 504 Where the Order Was Created

Write a runbook starting from `X-Correlation-ID` on a `504` response through gateway logs, trace spans, inventory retries, and the orders database. Define metrics proving a timeout cascade, and explain why a trace missing one branch does not prove no commit occurred.

*Acceptance criteria:* correlate by ID and time window, retrieve trace ID and spans, reconcile idempotency/business audit records, check sampling and exporter health, prevent cross-tenant order disclosure, and add post-incident regression tests.

## 13. Pre-Production Checklist

| Area | Verification Question |
|---|---|
| ID contract | Are correlation ID, request ID, trace ID, span ID, business ID, and idempotency key clearly distinguished? |
| Ingress | Does the public gateway generate/normalize IDs, validate/overwrite untrusted headers, and block internal bypasses? |
| `traceparent` | Are standard W3C propagators used without manual string assembly, with valid trace/span IDs? |
| `tracestate`/Baggage | Are sizes capped, keys allowlisted, JWTs/PII excluded, and partner forwarding restricted? |
| Java/Spring | Do Actuator + Micrometer bridge/OTel exporter work on your Boot version, with HTTP clients instrumented? |
| Logging | Do structured logs emit correlation/trace/span IDs, route templates, and status/phase, cleaning MDC after every request/task? |
| Async | Do `TaskExecutor`, Reactor, and message queues propagate context properly and pass concurrency tests? |
| Security | Are correlation/trace IDs never treated as credentials, with RBAC/tenant isolation on logs, traces, and domain resources? |
| HTTP/CORS | Is correlation ID returned on 2xx/4xx/5xx, readable by browsers if needed, and never served stale from caches? |
| Observability | Do metric labels stay low-cardinality, with monitoring on samplers, collectors, exporters, and retention? |
| Testing | Are MockMvc filters, captured W3C headers, parent–child span links, async/retry/timeout/error paths, and invalid headers tested? |
| Operations | Is there a runbook from correlation ID → logs → trace → business audit, including handling sampled/missing traces? |

## 14. Authoritative References for Further Reading

- **W3C Trace Context Recommendation:** `traceparent` and `tracestate` formats, version handling, validation, and HTTP propagation.
- **W3C Baggage Recommendation:** `baggage` carrier and boundary implications of propagating metadata.
- **OpenTelemetry Specification — Context, Propagators, Tracing, and Semantic Conventions:** span creation, parent–child vs. span links, attributes, and exporters.
- **Micrometer Tracing Reference:** `Tracer` abstraction, spans, MDC correlation, and OpenTelemetry bridges.
- **Spring Boot Reference — Observability:** Actuator, `management.tracing`, exporters, and HTTP client instrumentation.
- **Spring Framework Reference — HTTP Client Observability / Context Propagation:** `RestClient`, `WebClient`, and `ContextPropagatingTaskDecorator` across versions.
- **RFC 9110 — HTTP Semantics:** request/response headers, methods/statuses, `201`/`401`/`403`/`504`, and caching behavior.
- **RFC 9457 — Problem Details for HTTP APIs:** `application/problem+json` error bodies without leaking operational internals.
- **OpenAPI Specification 3.1:** documenting response headers so clients know how to retrieve correlation IDs.

**Conclusion:** Correlation IDs **tie together logs belonging to one request or workflow**, while trace IDs and span IDs **reconstruct the structure and timing of distributed execution**. Propagating standard `traceparent` headers through instrumented HTTP clients, anchoring correlation IDs at trusted boundaries, managing async context deliberately, and testing both success and failure paths turn these identifiers into reliable diagnostic tools. They remain observability metadata only—never substitutes for authentication, resource authorization, retry/idempotency controls, or sensitive-data protection.
