# Log Correlation in HTTP Request Authentication with HMAC

## 1. Objectives and Context

In machine-to-machine architectures, an HTTP request can traverse an API gateway, reverse proxy, security filters, an HMAC verifier, an anti-replay store, and multiple business services. A `401 Unauthorized` from the backend might stem from a bad signature, canonical request mismatch after a gateway rewrite, a revoked key, an expired timestamp, or a reused nonce. Without a way to **link events** across logs at every hop, operations teams struggle to trace which components a single request passed through.

**Log correlation** attaches related events to a consistent identifying context—typically consisting of a request ID, trace ID, and span ID. It serves **observability and investigation**, never authentication or authorization. A client-supplied trace ID does not prove the client is authorized to invoke the request; authorization follows only after the server verifies the HMAC and consults trusted policies.

This lesson belongs to the **Security logging** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module designs HTTP request authentication using shared secrets and canonical requests covering method, URI, signed headers, or body per signing contract, alongside timestamp/nonce anti-replay, key rotation, and proxy/gateway transformations.

After this lesson, you will be able to:

- Distinguish request ID, trace ID, span ID, client ID, key ID, nonce, and idempotency key.
- Correlate logs across gateways, Spring Security, HMAC verifiers, nonce stores, and business services.
- Choose trusted sources for correlation fields and prevent header spoofing/log injection.
- Integrate request IDs with `OncePerRequestFilter` and `MDC` in Spring MVC, and `WebFilter` and Reactor `Context` in WebFlux.
- Design security audit events for authentication outcomes, replays, key rotation, and authorization denials.
- Test correlation across successful requests, `401`, `403`, infrastructure failures, and multi-hop requests.

## 2. A Correlation ID Is Not a Client Identity

A request can carry multiple identifiers, each with a **distinct role and trust level**:

| Field | Entity Identified | Typical Lifecycle | Proves HMAC Identity? |
| --- | --- | --- | --- |
| `request_id` | One HTTP request or processing attempt at a boundary | Generated upon receipt; preserved across matching logs | **No** |
| `trace_id` | A distributed trace spanning multiple services | Propagatable across hops | **No** |
| `span_id` | One unit of work/operation inside a trace | Changes per span | **No** |
| `client_id` | Authenticated application/partner | Stable per registry, potentially across key versions | **Yes**, but only after verifier succeeds |
| `key_id` | Key version locator for secret lookup | Changes on rotation | **No** when merely read from headers |
| `nonce` | Single-use anti-replay value | Must be distinct across signed requests per contract | **No**; freshness proof when combined with HMAC |
| `idempotency_key` | Identifies the same business intent across retries | Per API/business contract | **No** |
| `tenant_id` | Data isolation scope tied to verified client | Per server-side policy | Does not prove identity alone; used for authorization |

For example, client `partner-reporting` uses key `reporting-v2` to send `GET /integrations/orders/O-17`. The gateway mints `request_id=req-edge-01`; the backend mints `request_id=req-backend-17`; both may share one `trace_id`. Once the verifier succeeds, the server confirms `client_id=partner-reporting` and `tenant_id=tenant-a`.

**Never write `client_id=request.getHeader("X-Client-Id")` into security audit logs prior to verification.** An attacker can fill in another partner's client ID, making logs look as though that partner is sending failing requests. Even a real `key_id` in the registry is merely a claimed key name; a bad signature never proves who holds the secret.

## 3. Correlation Flow Across the HMAC Authentication Chain

```mermaid
flowchart TD
    A["Client sends HTTP request + HMAC evidence"] --> B["Gateway: ingress request ID\ntracing context"]
    B --> C["Proxy: route / rewrite\nsafe correlation forwarding"]
    C --> D["Spring Security HMAC filter"]
    D --> E["Verifier: key + canonical bytes + MAC"]
    E --> F{"HMAC, time, nonce valid?"}
    F -- "No" --> L1["audit auth.failure\nrequest_id + trace_id\nclient_ref=unknown"]
    F -- "Yes" --> G["Registry resolves clientId / tenantId"]
    G --> H["audit auth.success\nverified client_ref"]
    H --> I{"Authority and tenant valid?"}
    I -- "No" --> L2["audit authz.denied\n403/404 per policy"]
    I -- "Yes" --> J["Controller / downstream service"]
    J --> K["Business logs + trace spans"]
```

**Key insight:** correlation context generally must be initialized **early**, before the HMAC verifier can return `401`. If you mint a request ID only after authentication succeeds, the exact requests most needing investigation—bad signatures, replays, revoked keys—lack a join key.

Still, an early correlation context **must never pre-populate a verified client ID**. Separate two phases:

1. **Pre-authentication:** request ID and tracing metadata are generated or normalized by a trusted boundary; no proven HMAC identity exists yet.
2. **Post-authentication:** enrich with `client_ref`/`tenant_ref` from the verified principal, then log authorization and business outcomes.

## 4. Choosing Sources for Request ID and Trace Context

### 4.1. Request ID at Entry Points

A simple, spoof-resistant design:

- At an organization-controlled HTTP ingress point, **mint a fresh request ID** using a suitable random generator or equivalent unique ID.
- Include it in gateway logs and optionally return it in the `X-Request-Id` response header for caller support.
- Treat any client-sent `X-Request-Id` header as an **unverified external correlation hint**. Reject it, ignore it, or store it in a separate validated field—never use it as an authoritative internal audit ID.
- Subsequent hops accept request IDs **from trusted gateways** over controlled internal channels; if origin cannot be verified, the backend mints a local ID.

No global HTTP standard requires every system to name the header `X-Request-Id`. Applications may choose another name; what matters is that **origin, validation, propagation, and semantics are documented**.

### 4.2. W3C Trace Context

Distributed tracing commonly uses `traceparent` and `tracestate` headers. A valid `traceparent` in the current version has the form:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
             |  |                                |                |
          version        16-byte trace ID        8-byte parent ID flags
```

This example shows a 16-byte trace ID and an 8-byte parent span ID in hex. All-zero values are invalid for those IDs. Use a spec-aware, version-aware tracing library rather than parsing headers with unchecked substring slicing.

Trace IDs and span IDs enable querying all events for a cross-service call. However:

- `traceparent` can originate from the Internet and be chosen by an attacker; it is **observability metadata**, not a credential.
- `tracestate` may carry tracing vendor metadata; bound its size and control contents—never place secrets or sensitive data inside.
- `baggage`, if used for context propagation, travels across many services; **never put shared secrets, full signatures, sensitive client IDs, or permissions** into baggage.
- At the trust boundary, decide consistently across gateways whether to accept external trace contexts, start new traces, or link traces.

**Request ID and trace ID do not have to be identical.** A trace can encompass multiple HTTP requests across services, each having its own local request ID. One request can also span multiple spans (HMAC parse, key lookup, nonce claim, business query).

## 5. Security Rules for Correlation Headers

An HTTP client may send:

```http
POST /public-api/orders HTTP/1.1
Host: api.example.test
X-Request-Id: caller-provided-value
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
X-Key-Id: fulfillment-v2
X-Timestamp: 2026-11-28T03:15:00Z
X-Nonce: request-9c12
X-Signature: <base64-hmac>
Content-Type: application/json

{"orderId":"O-17","amount":125000}
```

By default, treat `X-Request-Id`, `traceparent`, and forwarding headers from the Internet as **untrusted input**:

1. **Never trust for authentication:** these fields neither prove shared-secret possession, grant `GrantedAuthority`, nor establish a tenant.
2. **Prevent header injection:** bound length, count, character sets, and duplicate headers; never reflect CR/LF or control characters directly into logs or responses.
3. **Never substitute for HMAC proof:** a missing `X-Signature` or bad nonce must still fail authentication even if `X-Request-Id`/`traceparent` look valid.
4. **Prevent namespace hijacking:** an external request ID must never overwrite internal IDs or become an authorization key.
5. **Avoid high-cardinality abuse:** never place request IDs, trace IDs, nonces, or client IDs straight into metric labels to prevent time-series explosions.
6. **Trust only verified gateways:** if the backend honors an edge-issued internal correlation header, verify traffic comes from the edge over a trusted channel/identity and ensure the gateway stripped client-sent values.

A correlation ID is not necessarily secret, yet letting clients pick correlation IDs allows them to deliberately merge unrelated logs. **Audit uniqueness and integrity** require system-controlled IDs and explicit log schemas.

## 6. Does Correlation Belong in the Canonical HMAC Request?

This is a **signing-contract decision**, with no universal rule to "always sign" or "never sign" correlation headers.

| Design Choice | Pros | Risks and Conditions |
| --- | --- | --- |
| Omit `X-Request-Id`/`traceparent` from signing | Gateways can mint or update observability IDs without breaking MACs | Must never be relied on for authentication/authorization value |
| Sign an application correlation header | Cryptographically binds that value to client-signed bytes | Gateways must preserve exact value/format; must be in required signed headers |
| Gateway verifies HMAC pre-rewrite and mints correlation | Cleanly separates client-signed data from internal metadata | Backend must trust gateway's verification over a protected channel |
| Backend verifies behind gateway | Verifier sits close to business application | Contract must define exact request-target/signed headers across transforms |

Example where the client signs a canonical request containing:

```text
POST
/public-api/orders?source=partner
x-key-id:fulfillment-v2
x-timestamp:2026-11-28T03:15:00Z
x-nonce:request-9c12
sha256-body:<digest-of-raw-content-bytes>
```

Here, `X-Request-Id` is excluded from signing input; the gateway can mint its own ID without altering the message HMAC, provided signed components preserve contract semantics. However, if the gateway rewrites `/public-api/orders` to `/integrations/orders`, the backend must know which trust boundary supplies the canonical path; keeping a request ID cannot fix a signature mismatch.

If a contract mandates signing a request ID, specify it at the byte level, fix encoding/whitespace, handle duplicate headers, and require proxies to preserve it verbatim. There is no security reason to include hop-by-hop headers like `Connection` or `Transfer-Encoding` in signed headers across proxies.

Timestamp and nonce used for anti-replay **must remain inside HMAC coverage**, unlike request IDs used for observability. Never drop timestamp/nonce from signatures merely because "we already have a trace ID."

## 7. Structured Security Events for Cross-System Querying

Free-form log lines like `"Failed for partner A"` are hard to correlate and easily mistaken for verified identity. Define a unified, lean, provenance-accurate schema.

| Event Field | Trusted Source | Notes |
| --- | --- | --- |
| `event` | Code-defined name: `hmac.auth.success`, `hmac.auth.failure`, `hmac.authz.denied` | Never from raw headers |
| `time` | Server clock | Never use `X-Timestamp` as log event time |
| `request_id` | Internal ID issued at ingress/local boundary | Always present, even when auth fails |
| `trace_id` / `span_id` | Configured tracing instrumentation | Useful for finding spans of the same trace |
| `service` | Configured service name | Not client-supplied data |
| `route` | Normalized route template/route key | Avoid logging raw URI/query carrying PII |
| `auth_stage` | `parse`, `mac`, `freshness`, `key`, `authorization` | Internal enum |
| `outcome` | `success`, `failure`, `denied`, `error` | From actual processing result |
| `reason` | Allowlisted internal reason code | Never raw `Exception.getMessage()` |
| `client_ref` | Verified principal from registry | Before verification: `unknown` |
| `status` | Actual returned HTTP status | `401` differs from `403` |

Authentication success event:

```json
{
  "time": "2026-11-28T03:15:00Z",
  "event": "hmac.auth.success",
  "service": "order-api",
  "request_id": "req-17b4",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "route": "integrations.orders.read",
  "client_ref": "partner-reporting",
  "auth_stage": "freshness",
  "outcome": "success"
}
```

Invalid signature event:

```json
{
  "time": "2026-11-28T03:15:05Z",
  "event": "hmac.auth.failure",
  "service": "order-api",
  "request_id": "req-17b5",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "route": "integrations.orders.create",
  "client_ref": "unknown",
  "auth_stage": "mac",
  "outcome": "failure",
  "reason": "MAC_MISMATCH",
  "status": 401
}
```

`MAC_MISMATCH` is an **internal** reason. The API can return an identical public response for bad signatures, missing keys, or timestamp/nonce errors to prevent using responses as a key/secret-enumeration oracle. Correlation IDs let support look up internal events without disclosing granular reasons in public responses.

`client_ref` may be a verified ID **or a pseudonym** per data-protection policy. When pseudonymizing, use a dedicated audit key—never the HMAC request-signing shared secret.

## 8. Error Semantics: Same Trace, Different Decisions

| Condition | Typical HTTP | Security Event | `client_ref` in Audit |
| --- | --- | --- | --- |
| Missing or wrong signature | `401 Unauthorized` | `hmac.auth.failure`, matching reason | `unknown` |
| Expired timestamp or replayed nonce | `401` | `hmac.auth.failure`, reason `TIMESTAMP_EXPIRED`/`NONCE_REPLAY` | Typically `unknown` or restricted ref per policy |
| Revoked/disallowed key | `401` | `hmac.auth.failure`, reason `KEY_UNUSABLE` | `unknown` |
| Valid HMAC but missing `ORDER_CREATE` | `403 Forbidden` | `hmac.authz.denied` | Verified |
| Valid HMAC yet accessing another tenant's data | `403` or `404` per policy | `hmac.authz.denied` or domain denial | Verified |
| Key/nonce store unavailable | Appropriate server error, usually `503` | `hmac.auth.infrastructure_error` | Do not assert success |
| Valid HMAC, authorized, service succeeds | `200/201` | `hmac.auth.success` and separate business event | Verified |

A single trace can include a request to the gateway and another to the backend, both tied to the same `401` failure. Trace ID links the overall chain, while **per-hop request IDs** identify the exact HTTP request handled at each hop.

**Never turn tracing into a security decision:** a missing `traceparent`, an unsampled trace, or a failing tracing backend is never grounds to bypass HMAC. Tracing must remain controlled observability; a missing span never turns an invalid signature into a valid one.

## 9. Spring MVC: Setting Request ID Before the HMAC Filter

In the Servlet stack, a `OncePerRequestFilter` can mint a request ID and put it into `MDC` so synchronous logs on that thread share the field. The Java example below uses a server-generated ID rather than trusting client-supplied `X-Request-Id`.

```java
import java.io.IOException;
import java.util.UUID;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.web.filter.OncePerRequestFilter;

public final class RequestCorrelationFilter extends OncePerRequestFilter {
    public static final String REQUEST_ID_ATTRIBUTE =
            RequestCorrelationFilter.class.getName() + ".requestId";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        // Fresh local ID, even if the client sent a different X-Request-Id.
        String requestId = UUID.randomUUID().toString();
        request.setAttribute(REQUEST_ID_ATTRIBUTE, requestId);
        response.setHeader("X-Request-Id", requestId);

        try (MDC.MDCCloseable scope =
                     MDC.putCloseable("request_id", requestId)) {
            chain.doFilter(request, response);
        }
    }
}
```

`UUID.randomUUID()` is a straightforward choice yielding negligible collision probability. If your system needs another format, use a proper ID library—never predictable sequential counters as cluster-wide security audit identifiers.

**Filter placement matters:** the correlation filter must run early enough that even authentication failures inside `HmacAuthenticationFilter` carry `request_id`. One Spring Boot configuration registers the correlation filter **once** in the servlet container ahead of Spring Security:

```java
@Bean
FilterRegistrationBean<RequestCorrelationFilter> correlationRegistration() {
    var registration = new FilterRegistrationBean<>(
            new RequestCorrelationFilter());
    registration.addUrlPatterns("/integrations/*");
    registration.setOrder(Ordered.HIGHEST_PRECEDENCE + 10);
    return registration;
}
```

This assumes a Spring Boot version using Jakarta Servlet. Verify the actual order of `DelegatingFilterProxy`/`FilterChainProxy` in your app; adjust order if security filters register earlier. Never register the same correlation filter both as a servlet bean and via `http.addFilterBefore(...)` without a clear reason—that causes double execution.

### 9.1. Emitting Events Right After HMAC Verifier Succeeds

Assuming `AuthenticationManager` invoked the verifier to check signature, timestamp, nonce, and key rotation and returned a trustworthy `Authentication`:

```java
Authentication candidate =
        HmacAuthenticationToken.unauthenticated(parser.parse(request));

Authentication verified;
try {
    verified = authenticationManager.authenticate(candidate);
    if (verified == null || !verified.isAuthenticated()) {
        throw new BadCredentialsException("Invalid HMAC credentials");
    }
} catch (AuthenticationException ex) {
    auditLogger.authFailure(
            request,
            "INVALID_REQUEST_AUTHENTICATION"); // normalized internal code
    entryPoint.commence(request, response, ex);
    return;
}

// Use principal as client ID ONLY after verifier succeeds.
HmacPrincipal principal = (HmacPrincipal) verified.getPrincipal();
auditLogger.authSuccess(request, principal.clientId());
```

`HmacAuthenticationToken`, `HmacPrincipal`, and `auditLogger` are application-implemented components; this snippet cannot run standalone without them. `auditLogger` should fetch the request ID from `REQUEST_ID_ATTRIBUTE` or a trusted observation context, emit structured fields, and omit raw `ex.getMessage()`, raw signed headers, and key material.

**MDC lifecycle note:** MDC is typically thread-bound. `try-with-resources` in the correlation filter cleans up context when a synchronous request completes. When using async Servlets, thread pools, or `@Async`, configure proper context propagation; never assume the initial thread's request ID follows automatically across threads.

## 10. Spring WebFlux: Correlation in Reactor Context

WebFlux uses `WebFilter`, accepting `ServerWebExchange` and returning `Mono<Void>`. Execution may switch schedulers/threads, so you cannot rely on a `ThreadLocal` MDC automatically following a request across all operators.

Define a correlation value and filter:

```java
import java.util.UUID;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

public record RequestCorrelation(String requestId) {}

public final class ReactiveCorrelationWebFilter implements WebFilter {
    public static final String REQUEST_CORRELATION_ATTRIBUTE =
            "internal.requestCorrelation";

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange, WebFilterChain chain) {

        RequestCorrelation correlation =
                new RequestCorrelation(UUID.randomUUID().toString());

        exchange.getAttributes().put(
                REQUEST_CORRELATION_ATTRIBUTE, correlation);
        exchange.getResponse().getHeaders().set(
                "X-Request-Id", correlation.requestId());

        return chain.filter(exchange)
                .contextWrite(context ->
                        context.put(RequestCorrelation.class, correlation));
    }
}
```

In a reactive service within the **same subscription**, read the value from Reactor Context:

```java
Mono<String> requestId =
        Mono.deferContextual(context ->
                Mono.just(context.get(RequestCorrelation.class).requestId()));
```

This assumes the filter runs **once** early enough and downstream executes within the same reactive chain. `Mono.deferContextual` reads context at subscription time. If code manually calls `subscribe()` creating a detached subscription, or hands off work to a system that drops Reactor Context, context is lost.

In WebFlux, leverage your stack's **tracing/observation instrumentation** (such as Micrometer Tracing with an appropriate exporter/bridge) to link traces/spans and, when context propagation is configured, populate MDC for backend logs. Never manually write `trace_id` to `MDC` assuming every reactive thread holds the same value; doing so misattributes request A's logs to request B.

When the security `WebFilter` authenticates successfully, extract `client_ref` from the `Authentication` inside `ReactiveSecurityContextHolder`; never place an unverified header client ID into Reactor Context labeled "verified." When logging events from a reactive manager, compose publishers with `flatMap`/`doOnNext` and manage emission sites carefully; **never call `subscribe()` manually inside a filter**.

## 11. Joining Logs Across Gateway, Backend, and Downstream

Suppose a client calls external path `/public-api/orders`, the gateway rewrites it to `/integrations/orders`, and the backend calls a payment service.

```text
Gateway:
  edge_request_id = edge-abc
  trace_id        = 4bf92f3577b34da6a3ce929d0e0e4736
  route           = public.orders.create

Order API:
  request_id      = backend-def
  edge_request_id = edge-abc   # accepted only from trusted gateway
  trace_id        = 4bf92f3577b34da6a3ce929d0e0e4736
  route           = integrations.orders.create
  auth_outcome    = success
  client_ref      = partner-fulfillment

Payment service:
  request_id      = payment-ghi
  trace_id        = 4bf92f3577b34da6a3ce929d0e0e4736
  span_id         = <span-of-payment-operation>
```

Each hop can keep its own **local request ID** while linking via `trace_id` and a protected `edge_request_id`. If you want one single request ID across the whole chain, the gateway must mint it and downstream hops must trust it only over a secure internal channel—while still distinguishing local retry attempts.

Proxy transformations must be observable without leaking secrets:

- Log **route templates** or route keys, never raw URIs/queries holding tokens or PII.
- Record `canonical_contract_version` (e.g., `v2`) and verification point (`gateway` or `backend`) to catch client/server mismatches.
- Never log full canonical requests, raw bodies, secrets, or server MACs; these can be sensitive.
- If using `Forwarded`, `X-Forwarded-*`, or `X-Original-URI`, the backend may rely on them to reconstruct request targets only when set and sanitized by a trusted proxy per contract.
- Forward verified `client_ref` between services only via protected mechanisms, never via an identity header clients can spoof directly.

Correlation IDs **do not fix mismatched canonical bytes**. When a gateway rewrites a signed URI causing a MAC failure, resolve it in the signing contract and trust boundary—never "skip HMAC checks for requests sharing a trace ID."

## 12. Correlating Replays, Retries, and Key Rotation

### 12.1. Replay: Same Nonce, Different Request IDs

A client sends two HTTP requests carrying the same `X-Nonce` and signature within the validity window. The gateway may assign **two different request IDs** because they are two separate HTTP requests. The nonce store must detect the replay via an **atomic** single-use write scoped to the client/key per contract, regardless of whether request IDs differ.

```text
HTTP attempt A: request_id=req-101, nonce=N, auth=success
HTTP attempt B: request_id=req-102, nonce=N, auth=failure (NONCE_REPLAY)
```

Never log raw nonces, signatures, or canonical requests merely to "link" the two attempts. If replay investigations require correlating nonce values, compute a **nonce fingerprint** with a **dedicated** HMAC audit key, bounded scope, and short TTL:

```text
nonce_ref = truncate(
    HMAC-SHA256(audit_key, encode(client_ref, key_version, nonce))
)
```

`encode(...)` must use unambiguous encoding such as length-prefixing each field; `audit_key` must never be the client's HTTP signing secret. Restrict access and retention on fingerprints and keep them out of metric labels. For requests failing MAC verification, never treat a fingerprint keyed by the claimed key as proof that client sent the request.

### 12.2. Retries Are Not Permitted Replays

A valid business retry is a **new HTTP request with a new timestamp/nonce and new signature**, sharing the same business idempotency key per contract. Distinguish:

- `request_id`: a specific HTTP attempt.
- `idempotency_key`: the same business intent across retries.
- `nonce`: anti-replay value protecting a signature/request.

Never use trace IDs or request IDs in place of a nonce store. Nor use a nonce as an idempotency key, as their purposes and TTL policies differ.

### 12.3. Key Rotation

`reporting-key-v1` and `reporting-key-v2` can both map to `client_ref=partner-reporting` during an overlap window. Security audits should correlate by the verified client and, if needed for diagnostics, include an allowable `key_version_ref`. Once key v1 is revoked, requests using it must fail per policy, and failure events **must not assert** the key's owner sent the request.

Querying by correlation ID answers: "Starting at which request ID did `KEY_UNUSABLE` rise after rotation?", while identity provenance still comes strictly from the HMAC verifier.

## 13. Security, Privacy, and Log Data Quality

| Risk | Example | Countermeasure |
| --- | --- | --- |
| Log forging | Client sends request ID with CR/LF to fake log lines | Backend mints fresh ID; validate/escape any external hints |
| Correlation poisoning | Multiple clients reuse the same self-chosen ID | Never treat external IDs as internal audit IDs |
| Credential exposure | Printing raw `X-Signature`/shared secret/canonical bytes | Redact or omit at collection point |
| Identity leakage | Logging full client/tenant IDs unnecessarily | Use pseudonyms, RBAC, and policy-driven retention |
| Pre-auth misattribution | Using `X-Key-Id` as `client_id` | Set `client_ref=unknown` on failure; isolate `presented_key_ref` |
| Cross-request MDC leak | Servlet pool reuses worker thread | Clean up `MDC` via `try/finally`/`MDCCloseable` |
| Reactive context mix-up | Naive thread-local MDC in WebFlux | Use Reactor Context or proper tracing context propagation |
| Cardinality explosion | Metric labels carry `request_id`, nonce, or `trace_id` | Limit metrics to route, outcome, and reason |
| Lost audit events | Log sink overloaded or exporter down | Bounded queues, alerting, explicit audit failover policy |
| Incomplete traces | Sampling drops spans for failing requests | Keep security audits independent of trace sampling |

**Audit logs and distributed traces are not identical.** Traces may be sampled and carry short TTLs; security audits may demand longer retention, immutability, and stricter access controls. Never rely solely on a trace exporter to preserve security evidence; maintain a dedicated audit sink and schema per organizational requirements.

Time synchronization also matters: logs across nodes need managed clocks for reasonable relative ordering. Never substitute timestamp ordering for correlation IDs, because cross-host clock skew can invert event order. Span durations likewise confer no access proof.

## 14. Testing Correlation with MockMvc and WebTestClient

### 14.1. Testing HTTP Response Correlation with Audits

Assume the test suite provides a `CapturingAuditSink` helper recording events (not a built-in Spring API):

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class HmacCorrelationMvcTest {
    @Autowired MockMvc mockMvc;
    @Autowired CapturingAuditSink auditSink;

    @Test
    void invalidSignatureHasRequestIdButNoVerifiedClient() throws Exception {
        MvcResult result = mockMvc.perform(
                get("/integrations/orders/O-17")
                    .header("X-Client-Id", "victim-client")
                    .header("X-Key-Id", "reporting-v2")
                    .header("X-Timestamp", "2026-11-28T03:15:00Z")
                    .header("X-Nonce", "bad-nonce")
                    .header("X-Signature", "wrong-mac"))
                .andExpect(status().isUnauthorized())
                .andReturn();

        String requestId =
                result.getResponse().getHeader("X-Request-Id");
        assertThat(requestId).isNotBlank();

        assertThat(auditSink.events())
                .anySatisfy(event -> {
                    assertThat(event.requestId()).isEqualTo(requestId);
                    assertThat(event.type()).isEqualTo("hmac.auth.failure");
                    assertThat(event.clientRef()).isEqualTo("unknown");
                });
    }
}
```

The test context must wire the real or properly configured HMAC filter, authentication manager, and audit sink, with isolated test clocks and nonce stores. Simply getting `401` **is insufficient**, because the requirement is that logs carry the matching request ID **without trusting `X-Client-Id`**.

### 14.2. Testing WebFlux and Correlation Context

With `WebTestClient`, send validly signed and intentionally mis-signed requests; assert the response `X-Request-Id` matches the audit sink event's request ID. In reactive context tests, have a test endpoint/service read `Mono.deferContextual(...)` to verify the ID remains present within the **same subscription** even across `publishOn(...)` hops.

```java
webTestClient.get()
        .uri("/integrations/orders/O-17")
        .header("X-Key-Id", "reporting-v2")
        .header("X-Signature", "invalid-mac")
        .exchange()
        .expectStatus().isUnauthorized()
        .expectHeader().exists("X-Request-Id");
```

This sample deliberately omits other HMAC headers; its goal is **error-path correlation**, not testing HMAC math accuracy. Separate tests must send valid signatures with controlled timestamps, nonces, and verified test vectors to prove the verifier works end to end.

### 14.3. Complete Test Matrix

| Scenario | What to Verify |
| --- | --- |
| Valid HMAC | Response, audit success, and business events carry consistent request/trace correlation |
| Invalid signature | `401` carries request ID, audit `client_ref=unknown`, zero side effects |
| Client claims `X-Client-Id: victim` | Victim never logged as verified client |
| Client reuses another request's request ID | Internal request IDs stay independent |
| Client sends control chars in correlation header | Rejected/sanitized; no forged logs created |
| Valid HMAC but missing authority | `403` shares request ID; `auth.success` and `authz.denied` separated |
| Two HTTP requests reuse same nonce | Distinct request IDs; nonce store blocks second request |
| Retry of same business intent with fresh nonce | Separate request ID per attempt; idempotency key follows business contract |
| Key rotation v1 → v2 | Events still link to the same verified client reference |
| Revoked key v1 | Auth failure never impersonates client; `401` |
| Gateway rewrites path/headers | Trace links hops; HMAC verifies contract accurately or fails closed |
| Servlet thread reused | Request A's MDC never leaks into B |
| WebFlux switches schedulers | Reactor Context retains correlation inside subscription; no request mix-up |
| Tracing exporter fails or sampling drops span | Security audit still keeps request ID per design |
| Key/nonce store disconnected | Appropriate server error; infrastructure audit event carries request ID |
| Logs contain signature, secret, or raw body | Redaction test fails; fix log emitter |

Application HTTP tests alone do not prove the gateway truly strips `traceparent`, `X-Request-Id`, or internal headers. Add E2E tests through the real gateway/proxy, especially across TLS termination, path rewrites, and HTTP/1.1 ↔ HTTP/2 hops.

## 15. Lab: Designing Correlation for Two HMAC Clients

Build two endpoints:

- `GET /integrations/orders/{id}` requiring `ORDER_READ`.
- `POST /integrations/orders` requiring `ORDER_CREATE`.

Server policy:

- `partner-reporting` in `tenant-a` holds `ORDER_READ` and two keys in rotation.
- `partner-fulfillment` in `tenant-b` holds `ORDER_READ` and `ORDER_CREATE`.

Step-by-step tasks:

1. Define the correlation contract: returned request-ID header name, issuing party, gateway forwarding rules, and backend ID minting when no trusted upstream exists.
2. Define a structured audit schema containing `request_id`, `trace_id`, `span_id`, `event`, `auth_stage`, `outcome`, `reason`, `route`, and `client_ref`.
3. In MVC, write a correlation filter before the HMAC filter, storing the ID in a request attribute and scoped, cleaned-up MDC. In WebFlux, use `WebFilter` and Reactor Context.
4. Log verified client references only after HMAC, timestamp/nonce, and key status pass; failures log `client_ref=unknown`.
5. Test `401` bad MAC, `401` nonce replay, `403` missing permission, `403/404` cross-tenant access, and `503` when the nonce store is down. Confirm events carry request IDs and cause no unintended side effects.
6. Send two HTTP attempts with the same nonce and verify they receive distinct request IDs; prove correlation is not anti-replay.
7. Simulate key rotation v1/v2 pointing to the same client; confirm audits never confuse key ID with client ID.
8. Send requests through a real path-rewriting gateway with tracing headers to verify trust boundaries, propagated context, and canonical requests.
9. Verify log payloads contain no shared secrets, raw `X-Signature`, PII-bearing canonical requests, or raw bodies; verify retention, access controls, and behavior when the audit sink is disrupted.

## 16. Self-Check Questions

**1. Both request ID and nonce are per-request—can one value serve both roles?** No. Request ID links logs, whereas nonce is an HMAC-protected freshness element checked atomically for single use. They differ in contract, trust source, and lifecycle.

**2. Receiving `traceparent` from a client means we know who sent the request?** Not yet. Tracing context can be client-chosen; only HMAC verification provides a trusted principal.

**3. Why mint request IDs before the HMAC verifier runs?** Because `401` rejections from bad signatures or replays still need log correlation to diagnose root causes.

**4. Can `X-Key-Id` serve as `client_ref` when a signature fails?** No. Key ID is client-claimed data and does not prove key ownership. Use `unknown`, or a separate `unverified` reference if investigative policy requires one.

**5. Why must MDC in Spring MVC be cleaned up after each request?** Servlet threads are pooled and reused. Leaving MDC dirty causes subsequent requests to inherit the prior request's ID or client.

**6. Does thread-local MDC work the same way in WebFlux?** Not by default. Reactive execution switches threads; use Reactor Context or configured context propagation/tracing instrumentation.

**7. When a gateway rewrites a path causing HMAC failure, can adding a trace ID fix it?** No. Trace ID helps diagnose the hops, yet canonical requests and verification boundaries must still match the signing contract.

**8. Can security audits rely exclusively on a tracing exporter?** Not always. Traces may be sampled or short-lived; security audits often require separate durability, retention, and access controls.

## 17. Summary

**Log correlation connects operational evidence; it never replaces security.** Mint request IDs at trusted boundaries, use trace/span IDs to join across hops, attach correlation on both success and error paths, and emit **verified client references** only after HMAC, timestamp/nonce, and key state checks pass. In Spring MVC, scope MDC to the thread/request lifecycle; in Spring WebFlux, keep correlation in Reactor Context alongside proper tracing instrumentation.

Building a secure and debuggable HMAC system combines accurate canonical requests across gateways, an atomic anti-replay nonce store, controlled key rotation, separation of authentication and authorization, redacted structured audits, and multi-hop testing. A clean `trace_id` or `request_id` cannot turn an invalid signature into a valid one—it simply reveals **why and where** a request was rejected.
