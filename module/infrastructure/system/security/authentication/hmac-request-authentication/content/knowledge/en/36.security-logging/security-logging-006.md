# Never Logging Secrets During HMAC Authentication: Designing Secure Security Logging

## 1. Real-World Scenario: Valid HMAC, Yet the Secret Ends Up in Logs

An API authenticating HTTP requests with **HMAC (Hash-based Message Authentication Code)** relies on a shared secret held by both client and server. The client builds a **canonical request** from the HTTP method, URI, selected headers, or body hash per the signing contract. The server uses that secret to recompute the HMAC, compare signatures, check timestamp and nonce against replay, and select valid key versions per rotation policy.

This sits squarely within the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: verifying signed requests, preventing replays, maintaining proxy/gateway compatibility, and separating **authentication** from **authorization**.

A common failure occurs not in the HMAC math itself, but in logging:

```java
// WRONG: logs key material and sensitive values.
log.debug("HMAC secret={} suppliedSignature={} canonical={}",
        secret, signature, canonicalRequest);
```

That single log line may ship to a centralized platform, persist in backups, forward to third-party observability providers, or be read by staff unauthorized to access the key store. Even if the verifier uses standard HMAC-SHA256 and constant-time comparison, exposing the secret allows anyone holding it to forge valid signatures.

**Core rule throughout this lesson: never record shared secrets, secret versions, HMAC-signing keys, config values holding secrets, or data sufficient to reconstruct credentials in any log, trace, metric, or exception text.**

Avoiding `log.info("secret={}", ...)` is not enough. You must inspect the entire ingestion path: HTTP clients, gateways, reverse proxies, Servlet/WebFlux filters, cryptographic libraries, exception handlers, structured loggers, MDC, APMs, tracing, access logs, and log collectors.

### Learning Objectives

After this lesson, learners will be able to:

1. Identify every place where secrets and sensitive HMAC data can be recorded.
2. Distinguish **shared secret**, **key ID**, **client signature**, **nonce**, and canonical request contents.
3. Design security events using an **allowlist** of approved fields instead of relying solely on blacklist redaction.
4. Implement safe logging in Spring Security Servlet/MVC and Spring WebFlux.
5. Diagnose signature mismatches, replays, key rotations, or gateway rewrites without printing credentials.
6. Test against leaks and establish response procedures if a secret has already entered logs.

## 2. Data Classification: Not Every Field Has the Same Sensitivity

Example signed request:

```http
POST /api/orders?region=vn HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: client-42-v2
X-Request-Timestamp: 2026-11-28T03:00:00Z
X-Request-Nonce: nonce-unique-001
X-Signature: <hmac-signature-base64>

{"sku":"A-12","quantity":2}
```

In a properly designed HMAC scheme, the shared secret **is never transmitted directly** in the request, though it resides in application configs or a secret manager. Likewise, the HMAC signature is not the shared secret: it is the output computed from the secret and message. Still, a signature binds to a specific request and can be abused for replay if anti-replay is weak or nodes fail to reject reused nonces/timestamps. Therefore, avoid logging signatures too.

| Data | Role | Logging Policy |
| --- | --- | --- |
| Shared secret / HMAC key bytes | Secret proving credential ownership | **Never log**, not even partially, in Base64/hex, or as a hash |
| Old key version secrets during rotation | Still sensitive credentials | Never log even after expiry or revocation |
| Log-tag secrets, encryption keys, token-signing keys | Other system secrets | Never log |
| Client-sent `keyId` | Key lookup hint; does not prove identity | Do not log raw by default; log presence/syntax state |
| Key ID/credential alias from verified registry | Trusted metadata | May log controlled alias or pseudonym |
| Client-sent HMAC signature | Candidate proof; potentially replayable | Do not log raw; use `signature_present` or error codes |
| Server-computed expected signature | Output of secret and canonical bytes | Never log; never put in responses |
| Timestamp and nonce | Freshness and replay controls | Do not log raw by default; use skew buckets and `replay_detected` |
| Full canonical request | May include headers, URI, and body hash | Never log verbatim; use version, signed field set, and mismatch category |
| Raw body or business JSON | May hold PII, financial data, tokens | Do not log by default, even when using request caching |
| `Authorization`, `Cookie`, `Set-Cookie` | Credentials/sessions and sensitive data | Never dump in request/response logs |
| Fixed route template, trusted request ID | Correlation and tracing | Safe to log once normalized/validated |
| HTTP status, allowlisted reason code | Processing result | Ideal for structured logging |
| Client IP from untrusted `Forwarded` | Client-asserted metadata only | Never treat as verified identity; may be PII |

Some teams use "secret" broadly for API keys, bearer tokens, passwords, session cookies, and encryption keys. The baseline rules in this lesson protect **all** such material, not only HMAC shared secrets.

### Key ID Does Not Mean Key Material

Protocol-wise, a `keyId` can be public without exposing the secret. Yet an ID like `tenant-acme-prod-v2` reveals partner names and deployment topology. Thus, "never log secrets" **does not authorize** automatically logging everything that is not a secret. Emit a pseudonym derived from the *verified stored key ID* to correlate safely without exposing raw credential names.

### Never Hash Secrets for "Safe Logging"

The snippet below is unsafe:

```java
// WRONG: derives a stable fingerprint directly from the secret for logging.
log.info("secret_sha256={}", sha256Hex(hmacSecret));
```

A digest of the secret leaks credential information, allows cross-system correlation, reveals secret reuse, and permits dictionary attacks on weak secrets. For credential correlation, use a **trusted key ID** pseudonymized with a dedicated logging key or a random alias—**never hash the shared secret itself**.

## 3. Threat Model: Through Which Layers Can Secrets Leak?

A request passes through several systems before reaching the HMAC verifier.

```mermaid
flowchart TD
    A["Client holding shared secret"] --> B["CDN / API Gateway"]
    B --> C["Proxy / service mesh"]
    C --> D["Spring Security HMAC verifier"]
    D --> E["Controller / service"]
    B -. "access/debug log" .-> L["Log collector / APM"]
    C -. "HTTP header dump" .-> L
    D -. "exception/canonical dump" .-> L
    E -. "request body log" .-> L
    L --> F["Search, dashboards, backups,\nstaff, and third-party systems"]
```

Each layer brings distinct failure modes:

| Layer | Example Failure | Control |
| --- | --- | --- |
| Client SDK | Prints secret in debug config or dumps signing context | Define loggers that never accept key material; test SDK |
| Reverse proxy | Access log records full `Authorization` or tokenized queries | Allowlist access-log format; strip credentials and sensitive URIs |
| Gateway plugin | Debug mode logs headers + body to diagnose `401` | Redact before collection; restrict debug toggles |
| Spring security filter | Logs `request.getHeader("Authorization")` | Record only `authorization_present` and reason code |
| HMAC verifier | Logs `Mac` key, expected HMAC, or canonical string | Exclude key material and canonical bytes from audit API |
| Spring MVC | `CommonsRequestLoggingFilter` enables header/payload logging | Disable full header/body logging on sensitive routes |
| Spring WebFlux | Reactor Netty wiretap or `Flux<DataBuffer>` body dump | Disable sensitive body/header dumps; collect metadata only |
| Exception handler | `log.error("verification failed", ex)` where message holds secret | Control exception types/messages; never echo requests |
| MDC/tracing | Pushes raw `keyId`, signature, or headers into baggage | Allowlist only trusted tags, route templates, and request IDs |
| Metrics | Metric labels use raw `keyId` or signature | Keep label cardinality low and credential-free |
| Support/incident ticket | Pastes raw logs holding credentials | Enforce sanitized data-sharing workflows |
| Backups/exports | Secrets linger in archived logs across many locations | Enforce retention, encryption, access control, incident handling |

A single leak point negates protections elsewhere. Shipping logs over TLS or encrypting logs at rest lowers exposure risk; it **never makes logging secrets acceptable**.

## 4. Design Principle: Allowlist Logging

The most reliable approach is **constructing log events strictly from pre-approved fields**.

Instead of:

```java
// WRONG: captures everything and hopes a redactor catches it all.
log.debug("request={} headers={} body={} details={}",
        request, request.getHeaderNames(), body, verificationContext);
```

emit a clearly structured security event:

```json
{
  "event": "hmac.authentication.rejected",
  "request_id": "req-70af",
  "service": "order-api",
  "route_template": "/api/orders",
  "http_method": "POST",
  "auth_outcome": "rejected",
  "reason_code": "signature_mismatch",
  "canonical_contract_version": "hmac-v1",
  "authorization_present": true,
  "http_status": 401
}
```

The event omits `secret`, `signature`, `authorization_value`, raw bodies, nonces, and canonical strings. `reason_code` comes from a **fixed error set**, never raw exception messages or client headers.

### Trusted Data Rules

- `route_template` must come from a route registry/allowlist, never arbitrary raw paths/queries.
- `request_id` must be system-generated or sanitized at trusted ingress; bound charset and length.
- `key_tag` is derived solely from a verified key record; never attribute "client X" from an unverified `X-Key-Id`.
- `method` comes from a finite set of HTTP methods; log unrecognized methods as `"OTHER"` rather than arbitrary client strings.
- `reason_code` is an enum, not `ex.getMessage()`.
- `http_status` reflects the decided response code; never guess the final status from an authentication event alone.

### Authentication and Authorization Are Two Separate Event Types

Example when the signature is valid but the client lacks `orders:create`:

```json
{
  "event": "hmac.authentication.accepted",
  "request_id": "req-70b0",
  "verified_key_tag": "kt1:39f3d8e3e61f",
  "auth_outcome": "accepted"
}
```

```json
{
  "event": "hmac.authorization.denied",
  "request_id": "req-70b0",
  "verified_key_tag": "kt1:39f3d8e3e61f",
  "required_permission": "orders:create",
  "http_status": 403
}
```

These are **two distinct semantic events**. A valid HMAC signature proves the request matches a valid credential per contract; it **does not grant permission** on endpoints or tenants. When a request is unauthenticated, never attach `verified_key_tag`.

## 5. Safe Logging Field Set for HMAC

Recommended schema:

| Field | Type/Values | When Recorded? |
| --- | --- | --- |
| `event` | Fixed enum, e.g., `hmac.authentication.rejected` | Every security event |
| `timestamp` | Server-generated timestamp | Every security event |
| `request_id` | Controlled correlation ID | Every security event |
| `trace_id` | Validated/controlled trace ID | When trusted tracing exists |
| `service` / `environment` | Internal configuration | Every security event |
| `route_template` | Allowlisted template | When route is resolved |
| `http_method` | Enum or `OTHER` | When present |
| `authorization_present` | Boolean | Unauthenticated request paths |
| `key_id_present` | Boolean | Unauthenticated request paths |
| `canonical_contract_version` | Policy-selected version | When contract parses |
| `signed_header_set_id` | Policy-defined header-set ID | When debugging canonicalization |
| `body_size_bucket` | `empty`, `small`, `medium`, `large` | When operationally useful; omit body |
| `clock_skew_bucket` | E.g., `0-30s`, `30-120s`, `over-window` | When debugging timestamps; omit nonce |
| `reason_code` | Application enum | On failure |
| `verified_key_tag` | Pseudonym from stored key record | **Only after full verification** |
| `auth_outcome` | `accepted` / `rejected` / `unavailable` | When authentication concludes |
| `authz_outcome` | `allowed` / `denied` / `not_evaluated` | When authorization is evaluated |
| `http_status` | Actual status or annotated planned status | Once handler decides |

Do not include a body hash as "body anonymization." Hashing short, predictable, or financial payloads produces a sensitive fingerprint and creates cross-request linkability. Bucketed lengths or an internal mismatch code normally suffice.

### Why Not Print the Canonical Request to Debug Signing Errors?

A canonical request can include raw queries with access tokens, `Authorization` headers, or sensitive body data. On signature mismatch, instead of printing the signed message, record:

```text
event=hmac.authentication.rejected
reason_code=signature_mismatch
canonical_contract_version=hmac-v1
signed_header_set_id=headers-v1
route_template=/api/orders
gateway_route_id=edge-orders
request_id=req-70af
```

Compare **non-real test vectors**, contract configs, and per-hop metadata to track down path/query/header/body discrepancies. If deep capture is unavoidable during an incident, use an isolated sensitive-data procedure with restricted access rather than dumping secrets to standard logs.

## 6. Java: Security Event Logging API That Cannot Accept Secrets

To stop developers from "conveniently passing a secret to the logger," design an API accepting only enums, booleans, and normalized tags instead of arbitrary `Map<String, Object>` bags.

```java
public enum HmacFailureCode {
    MISSING_CREDENTIAL,
    MALFORMED_CREDENTIAL,
    INVALID_CREDENTIAL,
    SIGNATURE_MISMATCH,
    TIMESTAMP_OUT_OF_WINDOW,
    REPLAY_DETECTED,
    KEY_STORE_UNAVAILABLE,
    NONCE_STORE_UNAVAILABLE
}

public enum ApiRoute {
    ORDERS_CREATE("/api/orders"),
    ORDERS_READ("/api/orders/{id}"),
    UNKNOWN("unknown");

    private final String template;

    ApiRoute(String template) {
        this.template = template;
    }

    public String template() {
        return template;
    }
}
```

Audit logging class:

```java
public final class HmacSecurityAudit {
    private static final Logger LOG =
            LoggerFactory.getLogger(HmacSecurityAudit.class);

    public void rejected(
            String trustedRequestId,
            ApiRoute route,
            boolean authorizationPresent,
            HmacFailureCode reason) {

        LOG.warn(
                "event={} request_id={} route_template={} "
              + "authorization_present={} reason_code={} auth_outcome={}",
                "hmac.authentication.rejected",
                safeRequestId(trustedRequestId),
                route.template(),
                authorizationPresent,
                reason.name().toLowerCase(Locale.ROOT),
                "rejected");
    }

    public void accepted(
            String trustedRequestId,
            ApiRoute route,
            VerifiedKeyTag keyTag) {

        LOG.info(
                "event={} request_id={} route_template={} "
              + "verified_key_tag={} auth_outcome={}",
                "hmac.authentication.accepted",
                safeRequestId(trustedRequestId),
                route.template(),
                keyTag.value(),
                "accepted");
    }

    private static String safeRequestId(String value) {
        if (value == null || !value.matches("[A-Za-z0-9_-]{1,64}")) {
            return "unavailable";
        }
        return value;
    }
}

public record VerifiedKeyTag(String value) {
    public VerifiedKeyTag {
        if (value == null
                || !value.matches("[A-Za-z0-9_-]{1,16}:[a-f0-9]{16,64}")) {
            throw new IllegalArgumentException("Invalid verified key tag");
        }
    }
}
```

Required imports: `java.util.Locale`, `org.slf4j.Logger`, and `org.slf4j.LoggerFactory`. Types may be split into separate files in a real project; here they clarify the interface.

**Key design property:** `HmacSecurityAudit` accepts no `SecretKey`, `byte[] sharedSecret`, `Authorization`, `HttpServletRequest`, or arbitrary `Map`. Developers cannot accidentally leak key material through this API.

SLF4J's `{}` placeholder **does not mask secrets by itself**. Logs are safe only when arguments passed to the logger are already vetted fields.

## 7. Generating Key Tags Properly: Never Reuse the Shared Secret

When correlation by verified credential is needed, compute a pseudonym from the **stored key ID** using a dedicated logging key. This key is not an HTTP HMAC shared secret and must be protected per secret-manager policy.

Example:

```java
public final class VerifiedKeyTagFactory {

    private final byte[] loggingTagKey;

    public VerifiedKeyTagFactory(byte[] loggingTagKey) {
        if (loggingTagKey == null || loggingTagKey.length < 32) {
            throw new IllegalArgumentException("Invalid logging tag key");
        }
        this.loggingTagKey = loggingTagKey.clone();
    }

    public VerifiedKeyTag fromVerifiedStoredId(String storedKeyId) {
        Objects.requireNonNull(storedKeyId);

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(loggingTagKey, "HmacSHA256"));

            // Domain separation: never share output with other purposes.
            byte[] digest = mac.doFinal(
                    ("security-log-key-id:v1:" + storedKeyId)
                        .getBytes(StandardCharsets.UTF_8));

            // First 16 bytes (128 bits); no need to print the entire digest.
            String hex = HexFormat.of().formatHex(digest, 0, 16);
            return new VerifiedKeyTag("kt1:" + hex);
        } catch (GeneralSecurityException ex) {
            // Public exception contains neither key ID nor secret.
            throw new IllegalStateException("Cannot create key tag");
        }
    }
}
```

Required imports: `java.nio.charset.StandardCharsets`, `java.security.GeneralSecurityException`, `java.util.HexFormat`, `java.util.Objects`, `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`.

Mandatory points:

- `storedKeyId` must come from the credential registry **after** HMAC, timestamp, and nonce verify; never pull raw `X-Key-Id` in failure paths.
- `loggingTagKey` is independent of HTTP HMAC keys, never logged, and never hard-coded.
- Version-prefixed tags allow planning pseudonymization key rotations; rotating the tag key changes resulting tags unless a mapping is maintained.
- Never print `storedKeyId` in exceptions if the factory fails.
- If key-level correlation is unnecessary, **the simplest choice is to omit the key tag altogether**.

Tag generation does not prove authentication by itself. Only the full verifier flow authorizes attaching a `verified` label to an event.

## 8. Spring Security Servlet/MVC: Logging Right After Verification

In Servlet stacks with Spring Security 6, HMAC is commonly implemented with a custom `OncePerRequestFilter` positioned appropriately in `SecurityFilterChain`. The filter must block invalid credentials **before** the controller runs; HMAC errors inside the filter may need direct delegation to `AuthenticationEntryPoint`.

Verifier contract returning trusted results:

```java
public record HmacVerifiedRequest(
        Authentication authentication,
        HttpServletRequest requestForChain,
        String storedKeyId) {
}

@FunctionalInterface
public interface HmacRequestVerifier {
    HmacVerifiedRequest verify(HttpServletRequest request)
            throws AuthenticationException;
}
```

If the verifier reads the body to compute the signature, `requestForChain` must expose the exact signed body bytes cleanly (e.g., a bounded replayable request wrapper). `storedKeyId` is returned solely from the trusted key record once signature, timestamp, nonce, and key state all verify.

Filter branch example:

```java
public final class HmacAuthenticationFilter
        extends OncePerRequestFilter {

    private final HmacRequestVerifier verifier;
    private final AuthenticationEntryPoint entryPoint;
    private final HmacSecurityAudit audit;
    private final VerifiedKeyTagFactory tagFactory;

    // Constructor accepting the four dependencies.

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String requestId = trustedOrGeneratedRequestId(request);
        ApiRoute route = routeFromAllowlist(request);

        final HmacVerifiedRequest verified;
        try {
            verified = verifier.verify(request);
        } catch (AuthenticationException ex) {
            audit.rejected(
                    requestId,
                    route,
                    request.getHeader("Authorization") != null,
                    HmacFailureCode.INVALID_CREDENTIAL);

            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response, ex);
            return; // Stop here when signature is wrong or missing.
        }

        // Fail closed if the verifier breaks internal contract.
        if (verified == null
                || verified.authentication() == null
                || !verified.authentication().isAuthenticated()
                || verified.requestForChain() == null
                || verified.storedKeyId() == null) {
            SecurityContextHolder.clearContext();
            throw new ServletException("Invalid verifier result");
        }

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(verified.authentication());
        SecurityContextHolder.setContext(context);

        VerifiedKeyTag tag =
                tagFactory.fromVerifiedStoredId(verified.storedKeyId());
        audit.accepted(requestId, route, tag);

        // Do not place chain.doFilter inside catch(AuthenticationException).
        chain.doFilter(verified.requestForChain(), response);
    }

    private String trustedOrGeneratedRequestId(HttpServletRequest request) {
        // Returns ID generated by trusted ingress or application; validate at source.
        return (String) request.getAttribute("trustedRequestId");
    }

    private ApiRoute routeFromAllowlist(HttpServletRequest request) {
        // Example: safe mapping against published routes.
        return "/api/orders".equals(request.getServletPath())
                ? ApiRoute.ORDERS_CREATE
                : ApiRoute.UNKNOWN;
    }
}
```

This is an illustration, not a standalone class; supply imports, constructor, and verifier implementation. In a real system, `HmacRequestVerifier` must also classify key/nonce store outages distinctly rather than catching broadly and disguising infrastructure errors as bad credentials. Never log `ex.getMessage()`, `ex`, or parser/secret-store stack traces in auth failure logs unless guaranteed free of raw inputs and configs.

### 8.1. Do Not Log Bodies from ContentCachingRequestWrapper

`ContentCachingRequestWrapper` caches bytes read through the wrapper and is often used for logging. In HMAC APIs, however, bodies can carry PII, financial details, or business credentials. Never dump the entire body simply because `getContentAsByteArray()` is convenient:

```java
// WRONG: writes raw request body to logs.
log.debug("requestBody={}",
        new String(wrapper.getContentAsByteArray(), UTF_8));
```

Beyond data exposure, `ContentCachingRequestWrapper` does not rewind a stream already read by the verifier for the controller. When HMAC signs the body, use a size-bounded wrapper that replays the exact bytes post-verification. Logging can record `body_size_bucket` instead of bytes.

### 8.2. MDC and Request Completion

In Servlet apps, MDC (Mapped Diagnostic Context) is typically thread-bound. If adding `request_id` and `verified_key_tag`, clean them up:

```java
try (MDC.MDCCloseable requestTag =
             MDC.putCloseable("request_id", safeRequestId);
     MDC.MDCCloseable keyTag =
             MDC.putCloseable("verified_key_tag", verifiedKeyTag)) {

    chain.doFilter(requestForChain, response);
}
```

This example runs post-authentication; `safeRequestId` and `verifiedKeyTag` are normalized strings. Never place shared secrets or `Authorization` into MDC. With async servlets/executors, configure lifecycle-aware propagation and cleanup; never assume thread-bound MDC propagates automatically.

## 9. Spring WebFlux: Logging in Reactor Context Without Dumping Flux<DataBuffer>

Spring WebFlux uses `SecurityWebFilterChain`, `AuthenticationWebFilter`, and `ReactiveAuthenticationManager`. Verified principals travel in Reactor Context rather than a fixed `ThreadLocal`.

When HMAC signs the body, the verifier must consume a bounded `Flux<DataBuffer>` and replay those bytes to the downstream handler after verification. **Reading the body for logging** consumes the publisher and can break verification or starve the handler. For pooled buffers, retaining or logging them also causes memory leaks or overhead.

A manager can log post-authentication events via Reactor operators:

```java
public Mono<Authentication> authenticate(Authentication candidate) {
    HmacEvidence evidence = extractEvidence(candidate);

    return verifier.verify(evidence)
            .switchIfEmpty(Mono.error(
                    new BadCredentialsException("Invalid HMAC credential")))
            .map(verified -> {
                Authentication auth =
                        UsernamePasswordAuthenticationToken.authenticated(
                                verified.principal(),
                                null,
                                verified.authorities());
                return new VerifiedAuthentication(
                        auth, verified.storedKeyId());
            })
            .doOnNext(result -> audit.accepted(
                    trustedRequestIdFromEvidence(evidence),
                    routeFromEvidence(evidence),
                    tagFactory.fromVerifiedStoredId(result.storedKeyId())))
            .map(VerifiedAuthentication::authentication);
}
```

Here `VerifiedAuthentication` is an application record holding `Authentication` and the trusted stored key ID; `HmacEvidence` holds extracted credentials. Helpers must return only allowlisted request IDs/routes. The snippet shows composition, not a full verifier implementation.

Key points:

- Log `accepted` only after the verifier completes HMAC, timestamp, atomic nonce, and key-state checks.
- Never call `block()` or manually `subscribe()` to log; doing so breaks error propagation or runs work outside the request lifecycle.
- `doOnNext` is a per-subscription side effect; resubscribing a chain can repeat audit events. Make events idempotent and never wrap `retry()` blindly around nonce reservation.
- Never log raw `ServerWebExchange`, `ServerHttpRequest`, headers, or `DataBuffer`.
- Synchronous network log sinks can block the event loop; use bounded async queues, timeouts, and load-shedding policies.
- If combining MDC with Reactor, configure and test propagation explicitly; never assume current-thread MDC reflects the active request.

## 10. Pitfalls of Using Exceptions and Stack Traces as a Logging Channel

The following patterns risk credential leaks:

```java
// WRONG: SDK or parser exceptions may contain sensitive inputs.
log.error("HMAC verification failed: {}", ex.getMessage());
log.error("Key lookup failed", ex);

// WRONG: passes whole configs or objects into toString().
log.debug("securityConfig={}", configuration);
log.trace("request={}", request);
```

This does not ban all stack traces. Stack traces can aid operational debugging **provided** every exception type and message in the chain has been audited not to carry raw headers, key material, or canonical requests. For third-party libraries whose messages you do not control, log reason codes and correlation IDs; capture sensitive stack traces via separate authorized incident procedures if genuinely required.

### 10.1. Security Error Categories Instead of Dynamic Messages

A reason code table can include:

| `reason_code` | Meaning | Typical HTTP Response |
| --- | --- | --- |
| `missing_credential` | Required credential header missing | `401` |
| `malformed_credential` | Invalid auth header format | `400` or `401` per contract |
| `invalid_credential` | Invalid key/signature, without disclosing specifics publicly | `401` |
| `signature_mismatch` | HMAC does not match | `401` |
| `timestamp_out_of_window` | Outside freshness window | Typically `401` |
| `replay_detected` | Nonce already used | Typically `401` |
| `key_store_unavailable` | Unable to safely look up key | `503` or appropriate `5xx` |
| `nonce_store_unavailable` | Unable to guarantee anti-replay | `503` or appropriate `5xx` |
| `insufficient_authority` | Authenticated principal lacks permission | `403` |

Public responses can collapse authentication failures into a generic "Unauthorized" message while internal logs preserve detailed codes for triage. Never expose expected signatures, canonical bodies, or key existence/revocation states in `401` errors.

### 10.2. Fail Closed on Outages Instead of Turning Them Into Auth Accepted

When the key store or nonce store loses connectivity, the system must reject requests rather than skipping checks. **Logging failures are never grounds to fail open on authentication.** For legally mandated audits, policy may require aborting transactions if the audit sink cannot record them; that policy must be designed deliberately. For non-mandatory application logs, losing logs should not necessarily reject valid traffic, yet must never alter HMAC verification.

## 11. Risks in Logging Configuration and Observability Libraries

Controlling `log.info(...)` in application code is insufficient if infrastructure or libraries log requests/responses automatically.

### 11.1. Spring Boot and Logging Levels

Reference configuration:

```yaml
logging:
  level:
    root: INFO
    org.springframework.security: INFO
    org.springframework.web: INFO
    reactor.netty: INFO
```

This example simply curbs verbosity. No log level inherently guarantees secrecy: a bad `INFO` statement still leaks secrets, and libraries can dump headers via switches independent of log levels. **Never turn on `TRACE` or wiretapping across all production traffic to debug HMAC errors.**

Audit these specific areas:

- `CommonsRequestLoggingFilter`, `AbstractRequestLoggingFilter`, and HTTP logging libraries: never enable `includeHeaders`/`includePayload` on sensitive routes without strict filtering.
- Custom request/response logging filters: never serialize full `HttpServletRequest`, `ServerWebExchange`, or bodies.
- Reactor Netty wiretap: prints full traffic details; disable in production or ensure credentials/payloads are excluded.
- HTTP client interceptors and SDK retries: never dump outgoing `Authorization`, signatures, or config keys.
- Reverse proxy access logs: exclude full queries, headers, and bodies from log formats.
- OpenTelemetry/APM: restrict HTTP header capture, baggage, span attributes, and sensitive exception events.
- Error trackers: scrub request payloads, breadcrumbs, stack variables, and environment configs before exporting to external platforms.

### 11.2. Environment Variables and Secret Managers

A severe mistake:

```java
// WRONG: exposes configuration, potentially containing many credentials.
log.info("environment={}", System.getenv());
log.info("hmacConfig={}", hmacConfig);
```

Do not log configuration objects with auto-generated `toString()` (from Java records or Lombok) if they hold `sharedSecret`. Define safe `toString()` methods or avoid logging those objects; keep raw secrets out of exceptions, startup diagnostics, health endpoints, and actuator info.

Secret managers provision and rotate keys; log only safe system status such as `key_provider=internal_vault` or `key_cache_refresh=success`, never the retrieved secret values.

## 12. Gateways/Proxies, Forwarding Headers, and Secrets in Access Logs

When a client signs a canonical request against a public URL while the backend verifies after a gateway rewrite, HMAC errors can occur because method, URI, query, host/headers, or body changed. Debugging this **does not require printing the raw canonical request**.

For example, the client signs:

```text
POST https://api.example.test/v1/orders?region=vn
```

The gateway forwards:

```text
POST http://orders-service:8080/internal/orders?region=vn
```

If the contract signs the public URI, the server needs a trusted way to recover the exact public path/query or verify HMAC at the edge before rewriting. `Forwarded`/`X-Forwarded-*` can convey scheme/host, yet do not automatically restore raw original paths and can be spoofed by clients if ingress fails to sanitize them.

Suggested mismatch log:

```json
{
  "event": "hmac.authentication.rejected",
  "request_id": "req-a911",
  "route_template": "/api/orders",
  "trusted_gateway_id": "edge-a",
  "canonical_contract_version": "hmac-v1",
  "signed_header_set_id": "v1-default",
  "reason_code": "signature_mismatch",
  "http_status": 401
}
```

`trusted_gateway_id` must originate from trusted ingress/mTLS or network policy, never a client-supplied `X-Gateway-ID`. Correlating via request ID and contract version suffices to cross-check gateway config and **synthetic test vectors**.

Also close secondary leak vectors:

- Access logs omit `Authorization` and `X-Signature`.
- Do not log `X-Original-URI` verbatim if queries carry tokens.
- Do not dump bodies at the gateway to debug `Content-Encoding` mismatches.
- Do not log full `Forwarded` or `X-Forwarded-For` unless necessary and PII impact is assessed.
- Log internal route IDs/templates; never put raw paths/queries into metric labels.

If the gateway **verifies HMAC itself**, it must enforce the exact same no-secrets logging policy; identities forwarded to downstream services must be authenticated rather than passed as easily spoofable headers.

## 13. Timestamps, Nonces, and Key Rotation: Investigating Without Printing Secrets

### 13.1. Replay

Nonces must be scoped to the appropriate credential/client and marked single-use atomically; otherwise, concurrent requests can both slip through. A request with a valid HMAC signature but a replayed nonce **is not authentication accepted**.

Log example:

```json
{
  "event": "hmac.authentication.rejected",
  "request_id": "req-r2",
  "reason_code": "replay_detected",
  "clock_skew_bucket": "0-30s",
  "http_status": 401
}
```

Never print raw nonces or full canonical strings to find matching requests. Correlate using request ID/trace ID or verified stored-key info per policy; never treat an attacker-sent key ID as proven identity.

### 13.2. Key Rotation

During rotation, old and new keys may both remain valid within a server-defined overlap window. Monitoring "how much traffic still uses key v1?" requires logging a **trusted key version tag**, not key material.

You can emit:

```json
{
  "event": "hmac.authentication.accepted",
  "request_id": "req-r3",
  "verified_client_tag": "ct1:example",
  "verified_key_tag": "kt1:example",
  "key_lifecycle_state": "rotation_overlap"
}
```

Tags above are illustrative. Never expose detailed active/revoked key states in public responses. Once a key is revoked, requests using it must be rejected; no accepted event can legitimately occur per policy if the verifier properly rejects revoked keys.

### 13.3. Preventing Oracles via Logs and Public Metrics

Even without secrets in logs, a broad dashboard revealing "this key ID exists" can act as a credential-enumeration oracle. Restrict access to detailed events, avoid public responses distinguishing unknown keys from signature mismatches, and rely on low-cardinality aggregate metrics.

## 14. Leak Testing: Verify Both Success Paths and Failure Paths

A proper test suite must prove that valid requests, failures, outages, and gateway mismatches **never** log secrets. Test with synthetic secrets/sentinels, never production credentials.

| Scenario | Log Requirement |
| --- | --- |
| Valid HMAC, fresh nonce, active key | Accepted event with verified tag; omits secret/signature/body |
| Missing signature or key ID | Rejected event with `key_id_present`/reason; omits header dump |
| Invalid HMAC, client sends fake key ID | Never asserts identity of that key ID's owner |
| Timestamp outside window | Reason code, optional skew bucket; omits raw nonce |
| Nonce replay | Rejected; no accepted event emitted for the replay |
| Revoked key / rotation overlap | Logs lifecycle state/tag only; omits secret versions |
| Valid HMAC, insufficient authority | Separate auth accepted and authz denied/403 events |
| Key/nonce store outage | Fail closed; operational reason, omits config-bearing exceptions |
| JSON body holds tokens/passwords | Body omitted, even when using `ContentCachingRequestWrapper` |
| Header contains CR/LF or Unicode controls | No log injection created |
| Gateway rewrites host/path | Logs route/template + contract version; omits sensitive raw URI |
| WebFlux publisher cancelled/retried | Retains no body in logs; never logs accepted multiple times |
| Log backend slow | Does not excessively block event loop; never bypasses authentication |
| MDC/Reactor context thread hop | Never attaches another request's tags |
| Tracing and proxy access logs | Never capture prohibited credentials/headers/bodies |
| Heap dumps / support tickets | Covered by protective procedures outside app logging |

### 14.1. Unit Testing the Audit Logger with Fake Secrets

Suppose tests use Logback `ListAppender<ILoggingEvent>` or a test sink capturing `HmacSecurityAudit` events. Do not rely on "the secret just happens not to appear in today's log message"; plant recognizable sentinels to catch regressions.

```java
String fakeSharedSecret = "TEST-ONLY-SECRET-DO-NOT-LOG-7654";
String fakeSignature = "TEST-ONLY-SIGNATURE-1122";
String fakeBody = "{\"token\":\"TEST-ONLY-TOKEN-9090\"}";

// Inject sentinels into fake verifier/request test fixtures.
// Exercise success, wrong signature, replay, and outage branches.

String capturedLog = testLogSink.allText();
assertFalse(capturedLog.contains(fakeSharedSecret));
assertFalse(capturedLog.contains(fakeSignature));
assertFalse(capturedLog.contains("TEST-ONLY-TOKEN-9090"));
assertFalse(capturedLog.contains("Authorization:"));
assertTrue(capturedLog.contains("reason_code="));
```

This is pseudocode for a test fixture; `testLogSink` is a project-built helper. Expand tests for Base64, hex, URL-encoded secrets, and exception messages; never use these tests as justification to log first and redact later.

### 14.2. Unit Testing the Allowlisted Audit API

```java
HmacSecurityAudit audit = new HmacSecurityAudit();

// An attacker-sent fake keyId should only be treated as
// unverified metadata; NEVER pass it into audit.
audit.rejected("req-22", ApiRoute.ORDERS_CREATE,
        true, HmacFailureCode.INVALID_CREDENTIAL);

// Verify captured log contains only policy-approved reason,
// route template, boolean, and request ID.
assertNoSensitiveFields(testLogSink.events());
```

You do not need a real shared secret to validate log structure. Confirming the test sink records no `X-Signature` or raw `Authorization` is an essential check.

### 14.3. Integration Testing Through the Security Chain

For Spring MVC, use `MockMvc` with Spring Security filters enabled; for WebFlux, use `WebTestClient`. A request with a fake HMAC must return `401`, skip controller/service execution, and leave zero credentials in captured logs. A request with valid HMAC but missing permission must return `403`, log no secrets, and emit one accepted auth event plus one denied authorization event.

Never disable security filters in tests. For gateways, run end-to-end tests through a staging proxy checking access logs and tracing configs; Java unit tests **do not prove** gateways or APMs scrub credentials.

## 15. When a Secret Is Discovered in Logs

This is no longer a log-formatting bug; it is a **security incident** requiring formal response.

Core steps:

1. **Halt ongoing exposure:** disable the leaking log/capture path immediately via logging/config updates—never copy the secret into new logs while investigating.
2. **Scope the exposure:** determine which secret, credential/client, environment, time range, and which collectors, backups, exports, or tickets received it. Restrict log viewers.
3. **Rotate or revoke the exposed credential:** issue a new key via a trusted workflow, update clients, and enforce overlap/revocation timing on the old key. Never assume deleting logs suffices.
4. **Investigate access and abuse:** check for anomalous requests via request IDs, verified key tags, timestamps, and audit events without repeating the secret in reports.
5. **Remediate residual copies:** restrict access, purge/expire records across systems and policies, review backups/retention; document investigative findings and any notification duties.
6. **Prevent recurrence:** add automated tests, allowlist logging, APM/gateway audits, and code/secret handling reviews.

Note: once evidence shows a secret hit logs, never deem it "safe" simply because logs were deleted in one place. It may have replicated to collectors, snapshots, or backups. **Rotation/revocation** is the decisive step to stop unauthorized signing with the exposed secret.

## 16. Lab: Designing Secure Logging for a Signed Orders API

Given a Spring Boot application protecting `POST /api/orders` with HMAC-SHA256. Clients send `X-Key-Id`, timestamp, nonce, and signature; the canonical request includes method, URI, `Content-Type`, and SHA-256 of the raw JSON body. The server manages key rotation, stores nonces atomically, sits behind a path-rewriting gateway, and enforces `orders:create` via Spring Security.

Implement:

1. An HMAC verifier reading secrets from a protected store while **never** logging secrets, key bytes, expected signatures, or full canonical requests.
2. `HmacSecurityAudit` using an allowlist (`event`, `request_id`, `route_template`, `reason_code`, `auth_outcome`) whose API never accepts raw headers/bodies/secrets.
3. Post-verification generation of `verified_key_tag` from the stored key ID using a dedicated logging key; prior to verification, log only credential presence/format.
4. Separation of authentication and authorization audits. Valid HMAC missing `orders:create` must return `403`, never logged as "bad credentials."
5. Audits of Spring MVC filters, WebFlux reactive pipelines, reverse proxies, and APMs to eliminate header/body dump paths.
6. Unit/integration tests with fake secrets and sentinels verifying captured logs across success, failure, replay, rotation, outage, and proxy canonical mismatch paths.
7. Low-cardinality metrics, log retention/access controls, and an incident playbook if a credential ever leaks to logs.
8. Proof that log sink failures or slowdowns never bypass HMAC/anti-replay and do not block the event loop.

**Completion Criteria:** No authentication, authorization, debug, exception, gateway, or observability path logs shared secrets, secret versions, expected signatures, or raw sensitive credentials; security events follow an allowlist and distinguish unverified from verified key IDs; canonicalization, timestamp/nonce, key rotation, and permission errors remain diagnosable via request IDs, reason codes, versions, and safe verified tags. Logging thus serves operations without undermining the HMAC mechanism protecting the API.
