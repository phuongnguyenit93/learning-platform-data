# Distinguishing Expected 4xx Errors from Service-Quality-Impacting Failures

## 1. Why Can "HTTP Error Rate" Mislead Operations Teams?

A REST API receives three kinds of requests:

1. A client calls `GET /api/orders/not-exist` with a nonexistent ID. The API authenticates the caller, queries properly, and returns **404 Not Found** per contract.
2. A user sends `PATCH /api/orders/101` with a stale ETag after another request updated the order. The API blocks the overwrite and returns **412 Precondition Failed** per concurrency rules.
3. Many users with valid sessions call `GET /api/orders`, yet the database connection pool is exhausted; the API returns **503 Service Unavailable** or times out.

If dashboards turn red for every response from **400 upward**, on-call engineers get paged for completely legitimate 404s and 412s. Yet if the system excludes **all 4xx** from quality metrics, real outages slip by: a misconfigured scope deploy rejects all users with 403, a broken quota setting spikes 429s, or a new router returns 404 for an endpoint that worked yesterday.

**An HTTP status describes the outcome of a single request. Service quality must be judged by whether the system fulfills its contract for valid traffic and user experience.** These two layers relate closely but do not coincide.

Within the **INTEGRATION_API_REST** module, you have designed resources/URIs, HTTP methods, error contracts, pagination, caching, idempotency, OpenAPI, authentication, and authorization. This lesson turns those contracts into **observability signals** to separate valid rejections from failures harming availability, latency, correctness, and business progress.

### Learning Objectives

After this lesson, you can:

- Classify 400/401/403/404/409/412/422/429, 5xx, and timeouts by **origin, expectedness, and impact** rather than by leading digit alone.
- Design a stable error-code taxonomy with `application/problem+json`, structured logging, and correlation IDs.
- Define **SLIs/SLOs/error budgets** with explicit eligible populations, clear "good event" rules, and business-quality metrics.
- Implement HTTP observability in Java/Spring Boot using Actuator, Micrometer, tracing, and cardinality-bounded business metrics.
- Build dashboards, alerts, runbooks, and tests that catch 4xx regressions as well as 5xx failures masked inside 2xx responses.
- Protect tokens, personal data, and tenant boundaries across telemetry collection.

## 2. HTTP 4xx Are Usually Valid Rejections, Yet Not Always Harmless

### 2.1. Initial Classification Matrix

| HTTP | **Expected** 4xx Scenario | When It May Indicate a Quality Incident |
|---|---|---|
| **400 Bad Request** | Malformed JSON, missing params, invalid format | A newly shipped SDK generates invalid payloads for most users; an API changed schema breakingly |
| **401 Unauthorized** | Missing access token, expired token, wrong signature/audience | Broken JWKS/issuer config after deploy rejects all valid tokens; identity backend outages wrongly map to 401 |
| **403 Forbidden** | Valid principal lacking required scope or object permission | New authorization policy accidentally locks out legitimate owners; broken role/tenant mapping |
| **404 Not Found** | Resource genuinely absent or hidden to prevent BOLA | Router/proxy prefix change breaks valid endpoints with 404; lost data or wrong tenant mapping |
| **405 Method Not Allowed** | Client calls an unsupported HTTP method | Release altered routes/methods in violation of the OpenAPI contract |
| **408 Request Timeout** | Server did not receive the full request from the client in time | Connection faults, network pressure, or proxy behavior causing widespread timeouts |
| **409 Conflict** | Same `Idempotency-Key` with different payload; order state forbids transition | DB/service race causing legitimate requests to conflict en masse |
| **412 Precondition Failed** | Stale `If-Match`/ETag during concurrent update | Client/edge caching wrong ETags or abnormal ETag generation changes |
| **413 Content Too Large** | Upload exceeds documented size limit | Gateway abruptly lowered limits, blocking valid uploads |
| **422 Unprocessable Content** | Valid JSON failing semantic contract validation | Broken validation rules rejecting valid business data |
| **429 Too Many Requests** | API key/tenant exceeded documented quota | Mis-scoped quota bucket, broken limiter, or lowered limit blocking legitimate users with 429 |
| **499 (non-standard HTTP)** | Used by some proxies like NGINX when the client closes the connection | Users cancel because the server is slow; investigate latency and timeouts before blaming "the client" |

This table is a **starting point for asking questions**, not a rigid automatic classifier. A 404 from a bot probing bogus URIs has no product impact; the same 404 on checkout after a deploy is an outage. A 401 or 403 may show security controls working properly, yet a sudden spike on legitimate traffic remains an incident.

### 2.2. Do Not Conflate 429 with 503

**429 Too Many Requests** usually signals that one caller or quota key exceeded its usage policy—the server can still serve other consumers normally. **503 Service Unavailable** signals that the service temporarily cannot process requests due to overload or maintenance, affecting callers even below quota.

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Too Many Requests",
  "status": 429,
  "code": "CLIENT_RATE_LIMITED"
}
~~~

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/unavailable",
  "title": "Service Unavailable",
  "status": 503,
  "code": "SERVICE_OVERLOADED"
}
~~~

Both **may** carry `Retry-After`, though you should never fabricate a recovery time on a 503 when recovery is unknown. Never mask a broken Redis quota store with 429 without evidence the caller exceeded quota. For contract-valid 429s, clients should throttle per quota key; for 503s, clients need backoff+jitter, retry budgets, and safe degradation/failover.

A rise in 429s is **not automatically** an SLO violation: load tests intentionally exceeding quotas should trigger 429s. However, issuing 429s to requests below published limits is an experience incident despite carrying a 4xx status. Keep 429 metrics and policy/cohort diagnostics independent from 503.

### 2.3. 5xx Usually Signals Server Faults, Yet Still Needs Context

| HTTP / Signal | Primary Meaning | Quality Impact Examples |
|---|---|---|
| **500 Internal Server Error** | Unexpected application failure | Null pointer, failed transaction, mapping bug |
| **502 Bad Gateway** | Gateway received an invalid upstream response | Upstream closed connection, protocol mismatch |
| **503 Service Unavailable** | Service temporarily unable to respond | Exhausted DB pool, overload, maintenance lacking fallback capacity |
| **504 Gateway Timeout** | Gateway did not receive a timely response | Slow downstream, mismatched timeout budgets |
| **Statusless transport error** | No HTTP response received | TCP reset, TLS handshake failure, network timeout |
| **2xx with wrong result** | HTTP reports success while violating the business contract | Wrong tenant data, stale 200 payload, 202 job that never finishes |

Never treat all 5xx codes as the same root cause, and never count a CDN 502 alongside a service 500 for the same call as **two independent requests** in one SLI. Know which layer observes each request and where the denominator comes from. Because some failures never reach the app (gateway rejections or network drops), relying solely on Spring's `http.server.requests` hides real user impact.

## 3. Four Dimensions for Classifying Failure Events

Separate four dimensions instead of recording only `status=404`:

| Dimension | Question | Suggested Values |
|---|---|---|
| **HTTP outcome** | What did the API return? | `2xx`, `4xx`, `5xx`, `transport_error` |
| **Cause** | Which rule or component produced the outcome? | `VALIDATION`, `AUTHENTICATION`, `POLICY_DENY`, `CLIENT_QUOTA`, `DEPENDENCY`, `OVERLOAD`, `BUG` |
| **Contract expectation** | For this request, was rejection right? | `EXPECTED_REJECTION`, `UNEXPECTED`, `UNKNOWN` |
| **Quality impact** | Did valid users suffer lost functionality, wrong data, or excessive latency? | `GOOD`, `IMPACTING`, `NEEDS_REVIEW` |

An **Expected rejection** protects the contract: bad input, insufficient permissions, missing resource, or stale ETag. It may not be "commercial success" for the caller, yet it is **not a server availability failure** when answered accurately and on time.

An **Impacting failure** occurs when valid user requests do not receive the promised service: 5xx, timeouts, misconfigured 4xx, cross-tenant leaks, or 202 jobs stuck indefinitely. **`NEEDS_REVIEW`** covers ambiguous cases—never label all 4xx codes expected by default.

### 3.1. Comparison Cases

| Request | Response | Observability Conclusion |
|---|---|---|
| `GET /orders/123`, nonexistent ID | 404 | Expected rejection if contract hides/denotes absence |
| `GET /orders/123`, order exists and owner is authorized, yet deploy broke routing | 404 | Impacting failure because contract was violated |
| `POST /orders` missing required `cartId` | 400 | Expected rejection |
| `POST /orders` from valid session, new SDK omitted `cartId` | 400 | API validation worked, yet **product/integration quality** is impaired; alert on spike |
| `PATCH /orders/123` with stale ETag | 412 | Expected concurrency rejection |
| `GET /orders` gets 401 when user's token genuinely expired | 401 | Expected authentication rejection |
| `GET /orders` gets 401 due to stale JWKS cache after key rotation | 401 | Impacting failure / auth incident |
| Tenant A exceeds published 100 req/min quota | 429 | Expected quota enforcement |
| All tenants suddenly get 429 because quota bucket key was shared | 429 | Impacting failure |
| Gateway times out while provider already processed POST | 504 or transport timeout | Impacting; business outcome may be UNKNOWN and require reconciliation |
| API returns 200 with another tenant's list | 200 | **Severe security/correctness incident**, never counted as GOOD |

Do not force the service to guess each user's "true intent" per request. Define **deterministic rules by route + method + error code + policy outcome**, then monitor releases, affected user ratios, and client cohorts to spot regressions. Investigative reclassification must never quietly rewrite committed SLI definitions after an incident.

### 3.2. Distinguishing Error Origin

A request can traverse:

~~~mermaid
flowchart LR
    B[Browser or Java client] --> C[CDN/WAF]
    C --> G[API Gateway]
    G --> S[Spring REST API]
    S --> D[(PostgreSQL)]
    S --> P[Payment/Inventory API]

    C -. 4xx / 5xx .-> O[Edge observation]
    G -. 401 / 429 / 502 / 504 .-> O
    S -. 4xx / 5xx / 2xx .-> M[App observation]
    D -. timeout / error .-> M
    P -. timeout / 5xx .-> M
~~~

When the gateway returns 504 because Orders API was unresponsive, Spring may not record a finished request or may log 200 **after** the gateway already timed out. User-facing quality needs edge/gateway metrics or synthetic clients. Root-cause analysis uses per-hop telemetry correlated by trace/correlation ID—avoid summing metrics across every hop and claiming more failed requests than occurred.

## 4. Designing Stable Application Error Codes

HTTP statuses tell clients the behavioral class; **machine-readable error codes** identify the exact rule without parsing prose. Use `application/problem+json` per RFC 9457:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-7b21

{
  "type": "https://api.example.test/problems/order-version-conflict",
  "title": "Conflict",
  "status": 409,
  "detail": "The order was updated; please reload before modifying.",
  "code": "ORDER_VERSION_CONFLICT",
  "requestId": "req-7b21"
}
~~~

`code` and `requestId` are API-defined extensions, not mandatory RFC fields. `status` in the body must match the HTTP status. `detail` may be localized for users; **never group metrics by the `detail` string**. `type` should stay stable and document expected handling. Example code catalog:

| Code | HTTP | Group | Client Behavior |
|---|---|---|---|
| `INVALID_REQUEST` | 400 | Expected validation | Fix request |
| `TOKEN_INVALID` | 401 | Authentication | Acquire/refresh token safely |
| `FORBIDDEN` | 403 | Policy denial | Do not retry unchanged |
| `ORDER_NOT_FOUND` | 404 | Resource access | Stop or re-check ID |
| `ORDER_VERSION_CONFLICT` | 412 | Concurrency | Re-GET representation/ETag; confirm if needed |
| `IDEMPOTENCY_KEY_CONFLICT` | 409 | Command conflict | Do not alter payload and reuse key |
| `CLIENT_RATE_LIMITED` | 429 | Quota | Wait `Retry-After` and throttle |
| `DEPENDENCY_UNAVAILABLE` | 503 | Service health | Retry safely with backoff within deadline |
| `INTERNAL_ERROR` | 500 | Unclassified | Report to support with request ID; never expose stack trace |

**Never blindly map every `DataIntegrityViolationException` to 409.** Map conflicts only for known business constraints (such as unique idempotency keys) with clean transaction boundaries. Broken foreign keys from bugs or schema drift are server bugs to investigate. Likewise, never catch all `RuntimeException`s and return 400 just to keep dashboards "green."

### 4.1. Shared Error Classification Table

Maintain a config/enum table reviewed alongside OpenAPI:

~~~text
status | app_code                  | class                  | owner
400    | INVALID_REQUEST           | EXPECTED_REJECTION     | api-client
401    | TOKEN_INVALID             | EXPECTED_REJECTION     | auth
403    | FORBIDDEN                 | EXPECTED_REJECTION     | authorization
404    | ORDER_NOT_FOUND           | EXPECTED_REJECTION     | resource
409    | IDEMPOTENCY_KEY_CONFLICT  | EXPECTED_REJECTION     | command
412    | ORDER_VERSION_CONFLICT    | EXPECTED_REJECTION     | concurrency
429    | CLIENT_RATE_LIMITED       | EXPECTED_REJECTION*    | quota
500    | INTERNAL_ERROR            | IMPACTING              | application
503    | DEPENDENCY_UNAVAILABLE    | IMPACTING              | infrastructure

* 429 is treated as expected when quota policy is enforced properly.
  Misconfigured quotas require dedicated signals and alerts.
~~~

This table sets **defaults per error code**, not a substitute for regression monitoring. Any undocumented or unknown-origin 4xx must route to `NEEDS_REVIEW` or a separate analysis group—never assume "unknown 4xx = good." Whenever codes or policies change, update contracts, dashboards, and tests together.

## 5. SLIs, SLOs, and Error Budgets: Define "Good Events" Before Dividing

An **SLI (Service Level Indicator)** measures real user-facing quality. An **SLO (Service Level Objective)** sets a target over a time window. An **Error budget** is the permissible shortfall before missing the objective. Never start with a "total 4xx + 5xx" chart and call it an availability SLI.

### 5.1. Contract-Based Availability SLI

One workable definition for a REST API:

\[
\text{Availability SLI} =
\frac{\text{Eligible requests handled per contract}}
{\text{Total eligible requests}}.
\]

Define *eligible requests* **before an incident**, grounded in documented routes, clients, and traffic classes—for example, production calls to `/api/orders/**` at the public gateway, excluding internal health probes, tagged load tests, out-of-contract bots, and synthetic monitoring probes. Never exclude 5xx or slow requests from the denominator just to inflate the SLI artificially.

"Handled per contract" can include:

- **Appropriate 2xx/3xx** with accurate data, within latency bounds, and enforcing resource authorization.
- **Expected 4xx** for invalid input, missing permissions, stale ETags, or **legitimate quota** enforcement, provided the API responds accurately and on time.
- **Excluding** 5xx, client-edge transport/timeout errors, unexpected responses, regression-induced 4xx, and wrong-data 2xx.

Not every SLI must count expected 4xx as good events. A narrower SLI evaluating only **valid requests passing admission and auth** uses a smaller eligible set. What matters is transparent, consistent rules that never shift opportunistically after an outage.

### 5.2. Numerical Example

Suppose **10,000 eligible production requests** arrive in one window and are classified under published policy:

| Group | Requests | Counted Good for Availability? |
|---|---:|---|
| Contract-compliant, timely 2xx | 9,100 | Yes |
| Expected 4xx, accurate rule and timely | 700 | Yes |
| 5xx and transport timeouts | 150 | No |
| 4xx from routing/quota/security regression | 50 | No |
| **Total** | **10,000** | |

Good events = **9,800**, impacting events = **200**; availability SLI = **98%**. A dashboard computing `1 - 5xx_rate` looks overly optimistic by ignoring the 50 impacting 4xx responses. Conversely, treating all 700 expected 4xx responses as failures paints an inaccurately bleak view of server health.

Given a **99.9%** SLO across 100,000 eligible requests, the error budget equals **100 bad events** in that window. That illustrates request-count budgeting; production specs must also pin down rolling windows, low-traffic behavior, latency, business operations, and rollover rules.

### 5.3. Availability Is Not the Only Dimension

| SLI | Unit | How 4xx Relates |
|---|---|---|
| **Availability** | Share of requests served per contract | Expected 4xx can be good; unexpected 4xx are bad |
| **Latency** | Share of requests under threshold (e.g., GET order within SLO) | Slow expected 404s can still breach latency |
| **Correctness** | Share returning accurate tenant, price, state, and semantics | 200 with wrong JSON/data is bad; cannot infer from status |
| **Async completion** | Share of `202 Accepted` operations finishing within SLA | 202 does not automatically equal SUCCEEDED |
| **Freshness** | Age of cached/projected data | 200 serving excessively stale data can be a quality bug |
| **Security policy** | Share of accurate access-control decisions | 403 blocking unauthorized access is good; 200 leaking tenant data is an incident |
| **Client integration health** | 400/401/403/404/409 ratios by SDK/version/cohort | Spikes signal integration regressions even when server status codes are technically valid |

Production REST APIs combine **technical SLIs** (availability/latency) with **business SLIs** (orders completed, zero duplicate charges, zero tenant leaks). Never equate HTTP 200 counts with overall system health.

### 5.4. Windows and Error-Budget Burn

**Burn rate** measures how quickly the error budget is being consumed relative to the sustainable SLO rate. For a 99.9% SLO (0.1% bad-event allowance), a 1% bad-event rate in a short window equals roughly a **10×** burn rate. Multi-window alerting (short window for fast detection, longer window to suppress noise) beats naive "5xx > 1" thresholds. On low-volume routes, ratios swing wildly: enforce minimum volume gates, criticality tiers, and synthetic probes to curb false pages.

Every alert needs an **owner and response procedure**. If nobody knows what to do when 404s climb, a static 404 threshold only creates noise; yet a sudden 404 spike on `/api/checkout` right after deploy demands rapid triage.

## 6. Layering Telemetry: Metrics, Logs, and Traces

### 6.1. Metrics Answer "How Much, Where, and What Trend?"

Essential measurements (sliced by route template and method):

| Category | Metric / Feature | Question |
|---|---|---|
| Traffic | requests/sec, concurrent requests, active connections | Did demand shift abnormally? |
| HTTP status | count/rate by `status`, `method`, `uri` | On which endpoint are 401/403/404/429/5xx rising? |
| Latency | duration histograms and p50/p95/p99 | Are users waiting long before failing? |
| Quality classification | bad/good/expected/needs-review via **fixed** rules | Are errors violating the contract? |
| Dependency | DB pool usage, queue depth, outbound timeouts, upstream 5xx | What caused 503/504? |
| Rate limiting | `CLIENT_RATE_LIMITED` by policy/plan/route | Are callers hitting quotas or is the limiter broken? |
| Authentication / authorization | invalid JWT, forbidden by rule class | Did a deploy break issuer/JWKS or policies? |
| Business workflow | `operations_pending`, `reconciliation_age`, duplicate attempts | Are `202` jobs finishing on time? |
| Cache | hit/miss, stale/eviction, cache errors | Is the API serving stale data or leaking tenants? |

Never put `userId`, raw `orderId`, `access_token`, dynamic URIs `/orders/123`, or JSON payloads into metric labels: they trigger **high cardinality**, inflate cost, and leak data. Stick to controlled tags like `uri="/api/orders/{id}"`, `status="404"`, `error_code="ORDER_NOT_FOUND"`, and `policy="tenant-owner-read"`. Transaction-specific details belong in **access-controlled traces/logs**, never time-series labels.

### 6.2. Logs Answer "What Exactly Happened?"

A structured record might look like:

~~~json
{
  "timestamp": "2026-11-18T10:15:00Z",
  "severity": "INFO",
  "service": "orders-api",
  "environment": "production",
  "route": "/api/orders/{id}",
  "method": "GET",
  "status": 404,
  "error_code": "ORDER_NOT_FOUND",
  "error_class": "EXPECTED_REJECTION",
  "latency_ms": 12,
  "trace_id": "e829db1b7a4e4b37ad94c2ab8dd92b93",
  "request_id": "req-47a1"
}
~~~

Expected 400/404s can log at `INFO` or be sampled—**no `ERROR` stack trace for every invalid request**. Unexpected server errors warrant `ERROR` logs, sanitized exception chains, and trace IDs, without repeating the same stack across controller, service, exception handler, and gateway. Choose log levels with security in mind: a flood of invalid-token 401s may signal brute-forcing requiring a security event/alert even though each 401 is contractually expected.

For permission denials, record audits where appropriate: authenticated actor, tenant, action, policy decision, and timestamp. Never log raw access tokens, cookies, `Authorization` headers, card numbers, secrets, PII-heavy bodies, or foreign tenant owner metadata. Use hashed internal IDs or restricted-access audit stores during investigations.

### 6.3. Traces Answer "At Which Hop Did the Error Originate?"

W3C Trace Context propagates `traceparent` from gateway → Orders API → Inventory/Payment API. A helpful trace:

~~~text
trace 7b21...
  gateway: GET /api/orders       1.5 s (504 returned to client)
    orders-api: GET /api/orders   1.8 s
      postgres query             1.6 s (pool wait)
      mapper                     0.01 s
~~~

This reveals the gateway timed out before the app finished. Checking only Spring logs might show 200 after 1.8 s while the client actually saw 504 at 1.5 s. Correlate **edge request IDs**, trace IDs, dependency spans, and the client-observed final status.

Trace sampling can miss rare cases; if rare errors need capture, tune collector/policy sampling while respecting budgets and data sensitivity. Avoid placing PII or tokens into **baggage** since it propagates across services; callers can also inject arbitrary trace headers at gateways, so never treat a trace ID as proof of identity or permission.

### 6.4. CORS 4xx Errors Can Look Like Network Failures in Browsers

Browsers report `TypeError: Failed to fetch` on broken CORS/preflight even when the backend returns 200 on the actual request or 403 on `OPTIONS`. Server-only metrics miss that browser experience. Correlate **client-side errors**, CORS response headers (`Access-Control-Allow-Origin`, `Vary: Origin`), `OPTIONS` preflights, edge caches, and routes. CORS never replaces authN/authZ; a 403 from a misconfigured preflight is a regression despite being 4xx.

## 7. Java/Spring Boot: Collecting HTTP Metrics and Traces

Examples use Java 17+, Spring Boot 3.x, Spring MVC, and Micrometer. Metric and exporter names vary across Boot/Actuator versions; verify against your running setup rather than assuming every release matches verbatim.

### 7.1. Dependencies

Example `build.gradle` (Spring Boot BOM manages compatible versions):

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'

    // If exporting distributed traces via OpenTelemetry:
    implementation 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
~~~

With Actuator/Observability active, Spring MVC emits server request timers/metrics and traces when bridges/exporters are configured. **Do not add duplicate Counters reproducing default HTTP metrics.** Reserve custom metrics for domain semantics invisible to HTTP timers, such as `idempotency_conflict`, `reconciliation_due_age`, or `policy_expected_rejection`.

### 7.2. Configuring Actuator and Duration Distributions

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
  tracing:
    sampling:
      probability: 0.1
~~~

Enabling histograms lets Prometheus compute quantiles from distributions when supported by your registry/exporter. `sampling.probability: 0.1` is an illustrative sample rate, not a universal mandate. Restrict `/actuator/**` access via infrastructure and security controls; **never expose metrics endpoints publicly** on the Internet. Liveness/readiness health probes must likewise avoid exposing sensitive dependency details.

Exported Prometheus metrics may appear as `http_server_requests_seconds_count` and related histogram series depending on version/registry, typically labeled with `method`, templated `uri`, `status`, `outcome`, and configured dimensions. **Never assume identical names/tags across all Spring Boot versions**; inspect `/actuator/prometheus` in your test environment.

### 7.3. `ProblemDetail` from Domain Exceptions

Instead of assembling JSON strings inside controllers, map expected errors to structured HTTP codes and bodies. Example domain exceptions:

~~~java
final class OrderVersionConflictException extends RuntimeException {}

final class DependencyUnavailableException extends RuntimeException {}
~~~

Spring MVC handler:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiProblemHandler {

    @ExceptionHandler(OrderVersionConflictException.class)
    ResponseEntity<ProblemDetail> onVersionConflict(
            OrderVersionConflictException ex) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.PRECONDITION_FAILED,
            "The data has been updated; please reload the latest version.");
        problem.setTitle("Precondition Failed");
        problem.setProperty("code", "ORDER_VERSION_CONFLICT");

        return ResponseEntity.status(HttpStatus.PRECONDITION_FAILED)
            .cacheControl(CacheControl.noStore())
            .body(problem);
    }

    @ExceptionHandler(DependencyUnavailableException.class)
    ResponseEntity<ProblemDetail> onDependencyUnavailable(
            DependencyUnavailableException ex) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Dependent service is temporarily unavailable.");
        problem.setTitle("Service Unavailable");
        problem.setProperty("code", "DEPENDENCY_UNAVAILABLE");

        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .cacheControl(CacheControl.noStore())
            .body(problem);
    }
}
~~~

This handles **only** two domain exceptions, leaving others to Spring's appropriate handlers. If you add a fallback 500 handler, preserve internal logging/tracing of root causes while keeping stack traces out of client responses. If MDC holds a safe trace/request ID, attach it to `ProblemDetail`; never echo untrusted inputs, `Authorization` headers, or SQL-bearing exception messages.

**ETag note:** `412` applies specifically when an HTTP precondition (like `If-Match`) fails; pure domain state conflicts unrelated to preconditions often use `409 Conflict`. Choose codes per your actual contract instead of switching status codes arbitrarily and breaking clients.

### 7.4. 401/403 Are Handled in `SecurityFilterChain`

Authentication and access-denied failures typically happen in the **Spring Security filter chain** before reaching controllers; `@RestControllerAdvice` does not intercept all of them. Configure custom `AuthenticationEntryPoint` and `AccessDeniedHandler` beans for consistent Problem Details and codes while preserving Bearer `WWW-Authenticate` semantics. The Resource Server must validate issuer, audience, expiration, signature/introspection, and scopes—and never log raw tokens.

Distinguish clearly:

- **401 missing/expired/invalid-issuer token**: normally a valid rejection. If a broken validator/JWKS blocks valid tokens, alert on sudden drops in valid-user success and IdP dependency health.
- **403 missing scope**: valid authorization control; if role mappings broke after a deploy, it is a regression.
- **404 hiding resources**: valid BOLA defense; never disclose owner/tenant details in error bodies.
- **503 when identity service cannot verify**: fail closed safely and map to infrastructure fault codes rather than returning fake 401s to flatter SLIs.

### 7.5. Domain Metrics with Bounded Label Sets

Micrometer `MeterRegistry` can count **domain events** indistinguishable by HTTP status alone—such as idempotency conflicts or specific policy rejections:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

enum BusinessRejection {
    IDEMPOTENCY_CONFLICT,
    STALE_ORDER_VERSION,
    CLIENT_QUOTA_EXCEEDED
}

@Component
class BusinessRejectionMetrics {
    private final MeterRegistry registry;

    BusinessRejectionMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void record(BusinessRejection reason) {
        Counter.builder("api.business.rejections")
            .description("Expected policy rejections by stable reason")
            .tag("reason", reason.name())
            .register(registry)
            .increment();
    }
}
~~~

Because the enum has a small fixed set, cardinality remains bounded. Never use `error.getMessage()`, `userId`, raw ID-bearing URLs, tenant UUIDs, or API keys as metric names or tags. Calling `register(registry)` repeatedly with identical name/tags returns the existing meter; on ultra-hot paths, cache Counters per enum to avoid lookup overhead. Call `record` at **one authoritative decision point** so multi-layer exception handling never double-counts.

Every request is still tracked by default HTTP metrics. This domain metric **does not replace your availability SLI** directly: an expected 409 is not a server outage, while a wrong-data 200 triggers no rejection event at all.

### 7.6. Proportionate Log Levels

A straightforward policy:

| Event Group | Typical Log Level | Notes |
|---|---|---|
| Expected 400/404/409 | INFO/DEBUG, sampled | Avoid ERROR spam on every request |
| Expected 401/403 | INFO / security audit per policy | Distinguish normal auth mistakes from attacks |
| Expected quota 429 | INFO/WARN throttled, policy metric | Do not log a stack trace per request |
| 500 from bug | ERROR | Needs exception/trace without leaking secrets |
| 503/504 from dependency | WARN/ERROR by severity and layer | Record dependency, timeout/deadline, circuit state |
| Regression-induced 4xx spike | Independent alert/dashboard | Do not merely tweak per-request log levels |

Never treat log text as a "database" for SLI math when direct metric counters are far more reliable. Use logs for per-case investigation and access-controlled, retention-governed audits.

## 8. Building Dashboards That Don't Miscount Errors

Useful dashboards separate multiple rows instead of one "4xx+5xx Error Rate" panel:

| Panel | Primary Axes | Diagnoses |
|---|---|---|
| **Requests & SLI** | Good/bad eligible requests over time/route | User quality and SLO burn |
| **5xx / transport** | 500/502/503/504, edge & app timeouts | Service/dependency outages |
| **Expected 4xx** | 400/401/403/404/409/412/429 by code, route | Caller behavior and policies |
| **4xx anomalies** | Baseline comparison by release, SDK/client cohort, quota plan | Regression-driven 4xx |
| **Latency** | p50/p95/p99, queue/wait times | Slow 2xx responses |
| **Dependencies** | DB pool, broker lag, upstream errors | Indirect root causes |
| **Business correctness** | 202 pending past SLA, duplicate effects, reconciliation lag | Off-HTTP impact |
| **Security** | Deny spikes, cross-tenant attempts, invalid token trends | Abuse defense and policy verification |

Stratify by route: `GET /api/catalog`, `POST /api/orders`, and `POST /api/payments` carry different SLOs. Never let millions of bot-driven 404s drown out checkout performance; conversely, never arbitrarily drop "bad-looking" traffic to make charts prettier. Define eligible traffic via auditable contract and edge classification rules.

### 8.1. Sample PromQL Queries as Initial Signals

Assuming the exporter emits `http_server_requests_seconds_count` with `status`, `uri`, and `job` as verified in your environment, the **Spring application 5xx ratio** is:

~~~promql
sum(rate(http_server_requests_seconds_count{
  job="orders-api",
  status=~"5..",
  uri!~"/actuator/.*"
}[5m]))
/
sum(rate(http_server_requests_seconds_count{
  job="orders-api",
  uri!~"/actuator/.*"
}[5m]))
~~~

This is a **technical 5xx signal**, not a complete availability SLI: it misses CDN timeouts, impacting 4xxs, and wrong-data 2xxs. Handle zero-denominator no-traffic windows explicitly rather than assuming 100% health. For true contract-quality SLOs, emit explicit **good/bad telemetry under fixed criteria** at the proper boundary (edge/gateway plus business outcomes) over the **same eligible event set**.

Query to watch 429s separately:

~~~promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job="orders-api", status="429"
  }[5m])
)
~~~

This shows **which routes return 429**, not whether limits were enforced accurately or misconfigured. Pair it with low-cardinality policy IDs, affected client cohorts, rate-limit store health, and recent config changes. When gateways issue 429s before reaching Spring, include gateway metrics rather than mistaking Spring's count for the whole picture.

### 8.2. Cohorts and Baselines

Track error codes sliced by:

- API version (`/v1`, `/v2`) and route template.
- Application release version and client SDK version when reliably self-reported for aggregates.
- Method, broad auth state, and tenant plan tier (never raw tenant IDs as metric labels).
- Region/zone, gateway instance, or dependency provider.
- Deploy/config-change timestamps relative to prior baselines.

A 20× jump in 403s right after deploy with zero 5xx often indicates an authorization regression. Paging only on 5xx leaves legitimate users locked out. Conversely, steady crawler 404s do not need middle-of-the-night pages—track them via bot/route reports and periodic reviews.

## 9. Impact-Driven Alerts and Runbooks

Not every elevated metric warrants paging. Tier responses cleanly:

1. **Page immediately:** rapid availability SLO burn on critical journeys, widespread 5xx/timeouts, cross-tenant data exposure, duplicate charges, or 202 backlogs breaking order SLAs.
2. **Ticket / prompt triage:** abnormal 401/403/404/429 jumps on valid cohorts, rising p95 latency, new SDK spikes in 400/422, or delayed cache invalidation.
3. **Dashboards / product analytics:** expected form validation 400s, missing-ID 404s, steady 409 business conflicts, and out-of-quota client 429s.

### 9.1. Suggested Runbook

~~~text
Signal: Sharp 403 spike on POST /api/orders right after deploy.

1. Confirm breakdown by route, API version, release, and client cohort.
2. Compare against 2xx and total traffic: are legitimate users blocked?
3. Inspect policy-decision traces/logs and scope/role/tenant mappings.
4. Check issuer/JWKS config, token audience, and key rotation if 401s also rose.
5. Reproduce on staging/canary using an appropriately scoped test account.
6. If a regression is confirmed, roll back or disable the change safely.
7. Never add wildcard permissions or disable authorization to "fix" 403s.
8. Verify 403 drops and business SLIs recover; add a regression test.
~~~

Similarly for 429: inspect quota policies, tenant/API-key partitioning, Redis limiters, and `Retry-After`; if a shared limiter blocks everyone, fix the bug rather than blindly raising quotas. For 503: check pools/queues, dependency health, load shedding, circuit breakers, and retry storms. You may adjust paging sensitivity between peak hours and SLO windows, yet never let business-hours rules suppress severe outages.

### 9.2. Why Can Certain 4xx Spikes Still Demand Urgent Escalation?

Security and correctness create vital exceptions:

- A regression returning **200** with another tenant's order is a critical incident even with zero HTTP errors.
- A **401** surge from broken JWT validation after key rotation locks everyone out—directly hurting availability.
- Widespread **403**s from a bad policy change block users from checking out.
- Widespread **404**s from broken routing in a new API version break core functionality.
- Broken **429** quotas blocking a major customer violate contractual service expectations.

Maintain **canary/synthetic transactions with valid identities and permissions** checking both HTTP statuses and response contents to catch blind spots invisible to raw status counts.

## 10. Testing API Error Contracts and Observability

### 10.1. Test HTTP Responses First

Use `MockMvc` in Spring to verify validation and domain errors map stably. Assuming `OrderController` calls a service that throws `OrderVersionConflictException` with Security MockMvc configured and explicit fixtures:

~~~java
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ApiProblemIT {
    @Autowired MockMvc mvc;

    @Test
    void staleEtagReturns412WithStableCode() throws Exception {
        // Fixture must seed the order, authorized caller, and current ETag.
        // Illustrative URI here; configure security/fixtures in real tests
        // to reach the stale If-Match branch.
        mvc.perform(patch("/api/orders/{id}", "order-101")
                .header("If-Match", "\"stale-version\"")
                .contentType("application/json")
                .content("{\"note\":\"changed\"}"))
            .andExpect(status().isPreconditionFailed())
            .andExpect(jsonPath("$.code")
                .value("ORDER_VERSION_CONFLICT"));
    }
}
~~~

This is a **test skeleton requiring concrete fixtures and auth**, not runnable standalone with only Section 7's handler. Test 412 with real `If-Match` handling; implement ETag support before expecting the test to pass. Additional assertions should verify responses omit exception classes, SQL, and tokens, and include `Content-Type: application/problem+json` and proper `Cache-Control`.

### 10.2. Security Tests and 401/403 Errors

With Spring Security:

- Missing token or wrong issuer/audience/signature → 401.
- Valid JWT missing required scope → 403.
- Valid scope lacking cross-tenant object permission → 403 or 404 per policy.
- `jwt()` from `spring-security-test` injects a mock principal for authorization tests; it **does not verify real `JwtDecoder` signature/audience validation**.
- Add integration tests using real signed test-key/JWKS JWTs or controlled fake introspection to prove the Resource Server rejects tokens meant for other audiences.

Legitimate `401/403/404` rejections must carry stable error codes; when they jump on authorized callers, fire dedicated alerts. Never "fix" an SLO by loosening access controls.

### 10.3. Verifying Metrics and Traces Actually Exist

Calling an endpoint and asserting HTTP 409 **does not prove** the exporter emits proper tags. In Spring Boot 3.x, test contexts may tweak auto-observations; enable observability in tests (e.g., `@AutoConfigureObservability` per version) and inspect `MeterRegistry` or the test Prometheus endpoint. Never claim a metric was recorded if the test disabled exporters or observations.

Verify:

1. `GET /api/orders/{id}` returning 404 → HTTP metric has **templated** `uri` and `status=404`, with no `id=...` label.
2. `POST /api/orders` returning expected 409 → domain metric `api.business.rejections` increments **once** with the defined reason.
3. Dependency failure returning 503 → metrics/traces identify route and dependency without exposing stack traces in the body.
4. Gateway 504 with late backend 200 → edge telemetry/traces capture the client-facing 504 rather than showing only Spring's 200.
5. `X-Request-Id` and trace IDs propagate per policy without acting as credentials.
6. Error paths carrying tokens/PII → logs, traces, and metrics scrub them—no `Authorization` headers or PII-bearing SQL.

### 10.4. Testing 4xx Spikes as Regressions

Write integration/canary checks:

~~~text
Given:  user "alice" with orders.read scope and tenant A membership
When:   GET /api/tenants/A/orders/A101 with valid access token
Then:   200 + owner's order

When:   GET same order as a tenant B user
Then:   404 per resource-hiding policy

When:   valid client PATCHes with latest If-Match
Then:   2xx and version increments

When:   same PATCH with stale If-Match
Then:   412 ORDER_VERSION_CONFLICT

When:   fake dependency disconnects
Then:   503 DEPENDENCY_UNAVAILABLE; trace records dependency details
~~~

If a deploy breaks authorization so Alice gets 403/404, the canary fails despite being a 4xx—separating **intentional rejections** from **lost functionality**. Tests must assert business state too, not just status codes: a 200 leaking another user's data must fail.

### 10.5. Error Test and Expected Signal Matrix

| Scenario | HTTP | Default Classification | SLI / Alert to Check |
|---|---|---|---|
| User-supplied invalid JSON | 400 | EXPECTED_REJECTION | 400 rate by SDK/form |
| Genuinely expired JWT | 401 | EXPECTED_REJECTION | Auth UX / refresh success |
| Valid JWT rejected by broken JWKS validator | 401 or infra error per impl | IMPACTING | Valid-token rejection, synthetic auth |
| Insufficient scope | 403 | EXPECTED_REJECTION | Policy deny trend |
| Valid user blocked by new policy | 403 | IMPACTING | Canary + regression |
| Order does not exist | 404 | EXPECTED_REJECTION | 404 by route |
| New router returns 404 for valid endpoint | 404 | IMPACTING | Route probes / SDK cohorts |
| Stale ETag | 412 | EXPECTED_REJECTION | Optimistic-locking conflict rate |
| Client exceeds contract quota | 429 | EXPECTED_REJECTION | Quota policy and `Retry-After` |
| Misconfigured quota system | 429 | IMPACTING | Sub-threshold callers blocked |
| Exhausted DB connection pool | 503 | IMPACTING | DB pool, error-budget burn |
| Gateway wait exceeds upstream timeout | 504 | IMPACTING | Gateway latency / timeouts |
| Endpoint returns 202 while job stalls | 202 | IMPACTING per business SLA | Async completion age |
| API returns 200 with another tenant's data | 200 | IMPACTING / SECURITY | Data-isolation invariant |

`EXPECTED_REJECTION` in this table **assumes rules are enforced correctly**. When evidence points otherwise, investigate and update rules, tests, and measurements through review—never let callers self-tag requests as "expected."

## 11. Common Mistakes in Observability Design

| Mistake | Consequence | Fix |
|---|---|---|
| Counting all 4xx as server errors | Artificially bad SLO, noisy alerts | Classify expected rejections per contract; track 4xx separately |
| Excluding all 4xx from monitoring | Misses auth, routing, and quota regressions | Alert on baselines, cohorts, and canaries for 401/403/404/429 |
| Measuring only app 5xx | Misses timeouts, TLS, and gateway errors | Add edge telemetry and synthetic clients |
| Treating all 2xx as business success | Blind to wrong data and stuck 202 jobs | Track business correctness and completion SLIs |
| Mapping all exceptions to 400 | Hides bugs and misleads callers | Map only expected errors to explicit codes; 5xx for server faults |
| Using exception messages as error codes | High cardinality, data leaks, unstable charts | Use stable enums/codes; keep messages for humans |
| Logging stack traces on every 404 | Wasted cost and noisy logs | Sample/INFO for expected, ERROR for unexpected |
| Using `userId`/`orderId` as metric labels | Cardinality explosion, PII leaks | Route templates, reason enums, small cohorts |
| Summing errors from CDN and API | Double-counts single requests | Pick one SLI measurement boundary; use traces for root cause |
| Reading CORS errors only from backend 200s | Misses browser blocks | Track RUM/frontend errors alongside preflight/edge headers |
| Returning 503 when a client hits quota | Misguided client retries, hides fairness | Use 429 for client quota, 503 for service overload |
| Alert thresholds without runbooks | Pager fatigue | Tie alerts to user impact, owners, and action steps |
| Exposing Actuator/Prometheus publicly | Leaks infra details | Enforce network/auth restrictions and endpoint filtering |
| Logging `Authorization` headers in traces/logs | Token compromise | Redaction and allowlisted telemetry fields |

## 12. Practice Exercises

### Exercise 1 — Classifying Expected 4xx vs. Quality-Impacting Failures

Given these observations:

1. 10,000 GET requests; 200 responses are 404 for IDs probed by bots.
2. 300 checkout requests with valid tokens/scopes all receive 403 after a deploy.
3. One user sends PATCH with an old ETag and receives 412.
4. A tenant with a 100/min quota sends 120 req/min and receives twenty 429 responses.
5. A Redis limiter merges all API keys into one bucket, causing sub-quota tenants to get 429.
6. The API returns 200 with another tenant's order in the body.

Task: label each `EXPECTED_REJECTION`, `IMPACTING`, or `NEEDS_REVIEW`, and propose corresponding metrics, logs, and alerts. Explain why HTTP 4xx/2xx status alone is insufficient.

*Hints:* (1) usually expected per contract and traffic classification; (2) impacting; (3) expected; (4) expected if policy holds; (5) impacting; (6) severe impacting. Without evidence proving bot traffic or valid policy behavior, keep `NEEDS_REVIEW` until verified.

### Exercise 2 — Writing SLIs for the Orders API

In one month with 100,000 eligible requests: 96,000 are timely, accurate 2xx; 2,500 are expected 4xx; 1,000 are 5xx/transport timeouts; and 500 are 4xx from a route regression.

Compute the availability SLI when expected 4xx count as good; compare against a 99.9% SLO; compute the request error budget and by how much it was exceeded. Then design a second SLI for `POST /orders` returning 202 where operations must finish within 10 minutes.

*Check answer:* Good = 98,500; bad = 1,500; SLI = **98.5%**. On 100,000 requests with a 99.9% target, budget = **100 bad events**, exceeded by **1,400** events. The async SLI must measure operations completing within the SLA, not just HTTP 202 acceptance.

### Exercise 3 — Extending `ProblemDetail` and Metrics in Spring

Implement Spring `@RestControllerAdvice` for `InvalidCartException → 422 INVALID_CART`, `OrderVersionConflictException → 412 ORDER_VERSION_CONFLICT` with `If-Match`, and `DependencyUnavailableException → 503 DEPENDENCY_UNAVAILABLE`. Return `application/problem+json` without SQL or stack traces, adding a safe correlation ID. Use Micrometer to count `api.business.rejections` over a bounded enum.

*Acceptance criteria:* expected 4xx and impacting 503 return consistent HTTP statuses and codes; metrics carry no raw paths or user IDs and never double-count.

### Exercise 4 — Checking 401/403 Regressions After Key Rotation

A deploy alters JWKS caching or audience validation, spiking 401s to 80% for signed-in users. Write a runbook covering logs/traces/metrics to inspect, how to distinguish real expired tokens from validator bugs, valid-token canary checks, safe rollback, and regression tests.

*Acceptance criteria:* never disable signature/audience checks; treat rising 401s blocking valid requests as a quality incident; re-verify auth after fixing.

### Exercise 5 — Designing a Dashboard for 429 and 503

One partner exceeds 100/min and should see 429, while a DB incident triggers 503 across tenants. Design a dashboard separating quota keys/policies, per-route 429s, `Retry-After`, DB pool, queues, 503s, p99, and error-budget burn. Specify proper client retry behavior for each.

*Acceptance criteria:* never treat client-quota 429s as a server outage or 503s as client overuse; enforce bounded retry/backoff and idempotency on POSTs.

### Exercise 6 — Not Trusting HTTP 200/202

Orders API returns 202 for 1,000 operations; 950 finish within 5 minutes, 30 finish after 20 minutes, and 20 never finish. The business SLO is 99% completion within 10 minutes. Compute the completion SLI, identify breaching cohorts, design `operation_completion_age`/backlog metrics, and add alerts for `RECONCILING` beyond SLA.

*Check answer:* 950/1,000 = **95%**, below the 99% SLO; 50 operations breached the 10-minute threshold despite all initially receiving valid HTTP 202 responses.

### Exercise 7 — Writing Integration Tests for Observability

Create tests using Spring Security and PostgreSQL Testcontainers verifying:

- Malformed requests return 400 with a stable Problem Details code and no stack trace.
- Tenant A reading Tenant B's order gets 404/403 per policy without leaking data.
- Wrong-audience tokens are rejected with 401 by the real `JwtDecoder`.
- Exceeded tenant quotas return 429; disconnected DB returns 503.
- `MeterRegistry` records HTTP requests under URI templates; domain metrics increment once.
- Trace IDs correlate with request logs without raw tokens.

*Acceptance criteria:* separate mock `jwt()` authorization tests from real JWT/JWKS verification; assert data, metrics, and logs/traces within your test infrastructure's capabilities. Testcontainers alone does not guarantee security validation.

## 13. Self-Check

1. **Does a 404 always hurt the availability SLI?** No. When the resource does not exist and the server enforces the contract properly, it can be an expected rejection.
2. **Are all 4xx responses harmless?** No. Routing, authorization, or quota regressions break functionality even while returning 4xx.
3. **Does 429 mean server overload?** No. It usually signals consumer quota enforcement; verify limiter accuracy.
4. **How does 503 differ from 429?** 503 indicates temporary service unavailability; 429 rejects callers exceeding usage limits.
5. **If the API returns 200 with another tenant's data, should the SLI treat it as good?** No; that is a severe correctness/security failure.
6. **Should an SLI count only requests where the server emitted a status?** Not if representing user experience; gateway and transport timeouts also fail user requests.
7. **Should `userId` be a Prometheus label?** No; it risks cardinality explosion and data exposure.
8. **Why add application error codes beyond HTTP status?** To distinguish specific causes and emit stable signals for clients and telemetry.
9. **Does `jwt()` in MockMvc prove real JWT signature checking?** No; it bypasses the decoder. Test real bearer tokens/JWKS separately.
10. **Does `202 Accepted` prove a job completed?** No; track a business completion SLI and operation state.
11. **What alerts catch a 403 regression when 5xx = 0?** Authorized canary transactions, cohort baselines, and policy-deny anomaly detection.
12. **Can expected 4xx still require security logging?** Yes, especially scanning or brute-force probes—while protecting PII and tokens.

## 14. Authoritative References and Checklist

References:

- **RFC 9110 — HTTP Semantics:** semantics of 4xx, 5xx, and individual statuses — https://www.rfc-editor.org/rfc/rfc9110
- **RFC 6585 — Additional HTTP Status Codes:** 429 and related rules — https://www.rfc-editor.org/rfc/rfc6585
- **RFC 9457 — Problem Details for HTTP APIs:** structured error format — https://www.rfc-editor.org/rfc/rfc9457
- **RFC 9111 — HTTP Caching:** avoiding mis-cached private/error responses — https://www.rfc-editor.org/rfc/rfc9111
- **W3C Trace Context:** `traceparent`/`tracestate` for trace linkage — https://www.w3.org/TR/trace-context/
- **OpenTelemetry — Concepts and semantic conventions:** metrics, logs, traces — https://opentelemetry.io/docs/concepts/
- **Spring Boot Actuator/Metrics:** https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- **Spring Boot Tracing:** https://docs.spring.io/spring-boot/reference/actuator/tracing.html
- **Spring Security Resource Server:** https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html
- **Google SRE Workbook — Alerting on SLOs:** https://sre.google/workbook/alerting-on-slos/

Before publishing REST API dashboards and alerts, verify:

- Are **eligible traffic**, **good events**, and SLOs documented and frozen before incidents?
- Do 400/401/403/404/409/412/422/429 responses carry stable error codes classified per contract with spike monitoring?
- Are edge and application 5xx/transport timeouts distinguished by source without double-counting?
- Are **latency** and **business correctness/completion** SLIs tracking quality issues hidden behind 200/202?
- Do metrics use low-cardinality route templates and enums without dynamic user/token/ID labels?
- Do logs and traces include correlation IDs, causes, and policy decisions while excluding secrets/PII?
- Do `@RestControllerAdvice`, security filters, and gateways emit consistent errors without masking bugs as 4xx?
- Do authorized JWT/scope/tenant canaries catch 401/403/404 regressions?
- Are alerts tied to **user impact, error-budget burn, and runbooks** rather than raw exception counts?
- Do tests verify HTTP, metrics, traces, and domain state, running appropriately in CI before deploy?

**Core takeaway:** In REST APIs, **4xx can be an expected contract outcome**: rejecting malformed input, unauthorized access, conflicts, or quota overages. Yet **service quality** must be measured across the requests and workflows the system promises to serve: regression 4xxs, 5xxs, timeouts, and wrong-result 2xxs can all constitute incidents. Accurate root-cause classification, correlated metrics/logs/traces, and transparent SLI definitions keep operations focused on real user impact rather than chasing red status digits.
