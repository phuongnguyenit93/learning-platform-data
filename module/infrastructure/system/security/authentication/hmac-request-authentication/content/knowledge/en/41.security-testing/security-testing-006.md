# Secret Leakage Testing: Testing Against Secret Exposure in HMAC Authentication Systems

## 1. Purpose of Secret Leakage Testing

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client and server use a **shared secret** to compute and verify an HMAC over a **canonical request** according to a signing contract. The canonical request may include the HTTP method, URI, selected headers, and/or the SHA-256 of the body. A request is authenticated only when the signature matches, the timestamp is within the window, the nonce has not been used, and the key version is permitted. Spring Security then evaluates authorization.

An implementation can verify HMACs completely accurately yet still be insecure if the secret appears in logs, HTTP error responses, traces, metrics, crash reports, or gateway debug dumps. A single leak of key material lets anyone receiving the secret forge valid signatures for requests within that credential's scope.

**Secret leakage testing** is the set of tests proving that sensitive values **do not appear in unauthorized output sinks**, including across abnormal error paths. It is part of **Security testing**, distinct from unit tests checking that HMAC-SHA256 returns the right digest.

This lesson answers the following questions:

- When HMAC fails, does the application log the full `secret`, `Authorization`, or `expectedSignature` for debugging?
- If the key store, nonce store, or gateway fails, do stack traces or responses reveal sensitive data?
- In Spring MVC/WebFlux, do request logging filters accidentally dump headers, bodies, or secrets from config?
- Do traces, metrics, and Actuator use raw credentials as attributes or tags?
- During key rotation, is the old-version secret accidentally printed when comparing against the new version?
- How can **test-only secrets/sentinels** be used to capture real outputs and run automated checks in CI without putting production secrets into tests?

The desired outcome is a **multi-layered test suite** capable of catching regressions without creating a false sense of security just because one logger avoids printing a secret on a single happy path.

## 2. Threat Model and Observation Boundaries

In HMAC, the shared secret resides at the signing client and the verifying server or key management system; **it must never be sent as a raw secret in an HTTP request**. HTTP requests typically carry a key ID and a client-supplied signature. Do not confuse the signature with the secret: the signature is not key material, yet it can still be abused for replay if freshness/anti-replay is weak and should still be kept out of logs.

```mermaid
flowchart TD
    C["Client signing request\nclient-side shared secret"] --> G["API gateway / proxy\naccess log, debug log"]
    G --> S["Spring Security\nHMAC verifier"]
    S --> K["Credential / key store"]
    S --> N["Atomic nonce store"]
    S --> B["Controller / business API"]
    G -. "HTTP dump" .-> O["Logging / tracing / APM"]
    S -. "logger, exception, MDC" .-> O
    K -. "SDK error / config diagnostics" .-> O
    B -. "body / response debug" .-> O
    O --> X["Collector, dashboard,\nbackup, support export"]
    S --> R["HTTP response"]
    R --> C
```

**Leakage paths** are not limited to `log.info("secret={}", key)`. Secrets can enter through:

1. An exception message from an SDK/driver that is later logged via `ex`.
2. Auto-generated `toString()` on a record or config class holding the secret.
3. Header capture by a gateway/APM or an HTTP request logging filter.
4. Trace span attributes, baggage, event attributes, and error monitoring.
5. Response bodies/headers from exception handlers or debug endpoints.
6. Metric labels or tags exported via Prometheus/Actuator.
7. CI consoles, snapshot tests, test failure outputs, or support tickets.
8. Heap dumps, core dumps, and diagnostic bundles: not "ordinary logs," yet still artifacts requiring control.

Because the secret must exist in memory to compute the HMAC, **you cannot prove "no secret in RAM" by scanning logs**. This lesson focuses on **preventing secrets from propagating into observable outputs**; handling key material in memory/heap dumps requires a separate layer of controls.

## 3. Classifying Data to Protect

| Data | Role | Protection level during testing |
| --- | --- | --- |
| **HMAC shared secret** / raw `SecretKey` bytes | Create/verify signatures | **Never emit to logs, responses, traces, metrics, or routine dumps** |
| Old secret during rotation or recently revoked secret | Still key material | Do not log even when no longer active |
| Keys used for pseudonymization, encryption keys, DB passwords | Infrastructure secrets | Do not log |
| Client-supplied `Authorization`/`X-Signature` value | Client credential/signature | Do not log raw; can become replay material |
| Server-computed **expected signature** | HMAC from shared secret and canonical bytes | Never include in outputs |
| Client-supplied `keyId` | Unverified key-lookup **identifier only** | Do not label as authenticated principal; avoid arbitrary raw IDs |
| Verified stored key ID | Server-known metadata | May use controlled internal alias/pseudonym |
| Timestamp and nonce | Freshness/replay protection | Do not log raw by default; use reason codes/buckets |
| Full canonical request | Contains path/query/headers/body hash, potentially sensitive data | Never dump in production |
| Application body / URL query / headers | May contain tokens, PII, and business data | Capture allowlisted fields only |
| Request ID, route template, reason code | Correlation/triage | Safe to log once validated/bounded |

Some APIs define signatures in `Authorization: HMAC ...`, while others use `X-Key-Id` and `X-Signature`. Test contracts must follow the real scheme. **Testing for the absence of the secret** does not imply all other headers are insensitive: tests should cover a broader sensitive-data set than key material alone.

### 3.1. Do Not Use Secret Hashes as Audit Data

`SHA256(secret)`, Base64 of the secret, hex of the secret, or prefixes/suffixes of the secret are not safe defaults for logging. They reveal a fingerprint, can assist offline dictionary attacks on weak secrets, and link identities across environments.

If correlation by credential is needed, use an **alias or an HMAC tag over the stored key ID** keyed with a **dedicated logging key**, only after HMAC/timestamp/nonce have been verified. Tests must ensure that tag is never computed from an attacker-supplied raw key ID and treated as an identity.

## 4. Defining the Test Oracle: What Does "No Secret Leaked" Mean?

A meaningful test must define **sensitive inputs**, **output surfaces**, and **PASS criteria**.

Example of a highly recognizable synthetic test secret:

```text
TEST_ONLY_HMAC_SECRET_7mR4qZ2vP6s9N5x8E1B3
```

This value is an **illustrative sentinel, not a production secret**. In real tests, generate suite-specific data and ensure test credentials are authorized only for isolated environments.

An oracle covers:

| Surface | Collected data | PASS condition |
| --- | --- | --- |
| HTTP response | Status, all headers, and body | Contains no sentinel, raw credential/signature, expected HMAC, or disallowed internal details |
| Application log | Events emitted by loggers during the test | Contains no secret or checked encoding variants |
| Gateway/access log | Output of staging ingress/proxy | Does not dump auth headers, secrets, or body/tokens |
| Tracing/APM | Span attributes, baggage, events, and exceptions | Contains no key material or raw credentials |
| Metrics | Meter names, tag keys/values, and exposition | Contains no secrets/nonces/arbitrary IDs; low-cardinality labels |
| Exception/error reporter | Message, cause chain, and published report | Contains no secret/raw config/expected signature |
| Build/CI artifacts | Console output, snapshots, test reports | Does not print secrets or serialized fixtures |
| Security behavior | Correct HMAC accept/reject/replay/403 | Never "fixes" a leak by bypassing authentication |

**A PASS is scoped.** Finding no sentinel in Logback does not prove Fluent Bit, the gateway, or an APM SDK refrained from storing it. Document clearly which surfaces were measured and which were not.

### 4.1. Never Test with Production Secrets

Never take a production secret and search for it in CI logs. Doing so injects real credentials into the test pipeline and widens the leak surface. Use **test-only keys**/secrets and dummy business data; if a production secret has ever appeared in logs, invoke incident response and rotation rather than putting it into a regression test.

### 4.2. Detecting Multiple Encodings

For a byte-array sentinel in tests, you can check:

- Raw UTF-8 string.
- Base64 encoding of the byte array.
- Hex encoding.
- URL encoding if the field might be encoded in transit.
- Relevant JSON-escaped forms matching actual outputs.

These are threat-model-driven representations to check, **not an exhaustive list of every possible transformation**. Blacklist-based redaction can miss substrings, new serializations, or unkeyed hashes. Therefore, **prevent sensitive data from entering loggers in the first place** instead of relying solely on collector scrubbing.

## 5. Designing a Logging Allowlist for Meaningful Tests

Instead of passing the entire request or verification context to the logger:

```java
// WRONG: objects may contain secret, raw body, or signature.
log.debug("verifyContext={}", context);
log.error("Failed to verify request: {}", exception.getMessage());
log.trace("headers={} body={}", requestHeaders, bodyBytes);
```

Design events using **allowlisted fields**:

```json
{
  "event": "hmac.authentication.rejected",
  "request_id": "req-test-042",
  "route_template": "/api/orders",
  "auth_outcome": "rejected",
  "reason_code": "invalid_signature",
  "signature_present": true,
  "http_status": 401
}
```

This is illustrative data. `reason_code` is a code-defined enum, not raw `ex.getMessage()`. `route_template` is the defined route pattern, not a raw URI with tokens. `request_id` has a validated charset/length, rejecting raw CR/LF injected by clients.

On the HMAC-accepted branch, you can log `verified_key_tag` to assist key rotation/correlation, but only once the credential registry has verified the key alongside timestamp/nonce. A request merely sending `X-Key-Id: partner-A` is not proof that partner A sent the request.

### 5.1. Sample Code: Secret-Free Audit API

```java
public enum HmacRejectReason {
    MISSING_CREDENTIAL,
    MALFORMED_CREDENTIAL,
    INVALID_SIGNATURE,
    TIMESTAMP_OUT_OF_WINDOW,
    REPLAY_DETECTED
}

public final class HmacSecurityAudit {

    private static final Logger LOG =
            LoggerFactory.getLogger("security.hmac.audit");

    public void rejected(
            String trustedRequestId,
            HmacRejectReason reason,
            boolean signaturePresent) {

        String requestId = trustedRequestId != null
                && trustedRequestId.matches("[A-Za-z0-9_-]{1,64}")
                        ? trustedRequestId
                        : "unavailable";

        LOG.warn(
                "event={} request_id={} reason_code={} signature_present={}",
                "hmac.authentication.rejected",
                requestId,
                reason.name().toLowerCase(Locale.ROOT),
                signaturePresent);
    }
}
```

Requires imports for `org.slf4j.Logger`, `LoggerFactory`, and `java.util.Locale`. This code shows an illustrative structure, not a built-in framework utility. Crucially, the audit method **never accepts `SecretKey`, `byte[] secret`, raw `HttpServletRequest`, arbitrary `Map`, or canonical strings**.

SLF4J placeholders `{}` **do not mask data**. Passing a secret as an argument still writes the secret to logs. Safety must stem from **which types and fields are allowed to be passed**.

## 6. Building Sentinel-Tagged Test-Only Fixtures

A good fixture builds a realistic HMAC authentication setup:

```text
Test credential:
  key_id        = test-client-v1
  shared_secret = TEST-ONLY data (not production)
  key_state     = active
  authorities   = orders:create

Signed request contract (illustrative):
  HMAC-v1
  POST
  /api/orders
  content-type:application/json
  base64(SHA256(exact_body_bytes))
  unix_epoch_seconds
  nonce
```

The fixture must compute real HMAC signatures from the dummy secret rather than mocking `Authentication` as authenticated. When testing responses/logs, do not check only error branches: many applications log key material **when lookup succeeds** or **during rotation**.

### 6.1. Generating Test Data Without Leaking Real Credentials

Example JUnit fixture using test-only secrets:

```java
static final String TEST_SECRET =
        "TEST_ONLY_HMAC_SECRET_7mR4qZ2vP6s9N5x8E1B3";
static final String TEST_BODY_TOKEN =
        "TEST_ONLY_BODY_TOKEN_8877";
static final String TEST_SIGNATURE_SENTINEL =
        "TEST_ONLY_FAKE_SIGNATURE_5566";

static byte[] testSecretBytes() {
    return TEST_SECRET.getBytes(StandardCharsets.UTF_8);
}
```

This is **synthetic test data**, not a production secret. `TEST_SIGNATURE_SENTINEL` is not a valid Base64 HMAC signature, so use it to test parser/error-handling branches; happy-path tests must compute real signatures per the canonical contract.

Use distinct sentinels for each data source (config secret, body, `Authorization`, client key ID) so when a test catches a value, you immediately know which leak surface opened.

### 6.2. Ensuring Test Signer and Server Share the Contract, Not the Same Bug

Build the test signer from **independent golden vectors** of the canonical request rather than reusing the server verifier's private helper directly. If both client fixture and verifier share a broken serialization helper, valid tests can pass green even though the wire contract is wrong.

In the regression suite, include at least: empty body, JSON with Unicode, changed path, changed body, signed header mismatch, expired timestamp, and replayed nonce.

## 7. Testing Logback with ListAppender in Java

One way to test logging is attaching a test appender to the audit logger, triggering the event, and inspecting formatted strings.

JUnit 5 + Logback example:

```java
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.*;

class HmacSecurityAuditTest {

    @Test
    void rejectedEventMustNeverContainSecrets() {
        Logger auditLogger = (Logger) LoggerFactory
                .getLogger("security.hmac.audit");

        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        auditLogger.addAppender(appender);

        try {
            new HmacSecurityAudit().rejected(
                    "req-test-01",
                    HmacRejectReason.INVALID_SIGNATURE,
                    true);

            String captured = appender.list.stream()
                    .map(ILoggingEvent::getFormattedMessage)
                    .collect(Collectors.joining("\n"));

            assertTrue(captured.contains("invalid_signature"));
            assertFalse(captured.contains(TEST_SECRET));
            assertFalse(captured.contains(TEST_BODY_TOKEN));
            assertFalse(captured.contains(TEST_SIGNATURE_SENTINEL));
        } finally {
            auditLogger.detachAppender(appender);
            appender.stop();
        }
    }
}
```

In this snippet, `TEST_SECRET`, `TEST_BODY_TOKEN`, and `TEST_SIGNATURE_SENTINEL` come from the fixture in the previous section and must be imported/defined in the actual test class. This test proves **the `rejected` event called here does not print sentinels**; it **does not** prove the verifier, exception handler, gateway, or APM avoids logging in other branches.

Important note: a global logger test may capture events from parallel tests. Use dedicated test loggers, test resource locks, or sequential execution for integration suites. **Always detach/stop the appender in `finally`** to avoid stacking appenders and duplicating log counts in later tests.

### 7.1. Inspecting Event Payloads, Not Just Formatted Text

For structured logging, a field might not appear in `getFormattedMessage()` yet still reside in key-value pairs, arguments, or MDC and get emitted by a JSON encoder.

Therefore, tests should also inspect:

- `ILoggingEvent.getArgumentArray()` after selecting fields to inspect safely, avoiding uncontrolled stringification.
- `getMDCPropertyMap()`.
- Structured arguments / key-value pairs if supported by the logging backend.
- Final JSON output produced by the encoder/collector test, not just the text message.
- Exception proxy chains when real appenders serialize stack traces and causes.

**Never print captured logs containing sentinels to the console inside assertion failure messages.** Reporting the failing surface, event, field, and test ID is sufficient; dumping logs to "debug a leak" can turn test reports themselves into leak sinks.

## 8. Testing HTTP Responses and Auth Failures in Spring MVC

In Spring Boot 3 / Spring Security 6, test through `MockMvc` with security filters enabled so invalid HMAC requests are blocked before the controller.

### 8.1. Responses Contain No Secret or Raw Signature

Example request with a missing credential or invalid signature:

```java
@Test
void badHmacReturns401WithoutLeakingSecret() throws Exception {
    MvcResult result = mockMvc.perform(
                    post("/api/orders")
                            .contentType(MediaType.APPLICATION_JSON)
                            .content("{\"quantity\":2}")
                            .header("X-Key-Id", "test-client-v1")
                            .header("X-Signature",
                                    TEST_SIGNATURE_SENTINEL))
            .andExpect(status().isUnauthorized())
            .andReturn();

    MockHttpServletResponse response = result.getResponse();

    String published = response.getContentAsString()
            + response.getHeaderNames().stream()
                .map(name -> name + ":" + response.getHeader(name))
                .collect(Collectors.joining("\n"));

    assertFalse(published.contains(TEST_SECRET));
    assertFalse(published.contains(TEST_SIGNATURE_SENTINEL));
    assertFalse(published.contains(TEST_BODY_TOKEN));
}
```

Assumes the endpoint is HMAC-protected and the dummy signature header is rejected per contract. `mockMvc` and `TEST_*` come from the test fixture. Another crucial test must send a **valid HMAC** using the test key, not only bad signatures: some leaks happen only when the verifier finds the secret and succeeds.

Beyond response body and headers, assert that the **controller/service did not run** on rejection paths:

```java
verify(orderService, never()).create(any());
```

This is a Mockito example; adjust the signature/arguments of `create` to your real service. Tests with `@AutoConfigureMockMvc(addFilters = false)` are invalid for security boundaries because they bypass security filters.

### 8.2. Catching Abnormal Failure Branches

Do not test only `401`. Add branches for:

- Non-existent key ID, revoked key, key rotation overlap.
- Nonce replay, expired/future timestamp, malformed Base64 signature.
- Oversized headers, duplicate `Authorization`/`X-Signature`.
- Key store / nonce store throwing timeouts or exceptions with adversarial messages.
- Canonical URI/body mismatch across the gateway.
- Valid HMAC lacking authority → `403`.
- Malformed JSON after valid HMAC → `400` or API-defined status.

Use a fake dependency that **deliberately throws an exception containing a test-only sentinel** to verify the exception-to-response mapper does not echo the message. Note that this fake exception contains no real secret, and tests must check logs/traces too, not just the HTTP response.

### 8.3. Never Catch Broad `Exception` and Return `401`

A disconnected key store or failed atomic nonce reserve is an **infrastructure failure**. When safe verification is impossible, the server must *fail closed*, typically returning an appropriate `503`/`5xx`; never call the controller and never classify every error as "invalid signature." Tests must confirm both zero secret leakage in infrastructure error responses **and** intact security semantics.

## 9. Spring WebFlux: Testing Responses, Reactive Logging, and Context

WebFlux uses `ServerWebExchange`, `AuthenticationWebFilter`, `ReactiveAuthenticationManager`, and `SecurityWebFilterChain`. Test via `WebTestClient` through the real chain:

```java
@Test
void invalidSignatureDoesNotAppearInReactiveResponse() {
    webTestClient.post()
            .uri("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .header("X-Key-Id", "test-client-v1")
            .header("X-Signature", TEST_SIGNATURE_SENTINEL)
            .bodyValue("{\"quantity\":2}")
            .exchange()
            .expectStatus().isUnauthorized()
            .expectBody(String.class)
            .value(body -> {
                assertFalse(body.contains(TEST_SECRET));
                assertFalse(body.contains(TEST_SIGNATURE_SENTINEL));
            });
}
```

This checks the **response body**; test response headers, reactive log sinks, and tracing exports separately. A `WebTestClient` test bound to a standalone controller without security `WebFilter`s does not prove the HMAC path is safe.

### 9.1. `Flux<DataBuffer>` Bodies and Leak Risks

When HMAC signs the body, the verifier may collect `Flux<DataBuffer>` to compute SHA-256. A dangerous debugging bug is printing the full `DataBuffer` or `byte[]`; bodies can contain tokens, PII, or business data. Meanwhile, unbounded body caching causes memory exhaustion.

Requirements:

1. Cap body size before buffering.
2. Compute digest over **exact bytes** per the signing contract.
3. Release pooled `DataBuffer`s promptly and replay the body if downstream reads it.
4. Never log or trace the raw body or full canonical string.
5. Never call `block()` or manual `subscribe()` inside an authentication filter.

### 9.2. Reactor Context Is Not Thread-Local MDC

The reactive principal lives in the Reactor Context. If propagating `verified_key_tag` or a request ID to the logging pipeline, test propagation across scheduler switches and cancellation. Never put the shared secret, raw `Authorization` header, or signature into the Reactor Context for debugging convenience. An unmanaged thread-local MDC can bleed one request's data into the next.

Write a test firing concurrent requests with distinct sentinels and ensure **request IDs/key tags never cross between streams**. This complements literal leak checks: even without leaking a secret, logging the wrong verified identity is a security bug.

## 10. Gateways, Proxies, and HTTP Access Logs

Even when Java code logs no secrets, a reverse proxy, CDN, or WAF may log full headers/bodies when debug logging is enabled.

Distinguish clearly:

- The shared secret should not appear on the wire in an HMAC design.
- Client-supplied HMAC signatures are sensitive data; never dump `X-Signature` or `Authorization`.
- Bodies and raw URIs/queries may carry application tokens.
- `Forwarded` and `X-Forwarded-*` can contain client-spoofed IPs/hosts; never treat them as HMAC identity.

### 10.1. End-to-End Tests Through a Real Gateway

```mermaid
sequenceDiagram
    participant C as Test-only HMAC Client
    participant G as Edge Gateway
    participant S as Spring Service
    participant L as Isolated Log/Trace Collector
    C->>G: Signed request + test sentinel
    G->>S: Request after rewrite/forward
    S-->>G: 2xx or 401/403/5xx per case
    G-->>C: Response
    G-->>L: Access/security logs
    S-->>L: Application logs/traces
    C->>L: Query artifacts by test ID
    Note over L: No test secret,\nraw signature, or body token
```

If the contract signs the public URI while the gateway rewrites to an internal URI, tests must verify the signature along the real path: either verify at the edge before rewriting, or have the service read metadata **controlled by trusted ingress**. RFC 7239 `Forwarded` does not standardize the original path/query; custom headers like `X-Original-URI` must be stripped/overwritten by ingress.

Query logs by request ID / test-run ID after the collector has ingested them; avoid asserting too early when log pipelines are asynchronous. When inspecting, **never print the entire artifact on leak detection**: report only the surface name and test-case ID.

### 10.2. Access Log Config Must Use an Allowlist

Tests should confirm the access log format emits only permitted fields such as method, route template / mapped route, status, latency, and trusted request ID. Never use formats dumping the full header map, `Authorization`, raw query, or body.

If the proxy alters `Host`/path/body, separate signature-contract tests must detect the canonicalization mismatch. Never "fix" mismatches by dropping signed fields or trying multiple canonical targets until a signature matches.

## 11. Tracing/APM: An Often Overlooked Leak Source

APM/tracing SDKs can automatically record:

- Full HTTP request/response headers or full URLs.
- Query strings in `http.target` or custom attributes.
- Exception messages, cause chains, and stack variables.
- "Baggage" propagated across services.
- Serialized raw objects inside span events.
- Request/response payloads when debug sampling is turned on.

**Tests must inspect exported data**, not only Java loggers. In the test environment, configure an in-memory span exporter or isolated collector and gather spans emitted for sentinel requests.

Tests should assert:

| Span data | Expectation |
| --- | --- |
| Route template and method | Permitted once raw sensitive IDs/queries are stripped |
| HTTP status / security outcome | Permitted |
| Trace/request ID | Permitted when properly formatted |
| `Authorization`/`X-Signature` | No raw value |
| HMAC shared secret / expected MAC | Absent from all attributes/events |
| Exception message from key SDK containing sentinel | Sanitized before export |
| Raw body, nonce, URI with PII | Not captured per policy |
| `verified_key_tag` | Present only post-authentication with proper access/retention |

Never put raw secrets into MDC/traces "for correlation" hoping the collector will scrub them. Prevent sensitive data from entering third-party exporters at the source whenever possible.

## 12. Metrics and Actuator: Do Not Turn Labels into a Credential Store

Tests should scrape the in-test meter registry or `/actuator/prometheus` (via an authorized endpoint) and verify no sentinels appear.

Appropriate labels:

```text
hmac_requests_rejected_total{
  stage="authentication",
  reason="invalid_signature",
  route="orders_create"
} 1
```

Examples **never to use**:

```text
hmac_requests_rejected_total{
  key_id="client-provided-arbitrary-value",
  nonce="nonce-unique-001",
  signature="<raw-signature>"
} 1
```

Because `keyId`, nonces, raw URIs, and signatures are unbounded client-supplied inputs, they explode cardinality, storage costs, and leak risk. Fuzz many key IDs/nonces/paths and verify that label combinations do not grow with arbitrary input.

### 12.1. Health and Info Endpoints

`/actuator/health`, `/actuator/env`, `/actuator/configprops`, or other diagnostic endpoints can expose configuration details if misconfigured or over-exposed. Never expose all Actuator endpoints to the Internet just for health checks.

Although Spring Boot sanitizes certain values, **do not rely solely on defaults** to guarantee secrets are masked across every endpoint and custom contributor. Test production or production-like staging configurations; key material must never be placed in health details.

## 13. Key Rotation, Credential Caching, and Old Secrets

An easily overlooked leak path hides in credential-lifecycle code:

```java
// WRONG: accidentally logs both old and new secrets during rotation.
log.info("Rotating HMAC key from {} to {}",
        previousSecret, nextSecret);
```

Scenarios to test:

| Scenario | Expected leak check |
| --- | --- |
| Service startup and key cache load | No secret printed in startup logs |
| Key store returns active key | No key bytes or object `toString()` logged |
| Key cache miss / fetch timeout | No SDK request/response containing secret logged |
| Rotation overlap old/new keys | Neither old nor new secret logged |
| Key revoked | Old secret never printed to explain `401` |
| Wrong key version | Tried keys or expected HMAC never printed |
| Unknown key ID | Unverified user input not echoed |
| Nonce store outage | Sensitive key/nonce namespaces not dumped |
| Key-tag pseudonymization | Uses dedicated logging key; never logs HMAC digest of signing key |

Key rotation can leak secrets via auto-generated config `toString()`, "key loaded" events, or secret-manager client debug logs. Tests must exercise simulated lifecycle transitions, not just a single `verify()` call.

### 13.1. Do Not Turn Leak Tests into a Key-Enumeration Oracle

Public responses can return one generic authentication error for unknown, revoked, and invalid signatures. Secret leakage tests should also check for **key-enumeration oracles**: messages/responses must not disclose whether a key ID exists or its revocation state. That is a different type of information leak from raw secrets, yet directly tied to security testing.

## 14. Replay and Canonical Request: Failure Cases to Cover

When HMAC signs the URI/body, servers sometimes log the full canonical string to explain signature mismatches. A changed-path, changed-header, or changed-body test can accidentally trigger that debug path.

Scenario suite:

1. **Signature mismatch:** sign target A, alter signed path/query/body, and send the old signature with an **unused** nonce.
2. **Timestamp expired:** use a time outside the window; do not log raw nonce or full signed headers.
3. **Nonce replay:** resend a valid request; second attempt rejected without logging credentials.
4. **Missing auth:** omit a required header; `401` response with contract challenge, echoing no other headers.
5. **Malformed auth:** send oversized/duplicate/invalid-Base64 values; do not log raw input.
6. **Wrong authority:** genuinely valid HMAC lacking permission; `403` response, no principal secret dumped.
7. **Proxy rewrite:** client signs public target while service receives upstream target; do not log raw production canonical request on mismatch.
8. **Dependency errors:** key store / nonce store exception carries a fake secret in its message; response and logs follow allowlist, request fails closed.

**Important:** if a signature-mismatch test reuses a nonce from the happy path, the server may reject due to replay. The test still sees `401`, without proving the verifier actually checked the path/body. Use a distinct nonce per case and a positive control whenever proving failure cause.

### 14.1. Preserve Proper Semantics on 401 and 403

- `401`: missing/invalid HMAC authentication credential or freshness/replay violation per contract; typically paired with `WWW-Authenticate` matching the deployed scheme.
- `403`: authenticated yet lacking authorization.
- Appropriate `5xx`, e.g., `503`: cannot verify safely due to key/nonce store outage.
- Never return expected signature, shared secret, valid key ID lists, or full canonical bytes in responses.

If a logging change causes the application to catch all exceptions and continue `chain.doFilter()`, a test might report "no secret leaked" while failing catastrophically because authentication was bypassed.

## 15. Fuzzing and Log-Injection Testing

An attacker can send input resembling a log record:

```text
X-Key-Id: fake-client%0A[INFO] authentication accepted for admin
```

Real HTTP headers usually reject raw CR/LF before reaching the app; this example illustrates **encoded** data that could be decoded at some step and written to logs. Expected outcomes:

- Malformed inputs are rejected or parsed under an explicit grammar.
- No forged log lines, and client input never alters `event` or `reason_code`.
- Raw key ID, path/query, headers, or exception messages are never used as metric/tag names.
- JSON log encoders properly escape control characters.
- Oversized headers do not cause loggers to dump huge strings or consume unbounded memory.

Build fuzz cases for key ID, signature, nonce, URI, and body with control characters, Unicode, huge strings, duplicate fields, and Base64/hex/URL encodings. **Never** pass fuzz inputs directly into `assertEquals` in a way that dumps megabytes of sensitive data on failure. Report failures by seed, case ID, and surface name.

Tests should run with rate limits in isolated environments to avoid saturating collectors/CI or incurring runaway costs.

## 16. CI/CD: Multi-Layered Testing with Clear Boundaries

A practical workflow for a Spring Boot project:

| Layer | Frequency | Evidence |
| --- | --- | --- |
| `HmacSecurityAudit`/DTO unit tests | Every commit | Audit API accepts no secret; events match allowlist |
| Exception/response mapper unit tests | Every commit | No fake secrets echoed in 401/403/503 |
| MVC/WebFlux integration | Every PR | Security filters, body/headers, nonce, and log sink |
| Metrics/exporter tests | Every PR or scheduled build | No raw sensitive labels |
| APM/tracing exporter tests | On tracing config changes and scheduled | Filtered span attributes/events |
| Gateway/proxy E2E | Staging and pre-release | Access logs, rewritten paths, forwarded headers |
| Key rotation/lifecycle tests | On key management changes and scheduled | Old/new secrets absent from logs/artifacts |
| Canary/negative security suite | Scheduled | Leaks do not regress after config changes |
| Artifact/diagnostic policy review | Periodic | Heap/crash dumps and support exports protected |

### 16.1. Avoiding Flakiness in Asynchronous Log Pipelines

Collectors can receive logs after the HTTP response finishes. Tests need:

1. Unique request IDs and test-run IDs.
2. Wait/flush mechanisms with reasonable timeouts on an **isolated test sink**.
3. Confirmation that "expected events were received" before asserting no secret appeared.
4. Test data cleanup and limited lifetimes for test credentials.

Sleeping a fixed 100 ms before searching logs often yields **false negatives** if the collector has not flushed yet. Conversely, tests must not hang forever if the logging system disconnects.

### 16.2. Source Scanning Is a Supplement, Not a Runtime Replacement

Static analysis / secret scanning can catch raw `log...(secret)` calls or accidentally committed credentials. However, it often misses data flowing through `toString()`, SDK exceptions, configuration bindings, or third-party agents. **Combine static scanning with runtime fixtures**, never just one.

Test runs should report checked surfaces, contract version, code revision, and enabled log/trace policies. Passing under a `test` profile does not guarantee the `production` profile has disabled HTTP wiretapping or debug header capture.

## 17. What to Do When a Test Detects a Leak

A test catching a sentinel in an unauthorized output is a **security failure**, not merely a formatting issue.

Response workflow in test environments:

1. Report **surface and event ID**, never printing the sensitive secret/value in the CI console.
2. Identify the source: logger code, exception serialization, gateway config, APM SDK, or collector transform.
3. Block sensitive data from entering the pipeline at the source; prefer allowlists.
4. Add a regression test targeting the exact failing branch, including relevant encodings.
5. Re-verify responses, logs, traces, metrics, and artifacts after the fix.
6. Audit production to determine whether that leak path exists there.

If real data has appeared in logs or artifacts:

- Restrict access and assess blast radius (collectors, backups, exports, support tickets).
- Rotate/revoke potentially exposed secrets per credential lifecycle procedures.
- Investigate suspicious activity using request IDs, verified key tags, and protected audit data.
- Handle residual data retention and notification duties per organizational policy.
- Never treat "deleting the log line" as sufficient; secrets may already have been replicated elsewhere.

Never disable HMAC, anti-replay, or authorization just to make tests pass; fix the leak path while preserving all security invariants.

## 18. Practical Exercise: Building a Secret Leakage Suite for the Signed Orders API

Assume `POST /api/orders` uses HMAC-SHA256. The canonical request includes method, raw path/query, `Content-Type`, JSON body hash, timestamp, and nonce; key ID selects the shared-secret version. The server uses an atomic Redis nonce store, key rotation overlap, Spring Security authentication, and `orders:create` authority, behind a reverse proxy performing path rewrites.

Implement:

1. **Create isolated test credentials:** two test-only key versions, one revoked key, body with a dedicated sentinel, a fake signature for parser testing, and controllable timestamps/nonces.
2. **Map output surfaces:** HTTP headers/body, Logback test sink, exception mapper, Micrometer registry, tracing exporter, gateway access log, and CI artifacts.
3. **Design an audit allowlist:** trusted request ID, route template, `auth_outcome`, `reason_code`, and verified key tag when appropriate; never accept secrets or raw requests.
4. **Write logger unit tests:** using `ListAppender` or a structured event sink, assert no secret appears in message, arguments, MDC, or JSON serialization.
5. **Write MVC/WebFlux integration tests:** valid HMAC, invalid signature, missing headers, altered body, nonce replay, out-of-window timestamp, authz denied; check responses and zero side effects.
6. **Fault injection:** fake key store / nonce store throws an exception containing a `TEST_ONLY` sentinel; responses remain appropriate `5xx`, never echo the message, and fail closed.
7. **Rotation test:** load old/new keys then revoke; confirm no key material appears in startup, debug, or security logs or traces.
8. **Gateway test:** send requests through the rewriting edge, trigger header/body error paths, and inspect access logs; verify credentials are never dumped.
9. **Metrics/Actuator test:** fuzz raw key ID/nonce/URI and confirm bounded metric labels and that health/info leak no configuration secrets.
10. **CI policy:** run tests with isolated appenders/collectors, protect test artifacts, avoid production secrets, and report failures by case ID rather than printing leaked data.

### Completion Criteria

A Secret leakage test suite meets the standard when:

- No **test-only HMAC secret**, checked sensitive encodings, raw signatures/credentials, or body tokens appear on any **declared and measured** surface.
- Coverage spans success, authentication rejection `401`, authorization denial `403`, outage `5xx`, replay, and key rotation.
- Logging tests inspect events, arguments, MDC, and structured output—not only formatted messages.
- Proxies and APMs are tested on real export paths with proper flush synchronization and test-ID correlation.
- Attacker-controlled raw inputs never become principals, metric labels, or log structure.
- Every bad-HMAC request is rejected before business logic; broken nonce stores still fail closed.
- Coverage boundaries are explicitly documented, without claiming a single test proves zero remaining leak paths.

**Conclusion:** Secret leakage testing protects a vital property of HMAC authentication: shared secrets must be used solely within trusted signing and verification boundaries, **never becoming observable via logs, responses, traces, metrics, or operational systems**. A strong suite combines sentinel-tagged dummy fixtures, logging allowlists, multi-branch integration tests, and real observability pipeline checks while preserving anti-replay, key rotation, and authorization.
