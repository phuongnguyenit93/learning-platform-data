# HMAC Anti-Pattern: Logging Signatures — Writing Signatures to Logs and Its Security Consequences

## 1. Context and Objectives

The `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module teaches HTTP request authentication using HMAC with a **shared secret** and a **canonical request** covering method, URI, headers, and/or body per the signing contract; learners practice signature verification, timestamp/nonce replay protection, key rotation management, proxy/gateway testing, and separating authentication from authorization.

During implementation, troubleshooting `INVALID_SIGNATURE` errors is a real operational need. Consequently, developers sometimes add a log statement:

```java
// WRONG: anti-pattern example. Never use in production.
log.warn("HMAC failed: providedSignature={}, expectedSignature={}",
         suppliedSignature, expectedSignature);
```

Or enable dumping all headers:

```text
POST /v1/payments HTTP/1.1
X-Client-Id: merchant-a
X-Key-Id: key-2026-11
X-Timestamp: <timestamp>
X-Nonce: <nonce>
X-Signature: hmac-sha256=<full-mac-hex>       <-- should not be logged
Content-Type: application/json
```

**The "log signature" anti-pattern** is writing **full HMAC signature values** (either client-supplied or server-computed) into application logs, access logs, audit logs, traces, APM, error reports, SIEM, tickets, or routine debug artifacts. When the canonical string or raw body is also logged alongside the MAC, risk increases further because logs inadvertently become replayable copies of authenticated requests.

**Lesson objectives:** identify signature leakage paths; understand the exact risk based on HMAC's capabilities; design allowlist-based logging using outcome codes instead of secrets; inspect Spring Servlet/WebFlux, gateways/proxies, and telemetry; and establish an incident response playbook when signatures are discovered in logs.

## 2. Is a Signature the Same as a Shared Secret?

**No.** Three categories of data must be distinguished:

| Data | Meaning | Should it go into normal logs? |
|---|---|---|
| **Shared secret / HMAC key** | Secret key used to generate valid MACs for many distinct requests within the credential's permissions. | **Absolutely not.** Key exposure allows forging new signatures until revoked. |
| **HMAC signature / MAC** | Cryptographic output bound to **one specific canonical message** and corresponding key. | **Do not log full value.** Insufficient to forge MACs for arbitrary requests, yet can aid replaying that signed request if other conditions allow. |
| **Canonical request, raw body, signed headers** | Signing inputs, which may contain endpoints, queries, tenants, PII, business payloads, timestamps/nonces. | Log only controlled metadata; avoid raw canonical strings/bodies and sensitive fields. |

A valid HMAC value **does not directly reveal the key**, nor does it **allow deriving MACs for new payloads** when using a strong algorithm and key. Nevertheless, a signature can become a **reusable authentication artifact** for *that exact request*—for example, if an attacker also obtains the method, raw URI, headers, and body and replays them before the timestamp window expires.

Conditions determining whether replay succeeds or fails:

- **No nonce check:** anyone with a copy of the request, signature, and unexpired timestamp can replay the request; impact depends on endpoint semantics and idempotency.
- **Atomic, properly scoped shared nonce store:** a request already received and marked used will not be accepted a second time within its validity window; logging the signature does not easily lead to successful replay. However, if there is a **race**, regional store split, bad TTL, or another verifier lacking nonce checks, risk persists.
- **Only the signature is logged without request/canonical data:** direct abuse potential is significantly lower; never claim that knowing only the MAC allows signing arbitrary requests. Remaining risks include unnecessarily spreading authentication artifacts, correlation with other sources, and compounding impact if logs are later paired with request dumps.
- **Revoked key:** even a mathematically valid MAC must be rejected based on credential state; it is never automatically accepted merely because the signature matches.

**Practical rule:** a signature is *contextually sensitive authentication data*, not a globally reusable password. Never log it simply because "HMAC is a hash so it's safe." Calling something a "hash" does not render an authentication artifact harmless.

## 3. Why Logging Expands the Attack Surface

In production systems, application logs are routinely replicated to log collectors, dashboards, SIEMs, cold storage, support tickets, crash reports, APMs, and staging environments for investigation. Read permissions on those destinations are often far broader than permission to invoke HMAC-signed APIs.

```mermaid
flowchart LR
    C[Client sends HMAC request] --> G[Gateway / reverse proxy]
    G --> A[Spring Security verifier]
    A --> B[Business API]
    G -. debug / access log .-> L[Log collector]
    A -. logger / trace .-> L
    B -. exception / request dump .-> L
    L --> S[SIEM / APM / support ticket]
    S --> U[Authorized or unauthorized readers]
```

Common leakage paths:

1. **Request header logging:** `Authorization: HMAC ...`, `X-Signature`, `X-Hmac-Signature`, or custom headers appearing in access logs, debug dumps, HTTP client interceptors, or proxies/WAFs.
2. **Signature comparison logging:** logging both `expectedMac` and `receivedMac` to "compare them quickly." This is an especially dangerous anti-pattern because it exposes **the valid server-computed MAC** even when the client sent a wrong signature.
3. **Canonical request logging:** recording raw method, URI, signed headers, and body to troubleshoot byte-level mismatches; this can expose sensitive payloads. When paired with the MAC and timestamp/nonce, it forms a nearly complete replay bundle.
4. **Object logging:** `request.toString()`, header maps, DTOs, or exceptions holding authentication objects. Lombok `@Data`/`@ToString` or default record `toString()` can automatically print `signature`/`secret` fields when objects are logged.
5. **Metrics/traces:** putting signatures into Prometheus tags, span attributes, baggage, MDC, or URLs/queries causes leaks and **extreme cardinality**.
6. **Gateways ahead of the application:** even if Spring redacts headers, NGINX, ingress, CDNs, service meshes, or API gateways can capture intact headers. Redaction in only one place is insufficient.
7. **Forgotten temporary debug flags:** a "log full request for 10 minutes" flag left enabled, or rolled out broadly during a `401` spike, leaving trace files lingering longer than intended.
8. **Platforms outside direct control:** third-party APMs, technical support portals, CI artifacts, repositories holding production fixtures, dashboard screenshots, or chat/tickets with pasted logs.

The risk is **not limited to replay**. Over-logging increases compliance burden, widens incident notification scope, scatters customer data, concentrates sensitive artifacts in logs, and amplifies blast radius if log storage or access keys are compromised.

## 4. Flawed Code Patterns and Root Causes

### 4.1. Logging the Incoming Signature

```java
// WRONG: incoming signature is untrusted and does not need to be stored verbatim.
String signature = request.getHeader("X-Signature");
log.debug("HMAC signature received={}", signature);
```

A `DEBUG` statement can still appear in production when log levels are raised or via test log collectors. Never rely on "debug is usually off" as a security boundary.

### 4.2. Logging the Server-Computed MAC

```java
// WRONG: leaks the valid MAC for the request currently being verified.
byte[] expected = hmacSha256(secret, canonicalBytes);
byte[] received = signatureCodec.decode(signatureHeader);
if (!MessageDigest.isEqual(expected, received)) {
    log.warn("bad HMAC: expected={}, got={}",
             HexFormat.of().formatHex(expected),
             HexFormat.of().formatHex(received));
    throw invalidSignature();
}
```

If a request was tampered with and the client sent an invalid MAC, `expected` is the exact valid MAC computed by the server for the received request. Never expose `expected` in responses, exception messages, or logs.

### 4.3. Dumping All Headers and Bodies

```java
// WRONG: many frameworks stringify maps including Authorization/X-Signature.
log.info("headers={}, body={}", requestHeaders, requestBody);
```

If URI queries contain signed tokens, PII, or business data, logging `request.getRequestURI() + "?" + request.getQueryString()` can also leak sensitive data. Never assume raw URIs are safe solely because they feed canonicalization.

### 4.4. Conflating Signature and Principal

```java
// WRONG: a signature is not an identity, let alone an access grant.
authentication.setPrincipal(signatureHeader);
log.info("authenticated user={}", authentication.getPrincipal());
```

The principal must be the client identity verified via the credential registry, not the signature value. Tenant/scope/role authorization applies after authentication; never log signatures under a "user" label and treat them as audit identifiers.

## 5. Safe Logging Policy: Allowlist First, Redact Second

### 5.1. Enough Information to Diagnose Without Raw MACs

Metadata fields should be designed around **investigative goals**:

| Suggested field | Purpose | Safety conditions |
|---|---|---|
| Infrastructure-issued `requestId` or `traceId` | Correlate gateway ↔ verifier ↔ service. | Format-validated ID; avoid trusting and echoing verbatim attacker data. |
| `authScheme` and `contractVersion` | Identify which canonical contract the request used. | Accept only allowlisted values; never log raw unchecked headers. |
| `algorithm`, `keyVersion`, `keyStateClass` | Analyze key rotation/revocation errors. | Taken from trusted registry; log key ID only per policy, never log secrets. |
| `clientRef`, `tenantRef` | Identify affected party. | From trusted auth source; pre-verification record only normalized untrusted/bucketed state. |
| `signaturePresent` | Know whether a signature header was sent. | Boolean, contains no payload. |
| `signatureSyntaxValid` / `signatureLengthClass` | Diagnose encoding or byte-length errors. | Log only boolean or defined size bucket, never hex/base64. |
| `verifyOutcome` / `reasonClass` | Distinguish malformed, key lookup, MAC mismatch, freshness, replay. | Bounded enum code, no raw exception messages. |
| `method` / `routeTemplate` / `status` / `latencyMs` | Observe affected endpoints. | Use route **template** like `/v1/orders/{id}`, never raw query/body. |
| `clockSkewBucket`, `nonceStoreResult` | Diagnose timestamp and replay failures. | Numeric bucket and enum; no need for raw nonces or signatures. |

**Never log:** shared secrets, derived secrets, full submitted signatures, expected MACs, full canonical text, sensitive bodies, raw `Authorization`, cookies, access tokens, sensitive signed headers, or raw KMS responses. For key IDs, policy must assess sensitivity and cardinality; identifiers are not secrets yet can aid enumeration.

Example safe audit event (**fictional values**):

```json
{
  "event": "hmac.authentication",
  "requestId": "req-7f3c21",
  "routeTemplate": "/v1/payments/{id}",
  "method": "POST",
  "authScheme": "HMAC",
  "contractVersion": "v2",
  "clientRef": "merchant-a",
  "keyVersion": "2026-11",
  "signaturePresent": true,
  "signatureSyntaxValid": true,
  "verifyOutcome": "REJECTED",
  "reasonClass": "MAC_MISMATCH",
  "latencyMs": 12
}
```

This example contains **no** received signature, expected MAC, key bytes, canonical string, body, or nonce. Depending on data-protection policy, `clientRef` should be logged only after binding to a credential or replaced by a normalized reference.

### 5.2. Why Allowlisting Beats Regex-Only Redaction

If a logger automatically serializes every header and then replaces `X-Signature` with `[REDACTED]`, variants can still slip through:

- Alternative header names: `Authorization`, `X-Hmac-V2-Signature`, or partner-defined schemes.
- Multiple values under the same header name, differing casing, comma-joined values, or nested maps.
- Signatures copied into `exception.message`, MDC, OpenTelemetry attributes, JSON fields, or `request.toString()` invisible to header rules.
- Signature values placed inside query strings, debug payloads, or auxiliary headers forwarded by a gateway.

Therefore, **construct events from explicitly allowed fields** rather than serializing entire requests and trying to scrub forbidden parts. Log-collector redaction is a **secondary defense layer**, not a substitute for logging discipline at the source. Avoid relying on regexes to catch all base64/hex strings, which causes high false positives while missing unusual encodings.

## 6. Java/Spring Example: Type-Safe Auditing

The code below is a **Java 17 + SLF4J** example focused on logging; it is not a full filter or HMAC verifier. Canonical computation, secret lookup, `MessageDigest.isEqual` MAC verification, timestamp/nonce checks, and principal construction belong in a separate authentication component.

### 6.1. Event Containing Only Allowed Information

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.Set;

enum HmacOutcome {
    ACCEPTED, MALFORMED, KEY_LOOKUP_FAILED, KEY_REVOKED,
    MAC_MISMATCH, STALE_TIMESTAMP, REPLAY, INTERNAL_ERROR
}

// No fields for signature, secret, canonicalRequest, body, or raw headers.
record HmacAuditEvent(
    String requestId,
    String routeTemplate,
    String method,
    String contractVersion,
    HmacOutcome outcome,
    boolean signaturePresent,
    long elapsedMillis
) { }

final class HmacAuditLogger {
    private static final Logger LOG = LoggerFactory.getLogger(HmacAuditLogger.class);
    private static final Set<String> METHODS =
        Set.of("GET", "POST", "PUT", "PATCH", "DELETE");
    private static final Set<String> CONTRACTS =
        Set.of("v1", "v2", "dual-v1-v2", "unknown");

    void record(HmacAuditEvent e) {
        // Enum codes, route templates, and IDs must come from trusted sources.
        String method = METHODS.contains(e.method()) ? e.method() : "OTHER";
        String version = CONTRACTS.contains(e.contractVersion())
            ? e.contractVersion() : "unknown";
        String route = safeRouteTemplate(e.routeTemplate());
        String requestId = safeRequestId(e.requestId());
        long elapsed = Math.max(0, e.elapsedMillis());

        LOG.info(
            "event=hmac.auth request_id={} route={} method={} contract={} " +
            "outcome={} signature_present={} elapsed_ms={}",
            requestId, route, method, version,
            e.outcome(), e.signaturePresent(), elapsed
        );
    }

    // Example: route from registered mapping, not raw client path.
    private static String safeRouteTemplate(String route) {
        if (route == null || !route.matches("/[a-zA-Z0-9_{}./-]{1,128}")) {
            return "unmapped";
        }
        return route;
    }

    // Request ID may come from attacker-controlled headers; prevent log injection.
    private static String safeRequestId(String id) {
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
            return "invalid";
        }
        return id;
    }
}
```

This is a **fixed-field log output**; there is no path that directly accepts `signatureHeader`. Adding new metadata requires checking whether it could carry signatures, PII, or attacker-controlled text. Never use `record.toString()` on objects holding secrets; this illustrative record is explicitly restricted to audit fields only.

### 6.2. Integrating with Servlet and WebFlux Pipelines

A Servlet flow can use `OncePerRequestFilter` to capture the start timestamp and `requestId`; the HMAC verifier produces a **classified outcome** (e.g., enum `MAC_MISMATCH`, `REPLAY`). The audit component receives only the outcome enum, route template, and elapsed time. Never pass the entire request, header map, or free-form exception message to the logger.

```java
// Pseudocode inside authentication component; not a complete filter.
HmacAuditEvent event = new HmacAuditEvent(
    safeInfrastructureRequestId,
    matchedRouteTemplate,
    request.getMethod(),
    selectedContractVersion,
    HmacOutcome.MAC_MISMATCH,
    request.getHeader("X-Signature") != null, // boolean only
    elapsedMillis
);
auditLogger.record(event);

// Never do:
// log.debug("request={} headers={}", request, request.getHeaderNames());
// log.debug("authException={}", rawException.getMessage());
```

Here, `getHeader(...) != null` only demonstrates a boolean check, **never logging** its contents. In production, the parser must enforce duplicate-header rules, length bounds, and syntax; never rely on a single `getHeader` call as the entire security check. `safeInfrastructureRequestId` and `matchedRouteTemplate` must be normalized before constructing the audit event.

In **WebFlux**, log events inside the `WebFilter`/`ReactiveAuthenticationManager` after obtaining the outcome; never block the event loop to serialize/log bodies, never subscribe to the body a second time just for debugging, and never push `ServerWebExchange.toString()` or raw headers into MDC or Reactor Context. If capturing raw bytes for HMAC, use bounded caching/buffering with proper buffer lifecycle management; **never let raw bytes leak into observability pipelines**.

In both stacks, when `INVALID_SIGNATURE` occurs:

1. The system **rejects authentication** and never proceeds to protected controllers.
2. Auditing records **outcome/class**, never raw MAC or canonical text.
3. The request returns an auth error per contract, avoiding returning `expectedSignature` or revealing key existence.
4. Key rotation/revocation and authorization continue to apply per separate policy.

## 7. Gateways, Access Logs, OpenTelemetry, APM, and Test Pipelines

Fixing the application logger alone **is not enough**. HMAC data can be logged before Spring receives the request or after the response leaves.

| Collection point | Common symptom | Preventive action |
|---|---|---|
| API gateway / ingress | Access logs dump `$http_authorization`, `X-Signature`, entire headers. | Use an **allowlist** log template; disable header dumps; audit across all gateways/regions. |
| CDN / WAF / service mesh | Debug traces retain proxied headers including authorization. | Mask or avoid capturing credential headers at source and downstream. |
| Spring Servlet filters | `CommonsRequestLoggingFilter` / custom interceptors configured to log headers/payloads. | Review configs and wrappers; disable header/body logging on HMAC routes or allowlist fields. |
| Spring WebFlux | Tracing `ServerWebExchange`/headers or body via reactive filters. | Never stringify exchange; never subscribe to bodies for logging. |
| HTTP client / SDK | Client/partner wire logs contain outbound signatures. | Configure sanitizers and logging policies in SDKs and integration docs. |
| OpenTelemetry | `http.request.header.authorization`, custom `hmac.signature`, baggage/MDC. | Never collect sensitive headers; allowlist attributes and span events only. |
| APM / crash reporting | Exceptions, request snapshots, local variables, stack contexts contain MACs. | Disable request dumps/sensitive locals; audit scrubbing and access controls. |
| CI / test reports | Failed tests print expected/actual HMACs or full signed requests. | Use **test keys only** and dummy fixtures; keep production secrets/traffic out of tests. |
| Dashboards / tickets / exports | Operators copy full logs for troubleshooting. | Follow sanitized log-sharing processes, retention, and access controls. |

**Inspect both inbound and outbound requests.** An HMAC client can log outgoing signed headers in `WebClient`, `RestClient`, Feign, or SDKs; gateways can log `Authorization` under configs separate from the application. A dashboard exposing signatures as a "search field" also spreads artifacts across systems.

For tracing, log `traceId`/`spanId` to link verification points. Even when debugging canonicalization mismatches between proxy and client, logging raw canonical requests is unnecessary; use test vectors, synthetic traffic, and **permitted parameters** such as version, body length bucket, normalized signed-header set ID, or detailed failure path.

## 8. Should You Log Hashes or Fingerprints of Signatures?

A difficult case is investigating whether two systems observed **the exact same signature**. A seemingly harmless option:

```java
// DISCOURAGED by default:
log.info("signatureHash={}", sha256Hex(receivedMacBytes));
```

SHA-256 of a MAC **does not directly reveal the original MAC**, yet it creates a deterministic identifier of an authentication artifact, enabling **linkability** across logs and systems; someone holding a copy of the MAC from another source can compute the hash to match it. For short, weak, legacy, or structured values, safety assumptions require careful scrutiny. Never treat `sha256(signature)` as automatically "anonymizing" all authentication data.

**Preferred approach:** rely on infrastructure-issued request IDs and managed trace contexts. If a specific incident truly demands signature correlation, consider a **security-approved keyed telemetry fingerprint** separate from the HMAC authentication key, with strict scope, retention, and access limits. Both inputs and outputs remain sensitive; do not create a second unmanaged secret source. Normal HMAC authentication operations do not require this.

Similarly, **truncated MACs** (e.g., first 8 or 16 chars) are not a safe default. Truncated text remains part of the authentication artifact, creates unwanted correlation, and diagnoses canonicalization bugs far worse than test vectors and structured outcomes.

## 9. Testing the Anti-Pattern: Proving No Signatures Appear in Logs

Do not merely read one class's source code. Test **the actual log emission paths**, logging/tracing layers, and error paths using a test signature with an easily searchable pattern. In tests, use a dummy MAC or test key; never use production secrets/tokens to "check if logs leak."

### 9.1. Negative Test Checklist

| Test | Trigger | What to prove |
|---|---|---|
| Valid HMAC | Request with valid test signature, fresh timestamp/nonce. | Log shows outcome `ACCEPTED` with no raw signature. |
| Wrong signature | Flip 1 MAC byte. | Neither `received` **nor** `expected` is logged; response omits them. |
| Missing/duplicate header | Omit `X-Signature` or send 2 headers with differing case. | Parser rejects ambiguity; audit records only `MALFORMED`/boolean. |
| Wrong key ID | Client sends nonexistent/wrong-tenant key ID. | No secrets, full headers, or canonical request logged. |
| Revoked key | Valid HMAC using revoked test secret. | Rejected; audit `KEY_REVOKED` if policy allows, no MAC logged. |
| Stale timestamp | Mathematically valid signature outside time window. | Reports freshness failure without signature. |
| Nonce replay | Replay previously accepted test request. | Nonce store blocks; log records only `REPLAY`, no request dump. |
| Body mismatch | Body altered after signing. | Logs `MAC_MISMATCH`, no body/canonical logged. |
| Gateway forwarding | Enable real access logs, send test signature through ingress. | Signature absent from gateway, sidecar, app, tracer, and collector. |
| Errors/exceptions | Resolver/KMS timeout, parser exception, HMAC error. | Error handlers and APM do not dump headers/local secrets. |
| DEBUG/TRACE | Enable debug level in isolated test environment. | Config still emits no signature because logger uses allowlists. |
| Multi-version | V1, V2, `Authorization`, and custom signature headers. | All signature headers excluded properly, including nested maps. |
| Log injection | Client-controlled header contains newlines/tabs and spoofed text. | Output holds only validated enum/ID fields, no injected log lines. |
| Metric labels | Flood of requests with varying signatures. | No metric series created per signature/key bytes/nonce. |

For server-computed expected MACs, tests should control/mock the generated value to assert **it does not appear in logs**, rather than searching only for the client-sent signature. Also check exception captures, span exporters, and gateway logs—not just a single logger's appender.

### 9.2. Unit Test Example for Audit Logger

The JUnit 5 example below does not attach to a real logging backend: it tests a **pure allowlist formatter**, leaving real logger/exporter configs to integration tests. Prefer structured-output assertions over regex masking across raw strings.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.LinkedHashMap;
import java.util.Map;

class HmacAuditProjectionTest {
    // Production should accept only permitted fields,
    // never taking the whole request or signature here.
    static Map<String, Object> toAuditFields(
            String requestId, String routeTemplate, String outcome) {
        Map<String, Object> event = new LinkedHashMap<>();
        event.put("event", "hmac.authentication");
        event.put("requestId", requestId);
        event.put("routeTemplate", routeTemplate);
        event.put("outcome", outcome);
        return event;
    }

    @Test
    void auditEventMustNotContainAuthenticationArtifacts() {
        String incomingSignature =
            "hmac-sha256=TEST_RECEIVED_MAC_MARKER_ABC123";
        String expectedSignature =
            "hmac-sha256=TEST_EXPECTED_MAC_MARKER_XYZ789";

        // Audit builder path only receives normalized metadata.
        Map<String, Object> audit = toAuditFields(
            "req-test-42", "/v1/payments/{id}", "MAC_MISMATCH");
        String serializedForTest = audit.toString();
        assertFalse(serializedForTest.contains(incomingSignature));
        assertFalse(serializedForTest.contains(expectedSignature));
        assertFalse(audit.containsKey("signature"));
        assertFalse(audit.containsKey("secret"));
        assertFalse(audit.containsKey("canonicalRequest"));
        assertEquals("MAC_MISMATCH", audit.get("outcome"));
    }
}
```

This is only an **illustrative unit test**, since the two marker strings never actually pass through an HTTP request or logger. A stronger integration test must inject a test signature into a real HTTP request, run it through Spring Security, proxies, and log exporters, and assert the markers are absent **across all sinks**. For valid HMACs, use a test secret fixture and fake clock/nonce store; never use public production traffic.

### 9.3. Acceptance Criteria

An implementation passes when:

1. **Zero** logs contain raw/expected signatures or secrets across success, failure, exception, `DEBUG`, and `TRACE` paths.
2. Request and gateway telemetry contain only **allowlisted fields**; no accidental dumps of raw canonical requests, bodies, signed headers, or nonces.
3. Dashboards provide enough detail to distinguish `KEY_LOOKUP_FAILED`, `MAC_MISMATCH`, `STALE_TIMESTAMP`, `REPLAY`, and `AUTHORIZATION_DENIED` without MACs.
4. `401` authentication failures never turn into bypasses; valid HMACs still undergo nonce, key state/revocation, and **authorization** checks.
5. Checks run across **both Spring Servlet and WebFlux if both are supported**, plus ingress/gateway and collectors along the real traffic path.

## 10. Runbook When Signatures Are Discovered in Logs

### Step 1 — Confirm Scope

Open an incident record and identify all log destinations (application, gateway, APM, support, SIEM), time range, and affected tenants/clients/key versions if determinable from metadata. **Do not paste verbatim signatures or secrets** into incident tickets/chats. Stop further spread: disable/narrow raw header logging, enforce allowlists at the source, and check where logs were replicated.

### Step 2 — Assess Abuse Potential

Ask: do logs contain **only the signature**, or also method/raw URI/body/timestamp/nonce? Has the timestamp expired? Is the nonce store atomic and shared across all regions? Did the endpoint execute side effects? Did unauthorized parties access the logs? Is the key `ACTIVE` or `REVOKED`? Severity decisions must follow evidence—avoid automatically declaring "exposed MAC means exposed secret."

If a **shared secret** also appeared in logs, treat it far more severely: handle as a **suspected credential compromise**, revoke the key per emergency runbook, and issue a new key securely. If only a MAC and a historical request with a spent nonce leaked, fix the leak and audit data/log access, without assuming all keys lost confidentiality.

### Step 3 — Isolate and Preserve Evidence

Restrict log read permissions, revoke unnecessary share links, block free-form exports, and review retention. Ensure investigative evidence is protected per policy; avoid wiping all logs immediately and destroying forensic trails. If sensitive copies must be purged, coordinate with log-store owners, security, and retention obligations.

### Step 4 — Verify Mitigation and Root-Cause Fix

Switch logging to allowlisted events in verifiers, gateways, and SDKs; audit APMs and exceptions. Re-test with **test signatures** and search every sink. Confirm replay protection remains active across all regions; if actual replay occurred, investigate business actions and apply appropriate controls.

### Step 5 — Postmortem

Document the **origin**, duration of the misconfiguration, systems receiving copies, who/what had access, verified evidence, key revocation decision, and preventive actions. Establish static analysis/code review checklists for `log.*(signature)`, request dumps, and logging interceptors. Never leave real secrets inside training documentation examples.

## 11. Distinguishing Security Logging, Authentication, and Authorization

Logging is an **observability tool**; it does not decide whether a signature is valid. A secure system operates smoothly without ever logging full MACs, provided audit data adequately explains the **outcome category** and **decision path**.

Example for `POST /v1/payments/{id}`:

- Key lookup succeeds, HMAC matches, timestamp/nonce are fresh, yet principal lacks `payments:write` → **authentication succeeds, authorization denies**. Log the authorization outcome at the authorization layer; do not log the signature.
- HMAC mismatch because client signed a different raw URI than the gateway → **authentication fails**. Use test vectors, route template, contract version, and trace ID to localize; never return `expected MAC` to the client.
- HMAC matches yet nonce is already used → **replay rejected**. Log reason code `REPLAY` and bucketed timing info; do not re-log the raw signed request.
- Key version is revoked → **unauthenticated** even when computed MAC matches. Never use logged old signatures to "retry" or re-enable revoked keys.

### Hands-on Exercise

An HMAC integration team sees high `401` rates, enables full request header logging in NGINX, and adds:

```java
log.error("HMAC invalid client={} received={} expected={} canonical={}",
          clientId, receivedSignature, expectedSignature, canonicalRequest);
```

Perform four tasks: **(a)** list every artifact that can leak and which systems retain copies; **(b)** rewrite the audit event using an allowlist containing `requestId`, route template, contract version, reason enum, elapsed time, and key state class; **(c)** design a test sending a test signature through gateway, Servlet/WebFlux, and exporter to verify neither it nor expected MAC appears; **(d)** explain when an incident review/credential revocation is needed versus when a single logged MAC does not prove the shared secret leaked.

**Conclusion:** the right rule is not "redact a few signature characters and call it done," but rather **keep authentication artifacts out of logs by design**, use bounded identifiers/metrics for debugging, and ensure HMAC verification, anti-replay, revocation, and authorization execute independently of logging.
