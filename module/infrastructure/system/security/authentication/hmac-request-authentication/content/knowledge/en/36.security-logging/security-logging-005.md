# Never Log Secrets: Security Logging Principles for HMAC Authentication

## 1. Context and Lesson Objectives

In the **Security logging** chapter, the **Never Log Secrets** lesson focuses on producing logs sufficient for observability, investigation, and operations without exposing information that could be used to impersonate clients or leak business data. For the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, clients sign HTTP requests using **HMAC with a shared secret** over a **canonical request** containing the method, URI, headers, and/or body per contract. The backend verifies the signature, prevents replay via timestamp/nonce, supports key rotation, handles proxy/gateway modifications, and executes business logic only after both authentication and authorization.

A cryptographically sound HMAC design can still become insecure if a filter, framework, gateway, or APM system inadvertently logs the shared secret. Logs are typically shipped to centralized platforms, backed up, indexed, and displayed on dashboards; thus, sensitive material can be replicated across many locations and outlive a single HTTP request.

Lesson **objectives**:

- Identify exactly which data **must never be logged**, which may be logged conditionally, and which is safe to measure.
- Design an **allowlist-based event schema** for valid HMAC, bad signature, expired timestamp, replayed nonce, revoked key, insufficient permission, or replay store failure.
- Structure logging across Spring Security, Spring MVC, Spring WebFlux, reverse proxies/gateways, and monitoring without dumping bodies, authentication headers, or canonical requests.
- Write Java code that avoids leaks via `toString()`, exception messages, MDC, HTTP tracing, and `DEBUG`/`TRACE` log levels.
- Test that sensitive values **never appear in any controlled log output**, including error paths, prior to release.
- Understand how to respond if a secret has already leaked into logs: containment, revocation/rotation, and stored-data review.

## 2. Why Can Logs Become an Authentication Leak Channel?

HMAC lets the server verify that the sender knows the shared key and that the request was not tampered with across signed components. It **does not encrypt** the shared secret, nor does it teach logging frameworks which fields to hide. A seemingly convenient debug log line can turn into a credential copy or replayable request material.

Examples **never to use**:

```java
// WRONG: logs secret and client authentication material.
log.debug("HMAC secret={}, signature={}, request={}",
        sharedSecret, request.getHeader("X-Signature"), request);

// WRONG: canonical string may contain URI/query, headers, body,
// nonce, signature-related metadata, or business information.
log.trace("canonicalRequest={}", canonicalRequest);

// WRONG: body contains personal data, tokens, or payment details.
log.error("Authentication failed; body={}", requestBodyUtf8);

// WRONG: Throwable may contain request headers / credentials.
log.error("HMAC authentication failed", rawVerificationException);
```

Potential consequences include:

1. Anyone with read access to logs, backups, traces, or dashboards sees the active key and can forge new requests.
2. A logged signature alongside the request target, timestamp, nonce, and body can provide **replay** material within the server's acceptance window, particularly if replay protection fails or is not shared across nodes.
3. URI queries or JSON bodies inside canonical strings can contain PII, tokens, order IDs, tenant identifiers, or payment details.
4. Third-party log sinks become an extra copy of sensitive data outside the primary credential store's boundary.
5. Deleting a single log line does not purge copies in queues, indices, archives, exports, dashboard screenshots, or local machines of past viewers.

**Foundational Principle:** do not inspect verification steps by dumping all inputs; design **minimal observability events** indicating which conditions passed or failed. Pipeline filtering/masking is only a defense-in-depth layer, not a substitute for **never emitting sensitive data in the first place**.

## 3. Classifying Data Before Designing a Log Schema

Not every request field is secret in the same sense. Evaluate reusability, authorization constraints, and personal data.

| Data | Classification and Risk | Recommended Handling |
| --- | --- | --- |
| **HMAC shared secret**, decrypted keys, base64/hex secret representations | Credential authorizing request signing; exposure allows client impersonation. | **Never log**, not even a simple hash or partial prefix/suffix. |
| TLS private keys, secrets manager API credentials, internal privilege tokens | Credentials granting access beyond HMAC scope. | **Never log**; protect during loading, rotation, and configuration. |
| `Authorization`, `Cookie`, `Set-Cookie`, tokens in headers/queries | May hold bearer credentials, sessions, or sensitive data. | Do not log by default; never dump full headers. |
| Client-sent `X-Signature` or HMAC tag | Not the shared secret, yet usable with the original request for replay and correlation leakage. | Do not log raw value; log `signature_present=true/false` if needed. |
| Canonical request, string-to-sign, payload bytes | May include sensitive URI/query, headers/body, and replayable request parts. | Do not log raw content; use error codes and canonical version for diagnostics. |
| Raw JSON/body, multipart/files, request/response dumps | May contain PII, payment info, customer secrets. | Do not log by default; forbid body logging on authentication paths. |
| Full `X-Nonce` and `X-Timestamp` | Not secrets individually, yet combined with signed requests yield replay material and tracking trails. | Log check outcomes `freshness_status`/`replay_result`; avoid raw nonces. Timestamp may be logged bucketed/skew-grouped when needed. |
| `X-Key-Id`, client ID, tenant ID | Not necessarily secret, yet aid enumeration, user linkage, or tenant structure analysis. | Log only with clear audit/investigation purpose and access controls; consider pseudonymization. Never use as high-cardinality metric labels. |
| Raw URI/query, client IP, User-Agent, forwarded headers | May contain tokens/PII, attacker-controlled data, and log injection vectors. | Omit queries; prefer route templates/route IDs; bound and normalize allowed fields. |
| Event codes, outcomes, fixed reason codes, status codes, durations | Operational metadata with bounded value domains. | Safe to log/measure per published schema. |
| Correlation ID generated by trusted system | Joins events without raw requests. | Safe to log after verifying safe charset and bounded length; never treat as credential. |

**Do not "hash the secret and log the hash" by default.** If a secret has low entropy, an unkeyed hash enables dictionary attacks. Simple hashes of client IDs/PII can also be guessed if the domain is small. When a stable investigative reference is genuinely needed, generate a pseudonym using a **dedicated logging/tokenization key** with rotation and access controls. Never share the tokenization key with client HMAC secrets.

### Is Logging Full Signatures Different from Logging Secrets?

Yes. `X-Signature` is the MAC of one specific message; knowing only the signature generally does not suffice to sign a new request. Still, logging full signatures carries risk: if the request body, target, and timestamp/nonce are logged elsewhere, the pieces can be assembled for replay or analysis. Hence **still omit signatures** in routine authentication logs. Distinguish *insufficient to sign a new request* from *safe to distribute broadly*.

## 4. Designing HMAC Events with an Allowlist

A security logging event should answer concrete operational questions: which API area did the request target, which stage processed it, what was the outcome, which internal reason category applied, and was it an infrastructure failure?

Illustrative structured event sample:

```json
{
  "event": "hmac.authentication",
  "schema_version": 1,
  "request_id": "18df9b0c2b214e17a49e5d5c8672e781",
  "route_id": "partner_orders_create",
  "outcome": "REJECTED",
  "reason": "TIMESTAMP_EXPIRED",
  "http_status": 401,
  "stage": "AUTHENTICATION",
  "duration_ms": 12,
  "canonical_version": "HMAC-V1"
}
```

This example **omits** shared secrets, request bodies, signatures, raw timestamps/nonces, canonical strings, queries, full client IDs, and key IDs. `route_id` is a backend-configured identifier, not an arbitrary client-sent path. `request_id` comes from trusted ingress/backend, and `reason` comes from an internal enum.

### Recommended Schema

| Field | Valid Values | Purpose |
| --- | --- | --- |
| `event` | `hmac.authentication`, `hmac.authorization`, `hmac.infrastructure` | Identifies event type. |
| `schema_version` | Integer version | Helps dashboards adapt when schemas evolve. |
| `request_id` | Format-bounded random ID from trusted system | Joins logs across hops. |
| `route_id` | Allowlisted internal route name | Identifies API scope without raw URLs. |
| `stage` | `PARSE`, `KEY_LOOKUP`, `VERIFY`, `REPLAY`, `AUTHORIZATION` | Stage where processing ended or failed. |
| `outcome` | `ACCEPTED`, `REJECTED`, `ERROR` | Processing outcome. |
| `reason` | Bounded internal reason enum | Aggregates incidents without logging input values. |
| `http_status` | `200`, `201`, `401`, `403`, `413`, `503` ... | Tracks HTTP results. |
| `duration_ms` | Bounded non-negative number | Measures verifier performance. |
| `canonical_version` | Allowlisted value such as `HMAC-V1` | Diagnoses mismatches during signing contract migrations. |

Conditionally addable fields: node identifier, deployment region, key status category (e.g., `ACTIVE`, `VERIFY_ONLY`), pseudonymized partner API name, or skew bucket such as `PAST_GT_5M`. Each addition needs a **clear use case, retention period, and access policy**; do not dump every piece of metadata merely because it is available.

Note that `canonical_version` must come strictly from server-supported values; never log arbitrary unrecognized version strings sent by clients. Especially avoid catch-all fields like `additional_context` or `raw_details`, which routinely turn into uncontrolled dumps of request headers or bodies.

## 5. Separating Authentication, Authorization, and Infrastructure Logs

The table below illustrates how to emit internal events while keeping HTTP client responses consistent.

| Event | Internal Reason | Stage | Suggested Response |
| --- | --- | --- | --- |
| Missing `X-Signature` or required HMAC field | `MISSING_CREDENTIAL` | `PARSE` | `401 Unauthorized` |
| MAC mismatches canonical request | `SIGNATURE_INVALID` | `VERIFY` | `401 Unauthorized` |
| Timestamp malformed/too old/too far in future | `TIMESTAMP_MALFORMED`/`TIMESTAMP_EXPIRED`/`TIMESTAMP_FUTURE` | `PARSE` or `VERIFY` | `401` per API's HMAC scheme |
| Nonce already exists | `NONCE_REPLAY` | `REPLAY` | `401 Unauthorized` |
| Key revoked/expired | `KEY_NOT_ACCEPTED` | `KEY_LOOKUP` | `401 Unauthorized` |
| Signature and freshness valid | `AUTHENTICATED` | `VERIFY` | Proceed to authorization. |
| Authenticated principal lacks authority | `ACCESS_DENIED` | `AUTHORIZATION` | `403 Forbidden` |
| Nonce/credential store outage | `REPLAY_STORE_UNAVAILABLE` / `CREDENTIAL_STORE_UNAVAILABLE` | `REPLAY`/`KEY_LOOKUP` | Fail closed, possibly `503` per contract |
| Proxy rewrote raw URI/body away from contract | `CANONICAL_MISMATCH` when reliably classifiable | `VERIFY` | Authentication failure; investigate route/config |
| Body exceeds limit | `BODY_TOO_LARGE` | `PARSE` or gateway | `413 Content Too Large` |

**Internal classifications are not public messages.** Responses may use a generic `AUTHENTICATION_FAILED` error across credential errors to prevent enumeration via detailed reasons. If an API returns `401` for a custom HMAC scheme, document the HTTP challenge/`WWW-Authenticate` contract explicitly; do not imply it is a standard scheme unless defined. Never return `403` before authentication succeeds.

In security logging, an expected failure like `SIGNATURE_INVALID` rarely needs a stack trace or `ERROR` level. Unbounded logging per attack request can fill disks and spike operational costs. Aggregate counters by reason, rate-limit detailed event writes, and retain essential audit events per risk policy.

## 6. Java Example: Logging Fixed Reasons Without Logging the Request

The sample below uses Java, SLF4J, and enums. It illustrates code applied at the HMAC verifier or its wrapper; `requestId` must be **generated at trusted ingress** and `routeId` must come from server configuration. Never pass raw headers, request objects, canonical strings, or exceptions holding sensitive data into the logger API.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

enum HmacFailureReason {
    MISSING_CREDENTIAL,
    TIMESTAMP_MALFORMED,
    TIMESTAMP_EXPIRED,
    TIMESTAMP_FUTURE,
    SIGNATURE_INVALID,
    NONCE_REPLAY,
    KEY_NOT_ACCEPTED,
    REPLAY_STORE_UNAVAILABLE,
    CREDENTIAL_STORE_UNAVAILABLE
}

final class HmacAuditLogger {
    private static final Logger LOG =
        LoggerFactory.getLogger(HmacAuditLogger.class);

    private static final String ROUTE_ID = "partner_orders_create";

    void authenticationRejected(
            String serverGeneratedRequestId,
            HmacFailureReason reason) {

        // serverGeneratedRequestId must come from a trusted mechanism,
        // with length/charset bounds, never copied from arbitrary headers.
        LOG.warn(
            "event=hmac.authentication route_id={} request_id={} "
            + "outcome=REJECTED reason={}",
            ROUTE_ID,
            serverGeneratedRequestId,
            reason.name()
        );
    }

    void authenticationAccepted(String serverGeneratedRequestId) {
        LOG.info(
            "event=hmac.authentication route_id={} request_id={} "
            + "outcome=ACCEPTED",
            ROUTE_ID,
            serverGeneratedRequestId
        );
    }
}
```

Example usage after the verifier returns a verdict:

```java
try {
    AuthenticatedClient principal = verifier.verify(request);
    audit.authenticationAccepted(serverGeneratedRequestId);
    // Use verified principal to build Authentication
    // or Reactive Authentication; authorization runs next.
} catch (HmacRejectedException rejected) {
    // Verifier-supplied enum classification; do not log rejected
    // or rejected.getMessage() if it may carry request data.
    audit.authenticationRejected(
        serverGeneratedRequestId,
        rejected.reason());
    throw new BadCredentialsException("Invalid HMAC request");
}
```

`AuthenticatedClient`, `HmacRejectedException`, `verifier`, and `request` are **application-defined** types/parameters. When `HmacRejectedException` carries `REPLAY_STORE_UNAVAILABLE` or `CREDENTIAL_STORE_UNAVAILABLE`, route it to a **fail-closed** infrastructure error flow rather than turning every failure into `BadCredentialsException`/`401`; the snippet above shows expected credential errors only. In production, separate error enums and infrastructure exceptions cleanly by design.

### Avoiding Leaks Through `toString()` and Exceptions

Even a single-argument log call can leak sensitive data through object interpolation:

```java
// WRONG: Credential.toString() may contain secret/key material.
log.debug("Loaded credential: {}", credential);

// WRONG: request toString() may include headers/body.
log.warn("Bad signed request {}", signedRequest);

// WRONG: e.getMessage() may interpolate raw headers or expected signature.
log.warn("HMAC rejected: {}", exception.getMessage());

// WRONG: stack trace may carry sensitive exception messages.
log.error("Verification exception", exception);
```

Providing safe `toString()` implementations on DTOs is good defense in depth, but **cannot replace** an allowlisted logging API. Exceptions from libraries, HTTP clients, JSON codecs, or legacy code may include unexpected input values. When stack traces are needed for **unexpected** errors, audit the exception source, classify the error, emit an incident ID, and ensure sensitive messages stay out of centralized logs. When deep investigation data is needed, use an authorized sensitive-data workflow instead of dumping to routine logs.

### Not Every Successful Authentication Must Be Logged

High-throughput APIs may need only aggregate success/failure metrics plus detailed logs for operational errors or policy-mandated audits. An application can generate millions of `ACCEPTED` events per hour. Event design must weigh cost, investigative value, and log-flooding abuse potential; never equate log volume with security strength.

## 7. Where Logging Fits in the HMAC and Spring Security Flow

Typical request verification flow:

```mermaid
flowchart TD
    R["HTTP request at gateway/backend"] --> I["Attach system-generated request_id"]
    I --> F["Spring Security HMAC filter / WebFilter"]
    F --> P["Validate header format/bounds"]
    P --> K["Look up key within client/tenant scope"]
    K --> C["Build canonical request: method, URI, headers, body digest"]
    C --> M["Check HMAC, timestamp"]
    M --> N["Atomic nonce replay guard"]
    N --> A["Create authenticated principal"]
    A --> Z["Authorization by route/authority"]
    Z --> B["Business Controller/Handler"]

    P -.-> E["Safe audit: outcome + enum reason + request_id"]
    K -.-> E
    M -.-> E
    N -.-> E
    Z -.-> E
```

**Never pass data from `C` (canonical string, raw headers, body, shared secret) directly to `E` (audit logger).** Every event-emitting branch forwards only reason codes, route categories, and controlled correlation IDs.

In **Spring MVC/Servlet**, the HMAC filter can sit in `SecurityFilterChain` before `AuthorizationFilter`. If the filter throws `AuthenticationException` and relies on `ExceptionTranslationFilter`, it must sit downstream where that translator wraps it, or else invoke `AuthenticationEntryPoint` directly. Logs from `OncePerRequestFilter`, `HandlerInterceptor`, exception handlers, and HTTP request logging must all obey the same policy; controllers must not dump authenticated requests.

In **Spring WebFlux**, reactive filters use `SecurityWebFilterChain` and identity propagates via `ReactiveSecurityContextHolder`/Reactor Context. **ThreadLocal-based SLF4J MDC does not automatically cross every reactive operator/thread.** If correlation IDs are needed, carry them in reactive/observability context with an explicit MDC bridge and cleanup; never use a `static` map or assume MDC on the request thread remains on worker threads. Also avoid logging `Flux<DataBuffer>` or enabling wiretap that logs plaintext bodies.

### Authorization Denial Differs from Authentication Failure

A request with a valid MAC but insufficient authority needs an `hmac.authorization` / `ACCESS_DENIED` event, typically returning `403`. It is **not** `SIGNATURE_INVALID` and never justifies logging secrets or re-signing requests for "debugging." Clean classification lets dashboards distinguish signature attacks, client clock skew, expired keys, and misconfigured service permissions.

## 8. Leak Vectors Outside Java Application Code

In practice, secrets can be logged even when `HmacAuditLogger` is completely clean. Audit these collection points:

| Collection Point | Common Risk | Mitigation |
| --- | --- | --- |
| Reverse proxy / API gateway access log | Logs full `$request` or `$request_uri` including tokenized queries; debug logs headers/bodies. | Use allowlist log formats omitting query/headers/body; restrict log config permissions. |
| Gateway error log / WAF | Debug rules save rejected requests verbatim. | Disable or scrub payload capture; enforce RBAC and WAF policy controls. |
| Spring Security DEBUG/TRACE | Increases auth/HTTP routing log verbosity; custom code logs `Authentication` or exceptions. | Enable only under strict control; never invoke `toString()` on credentials or requests. |
| Spring `CommonsRequestLoggingFilter` | Depending on flags, logs query strings, headers, and payloads. | Never enable full request logging on HMAC APIs; audit `includeHeaders`/`includePayload`/`includeQueryString`. |
| WebFlux/Reactor Netty HTTP wiretap | Records frame data or plaintext HTTP when verbose modes are active. | Disable payload wiretaps in sensitive environments; verify logging levels and formats. |
| `WebClient`/`RestTemplate` interceptors | Log outbound headers, URL queries, tokens, or bodies; retries duplicate signed request logs. | Use allowlisted interceptors; never dump complete requests/responses. |
| Exception handlers / APM tracing | Auto-captures exception messages, attributes, headers, URLs, or HTTP bodies. | Configure global denylists and span-attribute allowlists; verify actual agent behavior. |
| Actuator / diagnostics / heap/thread dumps | Can expose environments, configs, or in-memory secret objects when captured. | Restrict endpoints and access; enforce redaction and dedicated dump procedures. |
| CI/CD, shell, support tickets, chat | `curl -v`, environment dumps, startup logs, error screenshots. | Never print keys or credentialed commands; use secret managers, mask job logs, restrict sharing. |
| Centralized log storage | Indexing, backups, exports, and analytics replicate unsafe events. | Minimize data at source, encrypt at rest/in transit, enforce RBAC, retention, and viewer auditing. |

Some components leak **only when debug/capture flags are enabled**; never assume they never log secrets. Always verify configuration, run tests with synthetic data, and inspect what fields reach the final sink.

### NGINX: Avoiding `$request` and Raw Queries in Access Logs

Minimal gateway logging configuration example (adjust for your environment):

```nginx
http {
    log_format auth_safe escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"method":"$request_method",'
        '"status":$status,'
        '"upstream_status":"$upstream_status",'
        '"duration_s":"$request_time"}';

    server {
        listen 443 ssl;
        server_name api.example.test;

        # Actual certificate/TLS/routing settings omitted.
        access_log /var/log/nginx/hmac-access.log auth_safe;

        location /api/ {
            proxy_set_header X-Correlation-ID $request_id;
            proxy_pass https://backend.internal.example.test;
        }
    }
}
```

In this example, `$request_id` is generated by NGINX at the gateway, while the backend must trust correlation headers only from controlled proxies and strip client-spoofed values. `$upstream_status` is quoted because it can hold `-` or comma-separated statuses on retries. The config omits `$request`, `$request_uri`, `$args`, full `$http_authorization`, `$http_x_signature`, and bodies.

Omitting the URI **reduces per-endpoint granularity**; compensate by emitting a server-side `route_id` or aggregating metrics by route template where the backend knows the pattern. **Never add `$uri` by default** if paths can contain phone numbers, emails, order IDs, access tokens, or sensitive data.

### TLS Termination Does Not Make Secrets Safe to Log

When TLS terminates at a gateway, the gateway sees plaintext HTTP. An encrypted client-gateway connection does not prevent gateways, WAF plugins, or edge observability from logging headers/bodies. If the gateway opens a fresh TLS/mTLS connection to the backend, protect **logs on both hops**. Never equate "encrypted packets on the wire" with "HTTP records scrubbed before storage."

## 9. Canonical Requests and Body Digests: How to Debug Safely?

When client and server disagree on canonicalization, operators often want to print the entire string-to-sign to diff it. For HMAC requests, the canonical string can contain raw URI/query, identifiers, signed headers, and body digests. Printing the raw canonical string bypasses every logging control.

Lower-risk approach:

1. **Log the canonicalization version** supported by the server, e.g., `HMAC-V1`.
2. **Log names of signed component groups** from a fixed list such as `method`, `path`, `content-type`, `timestamp`, `nonce`, `body_digest`, without real values.
3. **Log mismatch categories** identified by trusted logic, e.g., `UNSUPPORTED_CANONICAL_VERSION`, `DUPLICATE_SIGNED_HEADER`, `INVALID_CONTENT_TYPE_FORMAT`, or `SIGNATURE_INVALID`.
4. **Measure body length** in buckets instead of logging full payloads; omit body hashes unless strictly required.
5. For vector comparisons, use **fixed synthetic payloads** in development, never real production canonical requests.
6. For proxy-induced mismatches, inspect rewrite configs and send synthetic signed requests through the same gateway; never turn on raw header/body capture on customer traffic.

**Body SHA-256 can be sensitive.** Although digests do not directly invert arbitrary inputs, anyone with a candidate list can test guessable payloads—especially small, structured, or low-entropy domains. Never make `body_sha256` a default field on every event.

### Request-Target and Query Strings

If the signed URI is `/api/orders?token=...`, never print `request.getRequestURI() + "?" + request.getQueryString()`. A safer option maps to a programmatic route code like `partner_orders_create` and logs `method=POST` if useful and non-sensitive.

Never use `X-Forwarded-Uri`, `X-Original-URI`, or `Forwarded` as sources for a "safe route" if clients can supply those headers. Routing and logging must rely on values established by trusted gateways/backends.

## 10. Correlation IDs, MDC, and Trusted Data Principles

Correlation IDs join logs across gateway, HMAC verifier, replay store, and handler without dumping requests:

```text
gateway   request_id=18df... route=partner_orders_create status=401
backend   request_id=18df... event=hmac.authentication reason=NONCE_REPLAY
metrics   hmac_auth_failure_total{reason="NONCE_REPLAY",route="partner_orders_create"}
```

These lines illustrate abbreviated ID representation, not a mandatory parser format. A complete `request_id` should follow a bounded format (e.g., UUID or 32 hex chars) generated by a trusted system. If clients send `X-Request-ID`, decide which sources to trust, enforce length/charset bounds, or mint a fresh ID at the edge. Never log unbounded values containing newlines or control characters.

Example generating an ID at the application layer when no trusted ingress exists:

```java
String requestId = UUID.randomUUID().toString();
// Pass this ID to the appropriate logger/correlation context.
// Never reuse arbitrary client-supplied headers as trusted IDs.
```

In Spring MVC, `MDC.put("request_id", requestId)` with `MDC.remove("request_id")` in `finally` works well for synchronous flows. When handing off to async executors, MDC does not automatically propagate to all tasks; configure explicit propagation.

In WebFlux, Reactor can switch threads; calling `MDC.put` outside the reactive chain does not ensure every subscriber log shares the ID. Use Reactor Context and your observability stack's context propagation with an explicit bridge. Test correlation and cleanup across success, error, and cancel paths so IDs never mix between requests.

**Never put credentials into MDC**, because log patterns like `%X` can print the entire map on every log line. Putting a signature or secret into MDC once can replicate it thousands of times across framework logs.

## 11. Metrics Differ from Logs: Never Create Unbounded-Cardinality Labels

Metrics effectively track invalid signatures, clock skew, replays, or nonce store errors. Yet putting raw nonces, client IDs, key IDs, signatures, or request IDs into metric labels spawns unbounded time series, increases storage costs, and leaks metadata.

Example **to avoid**:

```text
hmac_verify_failed_total{nonce="5c650...",signature="abc...",client_id="partner-a"} 1
```

Better example:

```text
hmac_authentication_total{route="partner_orders_create",outcome="rejected",reason="signature_invalid"} 124
hmac_authentication_total{route="partner_orders_create",outcome="rejected",reason="timestamp_expired"} 17
hmac_authentication_total{route="partner_orders_create",outcome="rejected",reason="nonce_replay"} 4
hmac_authentication_total{route="partner_orders_create",outcome="error",reason="replay_store_unavailable"} 2
```

Numbers are illustrative. `route` and `reason` must come from published value sets. For verifier latency, use histograms over bounded route/stage dimensions; when an incident requires analyzing a specific tenant, use an access-controlled audit tool rather than inserting tenant ID into metric labels.

### Handling High-Risk Events

Not every failure warrants the same alerting severity:

| Event | Appropriate Observability |
| --- | --- |
| Isolated invalid signature | Counter by reason, optionally rate-limited `WARN` event. |
| Sudden spike in invalid signatures | Threshold/rate alert combining route and sanitized trusted source. |
| Frequent expired timestamps for a client group | Monitor skew buckets, clock health, and traffic latency. |
| Rising nonce replays | Security audit, verify store atomicity and retry policies; threshold alert. |
| Revoked key still being used | Audit credential lifecycle via access-restricted internal ID; never log key material. |
| Replay store failing or unable to fail closed | Infrastructure error metric, high-priority alert, verify rejection policy. |
| Valid HMAC but insufficient authority | Authorization event, `ACCESS_DENIED` reason, policy review. |

Never use attacker-controlled headers as metric labels or alert values. If studying malicious traffic sources is necessary, capture conditionally in an isolated, access-controlled investigative system per policy rather than duplicating all traffic into main logs.

## 12. Testing to Prove Secrets Never Leak

Code reviews searching for `log.debug` are necessary but insufficient. Leaks can come from libraries, exceptions, proxies, APMs, or future config changes. Tests should use easily identifiable **synthetic canary data** and inspect every sink observable by the test harness.

### 12.1. Test Matrix

| Scenario | Canary / Input | Assertion |
| --- | --- | --- |
| Valid HMAC | Fake secret, fake signature/nonce, JSON body containing canary | Success event omits secret/signature/body/nonce. |
| Invalid signature | Flip one byte in signature or body | Log contains only `SIGNATURE_INVALID` enum and allowlisted metadata. |
| Missing/expired timestamp | Header with canary string or stale timestamp | Raw `X-Timestamp` not logged; matching classification code present. |
| Replayed nonce | Deliberately resend signed request | `NONCE_REPLAY` event omits original nonce. |
| Revoked key | Test fixture `keyId` of a revoked key | Secret/key object not logged; key state audited per policy. |
| Replay store exception | Test exception whose message carries canary | Raw message/stack trace with canary not printed. |
| Malformed body parse | JSON with canary string in sensitive field | Error handler/decoder does not log raw body. |
| Header with newline/control chars | Input crafted to break log format | Raw header omitted; no forged log lines injected. |
| Request traverses gateway | URL query/headers contain canary | Access/error logs omit query/signature/secret. |
| WebFlux DEBUG/wiretap | Synthetic payload and headers | Trace payload capture disabled or omits sensitive data. |
| CI startup/config | Test secret from environment | No environment dump or secret config printed to job logs. |

### 12.2. Unit Test Example for Logger API

Skeleton test using Logback Classic, JUnit 5, and AssertJ. It tests **only `HmacAuditLogger` itself**; proving the whole application and gateway are safe also requires integration tests against real sinks.

```java
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

import static org.assertj.core.api.Assertions.assertThat;

class HmacAuditLoggerTest {

    @Test
    void rejectedHmacDoesNotEmitRequestSecrets() {
        var logger = (ch.qos.logback.classic.Logger)
            LoggerFactory.getLogger(HmacAuditLogger.class);

        var appender = new ListAppender<ILoggingEvent>();
        appender.start();
        logger.addAppender(appender);

        try {
            String requestId =
                "18df9b0c2b214e17a49e5d5c8672e781";
            String sentinelSecret = "TEST_SECRET_NEVER_LOG_8f24";
            String sentinelSignature = "TEST_SIGNATURE_NEVER_LOG_8f24";
            String sentinelNonce = "TEST_NONCE_NEVER_LOG_8f24";

            new HmacAuditLogger().authenticationRejected(
                requestId, HmacFailureReason.SIGNATURE_INVALID);

            String logged = appender.list.stream()
                .map(ILoggingEvent::getFormattedMessage)
                .reduce("", (a, b) -> a + "\n" + b);

            assertThat(logged)
                .contains("SIGNATURE_INVALID")
                .contains("hmac.authentication")
                .doesNotContain(
                    sentinelSecret, sentinelSignature, sentinelNonce);
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
```

This test confirms the logger relies only on the enum and fixture request ID; because the canaries **never entered the request/verifier path**, it is **insufficient** to catch leaks in other layers. End-to-end tests must configure a fake secret, send canary-laden requests through Spring Security, exercise both success and failure, and inspect logs across all relevant appenders/sinks. For gateways, inspect test-environment access/error logs or route to a test log sink.

### 12.3. End-to-End Canary Integration Testing

Concrete workflow:

1. Provision a fake HMAC key with an unmistakable marker such as `TEST_SHARED_SECRET_DO_NOT_LOG_...` in the test environment's credential repository.
2. Send signed requests whose bodies, URI queries, and headers carry distinct canaries, ensuring each canary identifies its origin.
3. Execute valid requests, invalid-signature requests, out-of-window timestamps, replays, and simulated infrastructure errors.
4. Collect logs from the application, Spring Security/filters, HTTP server/client, proxy/gateway, and APM exporter under test control.
5. Assert **zero occurrences of any canary** in formatted messages, structured attributes, exception details, context maps, and storage sinks.
6. Assert **presence of allowed metadata**: request ID, route ID, outcome, reason enum, and status so observability remains intact.
7. Re-run tests in a production-like environment whenever frameworks, instrumentation, debug configs, or vendor agents change.

Do not check only for a short secret prefix: if a sink encodes in Base64/hex, truncates strings, or JSON-escapes characters, assert against those encoded variants as well. Never turn testing into an excuse to store or circulate real secrets—canaries must always be synthetic and unprivileged in production.

## 13. Securing Log Storage and Data Lifecycles

Preventing secrets from being logged is the first step; even a safe schema holds sensitive operational metadata such as request IDs, pseudonymized internal identifiers, and access-failure histories. Therefore:

- Use TLS to ship logs/traces/metrics to collectors, verifying collector endpoints and credentials.
- Encrypt data at rest, segregate read and write permissions, apply least privilege, and audit access/exports.
- Enforce minimal retention aligned with investigative needs, legal mandates, and replay windows; purge indices/backups under controlled workflows.
- Restrict queries or exports capable of correlating multiple events to infer a client's or tenant's behavior.
- Govern schema versions and review every newly added log field.
- Apply sampling/rate limiting for repetitive auth failures so attackers cannot induce log-flooding outages.
- Protect against pipeline failures: applications must not lose security merely because a logger/collector is down. Where strict auditing is mandatory, define fail-safe/fail-closed behavior explicitly in architecture.
- Audit backups, dead-letter queues, debug captures, and dashboards, as copies there may outlive primary log index retention.

## 14. What to Do If a Secret Was Already Logged

Treat it as a **potential credential exposure incident**. Simply deleting a few log lines and keeping the old key is rarely enough because you cannot guarantee nobody viewed or exported the records.

Recommended response procedure:

1. **Stop ongoing leakage:** disable the leaking logger/capture across app, proxy, agent, or CI job; review and test the fix.
2. **Assess impact:** identify secret type, client/tenant, key ID/version, exposure window, and all affected log sinks, indices, backups, and accessors.
3. **Revoke or rotate:** revoke/rotate the exposed HMAC shared secret per credential lifecycle, prioritizing active keys. If a transition window is unavoidable to preserve availability, assess forgery risk and apply compensating controls.
4. **Investigate abuse:** search for anomalous requests, key usage, nonce replays, business impact, and accessed data during the exposure window—without logging secrets again during investigation.
5. **Purge/contain leaked records:** coordinate with sink, index, archive, backup, export, and vendor administrators per retention procedures; document practical deletion limits.
6. **Restore controls:** enforce allowlist logging, run end-to-end canary tests, tighten access controls, and add alerts for new capture sources.
7. **Document and notify:** follow incident response policies and applicable legal obligations using descriptions free of credentials.

If a secret was exposed and could have been used to sign requests, **never assume timestamp/nonce protections compensate for key exposure**. Anyone holding the key can sign fresh requests with fresh timestamps and nonces. Rotation/revocation and access investigation are decisive.

## 15. Common Pitfalls

| Pitfall | Why It Is Dangerous | Remedy |
| --- | --- | --- |
| Logging shared secrets or secret fingerprints | Directly enables forgery or aids key guessing. | Never log secrets or hashes of secrets; use key status enums. |
| Logging raw `X-Signature` for HMAC comparison | Can be combined with logged request parts for replay. | Log only `SIGNATURE_INVALID`, canonical version, and stage. |
| Logging canonical request on 401 | May contain sensitive URI/query, body digest, and headers. | Use synthetic test vectors and allowlist metadata. |
| Enabling `CommonsRequestLoggingFilter` with payloads and headers | Dumps every request in middleware prior to verifier. | Disable payload/header capture on HMAC APIs. |
| Masking only in Elasticsearch/dashboards | Raw data may linger in streams, indices, and backups. | Minimize data at source; treat collector masking as secondary. |
| Using `log.error("...", ex)` with credential-bearing exceptions | Stack traces/messages can expose inputs and keys. | Log enums for expected errors; handle unexpected ones via safe incident flows. |
| Putting `X-Nonce` or `X-Key-Id` in metric labels | High cardinality and metadata leakage. | Use bounded counters by reason and route. |
| Putting all headers into MDC/trace attributes | Prints across every single log line. | Allowlist only request ID, route ID, stage, and outcome. |
| Trusting client-supplied request ID or original URI | Log injection, correlation spoofing, misleading diagnostics. | Mint/validate at ingress and trust only verified proxy boundaries. |
| Checking logs only at Spring controllers | Gateways, reactive transport, error handlers, and APMs can still leak. | Run end-to-end tests from edge to sink. |
| Disabling all logging out of fear of leaking secrets | Blinds operations to attacks, replays, and outages. | Emit safe structured events and bounded metrics. |
| Retaining old secrets after finding them in logs | Anyone with log access can forge new requests. | Execute incident response, revoke/rotate, and investigate. |

## 16. Pre-Deployment Review Checklist

- [ ] Shared secrets, TLS private keys, tokens, signatures, and bodies are never passed to loggers on any branch.
- [ ] Canonical strings, raw URIs/queries, and full headers are absent from error/debug logs.
- [ ] Audit schema uses allowlisted fields and bounded reason enums; no arbitrary raw messages/details.
- [ ] Client/key/tenant IDs are logged only with valid audit purpose and access control; metrics omit high-cardinality IDs.
- [ ] Request IDs are generated/validated by trusted components and contain no control characters.
- [ ] Spring MVC logging filters, exception handlers, Spring WebFlux wiretap, HTTP client logging, and APM agents have been audited.
- [ ] Gateway access/error logs omit raw queries, signatures, authorization headers, and bodies.
- [ ] HMAC verification, timestamp/nonce, replay protection, key rotation, and authorization use distinct internal reason codes without exposing credentials in public responses.
- [ ] When replay/credential stores fail, the API fails closed per policy and logs infrastructure errors without sensitive data.
- [ ] Logger unit tests and synthetic canary integration tests confirm zero sensitive data reaches sinks.
- [ ] Log sinks enforce TLS, RBAC, retention, auditing, and incident handling procedures.
- [ ] A documented revoke/rotate runbook exists if a secret ever appears in logs.

## 17. Self-Assessment Questions

1. Why is `X-Signature` not a shared secret yet still unsuitable to log in full?
2. A canonical request contains method, URI, query, headers, and body digest. What sensitive data could leak if the full canonical string is logged?
3. Why can't regex redaction at a log collector replace allowlist logging right inside the filter?
4. In Spring MVC, which components outside `HmacAuthenticationFilter` might inadvertently log bodies or headers?
5. In WebFlux, why does putting a request ID into MDC at the start of a request fail to guarantee every reactive step carries the right ID?
6. Which fields make safe metric labels for nonce replay failures, and why are raw nonces/key IDs unsuitable?
7. Why should you avoid `log.error("Verification failed", exception)` when library exceptions might contain credential data?
8. Why can gateway logs post-TLS termination contain plaintext even though network hops use HTTPS/mTLS?
9. Are canary unit tests on the logger alone enough to prove the entire pipeline leaks no secrets? What additional checks are required?
10. If a shared secret was logged over several days, what actions are needed beyond deleting log records?
11. When HMAC is valid but the client lacks authority, should an authentication event or authorization event be emitted?
12. When a gateway alters path/query causing a MAC mismatch, how can you diagnose it effectively without dumping real requests?

**Key Takeaway:** HMAC logging must protect **all authentication material and potentially sensitive request data**, from clients and TLS gateways through Spring Security, HTTP codecs, APMs, and log sinks. Log **structured events with allowlisted fields** (route ID, trusted correlation ID, outcome, reason enum, HTTP status, latency) while keeping shared secrets, signatures, canonical requests, nonces, and bodies out of logs. Safe observability, canary testing, and key rotation procedures on leaks preserve both operational visibility and security boundaries.
