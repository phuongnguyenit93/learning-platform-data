# Securely Logging Client IDs in HMAC HTTP Request Authentication Systems

## 1. Context and Objectives

In machine-to-machine integrations, clients send HTTP requests accompanied by an HMAC signature computed from a **shared secret** and a **canonical request** per the signing contract. The canonical request may protect the HTTP method, URI, query, selected headers, and body or body digest. The server verifies the MAC, checks timestamp/nonce against replay, looks up an active key during rotation, and only then identifies the client and makes access-control decisions.

When a request fails or shows signs of attack, operations teams must answer: **which client made the request, was the authentication proof valid, which endpoint was called, and what was the authorization result?** Thus, logging the client ID is a vital part of the **Security logging** chapter in the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module.

However, a self-declared `X-Client-Id` or `X-Key-Id` value from the caller **does not prove identity**. Logging it as a verified identity corrupts the audit trail and can allow attackers to forge log entries implicating another client.

After completing this lesson, learners will be able to:

- Distinguish a verified `clientId` from a key ID, tenant ID, request ID, and client-asserted headers.
- Identify the **safe moment** to log the client ID in the HMAC verification flow.
- Design structured audit events for authentication success, failure, and authorization denial.
- Avoid logging secrets, signatures, canonical requests containing sensitive data, nonces, and replay-enabling details.
- Integrate logging with Spring MVC, Spring WebFlux, MDC, and Reactor Context following the request lifecycle.
- Test log safety across proxies/gateways, multiple keys in rotation, tampered requests, and repeated nonces.

## 2. What Is a Client ID and How Does It Differ from a Key ID?

Consider an order-management system serving two partners calling an HMAC-protected API.

| Concept | Meaning | Example | When Is It Trusted? |
| --- | --- | --- | --- |
| `clientId` | Application/partner identity registered on the server | `partner-reporting` | **After** verifying the signature and mapping from a trusted key registry |
| `keyId` | Key version locator used to look up the secret | `reporting-key-v2` | Initially only a **lookup hint** provided by the client |
| `tenantId` | Data isolation scope of the client | `tenant-a` | When retrieved from registry/policy post-authentication |
| `requestId` | ID used to correlate logs of a single request | `req-73a4` | When server-generated or normalized by a trusted gateway |
| `traceId` | Cross-service call-flow tracking ID | `a91f...` | Used to link traces; does **not** prove identity |
| `authority` | Server-granted access permission | `ORDER_READ` | After looking up policies for the authenticated client |
| `X-Client-Id` | Self-declared application header if used by the API | `partner-reporting` | Not an authenticated identity merely because the header holds this value |

A single client can own **multiple keys** during key rotation:

```text
clientId: partner-reporting
tenantId: tenant-a
keys:
  - reporting-key-v1   # Expiring or revoked
  - reporting-key-v2   # Active
permissions:
  - ORDER_READ
```

Two distinct keys can still authenticate as the **same client**. Consequently, logging the server-verified `clientId` enables tracking behavior across rotations, whereas `keyId` reflects credential lifecycle metadata. If investigating key versions is necessary, you may record an **internal key reference** subject to log access policies; avoid exposing raw key IDs or key existence status in error responses.

**Principle:** a string appearing in an HTTP header is never a safe identity to log under the `authenticated_client_id` label.

## 3. Trust Boundary of the Client ID

```mermaid
flowchart TD
    A["HTTP request + key ID + signature"] --> B["Parse HTTP and canonical request"]
    B --> C{"HMAC, timestamp, nonce,\nkey state valid?"}
    C -- "No" --> X["Auth failure event\nclient_ref = unknown"]
    C -- "Yes" --> D["Registry: key → clientId, tenantId"]
    D --> E["Authenticated Authentication"]
    E --> F["Log auth.success\nverified client_ref"]
    F --> G{"Sufficient authority and valid tenant?"}
    G -- "No" --> H["Log authz.denied\nverified client_ref"]
    G -- "Yes" --> I["Controller / business service"]
```

For an HMAC-protected request, the sequence must remain strictly separated:

1. **Pre-authentication:** the filter treats the key ID, signature, timestamp, nonce, and canonical bytes as untrusted data. You can log request receipt with a request ID and normalized route, but you must not label any client ID as "verified."
2. **Post-MAC and anti-replay:** the verifier confirms the key is valid, the request is within freshness bounds, and the nonce is unused. The registry resolves the exact `clientId`/`tenantId` bound to the verified key.
3. **After constructing `Authentication`:** log success with the client reference from the trusted principal; only then may this reference link per-client audits.
4. **During authorization:** `GrantedAuthority` and tenant/ownership checks decide whether the operation is allowed. If permissions are lacking, emit a separate `authorization.denied` event—do not log "HMAC signature failed."

For example, `partner-reporting` validly signs `POST /integrations/orders` while holding only `ORDER_READ`. The request authenticates successfully and logs `hmac.auth.success`; the subsequent authorization step logs `hmac.authz.denied` and returns `403 Forbidden`. Conversely, an invalid signature must log `hmac.auth.failure`, establish no client ID, and typically return `401 Unauthorized`.

## 4. When May Client IDs Be Logged?

| Moment | May Verified `clientId` Be Logged? | Appropriate Data |
| --- | --- | --- |
| Request just entered gateway | No, unless the gateway just completed a trusted authentication step | `requestId`, route, method, timestamp |
| Reading `X-Key-Id` or `X-Client-Id` | **No** | If truly necessary, log a separate, sanitized **unverified** reference |
| Invalid signature or missing credentials | No | `client_ref=unknown`, normalized internal error code |
| Expired timestamp or nonce replay | Only if the verifier has sufficient verified proof per logging policy | Typically failure event with restricted reference; avoid inferring client ID from headers |
| HMAC, replay, and key state all valid | Yes | Client reference from verification result; tenant reference if needed |
| Authenticated but missing permission | Yes | Verified client reference and denied rule code |
| Controller executing business logic | Yes, if read from the trusted principal | Client reference, operation, outcome, non-sensitive business code |

Merely finding a valid key ID in the registry does not prove the request was sent by that key's owner. If the signature is invalid, an attacker may have guessed a real client's key ID to send forged requests. Logging "`client_id=partner-reporting` failed authentication" from lookup data can mislead analysts into thinking that partner is actively attacking.

Some systems need to investigate failures targeting specific keys. In that case, use a **distinct field** such as `presented_key_ref` or `key_lookup_ref`, apply pseudonymization/access controls, and explicitly mark it `unverified`. Never merge it into `verified_client_ref`, and never let client-asserted values serve as the audit source of truth.

## 5. Designing a Structured Security Log Event

Structured logs allow querying by request ID, outcome, route, and event type without parsing free-form strings. Example internal schema:

| Field | Meaning | Trusted Source |
| --- | --- | --- |
| `event` | Event type, e.g., `hmac.auth.success` | Fixed event name in code |
| `timestamp` | Time backend records the event | Server clock |
| `request_id` | Links processing steps of one request | Gateway-validated/normalized or backend-generated |
| `client_ref` | Verified client reference | Principal from verifier + server registry |
| `tenant_ref` | Tenant scope if needed | Post-auth registry/policy |
| `route` | Normalized route name without resource IDs | Route/handler config |
| `method` | HTTP method | Trusted HTTP parser; validated and normalized |
| `outcome` | `success`, `failure`, `denied` | Auth/authz component decision |
| `reason` | Internal reason code from allowlist | Verifier/authorization, never raw exception messages |
| `status` | Actual HTTP status if available | Response after completion |
| `trace_id` | Cross-service trace correlation | Tracing middleware; not authentication proof |

Example **authentication success** (IDs are synthetic):

```json
{
  "event": "hmac.auth.success",
  "timestamp": "2026-11-28T03:15:00Z",
  "request_id": "req-73a4",
  "client_ref": "partner-reporting",
  "tenant_ref": "tenant-a",
  "route": "integrations.orders.read",
  "method": "GET",
  "outcome": "success"
}
```

Example **authentication failure**:

```json
{
  "event": "hmac.auth.failure",
  "timestamp": "2026-11-28T03:15:05Z",
  "request_id": "req-73a5",
  "client_ref": "unknown",
  "route": "integrations.orders.create",
  "method": "POST",
  "outcome": "failure",
  "reason": "MAC_MISMATCH",
  "status": 401
}
```

`reason=MAC_MISMATCH` is an **internal** code; HTTP responses returned to clients should use a generic authentication error and avoid disclosing whether the key exists. Some organizations forbid plaintext client IDs in centralized logs; in that case, replace `client_ref` with a **pseudonymous reference** from a controlled mapping service.

The examples avoid logging raw URIs like `/orders/123456789` because paths can carry customer or resource IDs. Use `route=integrations.orders.read` or route template `/integrations/orders/{id}`.

## 6. Data That Must Not Be Logged During HMAC Verification

| Data | Why Avoid It | Safe Alternative If Monitoring Is Needed |
| --- | --- | --- |
| **Shared secret**, secret key bytes, vault secrets | Key exposure allows request forgery | Sanitized internal secret version/group code |
| Raw `X-Signature` or server-computed MAC | Authentication proof could aid reverse analysis or unnecessary disclosure | Error code `MAC_MISMATCH`, request ID |
| Raw `Authorization` header | May contain other tokens/credentials | Fixed authentication scheme name |
| Full canonical request | May contain sensitive queries, headers, bodies | Count of signed fields, route key, canonical contract code |
| Raw request/response body | Personal data, order details, financial or private content | General business outcome and normalized error code |
| Full timestamp + nonce + signature together | Increases risk of leaking replayable evidence within validity window | `replay_rejected=true` and reason code |
| Raw `X-Forwarded-*` or `X-Client-Id` | Values may be spoofed or contain arbitrary input | Sanitized forwarded identity from trusted gateway |
| `Exception.getMessage()` and stack traces in responses | Can expose paths, key IDs, secrets, or policies | Public error code; internal trace per policy |

**The `clientId` field itself can be sensitive data:** it can expose partner lists or link to individuals or high-value tenants. Log it in clear text only when permitted by log policy; enforce retention, access control, and storage placement. For predictable client IDs, bare SHA-256 is not strong anonymization because it is vulnerable to dictionary guessing.

When a stable reference is needed while limiting identity exposure, use a **dedicated HMAC for audit pseudonymization** with a key completely separate from HTTP signing secrets:

```text
client_ref = hex(
    HMAC-SHA256(audit_pseudonym_key, UTF8(verified_client_id))
)[0..23]
```

This is a design suggestion, not a requirement that every system hash client IDs itself. The audit key must live in a dedicated secret manager with a rotation plan and access controls; changing the key alters pseudonyms unless a transition mechanism exists. The output remains **linkable across events**, not automatically anonymous in a legal sense.

## 7. Identities from Gateways/Proxies: How Far Can They Be Trusted?

Assume a gateway sits in front of Spring MVC:

```mermaid
flowchart LR
    C["Internet Client"] --> G["API Gateway"]
    G --> S["Spring Security\nHMAC verifier"]
    S --> L["Structured audit sink"]
    C -. "Arbitrary X-Client-Id" .-> G
```

If the backend verifies HMAC itself, **the logged client ID must come from the backend's registry lookup**. Incoming `X-Client-Id` or `X-Key-Id` headers are solely protocol signing/lookup inputs; never put them straight into MDC as `client_id`.

If the gateway **already verified HMAC** before forwarding, the backend may trust the gateway-forwarded identity only if:

1. The gateway strips any client-supplied "verified identity" headers before setting new values.
2. The backend accepts that result only over a trusted internal channel (e.g., mTLS with network/identity policies) or verifies a signed internal assertion.
3. The backend explicitly defines which gateways may attest on a client's behalf, along with expiry and scope of proof.
4. Business layers still enforce authorities, tenants, and ownership; authentication alone does not grant blanket permissions.

An `X-Verified-Client` header appearing on a request **is not proof**, even if its name sounds authoritative. Likewise, `X-Request-Id` and `traceparent` can be forged by clients; the system must validate character/length bounds or mint fresh IDs at the edge to prevent log forgery and tracing pollution.

Gateways can rewrite URIs, `Host`, signed headers, or bodies, causing backend HMAC verification to fail. Investigations must apply the canonicalization contract at the right trust boundary; logs can keep internal route names and contract version codes, but **must never dump the full canonical string** into production logs for visual comparison.

## 8. Spring MVC: Logging After `AuthenticationManager` Verification

In the Servlet stack, `OncePerRequestFilter` typically receives the HTTP request, builds an unauthenticated token, and calls `AuthenticationManager`/`AuthenticationProvider`. The provider runs the HMAC verifier to check signature, timestamp, nonce, and key state, then returns an `Authentication` holding a trusted principal.

Minimal principal and metadata definitions:

```java
public record HmacPrincipal(String clientId, String tenantId) {}

// Backend-normalized metadata, never taken directly from arbitrary headers.
public record AuditRequestContext(
        String requestId,
        String routeKey,
        String method
) {}

public enum InternalAuthReason {
    CREDENTIALS_INVALID,
    MAC_MISMATCH,
    TIMESTAMP_OUTSIDE_WINDOW,
    NONCE_REPLAY,
    KEY_UNUSABLE
}
```

A minimal structured logger:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.core.Authentication;

public final class HmacAuditLogger {
    private static final Logger LOG =
            LoggerFactory.getLogger(HmacAuditLogger.class);

    private final ClientReferenceService clientRefs;

    public HmacAuditLogger(ClientReferenceService clientRefs) {
        this.clientRefs = clientRefs;
    }

    public void authSuccess(Authentication verified, AuditRequestContext ctx) {
        if (verified == null || !verified.isAuthenticated()
                || !(verified.getPrincipal() instanceof HmacPrincipal principal)) {
            throw new IllegalArgumentException(
                    "Missing verified HMAC principal");
        }

        // Map strictly from the verified principal's clientId.
        String clientRef = clientRefs.fromVerifiedId(principal.clientId());
        LOG.info(
                "event=hmac.auth.success request_id={} client_ref={} route={} method={}",
                ctx.requestId(), clientRef, ctx.routeKey(), ctx.method());
    }

    public void authFailure(
            AuditRequestContext ctx, InternalAuthReason reason) {
        LOG.warn(
                "event=hmac.auth.failure request_id={} client_ref=unknown route={} method={} reason={}",
                ctx.requestId(), ctx.routeKey(), ctx.method(), reason.name());
    }
}
```

`ClientReferenceService` is an **application-designed** interface returning a normalized client ID or safe pseudonym; it accepts only IDs from verification results, enforces format/length bounds, and escapes control characters. `AuditRequestContext` must also be built server-side from normalized IDs and routes. The logger uses `{}` placeholders instead of string concatenation; if the system supports JSON structured logging, let the encoder escape characters and enforce a fixed schema.

Example invocation **right after authentication succeeds** inside a custom filter:

```java
Authentication candidate =
        HmacAuthenticationToken.unauthenticated(parser.parse(wrappedRequest));

Authentication verified;
try {
    verified = authenticationManager.authenticate(candidate);
    if (verified == null || !verified.isAuthenticated()) {
        throw new BadCredentialsException("Invalid HMAC authentication");
    }
} catch (AuthenticationException ex) {
    // Do not use ex.getMessage() as public log content.
    auditLogger.authFailure(ctx, InternalAuthReason.CREDENTIALS_INVALID);
    SecurityContextHolder.clearContext();
    entryPoint.commence(request, response, ex); // Typically 401
    return;
}

auditLogger.authSuccess(verified, ctx);

SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(verified);
SecurityContextHolder.setContext(context);
try {
    chain.doFilter(wrappedRequest, response);
} finally {
    SecurityContextHolder.clearContext();
}
```

This is an **illustrative core**, not an entire filter class. `wrappedRequest` must preserve replayable body bytes if the verifier reads raw bytes; `parser`, token, audit logger, and `entryPoint` are application components. Logging `authSuccess` must occur **after** MAC, timestamp, nonce, and key checks all pass; if the provider skips any of those steps, the "success" event name becomes misleading.

If logging a reason more specific than `CREDENTIALS_INVALID`, classify via an **internal enum** where the failure is detected—do not pull exception messages containing user data. Avoid duplicate logging from verifier, provider, and filter for the same event unless there is an explicit architectural reason.

### 8.1. Using MDC in Synchronous Requests

MDC enriches business logs emitted **on the same request thread** with metadata, but it must be cleared as soon as the request finishes:

```java
// After HMAC authentication succeeds:
HmacPrincipal principal = (HmacPrincipal) verified.getPrincipal();
String clientRef = clientRefs.fromVerifiedId(principal.clientId());

try (MDC.MDCCloseable idScope =
             MDC.putCloseable("request_id", ctx.requestId());
     MDC.MDCCloseable clientScope =
             MDC.putCloseable("client_ref", clientRef)) {

    chain.doFilter(wrappedRequest, response);
} finally {
    SecurityContextHolder.clearContext();
}
```

SLF4J's `MDC` is typically thread-bound. Use `try-with-resources` so `client_ref` from one request never leaks into a subsequent request when worker threads are reused. Verify how your real logging framework handles MDC; this snippet does not propagate MDC across async servlets, `@Async`, or separate thread pools.

Do not set `client_ref` prior to verification "for convenience," and never place unvalidated values from `request.getHeader("X-Client-Id")` into MDC.

## 9. Spring WebFlux: Obtaining Client ID from Reactive Authentication

WebFlux uses `WebFilter`/`AuthenticationWebFilter` and `ReactiveAuthenticationManager`. Authentication travels in the Reactor `Context` via `ReactiveSecurityContextHolder`; you cannot assume thread-bound `SecurityContextHolder`/MDC stays intact across operators or schedulers.

Example hook to log **one auth result event** in a reactive chain:

```java
Mono<Authentication> authentication = reactiveManager
        .authenticate(candidate)
        .doOnNext(verified -> auditLogger.authSuccess(verified, ctx))
        .doOnError(AuthenticationException.class,
                ex -> auditLogger.authFailure(
                        ctx, InternalAuthReason.CREDENTIALS_INVALID));

// authentication must be composed into AuthenticationWebFilter or WebFilter;
// never call authentication.subscribe() manually inside the filter.
```

`AuthenticationWebFilter` provides handlers for success and failure; if you use those for auditing, **do not** emit the same event again in the reactive manager. To read authentication directly inside a reactive service:

```java
Mono<String> verifiedClientId =
        ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication)
                .filter(Authentication::isAuthenticated)
                .map(Authentication::getPrincipal)
                .cast(HmacPrincipal.class)
                .map(HmacPrincipal::clientId);
```

In production, when context is absent or the principal is not an `HmacPrincipal`, enforce policy rather than falling back to a header-derived client ID. To propagate a client reference to logs inside a reactive pipeline, use Reactor `Context` or context propagation supported by your logging stack. Never put a client ID into thread-local MDC and assume it survives thread switches.

**Watch Emission Counts:** reactive publishers may be resubscribed or retried per configuration. Place audit events at the true authentication boundary, define per-attempt semantics clearly, and use `request_id`/attempt ID so multiple log entries are not mistaken for independent HTTP requests.

## 10. Logging HMAC Failures, Replays, and Key Rotation

| Scenario | Auth Outcome | How to Log Client ID? | Typical HTTP |
| --- | --- | --- | --- |
| Valid signature, active key, valid timestamp/nonce | `auth.success` | Verified client reference | Proceed to authorization |
| Invalid or missing signature | `auth.failure` | `unknown` | `401` |
| Expired timestamp | `auth.failure` | `unknown`, unless audit policy permits other verified proof | `401` |
| Replayed nonce | `auth.failure` | Carefully; may log restricted ref after MAC verification | `401` |
| Non-existent or revoked key | `auth.failure` | `unknown`, do not pull client ID from headers | `401` |
| Old key still valid during rotation overlap | `auth.success` | **Same client reference** if same client | Proceed |
| Valid signature but missing `ORDER_CREATE` | `authz.denied` | Verified client reference | `403` |
| Valid HMAC, cross-tenant access | `authz.denied` or domain denial | Verified client reference | `403`/`404` |
| Key/nonce store unreachable | `auth.infrastructure_error` | Typically `unknown`; do not claim auth success | Appropriate server error, usually `503` |

For key rotation, **do not use key ID as client ID in logs**: switching from `reporting-key-v1` to `reporting-key-v2` does not mean two different clients exist. When investigating which key signed a request, log a separate restricted key reference for verified events with appropriate validity and retention policies.

The nonce store must perform **atomic** mark-as-used operations with a TTL covering the accepted timestamp window; per-instance local caches are insufficient across multiple instances. Logging does not replace anti-replay: a `nonce_replay` event only proves the system detected and blocked the replay per policy—logging itself does not secure the request.

**Do not leak internals in responses:** reason codes like `MAC_MISMATCH`, `KEY_UNUSABLE`, and `NONCE_REPLAY` serve investigations; HMAC failure responses can return a uniform external code such as `INVALID_REQUEST_AUTHENTICATION` to prevent key enumeration.

## 11. Distinguishing Authentication Logs from Authorization Logs

In Spring Security, `Authentication` carries the principal and server-granted authorities. A valid HMAC does not entitle a client to invoke every endpoint.

Example audit for an authenticated client denied order creation:

```json
{
  "event": "hmac.authz.denied",
  "request_id": "req-73a6",
  "client_ref": "partner-reporting",
  "route": "integrations.orders.create",
  "method": "POST",
  "required_authority": "ORDER_CREATE",
  "outcome": "denied",
  "status": 403
}
```

`required_authority` must be the rule name from **server-side policy**, never echoing client-supplied roles. Depending on security needs, logging the principal's entire list of authorities on every request is unnecessary, verbose, and risks leaking permission configuration.

If a request is denied for accessing another tenant's resource, log only the violation category/route and the trusted client reference. Avoid logging raw target resource IDs or tenant IDs if they risk exposing personal or customer data. When an application intentionally returns `404` to hide resource existence, internal logs may carry a distinct reason code in a controlled sink.

**Classification Rule:** `401` typically belongs to authentication, `403` to authorization, and `429` to rate limiting. Key store/nonce store infrastructure errors must **fail closed** and emit the corresponding infrastructure error event; do not misclassify lost connectivity to a secret store as "client signed incorrectly," which misleads incident triage.

## 12. Reliability and Integrity of Audit Logs

Security logs are **security-sensitive assets**: attackers may try to inject newlines, forge JSON, or flood logs to obscure requests.

Design measures:

1. **Normalize at the source:** draw event names and reason codes from enums/allowlists; enforce strict formats and maximum lengths on method, route, and request ID.
2. **Escape properly:** use a structured JSON encoder; in text logs, strip/escape CR, LF, tabs, and control characters from any HTTP-influenced field.
3. **Never accept identity from unverified input:** `X-Client-Id`, `X-Key-Id`, and `X-Forwarded-*` are untrusted at the Internet edge.
4. **Bound log volume:** apply rate limiting, controlled sampling, and aggregation for repetitive events without dropping critical security alerts under load.
5. **Protect the sink:** restrict read/write permissions, enforce retention, encrypt in transit and at rest, monitor modifications, and apply tamper-resistance matching audit requirements.
6. **Separate metrics from logs:** avoid unbounded-cardinality labels like `clientId` or nonce in metrics. Aggregate by route/outcome/reason; keep client references in controlled audit logs.
7. **Synchronize time:** synchronize clocks across nodes/gateways to compare sequences; never use client-supplied timestamps as audit event timestamps.

`requestId` and `traceId` aid event correlation but are neither secrets nor proof of authentication. If accepting a client-supplied request ID, constrain length/charset and collision risk; when uniqueness must be guaranteed, let the backend or gateway mint its own canonical ID.

When the audit sink is unavailable, whether to fail closed or continue serving depends on operational/compliance requirements. Either way, ensure alerting, bounded buffers/backpressure, and protections against losing critical events; never let unbounded async logging exhaust memory.

## 13. Testing Client ID Logging in Spring Security

Tests must verify **log contents**, **provenance of the client ID**, and **side effects**—not just HTTP status codes.

Suggested matrix:

| Test Case | HTTP Result | What to Assert in Audit |
| --- | --- | --- |
| `partner-reporting` signs GET validly | `200` if resource exists | One `auth.success` event with accurate client reference |
| Client signs POST validly but lacks authority | `403` | Both `auth.success` and `authz.denied`, no `auth.failure` |
| Invalid signature with header `X-Client-Id: partner-reporting` | `401` | `auth.failure` with `client_ref=unknown`, no forged verified identity |
| Real client's key ID with invalid MAC | `401` | Key ID never logged as authenticated client ID |
| Missing or malformed signature | `401` | Internal reason code, no secrets/signatures |
| Expired timestamp | `401` | `auth.failure`, no business execution |
| Replayed nonce | `401` | Replay failure; no second side effect |
| Switch from key v1 to active v2 | Per client permissions | Client reference remains the exact same identity |
| Revoke key v1 | `401` with key v1 | No auth success event logged using revoked key |
| Gateway receives spoofed verified-identity header | `401` or rejected by gateway | No log asserting identity from spoofed header |
| Request contains CR/LF in non-sensitive header | Per validation | Cannot forge multiple fake log records |
| Requests A and B share same servlet thread | Per request | A's MDC never leaks into B |
| WebFlux switches schedulers | Per request | Client reference matches subscription, no cross-request mix-up |
| Key/nonce store failure | `503` or appropriate server error | Infrastructure event, no `auth.success` created |

Example with `MockMvc`, assuming the test suite provides a `CapturingAuditSink` to record internal events:

```java
@Test
void invalidHmacNeverLogsClaimedClientAsVerified() throws Exception {
    mockMvc.perform(get("/integrations/orders/O-17")
            .header("X-Client-Id", "partner-reporting")
            .header("X-Key-Id", "reporting-key-v2")
            .header("X-Timestamp", "2026-11-28T03:15:00Z")
            .header("X-Nonce", "nonce-invalid")
            .header("X-Signature", "invalid-signature"))
        .andExpect(status().isUnauthorized());

    assertThat(auditSink.events())
            .anySatisfy(event -> {
                assertThat(event.type()).isEqualTo("hmac.auth.failure");
                assertThat(event.clientRef()).isEqualTo("unknown");
            });
    assertThat(auditSink.events())
            .noneMatch(event -> event.type().equals("hmac.auth.success"));
}
```

`CapturingAuditSink` and the `event` type are application test helpers, not built-in Spring Security APIs. Test time should be pinned via a `Clock` when the verifier checks timestamps; each test needs isolated nonce stores and key fixtures. Do not substitute `@WithMockUser` for real signature verification.

When testing MDC, attach a test appender or instrument a service to observe `request_id`/`client_ref` during execution, then verify values from prior requests are absent on reused threads. For WebFlux, use `WebTestClient` and verify events from an audit sink bound to Reactor Context; do not assert on a thread-local MDC without configured context propagation.

## 14. Lab: Two Clients, Multiple Keys, and One Audit Sink

Build `GET /integrations/orders/{id}` requiring `ORDER_READ` and `POST /integrations/orders` requiring `ORDER_CREATE`.

Server policy:

- `partner-reporting`, tenant `tenant-a`, has `ORDER_READ` and two keys `reporting-v1`/`reporting-v2` in rotation.
- `partner-fulfillment`, tenant `tenant-b`, has `ORDER_READ` and `ORDER_CREATE`, with one active key.

Implementation steps:

1. Build an HMAC verifier over a canonical request agreeing on method, path/query, signed headers, and body digest. Ensure timestamp/nonce are signed and nonces are claimed atomically.
2. Build `HmacPrincipal` from the **post-verification key registry**. Never use `X-Client-Id` directly as the principal or `client_ref` log field.
3. Define event schemas for `hmac.auth.success`, `hmac.auth.failure`, and `hmac.authz.denied` with allowlisted reason codes and routes.
4. Implement `ClientReferenceService` returning normalized raw client IDs or pseudonyms per security policy, enforcing character and length bounds.
5. In Spring MVC, emit audits after authentication manager success and manage `MDC` via `try/finally` or `MDCCloseable`. In WebFlux, log based on `Authentication` in the reactive chain, avoiding manual `subscribe()`.
6. Write tests with an invalid HMAC claiming a real partner's client ID; assert `client_ref=unknown`. Test that key rotation preserves the same client reference and revoked keys emit no success events.
7. Verify logs contain no shared secrets, full signatures, raw bodies, or canonical requests; verify `401` responses reveal no internal details.
8. Test through a real gateway/proxy to validate sanitized request IDs and internal identities, including when the gateway rewrites paths/headers.

### Self-Check Questions

**1. Can `X-Key-Id` be logged as `client_id` immediately upon receiving a request?** No. Key ID is client-supplied data; there is not yet valid HMAC proof establishing identity.

**2. When a client rotates from key v1 to v2, should it log as two distinct clients?** No. Both keys map to the same verified `clientId` in the registry; key reference is an optional secondary field if needed.

**3. If the signature is wrong but the request carries `X-Client-Id: partner-reporting`, what should audit `client_ref` be?** Usually `unknown`; if recording the targeted key is needed, use a separate `unverified` field without impersonating a verified client.

**4. Why avoid logging raw signatures or canonical requests?** They may contain sensitive information and expose authentication evidence, personal data, or material aiding analysis/request reuse.

**5. If HMAC is valid but `ORDER_CREATE` is missing, which log type should emit?** Emit `auth.success` for authentication and `authz.denied` for authorization; typically return `403`.

**6. Does MDC in WebFlux automatically follow a request?** Not by default. Use Reactor Context or configured context propagation; thread switches can lose or mix up MDC.

**7. What conditions are required to trust `X-Verified-Client` from a gateway?** The backend must know it was set post-authentication by a trusted gateway, all client-supplied values were stripped, and the internal channel/assertion is protected.

**8. Is a client ID pseudonymized with an HMAC audit key completely anonymous?** Not necessarily. It still allows correlating requests and may be reversed via mapping tables or the key; it must remain subject to access controls, retention, and data protection policies.

## 15. Summary

**Logging client IDs is valuable only when the identity source is trustworthy.** For HTTP HMAC authentication, record a client reference as an authenticated identity **only after** MAC, canonical request, timestamp/nonce, and key state checks all pass; the client ID must come from the registry/policy or a protected internal gateway assertion. Requests with invalid signatures must never use self-asserted headers to spoof identity in audit logs.

Sound security logging also separates authentication from authorization, normalizes events/reasons, minimizes sensitive data, defends logs against injection and unauthorized access, manages MDC/Reactor Context lifecycles properly, and includes tests through gateways as well as during key rotation and replay. Logs provide operational visibility; **the verifier, nonce store, and authorization policies** are what enforce security decisions.
