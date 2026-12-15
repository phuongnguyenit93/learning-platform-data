# Logging General Reasons When Authenticating HTTP Requests with HMAC

## 1. Why Log General Reasons?

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, an HTTP request is authenticated using an HMAC computed from a **shared secret** and an agreed **canonical request**. The signing contract may cover the method, URI, headers, and/or body digest. The server must verify the signature, check timestamp/nonce against replay, enforce key state during rotation, and account for proxy/gateway effects. Once the principal is authenticated, the system must still enforce **authorization** independently.

The **Security logging** chapter focuses on recording security events without turning the logging system into a secret-leakage vector. The **Log general reasons** lesson answers three questions:

1. When HMAC verification fails, **which reason categories should be recorded** so operations and investigations can take action?
2. Which details **may be returned to the client**, and which must stay strictly in internal logs?
3. How do we ensure logs never contain shared secrets, signatures, sensitive canonical requests, bodies, unnecessary identifying data, or attacker-controlled strings?

Example partner call:

~~~http
POST /api/signed/payments HTTP/1.1
Content-Type: application/json
X-Key-Id: merchant-a-v2
X-Timestamp: 2026-11-28T03:20:00Z
X-Nonce: f45b6f1e-6d3b-4c6f-9a7a-36a9cf8cb21f
X-Signature: <base64-signature>

{"amount":125000,"currency":"VND"}
~~~

If the signature is invalid, the service returns a consistent authentication error. Internally, the service still needs to know whether the failure came from missing input, an invalid signature, replay, clock skew, or an unavailable verification store. **"Logging general reasons"** means recording **controlled, stable, well-grouped reason codes** instead of dumping full exception messages, canonical strings, or client-supplied values.

## 2. Two Consumers of Error Information with Different Goals

Clients need to know **what action to take next**: re-sign the request, adjust system clocks, verify permissions, or retry when the system is temporarily unavailable. Operations teams need metrics to diagnose integration bugs, detect replays, and pinpoint key/nonce store outages. Neither need requires disclosing every internal verification reason publicly.

| Channel | Content to Provide | Content to Avoid |
|---|---|---|
| HTTP response to client | Accurate HTTP status, stable public error code, normalized request ID | Whether key exists, secret, expected MAC, canonical string, when nonce was previously used |
| Internal security event | Controlled enum reason code, status, route template, trace ID, authn/authz outcome | Verbatim HMAC headers, request/response bodies, raw queries holding sensitive data |
| Metrics | Counters by reason/status/route group and latency metrics | Key ID/nonce/signature/trace ID as metric labels |
| Trace | Verification span and overall status, correlation across gateway and service | Auto-capturing raw headers/bodies, URLs containing tokens or sensitive queries |
| Controlled investigation | May require supplemental evidence from a dedicated system with strict TTL and separate permissions | Turning on full credential debug logging in production |

An API can return the same **401 Unauthorized** for a non-existent key ID, wrong signature, rejected timestamp, and replayed nonce. This limits using responses as an **oracle** to guess keys/secrets and lets clients handle errors uniformly.

Conversely, an unavailable nonce/secret store is an operational issue: **503 Service Unavailable** may be more appropriate than 401 since there is no basis to conclude the credentials are wrong. Even so, the request **must still be blocked** because authentication/anti-replay cannot be guaranteed.

## 3. A Broad, Stable Reason Taxonomy

### 3.1. Internal Reason Codes

Suggested taxonomy for an HMAC service (code names are illustrative and should be versioned and standardized system-wide):

| Internal Reason Code | When Logged | Event Group |
|---|---|---|
| `CREDENTIAL_MISSING` | Route requires HMAC but one or more signing fields are missing | `authn_rejected` |
| `CREDENTIAL_MALFORMED` | Duplicate headers, invalid signature encoding, invalid timestamp/nonce syntax | `authn_rejected` |
| `CREDENTIAL_INVALID` | Key no longer accepted, signature mismatch, canonical contract cannot be verified | `authn_rejected` |
| `FRESHNESS_REJECTED` | Timestamp outside configured window | `authn_rejected` |
| `REPLAY_REJECTED` | Nonce already claimed within the corresponding client/key scope | `authn_rejected` |
| `VERIFICATION_UNAVAILABLE` | Key store, nonce store, or required verification component failed | `authn_unavailable` |
| `AUTHORIZATION_DENIED` | Valid HMAC principal lacks permission or resource access | `authz_denied` |
| `PAYLOAD_LIMIT_REJECTED` | Body exceeded size limit prior to verification | `input_rejected` |
| `AUTHENTICATED` | Request passed HMAC authentication | `authn_accepted` |

**Reasons must come from a fixed enum or mapping table**, chosen by the server based on processing outcomes. Never take `reason` from a header, never interpolate `exception.getMessage()` into logs, and never use raw client input as a reason name.

A useful design choice is **grouping "unknown key," "key revoked," "wrong secret," and "bad body digest" under `CREDENTIAL_INVALID`** in routine logs. If the system genuinely needs deeper differentiation, use a separate protected diagnostic field with strict access controls so a key's existence never becomes broadly observable.

**Do not assign `BODY_MISMATCH` solely from an HMAC mismatch.** A wrong signature can stem from differences in method, raw URI, headers, body, canonical version, or secret. Only when independent evidence proves the client's body bytes differed from what the verifier received (such as test fixtures and digests in a test environment) is a more specific classification justified.

### 3.2. HTTP Status Codes and Reasons Are Not the Same Concept

| Rejected Step | Internal Reason | Suggested Response |
|---|---|---|
| Missing/malformed required credential | `CREDENTIAL_MISSING` or `CREDENTIAL_MALFORMED` | 401 per example policy; HTTP syntax errors may be 400 |
| Unable to verify HMAC on request | `CREDENTIAL_INVALID` | 401 |
| Timestamp outside window | `FRESHNESS_REJECTED` | 401 |
| Duplicate nonce | `REPLAY_REJECTED` | 401 |
| Key/nonce store unreachable | `VERIFICATION_UNAVAILABLE` | 503; fail closed |
| Authenticated but missing authority | `AUTHORIZATION_DENIED` | 403 |
| Body exceeds limit | `PAYLOAD_LIMIT_REJECTED` | 413 |
| Valid HMAC, sufficient permission | `AUTHENTICATED` (and separate authorization outcome if needed) | Per business result |

For HTTP 401, the server must send a `WWW-Authenticate` header with a challenge applicable to the resource. When an API defines a custom HMAC scheme, e.g., `WWW-Authenticate: HMAC realm="signed-api"`, this is an **API-contract convention**, not a scheme standardized out of the box by Spring Security.

Example response shared across several authentication failures:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="signed-api"
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: 22a7c641a5494aa9

{"type":"about:blank","title":"Unauthorized","status":401}
~~~

Do not send internal reasons like `REPLAY_REJECTED` or `CREDENTIAL_INVALID` in error bodies unless public policy permits. For systems needing to hint "clock skew" to clients, weigh disclosure risks and the API contract; in the baseline model, return a generic response and look up the request ID over an authenticated support channel.

## 4. Emitting Events at the Right Place in the Flow

~~~mermaid
flowchart TD
    A[HTTP request via gateway] --> B[HMAC filter / verifier]
    B --> C{How did checks fare?}
    C -- Missing/bad format/MAC --> D[Generic 401 to client]
    C -- Clock skew / nonce replay --> D
    C -- Key or nonce store error --> E[503; fail closed]
    C -- Authentication succeeded --> F[SecurityContext / principal]
    F --> G{Sufficient authority?}
    G -- No --> H[403]
    G -- Yes --> I[Business handler]
    D --> J[Security audit: reason enum]
    E --> J
    H --> J
    F --> K[Authn success event, if policy requires]
    J --> L[Metrics + alerts + centralized logs]
    K --> L
~~~

**Separate "making the authentication decision" from "logging the decision"**: the verifier determines an evidence-backed state; the security/audit layer turns that state into a fixed-schema event. Never allow callers to supply reasons or messages holding arbitrary request data.

When to emit events:

1. Generate a trusted correlation/request ID upon receiving the request (or validate an existing ID per gateway rules).
2. Check the HMAC route scope; do not emit HMAC failure reasons on routes intentionally excluded from HMAC.
3. From the verifier's verdict, emit **one authn outcome event** per conclusive verification check.
4. If authentication succeeds but authorization denies access, emit a **separate authz event**; never turn authn success into "bad signature."
5. When an infrastructure error occurs, emit `VERIFICATION_UNAVAILABLE` without secrets or exception messages.
6. Halt the request with the appropriate HTTP status; never continue the filter chain after rejection.

In systems with multiple filters, avoid emitting duplicate events across verifier, filter, entry point, and exception handler. A **centralized audit publisher** at the decision point keeps events consistent; granular sub-steps can emit separate metrics when needed.

## 5. A Safe, Queryable Log Schema

Instead of writing a free-form sentence:

~~~text
HMAC failed for keyId=merchant-a-v2 signature=abc... body={"amount":...}
~~~

emit a structured event (illustrative JSON):

~~~json
{
  "event": "security.hmac.authentication",
  "schema_version": 1,
  "outcome": "rejected",
  "reason": "CREDENTIAL_INVALID",
  "http_status": 401,
  "route": "POST /api/signed/payments",
  "request_id": "22a7c641a5494aa9",
  "principal_ref": "anonymous",
  "duration_ms": 8,
  "service": "payment-service"
}
~~~

Timestamps are normally attached automatically by the logging system using a UTC clock. You may add trace/span IDs, deployment environment, authenticated gateway identity, or HMAC contract revision if operationally valuable. Avoid unbounded-cardinality labels in metrics.

| Field | Safe Generation |
|---|---|
| `event`, `schema_version` | Application constants; version-managed on change |
| `outcome` and `reason` | Fixed enums from server verification result |
| `http_status` | Actual returned status code, set by the response handler |
| `route` | Server-determined **route template** or route ID; never raw user-sent URL/query |
| `request_id` | System-generated ID or received from trusted gateway, validated for length/charset |
| `principal_ref` | `anonymous` prior to auth; server-side pseudonymous reference after auth |
| `duration_ms` | Measured via monotonic clock for elapsed time, never client-declared timestamp |
| `service` | Service name from internal configuration |

**Key ID, client ID, tenant ID, IP, and user agent can all be identifying data.** If client-level tracing is genuinely required, use a controlled internal reference or policy-governed pseudonymization (e.g., a dedicated logging HMAC with a secret separate from authentication secrets). Never place an unverified raw `X-Key-Id` into logs or metrics as a trusted identifier; attackers can inject arbitrary values, causing log injection and cardinality explosions.

### 5.1. What Not to Log

- Shared secrets, Base64/hex-encoded secrets, rotating keys, or secret manager details.
- Verbatim `X-Signature`, expected HMACs, canonical request bytes with sensitive data, raw bodies, or raw queries holding tokens/PII.
- `Authorization`, cookie/session IDs, API keys, verbatim `X-Nonce`, or full header maps.
- Full stack traces for credential failures when exception messages hold request data/secrets. For infrastructure failures, log only the exception class and a controlled incident code; restrict access to deep technical details.
- Full copies of HTTP requests/responses from reverse proxies, tracing agents, or debug filters on routes carrying financial or credential data.

Hashing is not anonymization: SHA-256 over small value spaces can be brute-forced; fixed payload digests enable cross-transaction linking. Store digests only for explicit investigative needs with matching retention policies, preferring synthetic payloads in test environments.

### 5.2. Preventing Log Injection

Client headers can contain unusual characters, decoded newlines, or overly long strings. Concatenating them straight into log messages lets untrusted input forge log lines or break parsers:

~~~java
// Avoid: placing client input or exception messages directly into logs.
log.warn("HMAC rejected: " + request.getHeader("X-Key-Id")
        + " reason=" + exception.getMessage());
~~~

Log only **enums/constants**, bound lengths, and sanitize any client-influenced field that must appear; let the logging library perform JSON escaping in structured logs. Parameterized logging avoids unnecessary string building, yet **does not automatically make untrusted values safe**.

## 6. Java 17+ Example with SLF4J: Emitting General Reason Events

The example below is independent of canonical request construction. The verifier must return a classified result or exception; the audit layer accepts only server-controlled fields. `routeTemplate` comes from the route registry, `requestId` is issued/validated at the boundary, and `actorRef` is a pseudonymous identity from the trusted principal—never copied verbatim from HTTP headers.

~~~java
public enum HmacReason {
    CREDENTIAL_MISSING,
    CREDENTIAL_MALFORMED,
    CREDENTIAL_INVALID,
    FRESHNESS_REJECTED,
    REPLAY_REJECTED,
    VERIFICATION_UNAVAILABLE,
    AUTHORIZATION_DENIED,
    PAYLOAD_LIMIT_REJECTED,
    AUTHENTICATED
}
~~~

~~~java
public record HmacAuditEvent(
        String requestId,
        String routeTemplate,
        String actorRef,
        HmacReason reason,
        Integer httpStatus,
        long durationMs) {
    // Callers pass only server-generated or server-normalized IDs/routes.
}
~~~

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class HmacSecurityAuditLogger {
    private static final Logger LOG =
            LoggerFactory.getLogger(HmacSecurityAuditLogger.class);

    public void record(HmacAuditEvent event) {
        String outcome = switch (event.reason()) {
            case AUTHENTICATED -> "accepted";
            case VERIFICATION_UNAVAILABLE -> "unavailable";
            default -> "rejected";
        };

        // Field values are already controlled at the boundary.
        // Use the app's structured (JSON) log encoder in production.
        LOG.info(
            "security_event=hmac outcome={} reason={} status={} "
                + "route={} request_id={} principal_ref={} duration_ms={}",
            outcome,
            event.reason().name(),
            event.httpStatus(),
            event.routeTemplate(),
            event.requestId(),
            event.actorRef(),
            event.durationMs()
        );
    }
}
~~~

Emitting inside the filter right after the verifier concludes:

~~~java
// Coordination pseudocode; each branch sends a response and halts the chain cleanly.
try {
    Authentication auth = verifier.verify(request);
    audit.record(new HmacAuditEvent(
        trustedRequestId, routeTemplate, trustedActorRef(auth),
        HmacReason.AUTHENTICATED, null, elapsedMs()));
    continueFilterChain(auth);
} catch (BadCredentialsException invalid) {
    audit.record(new HmacAuditEvent(
        trustedRequestId, routeTemplate, "anonymous",
        HmacReason.CREDENTIAL_INVALID, 401, elapsedMs()));
    sendGeneric401AndReturn();
} catch (AuthenticationServiceException unavailable) {
    audit.record(new HmacAuditEvent(
        trustedRequestId, routeTemplate, "anonymous",
        HmacReason.VERIFICATION_UNAVAILABLE, 503, elapsedMs()));
    send503AndReturn();
}
~~~

This is **pseudocode** showing event placement, not a complete servlet filter. In real implementations, `BadCredentialsException` may cover multiple credential error variants; emit a more granular reason only when the **verifier provides a trustworthy classification**. `httpStatus = null` in the success event signifies that **no final HTTP response exists yet**; JSON encoders can omit unknown status fields. To record the actual status, emit a separate event on response commit or distinguish `planned_status` from `response_status`.

To log exactly once without duplicates, emit one authoritative audit event from the authentication/authorization decision, while capturing final HTTP status in an independent response observer. If an authenticated request hits a 500 error in the handler, the authentication event remains **`AUTHENTICATED`**; never retroactively change it to a credential failure.

### 6.1. Differences Between Servlet and WebFlux

**Spring MVC/Servlet:** you can attach request ID to `MDC` at request start, provided you call `MDC.remove(...)` or `MDC.clear()` in `finally` to prevent context leaking across requests on the thread pool. `AuthenticationEntryPoint` and `AccessDeniedHandler` are appropriate points for 401/403 responses, while the audit publisher records the reason at the decision point.

**Spring WebFlux:** `ThreadLocal`-based `MDC` does not automatically follow reactive chains across thread hops. Use **Reactor Context** and compatible context-propagation/observability mechanisms (or pass correlation data explicitly). Never call `block()` to log, and never perform blocking network log I/O on the Netty event loop. If an async logging pipeline uses a bounded queue, define explicit behavior when the queue is full.

## 7. Correlation Across Gateways/Proxies and Multi-Tenancy

A transaction may traverse a gateway, service mesh, and backend service:

~~~text
Client → Gateway  →  Payment service  →  Nonce store
          req_id A        req_id A          trace/span A
             |               |
          route map       HMAC reason
~~~

A correlation ID can join events per request, provided **a trusted party generates the ID**. If the client sends `X-Request-Id`, the gateway can regenerate it or validate/bound it. Never use unbounded client strings as log fields or authorization keys.

When a gateway rewrites `/public/v1/payments` to `/payments`, service logs should capture the **internal route template** and, if genuinely required, the **gateway-verified public route ID**. Never log the entire raw URI for "quick comparison," because raw queries can carry tokens, emails, or sensitive data.

In multi-tenant environments, key IDs belong to different clients/tenants. Log `principal_ref=anonymous` before verification, then attach the tenant/client reference from the key store **after HMAC validates**. Never infer a trusted tenant from an unauthenticated request's `X-Tenant-Id`.

When tracking failure rates per partner, add identifying labels only per data-protection policy and cardinality limits. Typically, group dashboards by service/route/reason and inspect individual requests by correlation ID in access-controlled internal logs.

## 8. Operational Analysis Using Metrics, Logs, and Alerts

### 8.1. Choosing Bounded-Cardinality Metrics

A useful counter metric:

~~~text
hmac_auth_requests_total{
    outcome="rejected",
    reason="CREDENTIAL_INVALID",
    route="payments.create",
    service="payment-service"
}
~~~

Labels like `reason`, `outcome`, and route ID have predictable finite sets. **Never** use nonces, signatures, raw paths, request IDs, self-declared key IDs, or IPs as metric labels; arbitrary string values explode memory and storage costs.

Operational signals to watch:

| Signal | Likely Indication | Next Diagnostic Step |
|---|---|---|
| Sudden rise in `CREDENTIAL_INVALID` on one route | Proxy rewrite broke canonicalization, secret/algorithm changed, client mis-signed, or malicious traffic | Compare canonical versions and recent deployments; verify with test vectors |
| Spike in `FRESHNESS_REJECTED` | Client/server clock drift, timestamp formatting issue, or stale retries | Check NTP/clocks, skew windows, and transit latency |
| Spike in `REPLAY_REJECTED` | Retries reusing nonces, duplicate delivery, or replay attack | Check nonce scope, idempotency, and request correlation |
| `VERIFICATION_UNAVAILABLE` appears | Redis/key store/secret manager outage | Check timeouts, dependency saturation, and fail-closed behavior |
| Rise in `AUTHORIZATION_DENIED` after role/policy change | Client/tenant permissions changed or route mapping misconfigured | Inspect policies/authorities; do not alter HMAC verification |
| Rise in `PAYLOAD_LIMIT_REJECTED` | SDK sending oversized payloads or anomalous traffic | Inspect body limits and streaming strategy |

Do not immediately conclude "we are under attack" solely because 401s rise. A gateway deployment altering paths or canonical rules produces identical symptoms. Cross-check config changes, request paths, per-route ratios, and dependency health.

### 8.2. Sampling, Retention, and Protecting the Log Stream

Valid requests can generate high traffic; summarize them with metrics, sample success logs, or audit only sensitive operations per policy. Auth failure and nonce store error events need enough evidence for monitoring, yet **logging itself must never become a DoS vector**: bound event size, field count, queue depth, and write rate; never capture whole requests as log payloads.

Enforce purpose-based and regulatory retention, role-based access to logs/traces, encryption in transit and at rest, and auditing of log store access. Re-evaluate identification controls when shipping data to external SIEMs or observability vendors; avoid sending credentials to vendors by default.

Routine logging system failures **are never justification to bypass HMAC**. Authentication decisions must remain independently enforced. If a business flow mandates durable auditing prior to execution, design an explicit fail-closed/transactional audit policy and measure availability impact; never let logging silently become an authentication bypass.

## 9. Testing Reasons and Log Safety

Proper tests must assert **HTTP status**, **absence of side effects** on rejection, and **accurate audit event classification**. Use an in-memory/fake audit sink to inspect events independently of text log formatters. Verify no field contains secrets or raw user input.

| Test Case | HTTP | Expected Event Reason |
|---|---|---|
| Missing all HMAC headers on signed route | 401 | `CREDENTIAL_MISSING` |
| Duplicate `X-Signature` or invalid Base64 signature | 401 per policy | `CREDENTIAL_MALFORMED` |
| Invalid key ID or MAC mismatch | 401 | `CREDENTIAL_INVALID` (does not reveal key existence) |
| Single byte altered in signed body | 401 | `CREDENTIAL_INVALID`; does not assume body is sole cause |
| Timestamp too old or too far in future | 401 | `FRESHNESS_REJECTED` |
| Re-send request with already-claimed nonce | 401 | `REPLAY_REJECTED` |
| Two requests race for the same nonce across two replicas | At most one passes authn | Each attempt records one outcome; replay properly classified |
| Key or nonce store timeout | 503 | `VERIFICATION_UNAVAILABLE` |
| Valid HMAC but missing `payments:write` | 403 | Authn success and authz `AUTHORIZATION_DENIED` |
| Body exceeds limit before verification | 413 | `PAYLOAD_LIMIT_REJECTED` |
| Proxy rewrites public path incorrectly | 401 or route error per contract | Classify internally strictly by verifier evidence |
| Request to public endpoint outside HMAC filter | Per that route | No spurious HMAC failure event |
| Client sends key ID/header with CRLF or huge string | 401/400 per policy | Logs suffer no line injection; arbitrary strings omitted |
| Client sends signature, fake secret, JSON with PII | 401 | No credentials/body in logs or traces |

Example verifying a rejected event:

~~~java
// JUnit/Mockito pseudocode: verifier throws BadCredentialsException.
mockMvc.perform(post("/api/signed/payments")
        .header("X-Key-Id", "untrusted-attacker-value")
        .header("X-Signature", "bad-signature")
        .content("{\"amount\":125000}"))
    .andExpect(status().isUnauthorized());

verify(auditSink).publish(argThat(event ->
        event.reason() == HmacReason.CREDENTIAL_INVALID
        && event.httpStatus() == 401
        && "anonymous".equals(event.actorRef())));
verifyNoInteractions(paymentService);
~~~

In real applications, also test `AuthenticationServiceException` → 503, authorization → 403, that the filter stops the chain on rejection, that request IDs are safely issued by gateway/service, and that auto-instrumentation leaves no header/body copies.

### 9.1. "Zero Data Leak" Testing

Tests can inject fake secrets/nonces/bodies with recognizable sentinel strings:

~~~text
TEST_SECRET_MUST_NOT_APPEAR
TEST_SIGNATURE_MUST_NOT_APPEAR
TEST_BODY_PII_MUST_NOT_APPEAR
TEST_NONCE_MUST_NOT_APPEAR
~~~

After executing both passing and failing requests, inspect outputs from the log encoder, trace exporter, and in-memory appender; every sentinel string must be **absent**. Re-run with gateway/proxy access logging enabled to verify edge observability omits raw URLs/queries and auth headers per policy.

To test log injection, send untrusted inputs containing newlines/control characters and oversized strings, then confirm the output remains **a single structured record** with an enum reason and zero forged events from client input.

## 10. Common Implementation Mistakes

**Logging `exception.getMessage()` for "quick" debugging.** Library or custom verifier messages can hold key IDs, signatures, canonical requests, or bodies; map exceptions to reason enums and record only controlled technical error types.

**Sending overly granular reasons to clients.** Differing responses between "key exists but MAC failed" and "key does not exist" create an oracle. Keep public credential responses uniform, reserving diagnostic detail for authenticated support channels.

**Putting nonces/signatures/raw routes into metric labels.** Input values have virtually infinite cardinality. Build dashboards from route templates, reason enums, and service IDs; look up individual requests in logs via trace/request ID.

**Equating every 401 with a body mismatch.** HMAC failures also stem from URI, headers, algorithms, key rotation, or timestamps; general reasons prevent premature assumptions without proof.

**Treating 403 as an HMAC authentication failure.** Only a valid HMAC establishes a principal; if that principal lacks permissions, it is `AUTHORIZATION_DENIED` and should not increment signature-mismatch counters.

**Swallowing infrastructure exceptions as "bad credentials" returning 401.** When the nonce store is down, fail closed and log the infrastructure reason. Never "temporarily pass traffic" to avoid disruption.

**Logging each failure redundantly across layers.** One request can spawn conflicting log lines with different reasons. Design one authoritative audit emitter and share that outcome with tracing and metrics.

**Relying on ThreadLocal MDC in WebFlux pipelines.** Across thread hops, logs lose or swap correlation IDs. Use Reactor Context or verified context propagation.

**Retaining logs forever assuming they lack secrets.** Even reasons, hashed IDs, and routes become sensitive when correlated; manage retention and access strictly.

## 11. Adoption Checklist

- [ ] Reasons come from an internal enum/taxonomy with explicit schema versioning and mapping rules.
- [ ] 401 for invalid authentication; 403 for missing permissions post-auth; 503 when unable to verify; 413 when body exceeds limits.
- [ ] HTTP responses never disclose key existence, expected signatures, shared secrets, or nonce state.
- [ ] Security events include route template, trusted correlation ID, outcome/reason, status, and processing duration; omit raw URLs/bodies/HMAC headers.
- [ ] Pre-authentication never treats header-claimed key IDs/tenants as trusted identity; principal references come strictly from server data post-verification.
- [ ] Structured logging defends against log injection, bounds event sizes, and never logs untrusted values verbatim.
- [ ] Metrics use low-cardinality labels (`reason`/`outcome`/`route`), never signatures, nonces, key IDs, or request IDs.
- [ ] Logs and traces enforce access controls, encryption, retention, auditing, and purpose-limited sharing.
- [ ] Servlet MDC is cleared at request end; WebFlux uses proper context propagation.
- [ ] Each attempt logs a single consistent audit outcome without duplication across security handlers.
- [ ] Key/nonce store outages block requests; replays and key rotations are tracked with dedicated reasons/metrics.
- [ ] Tests verify HTTP status, absence of side effects, reason codes, and absence of secrets/PII in logs and traces.

**Core Takeaway:** General reason codes form a **controlled event vocabulary** between the HMAC verifier and observability systems. They distinguish credential, freshness, replay, authorization, and infrastructure issues without forcing applications to expose attack-aiding details. Logged at the right point, with the right scope, and governed across their data lifecycle, security logs assist operations while preserving authentication and authorization boundaries.
