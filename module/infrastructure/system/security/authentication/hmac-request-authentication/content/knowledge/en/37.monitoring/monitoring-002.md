# Rejected Request Metrics in HMAC Authentication: Accurate Measurement, Classification, and Actionable Alerting

## 1. The Problem: Why Measure Rejected Requests?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, an HTTP client sends a request carrying an HMAC signature generated from a **shared secret** and a **canonical request**. The signing contract may include the HTTP method, URI, selected headers, and/or a body hash. The server must verify the signature, timestamp, anti-replay nonce, and key version during rotation; only after authentication succeeds does Spring Security evaluate the principal's permissions.

In real deployments, operational questions quickly arise:

- After the gateway changed how URIs are rewritten, did the `401 Unauthorized` rate spike unexpectedly?
- Are many requests being blocked by duplicate nonces or out-of-window timestamps?
- After key rotation, are clients still using the old key or hitting widespread signature mismatches?
- Is a surge in `403 Forbidden` an authorization error, or is it being mistaken for a signature failure?
- When the key store or nonce store fails, does the API **fail closed** while accurately reporting infrastructure health?
- Is a rejected request accidentally counted multiple times because the filter, handler, and interceptor all increment a counter?

**Rejected request metrics** are the measurement suite used to track decisions that prevent a request from passing security checks. These metrics help detect incidents, isolate root causes, and evaluate anti-replay effectiveness. They **do not replace** audit logs, distributed tracing, or proper HMAC testing.

This lesson focuses on application-layer metrics in Java/Spring Security using **Micrometer** and a monitoring system such as **Prometheus**. The examples apply to Spring MVC (Servlet) or WebFlux after adapting the APIs.

### Learning Outcomes

Learners should be able to:

1. Precisely define what constitutes a rejected request within HMAC authentication scope.
2. Distinguish authentication errors, authorization errors, HTTP input errors, and infrastructure failures.
3. Design counters with finite labels, excluding raw key IDs, nonces, URIs, or signatures.
4. Choose a placement that increments metrics **once per decision**.
5. Query rates and trends with PromQL, configuring baseline-aware alerts with low false positives.
6. Write tests for bad signatures, replays, key rotation, proxy rewrites, and dependency outages.

## 2. Defining What "Rejected" Means

Before writing code, publish the metric definition. If different teams use one name for different kinds of errors, aggregate charts will mislead everyone.

### 2.1. Recommended Core Scope

In this lesson, `hmac.requests.rejected` is a **Counter** of security decisions rejecting a request across two groups:

- **Authentication rejection:** a request requires HMAC but lacks a valid credential, has a wrong signature, an invalid timestamp, or a replayed nonce. The response is typically `401` per the API contract.
- **Authorization rejection:** the request authenticated, but the principal lacks sufficient authority or is denied by access policy. The response is typically `403`.

**Do not lump every unsuccessful HTTP response into this metric.** For instance, invalid JSON after authentication may return `400`; an oversized body may return `413`; rate limiting returns `429`; an unavailable nonce store may return `503`. These need tracking, but they do not mean "client sent a bad HMAC" or "lacks permission."

Classification table:

| Scenario | Stage | Typical HTTP | Count in `hmac.requests.rejected`? | Other Monitoring |
| --- | --- | --- | --- | --- |
| Missing signature header on HMAC endpoint | Authentication | `401` | Yes | `missing_credential` |
| Wrong key ID, revoked key, or signature mismatch | Authentication | `401` | Yes | `invalid_credential`; do not expose key status |
| Timestamp outside window | Authentication | Usually `401` | Yes | `timestamp_out_of_window` |
| Already-used nonce | Authentication | Usually `401` | Yes | `replay_detected` |
| Valid HMAC, client lacks `orders:create` | Authorization | `403` | Yes | `insufficient_authority` |
| Valid HMAC, resource belongs to another tenant | Authorization | `403` or `404` per policy | Per policy definition, do not infer solely from status | Resource authorization event |
| Invalid JSON after valid HMAC | Input/MVC | `400` | No | HTTP server requests, validation metrics |
| Body exceeds limit | HTTP/body policy | `413` | No | Payload size rejection |
| Rate limited by gateway | Traffic control | `429` | No | Gateway/rate-limit metrics |
| Key store or nonce store unavailable | Dependency | `503` or `5xx` | **Do not treat as rejected credential** | Separate dependency failure metric |
| Controller returns `500` | Business/infra | `500` | No | HTTP server requests |
| `permitAll` endpoint not requiring HMAC | Public | `2xx` | No | Normal traffic |

A service might want a broader metric for **"all requests not processed successfully."** In that case, create a separate metric or dashboard with a clear name and scope; never arbitrarily change the meaning of `hmac.requests.rejected`.

### 2.2. One Request May Pass Multiple Decisions

A request with a valid HMAC results in **authentication accepted**, and only then reaches **authorization allowed or denied**. If authorization returns `403`, record **one rejection event** at authorization; do not record authentication as "rejected" because the HMAC was genuinely valid.

```text
Valid HMAC -> authn accepted -> authz denied -> HTTP 403
                ^                 ^
                |                 |
          Do not increment   Increment reject once
```

Conversely, a bad-signature request will never undergo authorization against an authenticated principal, and only incurs an authentication rejection. If the framework has multiple exception translation paths, deduplication is needed so the same HTTP request is not counted in both places.

## 3. Observability Model and Metric Placement

A security metric is only useful if incremented at the **exact decision point**, not merely after observing the HTTP status.

```mermaid
flowchart TD
    A["Client sends HTTP request"] --> B["Gateway/proxy"]
    B --> C["Spring Security HMAC verifier"]
    C --> D{"Credential + HMAC\n+ timestamp + nonce valid?"}
    D -->|No| E["Authentication rejection\n401, increment counter once"]
    D -->|Key/nonce store error| F["Dependency unavailable\n5xx, separate metric, fail closed"]
    D -->|Yes| G["Authenticated principal"]
    G --> H{"Authorization policy\nallows?"}
    H -->|No| I["Authorization rejection\n403, increment counter once"]
    H -->|Yes| J["Controller and business logic"]
    J --> K["Independent HTTP status / latency metric"]
    E --> L["Metrics backend / dashboard / alerts"]
    F --> L
    I --> L
```

Distinguish three layers of observability:

| Layer | Typical Data | Purpose |
| --- | --- | --- |
| **Security decision counter** | Rejection counts by stage/reason/route | Diagnose authentication and authorization |
| **HTTP server metric** | Total requests, statuses, latency | Know how many `401`, `403`, `503` responses the API emits at pipeline end |
| **Audit event / trace** | Request ID, reason code, verified key tag per policy | Investigate individual requests, stitch multi-hop traces |

Two metrics can show different numbers without necessarily indicating a bug. For example, if a gateway blocks a `401` before it reaches the application, **the application counter does not increment**, whereas the gateway counter does. An HTTP `401` returned directly by a controller for custom logic is also not automatically an HMAC rejection.

Do not use `response.getStatus() >= 400` as the sole condition for HMAC metrics.

## 4. Designing the Metric Contract Before Implementation

Pick a name that exports consistently:

```text
Micrometer meter name: hmac.requests.rejected
Prometheus (typical):  hmac_requests_rejected_total
Type:                  Counter
Unit:                  requests / security rejection decisions
Description:           Number of HMAC-protected requests rejected
                       by authentication or authorization policies
```

Verify the actual Prometheus name on `/actuator/prometheus`, because exporters, versions, and naming conventions can vary. Counters increase monotonically from process start; dashboards use `rate()` or `increase()` instead of comparing raw totals directly across instances.

Recommended tags (labels):

| Label | Allowed Values | Why Useful |
| --- | --- | --- |
| `stage` | `authentication`, `authorization` | Separate `401` and `403` by decision |
| `reason` | `missing_credential`, `invalid_signature`, `timestamp_out_of_window`, `replay_detected`, `insufficient_authority`, `other_authentication` | Detect error groups, anti-replay monitoring |
| `route` | `orders_create`, `orders_read`, `other_protected` | Identify affected endpoints while keeping labels finite |
| `status` | `401` or `403` | Aid dashboards, cross-check expected HTTP outcome |

Example exposition:

```text
hmac_requests_rejected_total{stage="authentication",reason="invalid_signature",route="orders_create",status="401"} 37
hmac_requests_rejected_total{stage="authentication",reason="replay_detected",route="orders_create",status="401"} 8
hmac_requests_rejected_total{stage="authorization",reason="insufficient_authority",route="orders_read",status="403"} 12
```

These are **illustrative dummy figures**, not measurements from a live system. The `status` value here is the **expected status of the security handler**, without guaranteeing the client actually received that code if the network dropped or a gateway overwrote the response.

### 4.1. Cardinality: A Critical Rule

Do not put arbitrary values from the request into metric labels:

- `keyId`, raw `Authorization`, signature, or HMAC digest.
- `nonce`, exact timestamp, request ID, trace ID.
- `/api/orders/123456` or raw query strings instead of a route template.
- Client IP, client-claimed hostname, untrusted `Forwarded` and `X-Forwarded-*`.
- Exception messages or raw body.
- High-count tenant/user names, even pseudonymized.

An attacker can generate infinite fake key IDs or new query paths. If those values become labels, Prometheus time-series counts explode, consuming RAM/disk and slowing queries.

**Labels must originate from enums or allowlists in code**, never directly from `getHeader(...)` or `getRequestURI()`.

### 4.2. Calculating Label Budget

Using 2 stages, 6 reasons, 3 routes, and 2 statuses gives a theoretical product of 2 × 6 × 3 × 2 = 72 combinations per instance; many combinations are invalid in domain logic, so fewer appear in practice. Adding 100,000 key IDs would multiply that budget enormously.

Do not create nonsensical combinations like `stage="authorization", reason="invalid_signature"`. Define a fixed mapping table between reason, stage, and status to prevent arbitrary schema drift.

## 5. Java and Micrometer: Finite-Label Counter

### 5.1. Defining Stage, Route, and Reason

Java 17 / Spring Boot 3 example using Micrometer:

```java
public enum ProtectedRoute {
    ORDERS_CREATE("orders_create"),
    ORDERS_READ("orders_read"),
    OTHER_PROTECTED("other_protected");

    private final String tag;

    ProtectedRoute(String tag) {
        this.tag = tag;
    }

    public String tag() {
        return tag;
    }
}

public enum RejectionReason {
    MISSING_CREDENTIAL("missing_credential", "authentication", 401),
    INVALID_SIGNATURE("invalid_signature", "authentication", 401),
    TIMESTAMP_OUT_OF_WINDOW(
            "timestamp_out_of_window", "authentication", 401),
    REPLAY_DETECTED("replay_detected", "authentication", 401),
    OTHER_AUTHENTICATION(
            "other_authentication", "authentication", 401),
    INSUFFICIENT_AUTHORITY(
            "insufficient_authority", "authorization", 403);

    private final String tag;
    private final String stage;
    private final int status;

    RejectionReason(String tag, String stage, int status) {
        this.tag = tag;
        this.stage = stage;
        this.status = status;
    }

    public String tag() { return tag; }
    public String stage() { return stage; }
    public int status() { return status; }
}
```

Enums constrain the reason values. `INVALID_SIGNATURE` can group unknown key, revoked key, and mismatch errors on public dashboards; if deeper internal analysis is needed, audit logs hold dedicated reason codes with restricted read access.

### 5.2. Single-Counter Recorder

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import jakarta.servlet.http.HttpServletRequest;

public final class HmacRejectionMetrics {

    private static final String MARKER =
            HmacRejectionMetrics.class.getName() + ".recorded";

    private final MeterRegistry registry;

    public HmacRejectionMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordOnce(
            HttpServletRequest request,
            ProtectedRoute route,
            RejectionReason reason) {

        // Example intended for synchronous single-thread security execution.
        if (request.getAttribute(MARKER) != null) {
            return;
        }
        request.setAttribute(MARKER, Boolean.TRUE);

        Counter.builder("hmac.requests.rejected")
                .description("Security rejections for HMAC-protected API")
                .tags(
                        "stage", reason.stage(),
                        "reason", reason.tag(),
                        "route", route.tag(),
                        "status", Integer.toString(reason.status()))
                .register(registry)
                .increment();
    }
}
```

`Counter.builder(...).register(registry)` retrieves or registers a meter with the same name and tag set. In a system with fixed routes and reasons, Micrometer caches meters by tags; avoid building arbitrary names or tags from requests.

The `MARKER` on the request prevents **two handlers on the same synchronous Servlet thread** from double-recording an event. With async dispatches or multiple threads touching the same request, check-then-set on request attributes is not atomic; production systems must assign a single owner or use synchronized/atomic per-request state if concurrency genuinely occurs.

If the recorder fails due to a bug or broken registry, never let that be a reason to allow an invalid HMAC request to proceed. Metrics are for observation, not an input to authentication decisions.

### 5.3. Do Not Record "Success" Counters from 2xx

For a valid HMAC request, an endpoint may still return `400` on invalid JSON or `500` on a downstream failure. To calculate **authentication success rate**, maintain a separate authentication outcome counter recorded right when the verifier decides:

```text
hmac.authentication.outcomes
  outcome = accepted | rejected | unavailable
  route = orders_create | orders_read | other_protected
```

Do not treat HTTP `2xx` counts as "HMAC accepted"; those are two different semantic layers. This outcomes counter is an **optional supplement**, not a replacement for the primary rejection meter.

## 6. Spring Security MVC: Recording at the Right 401/403 Handlers

In Servlet stacks, HMAC can be enforced by a custom `OncePerRequestFilter` ahead of `AuthorizationFilter`. A convenient design records counters inside the **handlers that determine the security response**:

- `AuthenticationEntryPoint` when returning `401`.
- `AccessDeniedHandler` when returning `403`.
- Do not also increment counters in the verifier, filter catch block, entry point, and controller for the same event.

### 6.1. Exception Carrying a Safe Reason Code

```java
public final class HmacCredentialException
        extends AuthenticationException {

    private final RejectionReason rejectionReason;

    public HmacCredentialException(RejectionReason rejectionReason) {
        super("HMAC authentication rejected");
        if (!"authentication".equals(rejectionReason.stage())) {
            throw new IllegalArgumentException(
                    "Only authentication reasons are allowed");
        }
        this.rejectionReason = rejectionReason;
    }

    public RejectionReason rejectionReason() {
        return rejectionReason;
    }
}
```

Do not embed key ID, secret, supplied/expected signature, canonical request, or body into the exception message. The handler reads the enum to increment the metric.

Example branches:

```java
// Missing credential:
throw new HmacCredentialException(
        RejectionReason.MISSING_CREDENTIAL);

// Invalid signature / invalid key (same public message):
throw new HmacCredentialException(
        RejectionReason.INVALID_SIGNATURE);

// Timestamp outside window:
throw new HmacCredentialException(
        RejectionReason.TIMESTAMP_OUT_OF_WINDOW);

// Nonce replay:
throw new HmacCredentialException(
        RejectionReason.REPLAY_DETECTED);
```

The verifier only throws these exceptions **after evaluating the corresponding condition**. For nonce store failures, do not throw `REPLAY_DETECTED`; that is an outage requiring fail-closed behavior and separate error handling.

### 6.2. Entry Point and Denied Handler

```java
@Bean
SecurityFilterChain signedApiSecurity(
        HttpSecurity http,
        HmacRequestVerifier verifier,
        HmacRejectionMetrics metrics) throws Exception {

    AuthenticationEntryPoint entryPoint = (request, response, ex) -> {
        RejectionReason reason =
                ex instanceof HmacCredentialException hmac
                        ? hmac.rejectionReason()
                        : RejectionReason.OTHER_AUTHENTICATION;

        metrics.recordOnce(
                request, resolveProtectedRoute(request), reason);

        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        response.setHeader(
                HttpHeaders.WWW_AUTHENTICATE,
                "HMAC realm=\"signed-api\"");
        response.setContentType(
                MediaType.APPLICATION_PROBLEM_JSON_VALUE);
        response.getWriter().write(
                "{\"title\":\"Unauthorized\",\"status\":401}");
    };

    AccessDeniedHandler deniedHandler = (request, response, ex) -> {
        metrics.recordOnce(
                request,
                resolveProtectedRoute(request),
                RejectionReason.INSUFFICIENT_AUTHORITY);

        response.setStatus(HttpServletResponse.SC_FORBIDDEN);
        response.setContentType(
                MediaType.APPLICATION_PROBLEM_JSON_VALUE);
        response.getWriter().write(
                "{\"title\":\"Forbidden\",\"status\":403}");
    };

    return http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                    .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())
            .requestCache(cache ->
                    cache.requestCache(new NullRequestCache()))
            .exceptionHandling(errors -> errors
                    .authenticationEntryPoint(entryPoint)
                    .accessDeniedHandler(deniedHandler))
            .authorizeHttpRequests(authz -> authz
                    .requestMatchers("/api/health").permitAll()
                    .requestMatchers(
                            HttpMethod.POST, "/api/orders")
                        .hasAuthority("orders:create")
                    .anyRequest().authenticated())
            .addFilterBefore(
                    new HmacAuthenticationFilter(verifier, entryPoint),
                    UsernamePasswordAuthenticationFilter.class)
            .build();
}
```

This is illustrative Spring Security 6 wiring; remaining imports and implementations of `HmacRequestVerifier`, `HmacAuthenticationFilter`, and `resolveProtectedRoute` must be provided by the project. `resolveProtectedRoute` must return **an enum from an allowlist**, never the client's raw path/query; explicit matchers by method and path can be used.

Inside the HMAC filter:

```java
try {
    VerifiedHmacRequest result = verifier.verify(request);
    // Set trusted Authentication into SecurityContext.
    // If verifier read the body, result.requestForChain() replays bytes.
    chain.doFilter(result.requestForChain(), response);
} catch (HmacCredentialException ex) {
    // Do not wrap chain.doFilter in catch in production code;
    // this snippet only illustrates error delegation, see pattern below.
    entryPoint.commence(request, response, ex);
    return;
}
```

**Tighten the catch scope in real implementations:** wrap only `verifier.verify(...)`, and place `chain.doFilter(...)` **outside** the catch block. If the catch wraps downstream execution, authentication exceptions from other filters/handlers could be miscounted or the response written twice.

```java
final VerifiedHmacRequest result;
try {
    result = verifier.verify(request);
} catch (HmacCredentialException ex) {
    SecurityContextHolder.clearContext();
    entryPoint.commence(request, response, ex);
    return;
}

// Validate result, populate SecurityContext, then continue.
chain.doFilter(result.requestForChain(), response);
```

If the verifier returns a null result, an unauthenticated `Authentication`, or an invalid wrapper, that is an internal contract bug that must fail closed rather than allowing the request onward.

Some systems let authorization of anonymous requests trigger `AuthenticationEntryPoint` when credentials are missing instead of rejecting immediately in the HMAC filter. Both paths can share the same recorder, but tests must ensure no double counting and no HMAC bypass on protected routes.

### 6.3. Record Rejections Only for Routes Requiring Protection

`permitAll` on `/api/health` only allows anonymous access at the authorization layer; a custom HMAC filter must explicitly skip that endpoint if policy does not require HMAC. If the filter demands credentials on health checks, counters may increment `missing_credential` for a public route, polluting dashboards and causing unexpected `401`s.

Do not count `401`s from other security chains (e.g., Bearer auth for a web app) into the HMAC counter merely because they share the same HTTP status. When multiple schemes exist, define separate matchers and metric contracts.

## 7. Spring WebFlux: Rejection Metrics in Reactive Authentication

Spring WebFlux uses `SecurityWebFilterChain`, `AuthenticationWebFilter`, `ReactiveAuthenticationManager`, and `ServerWebExchange`. Do not use `HttpServletRequest` or `ThreadLocal` as in Servlet stacks.

Metrics can be placed at:

- `ServerAuthenticationEntryPoint` when HMAC authentication fails.
- `ServerAccessDeniedHandler` when an authenticated principal lacks permission.

A recorder for reactive exchanges can share the same enums, registry, and request-scoped marker:

```java
public void recordOnce(
        ServerWebExchange exchange,
        ProtectedRoute route,
        RejectionReason reason) {

    String marker = HmacRejectionMetrics.class.getName() + ".recorded";

    // Each exchange must have one logical owner of the security decision.
    if (exchange.getAttribute(marker) != null) {
        return;
    }
    exchange.getAttributes().put(marker, Boolean.TRUE);

    registry.counter(
            "hmac.requests.rejected",
            "stage", reason.stage(),
            "reason", reason.tag(),
            "route", route.tag(),
            "status", Integer.toString(reason.status()))
            .increment();
}
```

This is an illustrative method inside a class holding `MeterRegistry registry`. If an exchange can be processed concurrently across threads, atomic/idempotent mechanisms are needed if multiple spots can emit events; better yet, designate **a single owner** instead of recording across converter, manager, WebFilter, and entry point simultaneously.

Handler example:

```java
ServerAuthenticationEntryPoint entryPoint = (exchange, ex) -> {
    RejectionReason reason =
            ex instanceof HmacCredentialException hmac
                    ? hmac.rejectionReason()
                    : RejectionReason.OTHER_AUTHENTICATION;

    metrics.recordOnce(
            exchange, resolveProtectedRoute(exchange), reason);

    ServerHttpResponse response = exchange.getResponse();
    response.setStatusCode(HttpStatus.UNAUTHORIZED);
    response.getHeaders().set(
            HttpHeaders.WWW_AUTHENTICATE,
            "HMAC realm=\"signed-api\"");
    return response.setComplete();
};

ServerAccessDeniedHandler deniedHandler = (exchange, ex) -> {
    metrics.recordOnce(
            exchange, resolveProtectedRoute(exchange),
            RejectionReason.INSUFFICIENT_AUTHORITY);

    exchange.getResponse().setStatusCode(HttpStatus.FORBIDDEN);
    return exchange.getResponse().setComplete();
};
```

In `AuthenticationWebFilter`, use a corresponding `ServerAuthenticationEntryPointFailureHandler` to route authentication exceptions to the entry point. Reactive security context propagates through **Reactor Context**, not Servlet `SecurityContextHolder`. If HMAC signs the body, the verifier must read a bounded `Flux<DataBuffer>`, release pooled buffers properly, and replay the exact bytes downstream.

**Never call `block()` or manual `subscribe()` to increment a metric.** `Counter.increment()` is a very short synchronous in-memory registry operation suitable inside the security decision path. For tracing or metric export over I/O, let the registry/exporter handle transport asynchronously instead of blocking the event loop on a remote backend.

## 8. Counting Exactly Once in Tricky Scenarios

### 8.1. Multiple Filters/Handlers Observing One Request

One request might traverse a custom HMAC filter, `ExceptionTranslationFilter`, `AuthenticationEntryPoint`, `AccessDeniedHandler`, a logging filter, and an MVC exception handler. If each increments a counter based on `response.status`, the metric can exceed real request counts.

Choose **one boundary owning metric increments**. For example:

- Authentication error: only the entry point records the rejection.
- Authorization error: only the denied handler records the rejection.
- Verifier, security context, controller, and response logging **do not increment the same counter**.
- Requests carry a marker to avoid duplicates within the same dispatch or internal retry.

### 8.2. Async, Error Dispatches, and Retries

- Servlet `ERROR` dispatches can re-run the filter chain. Do not emit a new event merely because an error page goes through security.
- In WebFlux, a publisher can be re-subscribed when using `retry()` or `repeat()`. Metric recording inside `doOnError` may repeat per attempt; decide whether to count logical requests or per authentication attempt.
- Gateways or clients may retry the entire HTTP request. Those are usually **new HTTP requests**, so each request received and rejected by the server can be counted; do not confuse that with internal duplicate events for a single request.
- Anti-replay may reject a retry reusing a nonce, while a retry with a fresh nonce may represent another valid request. Do not treat retry metrics as an idempotency guarantee.

### 8.3. HMAC Outcomes, Authorization, and Network Status

If the security entry point already decided `401` and the client closes the connection before receiving the response, the counter may still increment because **the rejection decision occurred**. HTTP server completion metrics may log a different status or lack a completed observation.

Document clearly on dashboards that `hmac.requests.rejected` represents **security decisions**, not proof that the `401` packet was successfully received by the client.

### 8.4. Do Not Turn Infrastructure Failures into Signature Mismatches

If the key store or nonce store is unavailable, do not increment `invalid_signature` or `replay_detected` simply because the verifier could not complete verification. That is a system outage.

Separate metrics example:

```text
hmac_dependency_failures_total{dependency="key_store",operation="lookup"}
hmac_dependency_failures_total{dependency="nonce_store",operation="reserve"}
```

The `dependency` and `operation` labels must come from code enums. Requests must **fail closed** and return `503` or `5xx` per contract; never let requests through just to keep rejection rates low.

## 9. Anti-Replay and Key Rotation: Charts Must Reflect Reality

### 9.1. Replay Detected

HMAC does not inherently prevent re-sending a valid request. Verifiers typically check that the timestamp is within window, the nonce is unique per credential/client, and mark the nonce via an **atomic** operation in a shared store.

For requests reusing an existing nonce:

```text
reason="replay_detected", stage="authentication", status="401"
```

This metric increments when the server **genuinely identifies a replay**, not when the nonce store times out or the key does not exist. Atomic reserve errors/timeouts need separate infrastructure metrics.

If multiple nodes process the same nonce simultaneously, only one request is admitted within the window per policy. Concurrency tests must check accepted counts, not just `401` counts.

### 9.2. Timestamp Out of Window

`timestamp_out_of_window` can rise when client clocks drift, proxies queue messages for too long, or systems retry old requests. Alongside the rejected counter, you can maintain a **fixed-bucket clock skew histogram**, without using raw timestamps or IP/client IDs as tags.

A simultaneous jump in timestamp errors across multiple routes often points to time-synchronization issues rather than an attack.

### 9.3. Key Rotation

During overlapping key rotation, the verifier may accept both old and new keys within the grace window. Once an old key is revoked, requests using that key must be rejected; however, public responses should not distinguish between "key does not exist" and "key revoked."

Metrics on the rejection branch should use `invalid_signature` or `other_authentication` rather than a label like `key_id="client-secret-v1"`. To evaluate whether old keys are still in use, add an aggregate metric with a **finite version class** (`current`, `previous_allowed`) from the verified key record, without raw key IDs. Tracing the exact credential belongs in access-controlled audit logs carrying verified key tags.

## 10. How Do Proxies/Gateways Affect the Numbers?

An API may receive traffic through a CDN, gateway, reverse proxy, or service mesh. Proxies can alter paths, hosts, queries, headers, or bodies. If a client signs the public URI while the server verifies the rewritten internal URI without contract canonicalization, signature mismatches spike.

Example:

```text
Client signs:   POST https://api.example.test/v1/orders?region=vn
Gateway sends:  POST http://orders-service:8080/internal/orders?region=vn
HMAC verifier:  must use the exact representation published in the contract
```

When `invalid_signature` jumps suddenly:

1. Check gateway and service changes/deployments around that timeframe.
2. Compare contract versions and route templates across systems.
3. Verify whether forwarding metadata is controlled by trusted ingress.
4. Check the signed header set, path/query normalization, content encoding, and raw body hash using **synthetic test vectors**, without dumping production requests.
5. Distinguish requests blocked by the gateway before reaching the app from those reaching the HMAC verifier.

### 10.1. Do Not Trust Forwarded Headers as Labels

`Forwarded` and `X-Forwarded-*` can be spoofed by clients if the gateway does not strip them. They can also contain sensitive IPs or hostnames. **Never** use raw `X-Forwarded-For`, `X-Forwarded-Host`, or `X-Original-URI` as metric labels.

If gateway regions must be distinguished, use an internal `gateway_group` enum or a proxy identity derived from trusted mTLS/network policy. Never use arbitrary Internet hostnames.

### 10.2. Two Unaligned Data Layers

A request blocked by a WAF/gateway will not appear in the service's `hmac.requests.rejected` metric if it never reached the service. Therefore, an end-to-end dashboard should display:

- Gateway security rejection rate.
- Application HMAC authentication rejection rate.
- Application authorization rejection rate.
- HTTP response 4xx/5xx rates and request volume.

Do not mechanically add gateway rejects + app rejects if a single request can be observed at both hops; clearly define "per-hop handling" vs "logical request" to avoid double counting when aggregating.

## 11. Prometheus and PromQL: What to Query?

Assume the exporter exposes `hmac_requests_rejected_total` as above. Without a live exporter/Actuator, the queries below are **templates** requiring `job`, labels, and meter names tailored to your system.

### 11.1. Rejection Rate Per Second

```promql
sum(rate(hmac_requests_rejected_total[5m]))
```

`rate()` handles counter resets across process restarts and computes per-second rates over the window. Do not directly sum raw counter values from pods and treat that as requests in five minutes.

### 11.2. Breakdown by Stage

```promql
sum by (stage) (
  rate(hmac_requests_rejected_total[5m])
)
```

If authentication rises, inspect canonicalization, keys, nonces, and the gateway. If authorization rises while authentication remains flat, focus on policies, scopes, tenant/ownership, and permission changes.

### 11.3. Breakdown by Reason

```promql
sum by (route, reason) (
  rate(hmac_requests_rejected_total[5m])
)
```

Allowlisted `reason` values show which error is climbing on which route. Keeping raw URIs out of labels makes this expression safe to run.

### 11.4. Blocked Replays in Ten Minutes

```promql
sum(increase(
  hmac_requests_rejected_total{reason="replay_detected"}[10m]
))
```

This is the **number of replay rejection decisions at the application**, not the count of attackers, unique nonces, or duplicate business transactions. Legitimate clients resending a nonce after a timeout also increment this metric.

### 11.5. Rejection Ratio Against Authenticated Requests

For a valid ratio, **the denominator must share the same scope**: HMAC-protected routes, same stage, and same time range. A consistent approach is creating an `hmac.authentication.outcomes` counter across all authentication decisions, with `outcome="accepted"` or `"rejected"`, plus `"unavailable"` for dependency failures.

Query template:

```promql
sum(rate(hmac_authentication_outcomes_total{outcome="rejected"}[5m]))
/
clamp_min(
  sum(rate(hmac_authentication_outcomes_total{
    outcome=~"accepted|rejected"
  }[5m])),
  1e-9
)
```

This is the **rejected proportion among authentication attempts concluding in accepted or rejected**, excluding dependency unavailability; document this choice on the dashboard. For an overall failed-to-serve rate, use a different denominator including outages within the appropriate scope.

Do not blindly compute `hmac_requests_rejected_total / http_server_requests_seconds_count` if HTTP metrics include public health checks, gateway-blocked traffic, controller 4xxs, or other security schemes. If using an HTTP denominator, filter accurately by matching routes and scope from the same data source.

### 11.6. Inspecting the Actual Exporter

With Spring Boot Actuator and the Micrometer Prometheus registry configured, `/actuator/prometheus` usually exposes counters and timers. Verify:

- Actual meter names after dot-to-underscore conversion.
- Presence of the `_total` suffix on counters.
- Finite and accurate label values.
- Counter increments once per test request.
- Whether the metrics endpoint is access-restricted per operational policy.

Never expose secrets, raw credentials, or full traces in Prometheus exposition.

## 12. Dashboards: Observing Both Security and Availability

A useful dashboard has more than a single "cluster-wide 401" panel.

It can be organized as follows:

| Chart | Data Source | Question Answered |
| --- | --- | --- |
| HMAC rejects/s | `hmac.requests.rejected` | Are total security rejections rising or falling? |
| Authn vs authz | `stage` | Are clients mis-signing or lacking permissions? |
| Reject by reason | `reason` | Is it replay, timestamp, or invalid signature? |
| Reject by route | `route` | Which route was impacted after deploy? |
| Authn success/reject/unavailable ratio | Supplementary `hmac.authentication.outcomes` | How many authentications reached a conclusion? |
| Dependency errors | Key/nonce store failure metrics | Is the system failing closed due to an outage? |
| HTTP 401/403/503 | `http.server.requests` or gateway metrics | What statuses are clients actually seeing? |
| Request volume | HTTP request metrics | Did rejections rise due to higher traffic or a higher error rate? |
| Latency p95/p99 | HTTP timers | Are the verifier or dependencies slowing requests? |
| Gateway vs service | Metrics from both hops | Where are requests being blocked? |

Annotate gateway deployments, canonical contract changes, key rotations, and nonce store outages to correlate events over time.

Never build a "top 100 rejected key IDs" dashboard directly from client-supplied Prometheus labels. If investigating a specific credential, use protected audit events carrying **verified key tags** and authorized search tools.

## 13. Alerting: Which Thresholds Are Meaningful?

No single fixed rejection threshold fits every API. A low-traffic system may jump from 0 to 2 errors/min from one misconfigured client; a high-traffic system may routinely see hundreds of `401`s/min from Internet scanners.

Combine **rate**, **ratio**, **historical baseline**, **minimum traffic**, and **sustained duration**.

### 13.1. Example Signature Mismatch Spike Alert

```yaml
groups:
  - name: hmac-security
    rules:
      - alert: HmacSignatureMismatchSpike
        expr: |
          sum(rate(hmac_requests_rejected_total{
            reason="invalid_signature"
          }[5m])) > 5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "HMAC invalid-signature rejection rate is elevated"
          description: "Check gateway canonicalization and signer changes."
```

The threshold of **5 requests/second for 10 minutes is illustrative only**, not a recommended production threshold. Tune it based on real traffic, client count, individual routes, and impact severity.

### 13.2. Replay Spike

```promql
sum(rate(
  hmac_requests_rejected_total{reason="replay_detected"}[5m]
))
```

Pair this with total authentication attempts or request volume to avoid mistaking traffic growth for an abnormal replay rate. Replay spikes can come from clients retrying in violation of the contract or from attack activity; investigate via request IDs and authorized audit events.

### 13.3. Dependency Outage Is a Separate Alert

```promql
sum(rate(hmac_dependency_failures_total{
  dependency="nonce_store"
}[5m]))
```

This signal can affect the **availability** of the entire HMAC API due to fail-closed policy. Pair it with latency/error-rate alerts and a dependency runbook; do not watch only the rejection counter, because an outage can cause `401`s to drop while `503`s surge.

### 13.4. What to Include in the Runbook

Each alert should include at least:

1. Exact meaning of the metric and labels.
2. Where to find request IDs, traces, and redacted logs.
3. Recent changes to signers, gateways, and key rotations.
4. How to inspect the timestamp/nonce store safely.
5. How to distinguish client bugs, configuration errors, and attack activity.
6. How to mitigate impact **without disabling HMAC or bypassing anti-replay**.
7. Incident resolution criteria and recurrence follow-up.

## 14. Protecting Metrics, Logs, and Traces from Data Leaks

Even though `hmac.requests.rejected` contains no secrets, the observability pipeline can still leak data if raw headers, bodies, or canonical requests are mixed into traces or logs.

Principles:

- Never put shared secrets, HMAC key bytes, supplied/expected signatures, `Authorization`, cookies, or raw bodies into metrics, span attributes, or logs.
- Never put exact timestamps, nonces, or request IDs into **metric labels**; request IDs belong in policy-protected logs/traces.
- When correlating clients after authentication, use an alias or pseudonym **from the verified key record**, never the raw `keyId` from a failed request.
- Never use `ex.getMessage()` or raw query strings as `reason`/`route`.
- Restrict read access to `/actuator/prometheus`, dashboards, and audit logs; security metrics can reveal operational posture if public.
- Set proper retention and quotas to avoid log/metric flooding; protect exporters from untrusted requests.
- Correlate traces using a trusted ingress-generated or server-generated ID; do not treat arbitrary client-supplied `X-Request-Id` headers as trusted data.

A good metric answers **how many**, **where**, and **which cause category** without exposing secrets or payloads.

## 15. Testing Rejected Request Metrics

Tests must prove that **one rejection decision produces exactly one increment**, not just that HTTP returns the right error status.

### 15.1. Unit Test with SimpleMeterRegistry

Example using Spring Test's `MockHttpServletRequest`:

```java
@Test
void recordsAuthenticationRejectionExactlyOnce() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    HmacRejectionMetrics metrics = new HmacRejectionMetrics(registry);

    MockHttpServletRequest request = new MockHttpServletRequest();

    metrics.recordOnce(
            request,
            ProtectedRoute.ORDERS_CREATE,
            RejectionReason.MISSING_CREDENTIAL);

    // If the entry point accidentally runs again for the same request,
    // the marker must prevent double-counting.
    metrics.recordOnce(
            request,
            ProtectedRoute.ORDERS_CREATE,
            RejectionReason.MISSING_CREDENTIAL);

    double total = registry.get("hmac.requests.rejected")
            .tag("stage", "authentication")
            .tag("reason", "missing_credential")
            .tag("route", "orders_create")
            .tag("status", "401")
            .counter()
            .count();

    assertEquals(1.0, total);
}
```

This test requires JUnit Jupiter, Micrometer `SimpleMeterRegistry`, and Spring `MockHttpServletRequest` imports. Synchronous `recordOnce` tests do not prove multi-threaded async behavior; add dedicated concurrency and state-handling tests for async stacks.

### 15.2. Integration Tests via Spring Security MVC

Using `MockMvc` with real security filters, assuming a mock verifier handles test fixtures and `HmacRejectionMetrics` is wired into the entry point/denied handler:

| Test | HTTP | Counter Increment | What Must NOT Happen |
| --- | --- | --- | --- |
| Request missing HMAC credential | `401` | `missing_credential` +1 | Controller does not execute |
| Wrong signature or revoked key | `401` | `invalid_signature` +1 | No authenticated principal created |
| Expired timestamp | `401` | `timestamp_out_of_window` +1 | Old nonce not accepted |
| Duplicate nonce | `401` | `replay_detected` +1 | Business logic does not execute |
| Valid HMAC, missing permission | `403` | `insufficient_authority` +1 | Authn rejected not recorded |
| Valid HMAC, sufficient permission | `2xx` | Rejection counter unchanged | Do not assume all successes are 2xx if controller fails |
| Invalid JSON after valid HMAC | `400` | Rejection counter unchanged | Not classified as signature mismatch |
| Nonce/key store down | `503`/`5xx` | Dependency failure increments, **not** invalid signature | Must not fail open |
| Public `/api/health` endpoint | `2xx` | No increment | Does not require signature |
| Gateway rewrites path/header/body | Per contract | Correct reason on mismatch | Raw URI not put into tags |

Example general assertion:

```java
mockMvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"A1\"}"))
        .andExpect(status().isUnauthorized());

assertEquals(1.0,
        meterRegistry.get("hmac.requests.rejected")
                .tag("reason", "missing_credential")
                .counter()
                .count());
```

In applications with multiple required tags, `registry.get(...).tag(...)` may match multiple meters sharing the same reason and throw an ambiguity error; real tests should specify full `stage`, `route`, and `status` tags as in the unit test, or explicitly aggregate with `find(...)`. The snippet above illustrates integration structure; do not rely on ambiguous queries in production assertions.

### 15.3. Testing WebFlux with WebTestClient

In WebFlux, use `WebTestClient` running through the real `SecurityWebFilterChain`. Send a request missing HMAC and verify `401` plus exactly one increment on the authentication counter. Send a request with a valid HMAC but missing authority and verify `403` plus an authorization counter increment, not a signature mismatch increment.

When `Flux<DataBuffer>` body signing is used, verify body replay accuracy, payload limits, cancellation, and no double counting if a publisher is unexpectedly retried or re-subscribed.

### 15.4. Testing Concurrency, Key Rotation, and Gateways

- Two concurrent requests using the same nonce: at most one authenticates per policy; the replay-blocked request increments `replay_detected` exactly once.
- Rotation overlap: permitted key versions authenticate normally; revoked keys are rejected without exposing the key ID in metrics.
- Proxy URI rewrite: if the contract signs the public path, tests must route through a real gateway or simulate forwarding metadata with trust boundaries; mismatches must classify accurately.
- Dependency outage: disconnecting the key/nonce store triggers fail-closed behavior and separate outage metrics; never fake it as an invalid credential.
- High-cardinality attack: fuzz key IDs, nonces, paths, queries, and `X-Forwarded-For`; the number of rejection metric combinations must not grow with input variations.

## 16. Common Mistakes

1. **Counting every HTTP `401` as an HMAC invalid signature.** HTTP 401 can stem from other schemes, other routes, or missing headers.
2. **Combining `401` and `403` without a `stage` label.** Makes distinguishing authentication from authorization difficult.
3. **Labeling `503` from a nonce store outage as `invalid_signature`.** Hides infrastructure failure and distorts security dashboards.
4. **Incrementing counters across verifier, filter catch, entry point, and response logging.** Duplicates a single decision.
5. **Using raw `keyId`, URI, nonce, or IP as metric labels.** Causes cardinality explosion and data-leak risk.
6. **Using final status instead of security decision.** Mixes business, gateway, and validation errors into HMAC metrics.
7. **Comparing raw counter values across pods without accounting for resets.** Restarts confuse dashboards; use `rate`/`increase`.
8. **Computing rejection ratios against total public traffic.** The wrong denominator hides HMAC errors on protected routes.
9. **Disabling HMAC or nonce checks to lower rejection rates.** Removes security controls instead of fixing root causes.
10. **Not testing concurrency and retries.** Replays can be miscounted or admitted when the store lacks atomic operations.
11. **Failing to observe the gateway separately.** Edge-blocked requests never show up in service metrics.
12. **Having no runbook.** Alerts only show rising numbers without guiding checks on canonical contracts, key rotation, proxies, or time sync.

## 17. Lab Exercise: Building an HMAC Rejected Requests Dashboard

Suppose a service protects `POST /api/orders` and `GET /api/orders/{id}` with HMAC-SHA256. The contract signs the method, canonical URI, selected headers, body hash, timestamp, and nonce. The service sits behind a gateway, holds multiple credentials, and is undergoing key rotation. `POST /api/orders` requires the `orders:create` authority.

Tasks:

1. Create enums for stage/reason/route with a finite set of values, define `hmac.requests.rejected`, and document that it only measures `401`/`403` security decisions.
2. Implement `HmacRejectionMetrics` with Micrometer, wired once into the entry point/denied handler; do not record again in the verifier or controller.
3. Write a verifier checking signature, key version, timestamp, and atomic nonce; dependency failures must fail closed with separate infrastructure metrics.
4. Enable actuator metrics/Prometheus exporter in an appropriate test environment and verify actual metric names, labels, and values after each request.
5. Build dashboard panels for rejects/s, reason breakdown, authentication vs authorization, replay counts, HTTP `401`/`403`/`503`, and dependency errors.
6. Write illustrative alerts for signature mismatch spikes and nonce-store outages, tuning thresholds to real traffic/routes.
7. Test with `MockMvc` or `WebTestClient`: bad HMAC, duplicate nonce, revoked key, missing permission, invalid body, retries, proxy rewrites, and key rotation; compare counters before/after and confirm the controller does not execute when blocked.
8. Fuzz key IDs/paths/queries/nonces to prove metric cardinality is independent of arbitrary client data.
9. Define a runbook covering request IDs/traces, safe audit logs, gateway checks, and non-disclosure of shared secrets/expected signatures.

**Completion criteria:** Counters increment exactly once per request rejected by authentication or authorization within defined scope; metric labels are controlled and contain no sensitive data; replay/timestamp/signature/permission errors are classified consistently; key/nonce store errors are observed separately and never open a fail-open path; and dashboards, alerts, and tests can diagnose HMAC or proxy issues without confusing security errors with business errors.
