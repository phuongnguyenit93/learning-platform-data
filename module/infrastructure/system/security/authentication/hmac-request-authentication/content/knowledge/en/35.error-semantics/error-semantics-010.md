# Never Disclose Secret Details

## 1. Why Are Error Semantics a Security Boundary for HMAC?

In **HMAC-based HTTP request authentication**, sender and receiver share a **secret** used to compute a message authentication code (MAC) over a **canonical request**. The canonical request may include the method, URI, signed headers, timestamp, nonce, and SHA-256 of the raw body. When the signature is valid, the server must still check key state/rotation, time window, anti-replay, and authorization for the authenticated principal.

A system may verify MACs cryptographically correctly yet fail catastrophically if, when rejecting a request, it returns:

```json
{
  "error": "signature_mismatch",
  "secret": "production-shared-key-...",
  "expectedSignature": "Base64-tag-...",
  "canonicalRequest": "POST\n/v1/payments\n...",
  "keyStorePath": "vault://prod/tenants/tenant-42/client-api"
}
```

This is a **dangerous anti-pattern response and must never be implemented**. The flaw is not just the `secret` field: expected MACs, raw Authorization/signature headers, signed requests, and secret-store locators can assist request replays, internal topology discovery, or attack reconnaissance.

The **“Never disclose secret details”** lesson belongs to the **Error semantics** chapter of the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module. The module teaches designing HTTP request authentication using HMAC with shared secrets and canonical requests covering method, URI, headers, or body per signing contract; verifying signatures, timestamp/nonce anti-replay, key rotation, proxy/gateway testing, and distinguishing authentication from authorization.

**Learning objectives:**

- Distinguish **raw shared secret**, **secret reference**, **key ID**, **MAC tag**, **canonical request**, **nonce/timestamp**, and **authenticated principal** by sensitivity level.
- Design a **public error contract** that never discloses secrets, expected signatures, key existence, or backend internals.
- Choose appropriate **400/401/403/413/429/503** codes without introducing authentication bypasses or unnecessary disclosures.
- Apply **allowlist-based structured logging**, exception sanitization, trace/metric cardinality controls, and request-header redaction.
- Block leaks across Servlet/WebFlux filters, Spring Security exceptions, DTO serialization, `toString()`, logging MDC, APM agents, and gateways.
- Implement Java 17 HMAC-SHA-256 and Spring Security failure handling following a **fail-closed** model.
- Verify defenses using **sentinel secrets**, independent golden vectors, negative cases, mock HTTP responses, and fault injection.
- Build an incident runbook for when a secret leaks into logs, HTTP errors, traces, or support artifacts.

**Principle:** authentication errors must give clients **enough information to act per contract**, without publishing data that helps forge credentials, enumerate keys/tenants, or probe backend architecture.

## 2. Classify Data First: What Counts as a “Secret”?

In an HMAC protocol, not every piece of metadata is a cryptographic secret, yet many metadata items still must be restricted in error responses and telemetry.

| Data Item | Example | Classification / Handling |
| --- | --- | --- |
| Raw shared secret | 32 random bytes | **Strictly secret**; never return in responses or log |
| Encoded secret | Base64/hex of 32 bytes | **Identical secrecy level to raw bytes** |
| Secret manager credential | Vault token, IAM bearer token | **Strictly secret** |
| Secret reference / locator | `vault://prod/tenant-42/...` | Sensitive internal metadata; exclude from public responses |
| Key ID/version | `k-2026-11` | Not a raw secret, yet reveals credential inventory/rotation |
| Client ID/tenant ID | `client-api`/`tenant-42` | Potentially private info / enumeration vector |
| Supplied HMAC tag | Base64-encoded 32-byte MAC | **Authentication proof** bound to signed request; avoid logging/echoing |
| Expected HMAC tag | Server-computed tag from secret | Does not immediately expose secret, yet **never publish** (enables comparison, oracles, replay) |
| Canonical request | Path/query/headers/body hash | May hold PII, signed nonces, and business metadata; never return in full |
| Raw request body | Payment JSON, webhook payload | May contain personal/business data; do not log by default |
| Timestamp + nonce | `1795856400` + 16-byte nonce | Not a key, yet part of signed attempt data; no need to echo |
| Authenticated principal | `svc-payments-42` | Identity from trusted catalog post-verify; expose only per policy |
| HTTP status + generic error code | `401`, `invalid_request_authentication` | Acceptable public data |
| Server-generated request ID | Opaque random identifier | Safe to return to assist troubleshooting |

### 2.1. Raw Secret and Encoded Secret Are the Same Thing

```text
raw bytes 32 B
   -> Base64 string 44 ASCII chars
   -> hex string 64 ASCII chars
```

All three forms **represent the same key material**. “Not logging raw bytes” while logging `Base64.getEncoder().encodeToString(secret)` is still a **complete secret leak**.

### 2.2. MAC Tags Are Not Shared Secrets, Yet Must Never Be Echoed

A MAC tag on one message **does not normally allow recovering the raw secret** of HMAC-SHA-256 when primitives and keys are strong. However, the tag is the **signature for a specific request**. If the timestamp remains valid, the nonce has not been consumed, or another service lacks anti-replay, an attacker can try reusing that signed message.

Never argue “tags aren't secrets so we can log them”. Keep responses and logs at the **outcome** level, not raw proofs.

### 2.3. Key IDs Cannot Sign Requests, Yet Expose Internal State

`k-2026-11` alone does not compute an HMAC. Even so, a response like:

```json
{"error":"key k-2026-11 exists, but k-2026-10 is active"}
```

exposes **rotation state**, which keys customers use, and whether a key exists. Return generic errors on public APIs and keep specific reasons inside access-controlled internal audits.

## 3. Threat Model: Which Channels Can Leak Secrets?

```mermaid
flowchart TD
    A[Raw HMAC secret in KMS/Vault] --> B[Key resolver / HMAC verifier]
    B --> C[Expected MAC + verification result]
    C --> D{Authentication succeeded?}
    D -- No --> E[Exception + HTTP error]
    D -- Yes --> F[Authentication + authorization]
    E --> G[HTTP response]
    E --> H[Logger / MDC]
    E --> I[Trace / APM / error reporting]
    E --> J[Metrics / dashboards]
    E --> K[Support ticket / incident export]
    G --> L[Internet caller]
    H --> M[Log readers / vendors]
    I --> M
    J --> M
    K --> M
```

**Critical trust boundaries:**

1. **Secret manager → verifier memory:** secret is used solely to compute the MAC and never flows into HTTP responses.
2. **Verifier → exception:** exceptions never hold raw secrets, full tags, or canonical requests.
3. **Exception → Spring Security handler:** passes only a **safe classification**, never serializing throwables.
4. **HTTP handler → Internet client:** exposes no key inventory, internal URLs, or stack traces.
5. **Application → logs/traces/metrics:** data leaves the process into systems with broader access and longer retention.
6. **Gateway/proxy → backend:** verbose debug logging or proxy-generated 4xx/5xx pages can expose headers/bodies even when the app redacts.
7. **Support/incident → third parties:** screenshots, raw traces, HAR files, and ticket attachments can leak credentials.

### 3.1. What Can an Attacker Control?

An attacker can control:

- `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature`.
- Method, URL, query, headers, and raw body upstream of the gateway.
- Request frequency, timing, and payloads to observe **status/body/timing**.
- Strings containing CRLF, tabs, JSON escapes, or huge inputs to trigger **log injection**.
- A compromised credential of their own tenant to probe lateral movement across tenant/merchant boundaries.

Attackers normally **lack** direct Vault read access, yet they can exploit exception logs, debug endpoints, or misconfigured APM dashboards to infer sensitive details.

### 3.2. “Show Only in Debug Mode” Is Insufficient

Debug mode can be accidentally enabled in production, and logs are aggregated automatically and retained longer than key lifetimes. A secret inside a debug log is still a security incident. Never rely on `if (log.isDebugEnabled())` to guard raw secret contents.

### 3.3. Logs and Traces Are Not Strictly “Private”

Support staff, APM vendors, log forwarders, and service accounts read telemetry. Log permissions are almost always broader than Vault permissions. Writing raw shared secrets into logs widens the attack surface and violates **least privilege**.

## 4. Public Error Contract: Helpful Without Leaking Internals

A backend-to-backend HMAC API can publish a safe error set that **never reflects untrusted inputs**:

| Scenario | Public HTTP | Illustrative Public Code | Creates Authenticated Principal? |
| --- | ---: | --- | --- |
| Missing/bad HMAC, unknown client/key, revoked key | 401 | `invalid_request_authentication` | No |
| Stale timestamp / nonce replay | 401 | `invalid_request_authentication` | No |
| Malformed HTTP framing or invalid request shape | 400 | `invalid_request` | No |
| Signed body exceeds size limit | 413 | `payload_too_large` | No |
| Gateway rate limiting | 429 | `too_many_requests` | No |
| KMS/Vault/catalog/replay store unavailable | 503 | `authentication_temporarily_unavailable` | No |
| Valid HMAC, principal lacks permission | 403 | `access_denied` | Yes |
| Valid HMAC, resource belongs to another tenant | 403 or 404 per policy | `access_denied` or `not_found` | Yes |
| Unexpected application bug | 500 | `internal_error` | Do not infer from status |

Illustrative 401 response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="payments"
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_request_authentication","requestId":"r-opaque-123"}
```

**`HMAC` in the challenge is an illustrative internal scheme** that the API must define itself; it is not a universal standard name across all providers. HTTP 401 requires an appropriate authentication challenge. If the API uses a different contract, never arbitrarily return `Basic` or `Bearer`.

### 4.1. Guiding Clients Without Exposing Keys

Partners can receive public documentation explaining:

- Sign method/URI/headers/body per the **versioned canonical contract**.
- Keep timestamps within the official window.
- Generate a fresh nonce and re-sign when retrying.
- Contact support with the **`requestId`**, never with the shared secret.

Put this guidance in **API documentation** rather than reflecting internal diagnostics inside individual error responses.

### 4.2. Never Confuse 401 and 403

When the HMAC fails, the server does not know who the caller is → **401**. When MAC and anti-replay pass, the server knows the principal, yet resource authorization denies access → **403** (or 404 under a resource-hiding policy).

Turning every denial into 401 does not hide secrets better; it breaks semantics, triggers wrong retry behavior, and blinds authorization monitoring.

### 4.3. 503 Is Fail-Closed, Not Caller Authentication Failure

During a Vault/Redis outage, the server **lacks evidence** to verify. Never admit the request, and never claim the client's key is wrong. `503` lets callers apply backoff and keeps operational ownership clear.

Never pick an arbitrary `Retry-After` number without an underlying backoff policy or reliable recovery estimate.

## 5. Authentication Oracles: Preventing Key-Existence Leaks via Errors

A common mistake is emitting distinct errors per lookup branch:

```json
{"error":"tenant-42 exists but client-api is unknown"}
```

```json
{"error":"key k-2026-11 is revoked; use k-2026-12"}
```

```json
{"error":"signature mismatch; expected ..."}
```

These three responses let attackers learn whether tenants/clients/key IDs exist, where key rotation stands, and data aiding follow-up attacks.

**Recommended design:**

```text
Internal reasons:
  MISSING_SIGNATURE
  MALFORMED_SIGNATURE
  UNKNOWN_CREDENTIAL
  KEY_NOT_VERIFY_ELIGIBLE
  BAD_MAC
  TIMESTAMP_OUT_OF_WINDOW
  NONCE_ALREADY_USED

Public:
  HTTP 401
  {"error":"invalid_request_authentication"}
```

### 5.1. Generic Responses Do Not Mean Zero Observability

Internal reasons remain essential for access-controlled metrics and audits:

```text
auth.outcome    = rejected
reasonCategory  = bad_mac
routeTemplate   = /v1/tenants/{tenantId}/payments
requestId       = server-generated opaque ID
responseStatus  = 401
```

**Never** place raw signatures, expected tags, raw bodies, or secret-store locators into the event.

### 5.2. Uniform Status/Body Alone Does Not Eliminate Timing Oracles

Even with identical 401 bodies, latency can still differ between unknown and known keys due to:

- Vault/cache hits vs. misses.
- Database access patterns.
- Skipping HMAC computation on unknown credentials.
- Key version/tenant policy lookups.
- Rate limiting and HTTP connection behavior.

`MessageDigest.isEqual` does not make **the entire endpoint constant-time**. If your threat model covers timing enumeration, measure and minimize variance, rate-limit, and load-test. Never sacrifice correctness by “picking a dummy key and accepting if its MAC matches”; if dummy computation is used at all, keep it strictly reviewed and **never grant a principal**.

### 5.3. Public Errors Must Not Be Influenced by Client Input

Do not do this:

```java
// WRONG: reflects keyId/nonce into HTTP response.
response.getWriter().write(
    "{\"error\":\"Unknown key " + request.getHeader("X-Key-Id") + "\"}");
```

Beyond enumeration, attacker-controlled strings can cause response injection or broken JSON if poorly escaped. Use only **allowlisted error codes and constants** in public responses.

## 6. Boundary Between Safe Metadata and Authentication Proof

Some details may be shown **through an authenticated, authorized support channel**, yet must never appear automatically in public error responses.

| Support Need | Low-Risk Approach | Avoid |
| --- | --- | --- |
| Client asks why 401 occurred | Return `requestId`, point to canonical contract docs | Echoing expected MAC or raw canonical bytes |
| Customer lost key | Provision **new credential** via secure enrollment | “Reminding” them of the raw secret in an HTTP error |
| Partner rotating keys | Authenticated management API shows permitted key IDs/statuses | Public error announcing which new key is active |
| Key A incident | Revocation event in ACL-protected audit log | Logging raw key A or dumping caches |
| Wrong body signature | Debug with **test-only fixture** and sender-side hashes | Pasting production bodies/secrets into public pastebins |
| Need correlation | Server-generated request ID and audit category | Full Authorization header, cookies, or nonces |
| Tenant ownership mismatch | Generic denial and protected policy audit | Response revealing which tenant owns the merchant |

### 6.1. A “Key Fingerprint” Is Not Automatically Safe

An unkeyed `SHA-256(secret)` helps link logs, yet if the secret has weak entropy or is password-derived, fingerprints enable dictionary attacks. Never expose raw secret hashes/fingerprints in public errors.

When correlation is truly needed in internal telemetry, use an **access-controlled opaque server-generated key record ID**, or keyed pseudonymization using a separate key with rotation/ACL policies. **Never** reuse the request's HMAC key to generate log fingerprints arbitrarily.

### 6.2. Never Return “Expected Signature” for Debugging Convenience

The expected signature is a server-computed MAC output. Returning expected bytes for attacker-chosen requests creates a **MAC oracle**: with enough control over messages, an attacker obtains valid tags for those messages and can replay them within the freshness window if gaps exist.

Even when visible to only a few callers, it remains an architectural flaw. **Never place expected MACs into public responses.**

### 6.3. Canonical Requests Can Carry Sensitive Data

A canonical request can contain queries with emails/merchant IDs, `X-Nonce` headers, body digests, and tenant paths. Never echo full canonical requests in production to prove “what the server signed”. Debug canonicalization using **golden fixtures**, test environments, or client-side tools operating on **the client's own data**.

## 7. Error Semantics and Trust Boundaries in Spring Security

In Spring MVC Servlet, custom HMAC filters usually run before authorization filters and may sit **before** `ExceptionTranslationFilter`:

```text
SecurityContextHolderFilter
       |
HmacAuthenticationFilter
       |  -> Invalid MAC -> AuthenticationEntryPoint -> 401
       |  -> Vault down  -> safe 503
       v
ExceptionTranslationFilter
       |
AuthorizationFilter
       |  -> authenticated-but-denied -> AccessDeniedHandler -> 403
       v
Controller
```

`ExceptionTranslationFilter` primarily catches `AuthenticationException` and `AccessDeniedException` thrown **downstream** inside its wrapped chain. If a custom HMAC filter ahead of `ExceptionTranslationFilter` throws `BadCredentialsException` directly, **do not blindly assume** ETF will convert it to 401.

### 7.1. Safe Structuring

- At the **HMAC filter**: catch `HmacRejectedException` explicitly and call `AuthenticationEntryPoint`; backend unavailable → 503; malformed/size errors per contract.
- At the **authorization layer**: `AccessDeniedHandler` handles 403 once the principal is authenticated.
- At the **business layer**: `@ControllerAdvice`/business error handlers manage domain validation and DB errors.
- At the **generic server boundary**: unexpected exceptions → generic 500 + protected alerts, **never stack traces**.

### 7.2. Never Wrap `chain.doFilter` in a Catch-All Turning Errors into 401

```java
// WRONG: turns downstream 403/500 into "Invalid HMAC".
try {
    verifyHmac();
    chain.doFilter(request, response);
} catch (Exception any) {
    response.sendError(401, any.getMessage());
}
```

This snippet has **two bugs**: catching too broad a scope and returning `any.getMessage()`, which can leak internals or secrets. Even without secrets, HTTP 401 is wrong when the MAC passed yet permissions failed.

### 7.3. `@ControllerAdvice` Does Not Cover All Servlet Filter Exceptions

`@ControllerAdvice` operates within Spring MVC exception resolution. A custom filter may throw before `DispatcherServlet`, so never treat advice as the sole anti-leak boundary.

## 8. Exception Taxonomy Design: Internal Reasons, Fixed Public Messages

Separate internal reasons from what HTTP clients observe.

```java
import org.springframework.security.core.AuthenticationException;

public final class HmacAuthRejectedV1
        extends AuthenticationException {

    public enum Reason {
        MISSING_CREDENTIAL,
        MALFORMED_CREDENTIAL,
        UNKNOWN_CREDENTIAL,
        KEY_INACTIVE,
        BAD_MAC,
        TIMESTAMP_OUT_OF_WINDOW,
        NONCE_REPLAY
    }

    private final Reason internalReason;

    public HmacAuthRejectedV1(Reason internalReason) {
        // Never embed clientId, keyId, secret, expected MAC,
        // or canonical request in the exception message.
        super("HMAC authentication rejected");
        this.internalReason =
            java.util.Objects.requireNonNull(internalReason);
    }

    public Reason internalReason() {
        // For protected internal metrics/audits only.
        return internalReason;
    }
}
```

Backend unavailability gets its own type:

```java
public final class HmacBackendUnavailableV1
        extends RuntimeException {

    public enum Dependency {
        KEY_CATALOG, SECRET_MANAGER, REPLAY_STORE
    }

    private final Dependency dependency;

    public HmacBackendUnavailableV1(
            Dependency dependency, Throwable cause) {

        super("HMAC verification dependency unavailable",
              cause);
        this.dependency =
            java.util.Objects.requireNonNull(dependency);
    }

    public Dependency dependency() {
        return dependency;
    }
}
```

### 8.1. Why Separate `cause` from Public Messages?

A `cause` from a secret-manager SDK can carry internal HTTP URLs, secret locators, request headers, or access-token context depending on the library. **Never serialize throwables** into HTTP responses and **never log raw causes unconditionally**.

On secure incident channels, you may retain sanitized exception traces under access control, while public responses emit only constant error codes.

### 8.2. Never Use Exception Messages to Carry Dynamic Credential Data

```java
// WRONG: formatters/toString/loggers can automatically emit the message.
throw new BadCredentialsException(
    "Expected HMAC " + expectedTagB64
    + " for secret " + secretB64);
```

Even if the current handler ignores the message, another layer might invoke `ex.toString()`, a logger, or a tracer capturing exception details. **At the source**, keep secrets and expected tags out of exception messages and custom causes.

### 8.3. Exception Classification Helps Operations Too

- `HmacAuthRejectedV1` = **client-supplied request failed policy**.
- `HmacBackendUnavailableV1` = **system could not verify**.
- `AccessDeniedException` = **authenticated principal lacked permission**.
- Unknown programming exceptions = **bugs**.

Never map all exceptions to `BAD_MAC`; doing so hides outages and tricks partners into pointless key rotations.

## 9. Java 17: Public Error Response DTO Without Secret Fields

One safeguard against accidental serialization is a DTO with **strictly two allowed fields**:

```java
public record HmacPublicErrorV1(
        String error,
        String requestId) {

    public HmacPublicErrorV1 {
        if (!java.util.Set.of(
                "invalid_request_authentication",
                "invalid_request",
                "payload_too_large",
                "too_many_requests",
                "authentication_temporarily_unavailable",
                "access_denied",
                "internal_error").contains(error)) {
            throw new IllegalArgumentException(
                "Unsupported public error code");
        }

        if (requestId == null
                || !requestId.matches("[A-Za-z0-9_-]{8,80}")) {
            throw new IllegalArgumentException(
                "Invalid server-generated request id");
        }
    }
}
```

Serialized by Jackson/Spring MVC, this record produces:

```json
{
  "error": "invalid_request_authentication",
  "requestId": "rOpaqu3_Example42"
}
```

**Never add** fields like `debugSecret`, `expectedSignature`, `keyExists`, or `exceptionStackTrace`, even behind `if (debug)` in production.

### 9.1. `requestId` Must Be Server-Issued

Attackers can send `X-Request-Id` with CRLF or huge strings to inject logs. If accepting client-supplied correlation IDs, strictly validate length/charset and keep them separate from **trusted server-generated IDs**.

For example, use `UUID.randomUUID()` formatted cleanly; never seed IDs with HMAC secrets or full request bodies.

### 9.2. Error DTOs Are One Layer, Not Complete Protection

A response writer might still mistakenly call `response.sendError(500, exception.getMessage())` bypassing the DTO, or a gateway might append debug headers. Always run **integration tests against actual HTTP responses**, not just DTO constructor unit tests.

## 10. Java 17: Allowlisted HTTP Error Writer and `no-store`

For Servlet `HttpServletResponse`, create a writer accepting **constant status/error codes**, never raw exceptions.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import jakarta.servlet.http.HttpServletResponse;

public final class SafeHmacHttpErrorsV1 {
    private SafeHmacHttpErrorsV1() {}

    public static void unauthorized(
            HttpServletResponse response,
            String trustedRequestId) throws IOException {

        if (!response.isCommitted()) {
            // Private HTTP HMAC scheme published by the API.
            response.setHeader("WWW-Authenticate",
                    "HMAC realm=\"payments\"");
        }

        write(response, 401,
                "invalid_request_authentication",
                trustedRequestId);
    }

    public static void unavailable(
            HttpServletResponse response,
            String trustedRequestId) throws IOException {

        write(response, 503,
                "authentication_temporarily_unavailable",
                trustedRequestId);
    }

    public static void forbidden(
            HttpServletResponse response,
            String trustedRequestId) throws IOException {

        write(response, 403,
                "access_denied",
                trustedRequestId);
    }

    public static void write(
            HttpServletResponse response,
            int status,
            String code,
            String trustedRequestId) throws IOException {

        // Never let callers pass arbitrary error strings.
        if (!java.util.Set.of(
                "invalid_request_authentication",
                "authentication_temporarily_unavailable",
                "access_denied",
                "invalid_request",
                "payload_too_large",
                "too_many_requests",
                "internal_error").contains(code)) {
            throw new IllegalArgumentException(
                "Unknown public error code");
        }

        if (response.isCommitted()) {
            // Cannot safely alter an already-sent response.
            return;
        }

        String requestId = new HmacPublicErrorV1(
                code, trustedRequestId).requestId();

        response.setStatus(status);
        response.setCharacterEncoding(
                StandardCharsets.UTF_8.name());
        response.setContentType("application/json");
        response.setHeader("Cache-Control", "no-store");
        response.setHeader("Pragma", "no-cache");

        response.getWriter().write(
                "{\"error\":\"" + code
              + "\",\"requestId\":\"" + requestId + "\"}");
    }
}
```

### 10.1. Intentional Design Choices

- `code` comes exclusively from **allowlist constants**, never `ex.getMessage()`.
- `trustedRequestId` is generated/validated at a server-side boundary.
- `401` carries `WWW-Authenticate` per the API's custom contract.
- `Cache-Control: no-store` prevents caching responses carrying metadata.
- `setStatus` + writer keeps body control explicit; never call `sendError(..., secretBearingMessage)`.
- If the response is already committed, the writer never attempts **a second response**.

### 10.2. Failures After the HTTP Response Has Committed

If a downstream handler already streamed a 200 response before throwing, you cannot reliably replace it with a 401/503. **That is why HMAC must be verified before business logic runs or emits response bytes.**

### 10.3. Is String-Concatenated JSON Safe Here?

In this example, `code` and `requestId` have strict grammars without quotes, backslashes, CRLF, or free-form user input. In larger applications, use a JSON serializer on **allowlisted DTOs**; the essential rule remains **never putting raw `Throwable` or credential objects into DTOs**.

## 11. Java 17: `AuthenticationEntryPoint` and `AccessDeniedHandler`

Spring Security separates these two handlers:

```java
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.access.AccessDeniedHandler;

public final class HmacSecurityHandlersV1 {
    private HmacSecurityHandlersV1() {}

    public static AuthenticationEntryPoint entryPoint() {
        return (request, response, failure) -> {
            String id = ServerRequestIdsV1.getOrCreate(request);
            SafeHmacHttpErrorsV1.unauthorized(response, id);
        };
    }

    public static AccessDeniedHandler accessDeniedHandler() {
        return (request, response, denied) -> {
            String id = ServerRequestIdsV1.getOrCreate(request);
            SafeHmacHttpErrorsV1.forbidden(response, id);
        };
    }
}
```

Helper generating server-side request IDs:

```java
import jakarta.servlet.http.HttpServletRequest;
import java.util.UUID;

public final class ServerRequestIdsV1 {
    private static final String ATTR =
            ServerRequestIdsV1.class.getName() + ".requestId";

    private ServerRequestIdsV1() {}

    public static String getOrCreate(
            HttpServletRequest request) {

        Object current = request.getAttribute(ATTR);
        if (current instanceof String known) {
            return known;
        }

        // UUID contains no key material and takes no untrusted
        // input as authority.
        String created =
                UUID.randomUUID().toString().replace("-", "");
        request.setAttribute(ATTR, created);
        return created;
    }
}
```

**Note:** `AuthenticationEntryPoint` is for unauthenticated or invalid authentication; `AccessDeniedHandler` is for authenticated callers lacking permission. Never invoke `HmacSecurityHandlersV1.entryPoint()` for general business exceptions.

## 12. Anti-Pattern: Logging the Entire HMAC Verification Context

Easy to write, dangerous in practice:

```java
// DO NOT DO THIS: 'debug' does not justify logging credentials.
log.warn("HMAC failed: key={}, secret={}, expected={}, actual={}, canonical={}",
        keyId, secret, expectedMac, suppliedSignature, canonical);
```

Risks:

1. If `secret` is a `String`/Base64, the logger writes the **entire secret**.
2. `expectedMac` is secret-derived output that attackers must never see.
3. `suppliedSignature` is proof replayable within short windows.
4. `canonical` may expose signed URIs, body hashes, nonces, and identifying data.
5. `keyId` from the request is untrusted and can carry log-forging/control characters if unparsed.
6. Log collectors/APMs can replicate logs across tenants or third-party vendors.

**Replace with an allowlisted structured event:**

```text
event=HMAC_AUTH_REJECTED
requestId=7fd641e1bd034ef88e2369b56e16d1b2
result=rejected
reason=BAD_MAC
routeTemplate=/v1/tenants/{tenantId}/payments
algorithm=HmacSHA256
publicStatus=401
```

In this sample log, there are no raw keys, key values, supplied/expected MACs, nonces, or bodies.

### 12.1. Blacklist Redaction Is Usually Insufficient

A blacklist stripping `password`, `secret`, and `token` misses:

- `Authorization`, `X-Signature`, `X-Api-Key`.
- `hmacKey`, `clientSecret`, `credentialValue`.
- Custom nested properties like `config.auth.hmac.shared`.
- Base64 secrets embedded in exception messages without field names.
- HTTP response headers echoing `X-Debug-Canonical`.
- Multi-line logs and escaped representations.

**Prefer an allowlist**: emit only fields explicitly designed to be safe; never log whole request objects or maps expecting regexes to scrub them afterward.

### 12.2. Never Rely on `toString()` of Request or Credential Records

Auto-generated `record.toString()` or Lombok `@Data` can dump every field into logs. A record holding `byte[]` happens to print an object identity rather than bytes, yet **never rely on current `toString()` quirks for security**, as fields may later become `String` or serializers may encode byte arrays.

Keep **audit metadata records** strictly separate from **secret-bearing objects**.

### 12.3. Logger Arguments Can Still Be Captured Unintentionally

Even when `log.debug` is disabled, instrumentation or appenders may inspect throwables/arguments if configured; never even construct messages holding raw secrets. Never write `String.format("secret=%s", ...)` prior to checking debug flags.


## 13. Java 17: Keep HMAC Keys Short-Lived and Out of Exceptions

A shared secret stored in Vault/KMS/secret manager may be fetched by a resolver as an **owned raw byte array** to compute the MAC. Even when secret bytes never reach the error DTO, they can still leak if code accidentally:

- Converts them to `String`, hex, or Base64 for debugging.
- Embeds `secret` in a `RuntimeException` message.
- Lets `Exception.toString()` on a credential wrapper print the secret.
- Stores `SecretKeySpec`, `rawKey`, or `expectedTag` inside `Authentication.credentials`.
- Dumps local variables to error reporting/APM tools.
- Serializes a key-holding object inside an API response.

### 13.1. MAC Primitive: Never Log Expected Tags or Secrets

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacFullTagVerifierV1 {
    private HmacFullTagVerifierV1() {}

    // rawKey must be a copy owned by the current request;
    // this function performs best-effort zeroization.
    public static boolean matches(
            byte[] ownedRawKey,
            byte[] canonicalBytes,
            String suppliedBase64Tag)
            throws GeneralSecurityException {

        Objects.requireNonNull(ownedRawKey);
        Objects.requireNonNull(canonicalBytes);

        try {
            // Required format: full 32-byte HMAC-SHA256,
            // canonical 44-char padded Basic Base64.
            if (ownedRawKey.length != 32) {
                // Server provisioning/configuration bug;
                // never disguise as 401 HMAC mismatch.
                throw new IllegalStateException(
                    "Invalid provisioned HMAC key length");
            }

            if (suppliedBase64Tag == null
                    || !suppliedBase64Tag.matches(
                            "[A-Za-z0-9+/]{43}=")) {
                return false;
            }

            final byte[] suppliedTag;
            try {
                suppliedTag = Base64.getDecoder()
                        .decode(suppliedBase64Tag);
            } catch (IllegalArgumentException malformed) {
                return false;
            }

            if (suppliedTag.length != 32
                    || !Base64.getEncoder()
                        .encodeToString(suppliedTag)
                        .equals(suppliedBase64Tag)) {
                return false;
            }

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(
                    ownedRawKey, "HmacSHA256"));
            byte[] expectedTag = mac.doFinal(canonicalBytes);

            // Never pass expectedTag to loggers/responses.
            try {
                return MessageDigest.isEqual(
                        expectedTag, suppliedTag);
            } finally {
                Arrays.fill(expectedTag, (byte) 0);
            }
        } finally {
            // Best effort: JVM/HSM/libs may retain copies.
            Arrays.fill(ownedRawKey, (byte) 0);
        }
    }
}
```

**Limits of this example:** this class only checks the full tag. **Credential lookup, key ownership/state/rotation, canonical requests, timestamps, atomic nonces, tenant scoping, and authorization must be handled by other layers**. Returning `true` from `matches` **does not automatically grant access**.

### 13.2. Why Never Print “Expected vs. Received” on Mismatch?

Engineers often write:

```java
// NEVER DO THIS.
throw new IllegalArgumentException(
    "Expected tag=" + Base64.getEncoder()
       .encodeToString(expectedTag)
    + ", received=" + suppliedBase64Tag);
```

That turns the exception into a container for authentication proofs, whose message can travel to gateways, HTTP errors, or APMs. Throw `new HmacAuthRejectedV1(Reason.BAD_MAC)` instead. To diagnose mismatches, use **public golden fixtures** or local integration tests with test-only secrets.

### 13.3. Zeroing `byte[]` Is Best-Effort Only

`Arrays.fill(ownedRawKey, (byte) 0)` only clears the array owned by the verifier; the secret manager, JCA provider, native libraries, or heap copies may retain bytes. Never claim “secrets are completely wiped from RAM”.

For high-throughput keys, production systems may use secret manager caching or HSM MAC interfaces, while enforcing lifecycle, revocation, IAM, heap-dump policies, and log hygiene. Never zeroize a **shared cached `byte[]`** still used by concurrent requests; adapters must pass a **per-request owned copy** to the helper above.

### 13.4. Never Provision Secrets Through Error Endpoints

A key rotation error is no excuse to return the raw key to a caller inside JSON. If a client needs credential re-issuance, use an **authenticated provisioning workflow** with secure transport, bounded display duration, and revocation policies. Never use HMAC verification responses to “remind” callers of shared secrets.

## 14. `SecurityContext` Holds Only Trusted Principal and Authorities

A verified caller should be a compact record with zero secret-bearing fields:

```java
import java.security.Principal;
import java.util.List;
import java.util.Objects;
import org.springframework.security.core.GrantedAuthority;

public final class HmacVerifiedIdentityV1 {
    private HmacVerifiedIdentityV1() {}

    public record HmacPrincipal(
            String tenantId,
            String principalId,
            String clientId) implements Principal {

        public HmacPrincipal {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(principalId);
            Objects.requireNonNull(clientId);

            if (tenantId.isBlank()
                    || principalId.isBlank()
                    || clientId.isBlank()) {
                throw new IllegalArgumentException(
                        "Missing authenticated identity");
            }
        }

        @Override public String getName() {
            return tenantId + ":" + principalId;
        }
    }

    public record VerifiedCaller(
            HmacPrincipal principal,
            List<GrantedAuthority> authorities) {

        public VerifiedCaller {
            Objects.requireNonNull(principal);
            Objects.requireNonNull(authorities);
            authorities = List.copyOf(authorities);
        }
    }
}
```

**Trust contract:** `VerifiedCaller` is returned by the HMAC verifier only when **credential, full MAC, timestamp window, and single-use nonce all pass**. Principal and `GrantedAuthority` values must come from trusted key/authorization catalogs, never from caller-declared `X-Role` headers or request bodies.

### 14.1. Never Store the Raw HMAC Key in `Authentication.credentials`

`UsernamePasswordAuthenticationToken.authenticated(principal, null, authorities)` is a clean adapter option post-verification. Set credentials to `null`, not the shared key or HMAC tag. Tokens can surface in debug dumps, `toString()`, or security events.

### 14.2. Principals and Secrets Have Separate Lifecycles

When rotating key A→B, the same service principal may sign with two key versions during a planned grace period. Never change business identity merely because the key ID rotated.

**When key A is revoked**, requests using A must never yield a `VerifiedCaller`, even if the MAC matches mathematically. Key lifecycle rules must run **before** creating an authenticated context.

## 15. Servlet Filter: Safely Mapping Errors Before Business Operations

This **Spring MVC servlet** sample shows where to place public response writers and cleanup. `HmacRequestVerifierV1` is a domain interface that fully verifies HMAC, timestamp/nonce, and key state, and prepares a **replayable request wrapper** if it consumed the body.

```java
import jakarta.servlet.http.HttpServletRequest;

public interface HmacRequestVerifierV1 {
    record Result(
            HttpServletRequest replayableRequest,
            HmacVerifiedIdentityV1.VerifiedCaller caller) {}

    // Only return when authenticated.
    // If body was consumed, replayableRequest MUST replay
    // exactly the bytes that were verified.
    Result verify(HttpServletRequest input);
}
```

Filter using selective exception classification:

```java
import java.io.IOException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.web.filter.OncePerRequestFilter;

public final class SafeHmacAuthenticationFilterV1
        extends OncePerRequestFilter {

    private final HmacRequestVerifierV1 verifier;
    private final AuthenticationEntryPoint entryPoint;

    public SafeHmacAuthenticationFilterV1(
            HmacRequestVerifierV1 verifier,
            AuthenticationEntryPoint entryPoint) {
        this.verifier = java.util.Objects.requireNonNull(verifier);
        this.entryPoint = java.util.Objects.requireNonNull(entryPoint);
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        SecurityContextHolder.clearContext();
        String trustedRequestId =
                ServerRequestIdsV1.getOrCreate(request);

        try {
            // Catch only errors from the verification phase.
            final HmacRequestVerifierV1.Result result;
            try {
                result = verifier.verify(request);
            } catch (HmacAuthRejectedV1 rejected) {
                // Never read rejected.getMessage() or
                // exception cause to put into response.
                entryPoint.commence(
                        request, response, rejected);
                return;
            } catch (HmacBackendUnavailableV1 unavailable) {
                SafeHmacHttpErrorsV1.unavailable(
                        response, trustedRequestId);
                return;
            }

            if (result == null
                    || result.caller() == null
                    || result.replayableRequest() == null) {
                // Fail closed when verifier violates contract.
                entryPoint.commence(
                    request, response,
                    new HmacAuthRejectedV1(
                        HmacAuthRejectedV1.Reason.BAD_MAC));
                return;
            }

            var caller = result.caller();
            Authentication authentication =
                UsernamePasswordAuthenticationToken.authenticated(
                    caller.principal(), null,
                    caller.authorities());

            SecurityContext context =
                    SecurityContextHolder.createEmptyContext();
            context.setAuthentication(authentication);
            SecurityContextHolder.setContext(context);

            // Downstream exceptions are handled by authorization /
            // MVC / server error boundaries, NEVER caught as 401 BAD_MAC.
            chain.doFilter(result.replayableRequest(), response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

**Non-negotiable requirements:**

- `verifier.verify(...)` must verify HMAC **over exact HTTP bytes** per the published canonical contract, not merely look up key IDs.
- Since bodies may be readable only once, `Result.replayableRequest()` must preserve exact raw body bytes for MVC. When body reading isn't needed, it may return the original request.
- `HmacAuthRejectedV1` invokes the entry point with a **generic public response**, regardless of internal reason.
- `HmacBackendUnavailableV1` returns 503/fails closed—never falls back to another secret or accepts.
- When `verifier` throws an unexpected runtime exception, it propagates to the generic 500 boundary while clearing context.
- `chain.doFilter` sits outside the verifier's catch block, so downstream `AccessDeniedException` never mutates into 401.
- Never place full request bodies, raw secrets, or expected tags into `SecurityContext`.
- `finally` clears ThreadLocal even on handler failures or client disconnects.

### 15.1. Filter Running Ahead of `ExceptionTranslationFilter`

Inserting an HMAC filter before `UsernamePasswordAuthenticationFilter` can place it **ahead of `ExceptionTranslationFilter`**. Exceptions thrown directly by the HMAC filter are not guaranteed to be caught by ETF; therefore, this example explicitly invokes `AuthenticationEntryPoint` on auth rejections.

**Never** assume `@ControllerAdvice` catches all servlet filter exceptions; it serves Spring MVC handler exception resolution.

### 15.2. Unexpected Verifier Failures

If a failure occurs after fetching the secret yet before HMAC finishes, the verifier implementation must wipe owned key bytes inside `finally`. The filter **never** attempts to populate `Authentication` on verifier errors. Generic 500 responses must likewise use **safe constant messages** without echoing throwables or causes.

### 15.3. Never Register the Filter Twice

In Spring Boot, instantiating the filter via `new` inside `SecurityFilterChain` avoids a filter bean being auto-registered on the servlet container **and** inserted into the Spring Security chain. Double execution can read the body twice or double-claim the nonce, then leak internal exceptions down the error path.

## 16. Spring Security Config: Separate Entry Point and Access Denied Handler

Sample configuration for a **pure backend HMAC API** without cookie-based browser authentication:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.security.web.context.NullSecurityContextRepository;

@Configuration
public class SafeHmacSecurityConfigV1 {

    @Bean
    SecurityFilterChain hmacChain(
            HttpSecurity http,
            HmacRequestVerifierV1 verifier)
            throws Exception {

        var entryPoint =
                HmacSecurityHandlersV1.entryPoint();

        var filter = new SafeHmacAuthenticationFilterV1(
                verifier, entryPoint);

        http
            .securityMatcher("/v1/**")
            .securityContext(c -> c.securityContextRepository(
                new NullSecurityContextRepository()))
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .exceptionHandling(e -> e
                .authenticationEntryPoint(entryPoint)
                .accessDeniedHandler(
                    HmacSecurityHandlersV1.accessDeniedHandler()))
            .authorizeHttpRequests(a -> a
                .requestMatchers(
                    HttpMethod.POST, "/v1/tenants/*/payments")
                    .hasAuthority("payments:create")
                .anyRequest().authenticated())
            .addFilterBefore(
                filter, UsernamePasswordAuthenticationFilter.class);

        return http.build();
    }
}
```

### 16.1. Why Stateless and `NullSecurityContextRepository`?

This API's HMAC authentication is **per-request**. Never persist the context into an `HttpSession` so a subsequent unsigned request appears authenticated. `NullSecurityContextRepository` blocks repository persistence, though it **does not** replace the stateful anti-replay nonce store shared across nodes.

### 16.2. Why Disable CSRF in This Example?

Because this profile exclusively uses machine-to-machine HMAC credentials and **never relies on browser cookies for authentication**. If the application uses session/cookie authentication on other routes, CSRF protection must still be configured for those routes. Never copy `csrf.disable()` blindly when browser flows exist.

### 16.3. Route Matchers and Multi-Chain Setups

`securityMatcher("/v1/**")` does not cover `/v2/**`, actuator, admin key-rotation endpoints, or WebSockets. Other routes require dedicated security chains; never leave a permit-all fallback accidentally exposing data.

### 16.4. Public Errors Can Differ Between Server Edge and Application

Gateways/WAFs may emit 413/429/502/504 ahead of Spring Security. Always test **gateway responses too**, not only Java filters, to make sure signed headers or secret-store paths never appear on edge error pages.

## 17. Structured Logging: Allowlist from Event Construction

A safe audit event should carry a **fixed set of fields**, avoiding serializing any `HttpServletRequest`, `Authentication`, or `Throwable`.

Example:

```java
import java.util.Objects;
import org.slf4j.Logger;

public final class HmacSafeAuditV1 {
    private HmacSafeAuditV1() {}

    public enum Outcome {
        VERIFIED, REJECTED, UNAVAILABLE,
        AUTHORIZATION_DENIED
    }

    public enum Category {
        NONE, BAD_MAC, INVALID_CREDENTIAL,
        TIMESTAMP, REPLAY, KEY_CATALOG,
        SECRET_MANAGER, REPLAY_STORE, POLICY
    }

    public record Event(
            String serverRequestId,
            Outcome outcome,
            Category category,
            int httpStatus) {

        public Event {
            Objects.requireNonNull(serverRequestId);
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(category);
            if (!serverRequestId.matches("[a-f0-9]{32}")) {
                throw new IllegalArgumentException(
                    "Request ID must be server-issued UUID hex");
            }
            if (httpStatus < 100 || httpStatus > 599) {
                throw new IllegalArgumentException(
                    "Invalid HTTP status");
            }
        }
    }

    public static void write(Logger log, Event event) {
        Objects.requireNonNull(log);
        Objects.requireNonNull(event);

        // Log only trusted short ID + enum names + status.
        log.info(
            "hmac_auth requestId={} outcome={} category={} status={}",
            event.serverRequestId(),
            event.outcome().name(),
            event.category().name(),
            event.httpStatus());
    }
}
```

**There is no `rawSecret` field to log**, nor any throwable `getMessage()`, `X-Signature`, or canonical request.

### 17.1. Internal Reasons Still Require Access Control

`Category.BAD_MAC` or `KEY_CATALOG` aids operations, yet can indirectly disclose credential inventory if broad users read logs. Gate audit access by role, retention, and tenant/operations scope. Public clients receive only generic errors.

### 17.2. Why Never Log Untrusted `clientId` Directly?

HTTP header values may hold CRLF, Unicode control characters, or megabytes of data if upstream omits limits. When correlation by client ID is needed, log only the **authenticated ID from the trusted catalog** after validation and under retention policies; never log full secrets or claimed roles.

### 17.3. Changing Log Formats Does Not Make Untrusted Inputs Safe

JSON logging or structured events simplify parsing, yet putting a raw secret into a `"secret"` field still leaks it. **Choose safe fields first** rather than expecting JSON escaping or obfuscation to protect secrets.

### 17.4. Never Automatically Log `Throwable` for Every HMAC Rejection

`BAD_MAC` and nonce replay rejections can happen at high volume. Recording full stack traces per request wastes resources and risks embedding request metadata inside exception chains. Log safe categories/metrics for normal rejections, and route **sanitized backend incident stack traces** to restricted channels.

## 18. MDC: Cross-Thread and Telemetry Leaks

`MDC` (Mapped Diagnostic Context) typically carries request IDs, tenant IDs, and trace context. It is often **stored in ThreadLocal** and can bleed across pooled threads if not cleared.

```java
// DO NOT DO THIS: attaching HMAC credentials to logging context.
org.slf4j.MDC.put("secret", sharedSecretBase64);
org.slf4j.MDC.put("signature", request.getHeader("X-Signature"));
org.slf4j.MDC.put("rawBody", rawBodyJson);
```

Many logging patterns automatically print **all MDC fields** (`%X`). When that happens, secrets leak into unrelated log statements across the app.

### 18.1. MDC Should Hold Policy-Approved Values Only

```java
import org.slf4j.MDC;

public final class SafeMdcScopeV1 implements AutoCloseable {
    private final String previousRequestId;

    public SafeMdcScopeV1(String trustedRequestId) {
        if (trustedRequestId == null
                || !trustedRequestId.matches("[a-f0-9]{32}")) {
            throw new IllegalArgumentException(
                "Invalid trusted requestId");
        }

        previousRequestId = MDC.get("requestId");
        MDC.put("requestId", trustedRequestId);
    }

    @Override
    public void close() {
        if (previousRequestId == null) {
            MDC.remove("requestId");
        } else {
            MDC.put("requestId", previousRequestId);
        }
    }
}
```

Use with `try-with-resources` for **synchronous scopes**:

```java
try (var scope = new SafeMdcScopeV1(trustedRequestId)) {
    // Log only safe fields, never secrets.
    auditService.recordSafeEvent();
}
```

This example does not automatically propagate MDC across async executors or Reactor pipelines; those models need explicit context propagation and cleanup.

### 18.2. Reactor/WebFlux Cannot Naively Rely on Servlet-Style ThreadLocal MDC

In WebFlux, reactive execution switches threads; setting MDC on an incoming request expecting it to “follow” operators breaks. Use properly configured Reactor Context / OpenTelemetry context propagation, **never store raw secrets in context**, and verify logs/traces across multi-threaded operators.

### 18.3. `@Async` and Executors

Executor worker threads are reused. One task can accidentally carry stale MDC from `tenant-42` into `tenant-99` if copying/cleanup is buggy. Use task decorators or controlled context propagation, always clearing or restoring scoped values inside `finally`.

## 19. APM, Tracing, and Exception Recording: Leaks Beyond Loggers

Tracing agents can automatically capture:

- HTTP request headers, query strings, and response statuses.
- Error stack traces, `exception.message`, and `exception.stacktrace`.
- DB/HTTP client spans, URLs, and request/response bodies.
- Baggage propagated to downstream services.
- Custom attributes attached via `span.setAttribute(...)`.

**Never put** raw keys, full signatures, Authorization headers, canonical requests, signed bodies, or secret-store credentials into span attributes, events, or baggage.

### 19.1. Safe Span Attributes

```text
hmac.auth.outcome = "rejected"
hmac.auth.reason_category = "bad_mac"
http.response.status_code = 401
http.route = "/v1/tenants/{tenantId}/payments"
service.name = "payments-api"
```

Avoid:

```text
hmac.secret.base64 = ...
hmac.expected_mac = ...
http.request.header.authorization = ...
http.request.body = ...
hmac.canonical_request = ...
```

### 19.2. `recordException(e)` Is Not Safe by Default

OpenTelemetry/APM `recordException` captures `exception.message` and stack traces. If an upstream SDK throws an exception containing a secret path or header, exported traces leak it.

- Construct **safe domain exceptions** at the source without keys or expected MACs.
- Audit instrumentation auto-capture settings and redaction configs.
- For backend incidents, emit sanitized categories/traces only to ACL-protected telemetry rather than dumping raw throwables everywhere.
- Confirm tracing baggage does not propagate secrets via HTTP headers to other services.

### 19.3. Sentry, Crashlytics, APM Agents, and Heap Dumps

Even when application loggers use allowlists, an error reporter may attach request objects, session details, environment variables, or local variables automatically.

Configure:
- Sensitive-field scrubbing **prior to upload**, not only in the dashboard UI.
- Disable request body / raw sensitive header capture on HMAC routes.
- Sanitize secret-store exceptions.
- Enforce ACLs/retention on artifacts and crash dumps.
- Test with real sentinel values to prove zero leaks.

Never assume a plugin with “redaction enabled” suffices until you inspect the stored output on the vendor side.

## 20. Metrics and Dashboards: Bound Cardinality, Exclude Credentials from Labels

Metrics are widely readable and retained long-term. A common instrumentation flaw:

```text
hmac_auth_failure{
  client_id="<raw X-Client-Id>",
  signature="<full Base64 tag>",
  secret="<raw key>",
  nonce="<raw nonce>"
} 1
```

**Never do this.** Secrets and signatures must never become metric labels. Raw user-supplied IDs cause **high cardinality** and let attackers exhaust metrics backend memory.

### 20.1. Recommended Metric Labels

```text
hmac_auth_total{result="success"}
hmac_auth_total{result="rejected",reason="bad_mac"}
hmac_auth_total{result="rejected",reason="timestamp"}
hmac_auth_total{result="rejected",reason="replay"}
hmac_auth_backend_unavailable_total{dependency="secret_manager"}
hmac_auth_backend_unavailable_total{dependency="replay_store"}
hmac_auth_response_total{status="401"}
hmac_auth_response_total{status="503"}
hmac_key_revocation_propagation_seconds
```

`result`, `reason`, and `dependency` use **finite enum vocabularies**. Never attach raw `clientId`/`keyId`/`nonce` to per-request metrics. When customer-level breakdown is required, use restricted audit events or rollups with tightly bounded labels.

### 20.2. Avoid “Hashing the Signature into a Metric Label”

A SHA-256 of a signature still generates a distinct label per request, causing cardinality explosion and enabling correlation of signed attempts. Never use content-derived identifiers as default metric labels.

### 20.3. Separate Security Monitoring from Business Authorization

HMAC `BAD_MAC` is **authentication rejected**, whereas `payments:create` denial is **authorization denied**. Separating these metrics helps distinguish key rotation incidents from permission rollouts without dumping full context or key material onto dashboards.

## 21. Reverse Proxies, API Gateways, and Web Application Firewalls

A gateway can generate error responses before a request ever reaches Spring Security:

```text
Internet client
    |
    v
CDN / WAF          -> 400/413/429 response
    |
    v
API Gateway        -> 401/403/502/504 response
    |
    v
Spring Security    -> 401/403/503 response
    |
    v
Business service
```

If the gateway enables verbose request/response logging, it can capture `X-Signature`, `Authorization`, queries/bodies, or internal `X-Original-URI` headers **even when the Java app logs nothing**.

### 21.1. Header Redaction at Every Layer

Headers treated as sensitive in an HMAC profile (depending on contract):

```text
Authorization
X-Signature
X-Api-Key
X-Hmac-Signature
X-Client-Secret
Cookie
Set-Cookie
Proxy-Authorization
```

`X-Client-Id`, `X-Key-Id`, `X-Timestamp`, and `X-Nonce` may not hold raw secrets yet need not be recorded verbatim in every access log. Enforce **default-deny capture** or field allowlists at each layer.

### 21.2. Never Trust Inbound Debug Headers

A client might send:

```http
X-Debug-Hmac: true
X-Return-Canonical: true
X-Log-Signature: true
```

Never allow clients to toggle internal disclosure policy via headers. Production debug modes, if any exist, must require authenticated administrative channels, policy/approval, and still never emit raw keys or expected MACs.

### 21.3. Never Echo Untrusted Headers

```http
X-Original-URI: /internal/keys?secret=...
X-Authenticated-Principal: admin
```

Internet-originating internal headers must be stripped/validated at the gateway. Never return them in HTTP errors or log them as trusted identities. For HMAC, if the gateway rewrites the public URI, verify before rewriting or protect canonical public-target metadata passed to the backend.

### 21.4. Proxy Errors Do Not Mean the Backend Rejected HMAC

A `502 Bad Gateway` may stem from a network/KMS outage ahead of the app; public responses should emit a generic gateway message without exposing private upstream IPs, stack traces, or secret-store URLs. Link correlation IDs between gateway and backend through a trusted mechanism.

## 22. Multi-Tenancy and Key Rotation: Never Leak Credential Inventory

In multi-tenant systems, credential lookups must be scoped by:

```text
(tenantId, clientId, environment, purpose, keyId)
```

Two tenants might share names like `client-api` and `k-2026-11`, yet hold **independent raw secrets**. A public 401 must never return:

```json
{
  "tenant": "tenant-42",
  "client": "client-api",
  "knownKeys": ["k-2026-10", "k-2026-11"],
  "currentSigner": "k-2026-11",
  "verifyOnlyUntil": "2026-12-01T00:00:00Z",
  "secretLocator": "vault://prod/tenant-42/client-api"
}
```

Such details belong strictly in an **authenticated management UI/API** scoped to the proper tenant/client with auditing—never in an HMAC authentication failure response.

### 22.1. Planned Rotation vs. Emergency Revocation

- **Planned:** key A may remain `VERIFY_ONLY` briefly to aid client cutover to B. Public HMAC errors should not announce which of A/B is active.
- **Compromise:** key A is `REVOKED` and must not verify even with a valid MAC; never grant a grace period to a leaked key.
- **Secret store unavailable:** return 503/fail closed; never fall back to a previously revoked key.

When a key leaks into logs, it is a **security incident**; revoke and rotate according to blast radius rather than merely turning on log redaction.

### 22.2. Secret Paths Can Leak Tenant Topology

Even without raw secret bytes, a locator like `vault://prod/tenants/tenant-42/client-api/key-B` reveals tenant names, environments, deployment layout, and key rotation. Exclude locators from error bodies and broad telemetry. Secret manager access must rely on a server-side trusted catalog/IAM, never a caller-supplied path.

### 22.3. Caller-Supplied Tenant ID Headers Are Untrusted

A caller-declared `X-Tenant-Id: tenant-42` is only a candidate lookup hint. Only after MAC and key-record ownership verify should an authenticated tenant principal be created. Never write unverified `X-Tenant-Id` into an audit field named `authenticatedTenant`.

## 23. Replay Protection and Idempotency in the Error Contract

For an HMAC request:

```text
Client request:
  keyId      = k-2026-11
  timestamp  = T1
  nonce      = N1
  signature  = HMAC(secret, canonical T1/N1/body)

Server:
  full MAC pass
  timestamp pass
  replayStore.reserveOnce(principal, N1) = true
  -> authenticated
```

When the exact same request is re-sent:

```text
replayStore.reserveOnce(principal, N1) = false
-> authentication rejected, public 401 generic
```

### 23.1. Why Not Return “Nonce N1 Already Used at ...”?

Echoing nonces and timestamps can provide a replay-state oracle, expose internal processing, or leak request details. Public responses only need `invalid_request_authentication`; internal `NONCE_REPLAY` reasons can drive rate limiting and security alerts.

### 23.2. Redis Timeout Differs from Duplicate Nonce

- `false`: server **knows** the nonce already exists → reject.
- Timeout/unavailable: server **cannot verify** uniqueness → 503/fail closed.
- Never fall back to a local in-memory allowlist to preserve availability across multiple pods/regions.

### 23.3. Retrying After Timeout

A request that reserved its nonce may finish business execution while the response drops. On retry, the client uses a **fresh timestamp, fresh nonce, and fresh signature**, keeping the business `Idempotency-Key` for the same intent. The server never needs to echo the old raw nonce in HTTP errors for the client to retry.

### 23.4. Never Treat an Idempotency Key as an HMAC Secret

`Idempotency-Key` is a business request identifier, not a shared secret. Scope it by authenticated principal/tenant with privacy/length rules, and avoid logging unbounded keys in metrics. Even on idempotency cache hits, authenticate and authorize before returning cached results.

## 24. Resource Authorization and 403: Do Not Reveal Tenant/Resource Existence

If tenant-42's HMAC is valid yet the caller requests a merchant belonging to tenant-99:

```text
HMAC verification:
  authenticated tenant = tenant-42
  principal = svc-payments-42
  authorities = [payments:create]

Business authorization:
  requested merchantId = m-99 (belongs to tenant-99)
  -> DENY
```

This is **not** `BAD_MAC`. Still, a `403` response can inadvertently leak:

```json
{
  "error":"access_denied",
  "actualOwnerTenant":"tenant-99",
  "resourceExists":true,
  "adminContacts":["alice@example.org"]
}
```

Never do this. If the threat model prohibits confirming resource existence, return **404 not found** under a consistent API policy while blocking cross-tenant access and ensuring timing/lookup patterns do not leak sensitive data.

### 24.1. Use Only the Trusted Principal in Policies

Authorization services must not take tenant identity from an unverified `X-Tenant-Id` header. Use the **authenticated principal** constructed from the verified credential record and tenant boundary, then check resource ownership.

### 24.2. 403 Can Arise Later via Method Security

Spring `@PreAuthorize`/`AuthorizationManager` may deny access after the filter sets `Authentication`. If a filter catches downstream `AccessDeniedException` and returns HMAC 401, the system misclassifies the error and risks confusing debug info.

### 24.3. Exclude Internal Authorization Policies from Errors

Never return expressions like `hasAuthority('ROLE_ADMIN') && tenantId == ...` or lists of missing permissions. Those help attackers map privilege-escalation paths; authenticated/self-service permission-discovery APIs require a dedicated contract.


## 25. Public Golden HMAC Vectors for Secret-Free Debugging

One way to help partners fix canonicalization **without asking for shared secrets** is publishing **test-only HMAC vectors**: a public raw key, fixed request, body hash, and expected signature. These vectors are strictly for unit tests and **never represent production credentials**.

Lesson profile: `HMAC-ERROR-REDACTION-V1`, HMAC-SHA-256, full 32-byte tag, padded Basic Base64.

Sample request:

```http
POST /v1/tenants/tenant-42/payments?merchantId=m-42 HTTP/1.1
Content-Type: application/json
X-Tenant-Id: tenant-42
X-Client-Id: client-api
X-Key-Id: k-test-01
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <Base64 Basic full HMAC tag>

{"orderId":"O-42","amountMinor":250000,"currency":"VND"}
```

The body is **56 UTF-8 bytes**, with no trailing LF:

```json
{"orderId":"O-42","amountMinor":250000,"currency":"VND"}
```

Body SHA-256 lowercase hex:

```text
eaeb86c57439a64c80d023bc882535c45ebfcabb7617add8d2a628637faab41a
```

**Public test key**, 32 raw bytes shown in hex:

```text
00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff
```

**Canonical request of exactly 11 lines**, joined by LF (`\n`), with no trailing LF; **282 UTF-8 bytes**:

```text
HMAC-ERROR-REDACTION-V1
POST
/v1/tenants/tenant-42/payments
merchantId=m-42
content-type:application/json
tenant-id:tenant-42
client-id:client-api
key-id:k-test-01
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
eaeb86c57439a64c80d023bc882535c45ebfcabb7617add8d2a628637faab41a
```

Full HMAC-SHA-256:

```text
Tag HEX, 32 bytes:
8c1e8ef89ea2824cca4601835727e240a84eff22d8797de8d2c6b6b56eb2338e

Tag Base64 Basic padded, 44 ASCII chars:
jB6O+J6igkzKRgGDVyfiQKhO/yLYeX3o0sa2tW6yM44=
```

### 25.1. When the Body Amount Changes

If `amountMinor` changes from `250000` to `250001`:

```json
{"orderId":"O-42","amountMinor":250001,"currency":"VND"}
```

New body SHA-256:

```text
db14082abf9cce1c093d31baca5cb661e24b54afe5650eb13f5bef67bb217d28
```

New tag (if re-signed with the test key):

```text
R6AG20QO/8bpXldoh8VSI1LHrmcC0tAvbURIIgipU5Y=
```

If an attacker keeps the old tag `jB6O+...`, MAC mismatches → **generic 401**, with no expected tag in the error response.

### 25.2. When Changing Tenant

If **both path and signed tenant ID** change to `tenant-99` while keeping the same **test-only** key:

```text
uqIECPkJk8TSEgKLCusjVYnvj48m1TLoe3s8Qrq94fU=
```

The tag changes because canonical identity/target changed. In production, `tenant-99` must hold **separate key material**, and the verifier looks up strictly within the tenant/client/environment/purpose/keyId scope without falling back to `tenant-42`'s secret.

### 25.3. Three Vectors for Comparison

| Input | Body Length | Canonical Length | Base64 Full Tag |
| --- | ---: | ---: | --- |
| Valid | 56 B | 282 B | `jB6O+J6igkzKRgGDVyfiQKhO/yLYeX3o0sa2tW6yM44=` |
| Body amount +1 | 56 B | 282 B | `R6AG20QO/8bpXldoh8VSI1LHrmcC0tAvbURIIgipU5Y=` |
| Tenant/path changed | 56 B | 282 B | `uqIECPkJk8TSEgKLCusjVYnvj48m1TLoe3s8Qrq94fU=` |

**The values above are computed independently from raw body bytes and the raw 32-byte test key.** They enable debugging in development environments **without ever writing production secrets or expected tags to logs**.

### 25.4. Test Vectors Do Not Mean Similar Requests Will Authenticate

Even a valid test MAC is rejected if timestamp `1795856400` falls outside the current window, the nonce is already consumed, or the key is inactive. Unit tests must use `Clock.fixed` and test replay stores per contract to cover those layers.

## 26. JUnit 5: Verifying Golden Vectors Without Production Credentials

This Java 17 snippet uses JCA `Mac` and SHA-256 directly, decoupled from Spring Security; no production secrets:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class HmacErrorRedactionGoldenV1Test {

    static byte[] body(long amountMinor) {
        return ("{\"orderId\":\"O-42\",\"amountMinor\":"
            + amountMinor + ",\"currency\":\"VND\"}")
            .getBytes(StandardCharsets.UTF_8);
    }

    static byte[] canonical(
            String tenant, byte[] rawBody)
            throws Exception {

        String bodyHash = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256")
                .digest(rawBody));

        return String.join("\n",
            "HMAC-ERROR-REDACTION-V1",
            "POST",
            "/v1/tenants/" + tenant + "/payments",
            "merchantId=m-42",
            "content-type:application/json",
            "tenant-id:" + tenant,
            "client-id:client-api",
            "key-id:k-test-01",
            "x-timestamp:1795856400",
            "x-nonce:AAAAAAAAAAAAAAAAAAAAAA",
            bodyHash).getBytes(StandardCharsets.UTF_8);
    }

    static byte[] testKey() {
        return HexFormat.of().parseHex(
            "00112233445566778899aabbccddeeff"
          + "00112233445566778899aabbccddeeff");
    }

    static String sign(
            String tenant, byte[] rawBody)
            throws Exception {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(
            testKey(), "HmacSHA256"));

        return Base64.getEncoder().encodeToString(
            mac.doFinal(canonical(tenant, rawBody)));
    }

    @Test
    void originalMatchesIndependentFixture()
            throws Exception {

        byte[] raw = body(250000);
        assertEquals(56, raw.length);
        assertEquals(282,
            canonical("tenant-42", raw).length);

        assertEquals(
            "eaeb86c57439a64c80d023bc882535c45ebfcabb7617add8d2a628637faab41a",
            HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                    .digest(raw)));

        assertEquals(
            "jB6O+J6igkzKRgGDVyfiQKhO/yLYeX3o0sa2tW6yM44=",
            sign("tenant-42", raw));
    }

    @Test
    void tamperedBodyMustChangeExpectedMac()
            throws Exception {

        assertEquals(
            "R6AG20QO/8bpXldoh8VSI1LHrmcC0tAvbURIIgipU5Y=",
            sign("tenant-42", body(250001)));

        assertNotEquals(
            sign("tenant-42", body(250000)),
            sign("tenant-42", body(250001)));
    }

    @Test
    void tenantBindingMustChangeMac()
            throws Exception {

        assertEquals(
            "uqIECPkJk8TSEgKLCusjVYnvj48m1TLoe3s8Qrq94fU=",
            sign("tenant-99", body(250000)));
    }

    @Test
    void fullTagVerifierDoesNotAcceptTamperedBody()
            throws Exception {

        byte[] originalCanonical =
            canonical("tenant-42", body(250000));
        byte[] tamperedCanonical =
            canonical("tenant-42", body(250001));

        // Secret array is zeroized by helper; allocate fresh copy each call.
        assertTrue(HmacFullTagVerifierV1.matches(
            testKey(), originalCanonical,
            "jB6O+J6igkzKRgGDVyfiQKhO/yLYeX3o0sa2tW6yM44="));

        assertFalse(HmacFullTagVerifierV1.matches(
            testKey(), tamperedCanonical,
            "jB6O+J6igkzKRgGDVyfiQKhO/yLYeX3o0sa2tW6yM44="));
    }
}
```

### 26.1. Why Are Expected Test MACs Present in Source Code?

These are **public, deterministic test fixtures**. They use no production keys and carry no authentication value in production. We do not forbid test signatures in docs: we forbid leaking **production secrets, production expected MACs, and actual signed requests** through errors and telemetry.

### 26.2. Where Should Fixtures Live?

In real projects, keep fixtures in test-only scopes and never bundle test keys into production configs. CI runs cryptographic byte tests via JCA without reading production Vault credentials to generate golden snapshots.

## 27. Sentinel Secret Tests: Proving Errors Contain No Sensitive Data

A test suite should place an **easily recognizable dummy value** into leak-prone spots, then assert that **HTTP responses** and **captured log appenders/test trace exporters** never contain that value.

**Use canary/test-only strings exclusively**—never use raw production secrets in leak tests.

### 27.1. Testing Responses When the Verifier Rejects

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

class HmacErrorExposureV1Test {

    // NOT a production key; test sentinel only.
    static final String SENTINEL =
        "TEST_ONLY_SECRET_CANARY_4fc8d2c1e952";

    static MockHttpServletRequest request() {
        return new MockHttpServletRequest(
            "POST", "/v1/tenants/tenant-42/payments");
    }

    @Test
    void generic401MustNotExposeKeyOrExpectedSignature()
            throws Exception {

        HmacRequestVerifierV1 rejectedVerifier = input -> {
            throw new HmacAuthRejectedV1(
                HmacAuthRejectedV1.Reason.BAD_MAC);
        };

        var filter = new SafeHmacAuthenticationFilterV1(
            rejectedVerifier,
            HmacSecurityHandlersV1.entryPoint());

        var response = new MockHttpServletResponse();
        AtomicBoolean called = new AtomicBoolean();

        filter.doFilter(
            request(), response,
            (req, res) -> called.set(true));

        assertFalse(called.get());
        assertEquals(401, response.getStatus());

        String responseText =
            response.getContentAsString();

        assertTrue(responseText.contains(
            "invalid_request_authentication"));

        assertFalse(responseText.contains(SENTINEL));
        assertFalse(responseText.contains("expectedSignature"));
        assertFalse(responseText.contains("secretLocator"));
        assertFalse(responseText.contains("vault://"));

        assertEquals(
            "no-store",
            response.getHeader("Cache-Control"));
    }

    @Test
    void backendCauseWithCanaryMustNotEscapeTo503()
            throws Exception {

        HmacRequestVerifierV1 unavailable = input -> {
            // Simulate SDK accidentally embedding secret in cause.
            throw new HmacBackendUnavailableV1(
                HmacBackendUnavailableV1.Dependency.SECRET_MANAGER,
                new IllegalStateException(
                    "Dangerous external cause: " + SENTINEL));
        };

        var filter = new SafeHmacAuthenticationFilterV1(
            unavailable,
            HmacSecurityHandlersV1.entryPoint());

        var response = new MockHttpServletResponse();

        filter.doFilter(
            request(), response,
            (req, res) ->
                fail("Unavailable verifier must stop chain"));

        assertEquals(503, response.getStatus());
        assertFalse(
            response.getContentAsString().contains(SENTINEL));
        assertFalse(
            response.getContentAsString()
                .contains("Dangerous external cause"));
    }
}
```

**Important caveat:** the canary appears in test sources because the test declares it. The objective is ensuring **the canary never appears in process outputs**, such as HTTP responses, logs, traces, metrics, or crash reports—you cannot simply grep the entire codebase expecting the canary string to be absent.

### 27.2. Testing the Logger with Captured Events

When using Logback in test scope, attach a test appender to `HmacSafeAuditV1`'s logger and inspect formatted messages:

```java
import static org.junit.jupiter.api.Assertions.*;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

class HmacSafeAuditV1Test {

    @Test
    void auditEventNeverSerializesSecretFields() {

        var logger = (ch.qos.logback.classic.Logger)
            LoggerFactory.getLogger(HmacSafeAuditV1.class);

        var appender = new ListAppender<ILoggingEvent>();
        appender.start();
        logger.addAppender(appender);

        try {
            HmacSafeAuditV1.write(logger,
                new HmacSafeAuditV1.Event(
                    "7fd641e1bd034ef88e2369b56e16d1b2",
                    HmacSafeAuditV1.Outcome.REJECTED,
                    HmacSafeAuditV1.Category.BAD_MAC,
                    401));

            String output = appender.list.stream()
                .map(ILoggingEvent::getFormattedMessage)
                .collect(java.util.stream.Collectors.joining());

            assertTrue(output.contains("BAD_MAC"));
            assertFalse(output.contains(
                HmacErrorExposureV1Test.SENTINEL));
            assertFalse(output.contains("secret="));
            assertFalse(output.contains("expectedMac="));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
```

**Also test** KMS client loggers, HTTP client loggers, gateway access logs, and APM exporters. A unit test on `HmacSafeAuditV1` alone does not prove every logger system-wide is safe.

### 27.3. Check Multiple Encodings of the Same Secret

When a test holds raw sentinel bytes, assert across all encodings:

- Raw text sentinel.
- Base64-encoded sentinel.
- Hex-encoded sentinel.
- URL-encoded/JSON-escaped representations.
- Upper/lowercase variants or chunked fragments if exporters split messages.

Never inject these variants into public errors for testing; assert **none appear in outputs**. For production secrets, never generate encoded strings to “search logs” unless an incident plan defines safe handling.

### 27.4. High-Security Negative Tests

- Exception `getCause()` contains canary → client still receives only a safe error.
- `X-Key-Id` holds CRLF/long strings → never reflected into logs or responses.
- Unknown/revoked/bad MAC → identical public status and body shape.
- Failed HMAC → no authenticated principal, business logic never executes.
- Backend unavailable → 503, never falls back to stale secret.
- Authorization denied → 403, never exposes owning tenant.
- Caller sends debug flags/headers → no extra `expectedMac` fields emitted.
- Throwable serializer/`@ControllerAdvice` → never inserts stack traces or raw headers into JSON.

## 28. WebFlux: Same Principles, Different Response Mechanism

In Spring WebFlux, errors may emit from a `Mono` or `Flux`. `ReactiveSecurityContextHolder` carries authentication via **Reactor Context** rather than Servlet ThreadLocal. Error handling must stay scoped to **the verification publisher** so downstream exceptions are not mis-caught.

Illustrative publisher:

```java
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

public final class SafeReactiveHmacFilterV1
        implements WebFilter {

    public interface Verifier {
        // Mono.just(VerifiedCaller) only after full HMAC,
        // key lifecycle, timestamp, and atomic nonce PASS.
        Mono<HmacVerifiedIdentityV1.VerifiedCaller> verify(
            ServerWebExchange exchange);
    }

    private final Verifier verifier;

    public SafeReactiveHmacFilterV1(Verifier verifier) {
        this.verifier = java.util.Objects.requireNonNull(verifier);
    }

    private enum Kind {
        VALID, REJECTED, UNAVAILABLE
    }

    private record Decision(
            Kind kind,
            HmacVerifiedIdentityV1.VerifiedCaller caller) {

        static Decision verified(
                HmacVerifiedIdentityV1.VerifiedCaller caller) {
            return new Decision(Kind.VALID, caller);
        }

        static Decision rejected() {
            return new Decision(Kind.REJECTED, null);
        }

        static Decision unavailable() {
            return new Decision(Kind.UNAVAILABLE, null);
        }
    }

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange,
            WebFilterChain chain) {

        // Map verifier exceptions only; never wrap
        // chain.filter(...) in onErrorResume.
        Mono<Decision> phase = verifier.verify(exchange)
            .switchIfEmpty(Mono.error(
                new HmacAuthRejectedV1(
                    HmacAuthRejectedV1.Reason.BAD_MAC)))
            .map(Decision::verified)
            .onErrorResume(
                HmacAuthRejectedV1.class,
                error -> Mono.just(Decision.rejected()))
            .onErrorResume(
                HmacBackendUnavailableV1.class,
                error -> Mono.just(Decision.unavailable()));

        return phase.flatMap(decision -> {
            if (decision.kind() == Kind.REJECTED) {
                return ReactiveSafeHmacErrorsV1.write(
                    exchange, 401,
                    "invalid_request_authentication");
            }

            if (decision.kind() == Kind.UNAVAILABLE) {
                return ReactiveSafeHmacErrorsV1.write(
                    exchange, 503,
                    "authentication_temporarily_unavailable");
            }

            var caller = decision.caller();

            Authentication auth =
                UsernamePasswordAuthenticationToken
                    .authenticated(
                        caller.principal(),
                        null,
                        caller.authorities());

            return chain.filter(exchange)
                .contextWrite(
                    ReactiveSecurityContextHolder
                        .withAuthentication(auth));
        });
    }
}
```

Allowlisted response writer:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class ReactiveSafeHmacErrorsV1 {
    private ReactiveSafeHmacErrorsV1() {}

    public static Mono<Void> write(
            ServerWebExchange exchange,
            int status,
            String code) {

        if (!java.util.Set.of(
            "invalid_request_authentication",
            "authentication_temporarily_unavailable",
            "access_denied").contains(code)) {
            return Mono.error(new IllegalArgumentException(
                "Unknown public error code"));
        }

        var response = exchange.getResponse();
        if (response.isCommitted()) {
            return Mono.error(new IllegalStateException(
                "Response already committed"));
        }

        response.setStatusCode(
            HttpStatusCode.valueOf(status));
        response.getHeaders().setContentType(
            MediaType.APPLICATION_JSON);
        response.getHeaders().setCacheControl("no-store");

        if (status == 401) {
            response.getHeaders().set(
                "WWW-Authenticate",
                "HMAC realm=\"payments\"");
        }

        byte[] json = ("{\"error\":\"" + code + "\"}")
            .getBytes(StandardCharsets.UTF_8);

        return response.writeWith(
            Mono.fromSupplier(() ->
                response.bufferFactory().wrap(json)));
    }
}
```

### 28.1. Never Use `subscribe()` to Run Verification Out-of-Band

```java
// WRONG: authentication runs in a detached publisher,
// allowing business logic to run before the result completes.
verifier.verify(exchange).subscribe();
return chain.filter(exchange);
```

Properly compose with `flatMap` so the chain runs **only after the verifier emits `VerifiedCaller`** and sets Reactor Context.

### 28.2. Body Handling in a Reactive Verifier

If HMAC signs the SHA-256 of the raw body, `Verifier.verify(exchange)` must **consume the body once, cap bytes, compute the MAC, and supply a `ServerHttpRequestDecorator`** holding the exact bytes downstream. The `WebFilter` snippet above illustrates **error mapping and context** only, not body replay. Never copy it verbatim to sign the body and then leave controllers reading an already-consumed `Flux<DataBuffer>`.

### 28.3. Do Not Misuse Error Hooks

`doOnError(error -> log.error("{}", error))` can print `Throwable.toString()` containing sensitive causes. Use safe error categories, tracing scrubbers, and proper correlation IDs. Never place raw HMAC secrets inside Reactor Context or tracing baggage.

### 28.4. Authorization Denial Remains 403

In the success branch, `chain.filter(exchange)` is left to Spring Security authorization and error handling; never wrap it in a catch-all `onErrorResume(Throwable.class, e -> 401)`. Missing permissions after HMAC are not invalid signatures.

## 29. Integration Tests: Verify Real HTTP Responses, Not Just DTOs

`MockMvc`/`WebTestClient` tests must prove **status, headers, JSON body, absence of secrets, and zero business side effects**.

| Test | HTTP Status | Must Never Disclose |
| --- | ---: | --- |
| Missing signature | 401 | Expected MAC, key status |
| Malformed Base64 signature | 401 | Parser stack trace |
| Wrong HMAC | 401 | Secret, expected tag, canonical bytes |
| Unknown client | 401 | List of registered clients |
| Unknown key | 401 | Available key IDs |
| Revoked key | 401 | Rotation timeline |
| Expired key | 401 | Internal `verifyUntil` |
| Stale timestamp | 401 | Exact server clock/internal TTL unless contracted |
| Nonce replay | 401 | Stored nonce/replay cache state |
| Secret manager timeout | 503 | Vault path/host/token, cause message |
| Replay store timeout | 503 | Redis URL/credentials |
| Catalog DB exception | 503 or generic 5xx | SQL query/parameters |
| Malformed framing/duplicate signed header | 400/401 per API contract | Header debug dump |
| Body > allowed size | 413 | Body contents/partial payload |
| Rate limiting | 429 | Internal quota state and sensitive identifiers |
| Valid HMAC, missing authority | 403 | Authorization policy expression |
| Valid HMAC, merchant in another tenant | 403/404 | Owning tenant identity |
| Downstream unexpected exception | 500 | Stack trace, raw request data |
| Gateway 502/504 | 502/504 | Internal upstream URL/secrets |
| Response already committed | Do not write second response | Secrets/canonical data on fallback error page |

### 29.1. MockMvc / Spring Security

Use `@SpringBootTest` + `@AutoConfigureMockMvc` or `MockMvcBuilders.webAppContextSetup(...).apply(springSecurity())` to run the real filter chain. Unit tests invoking the filter standalone check only response mapping, not filter ordering or route coverage.

**`@WithMockUser` does not prove HMAC verification works.** It injects pre-built authentication—useful for testing authorization, yet separate from end-to-end HMAC signed request tests.

### 29.2. WebTestClient / Spring WebFlux

Use `@SpringBootTest` + `@AutoConfigureWebTestClient` or `WebTestClient` bound to the application context. For reactive bodies, verify **exact downstream bytes** too; hashing accurately in a filter while the handler receives altered bytes is a security defect.

### 29.3. Inject Canaries into Leak-Prone Spots

In test profiles, inject sentinels into:

- Secret manager SDK exception cause.
- Forged `X-Signature` and `Authorization` headers.
- `keyId` containing escaped characters.
- Raw body carrying markers.
- Mock trace/APM exporter.
- Mock gateway upstream 502 message.
- Structured audit event with bounded fields.

Assert the sentinel **never appears in HTTP bodies/headers, log outputs, or exported telemetry**, while allowed fields like server request IDs and generic statuses remain present.

### 29.4. Reused Key IDs Across Tenants

When `tenant-42/client-api` and `tenant-99/client-api` share the text `k-test-01`, they must use distinct key material and catalog records. Tenant-42's HMAC grants zero read access to tenant-99, and public errors must not disclose another tenant's key existence. Test negative cross-tenant lookups and cache scoping.

## 30. Security and Fault-Injection Test Matrix

### 30.1. Unit Tests for Public Errors and Serialization

| ID | Case | Expectation |
| --- | --- | --- |
| U01 | Missing signature | Generic public 401 |
| U02 | Unknown client | Same body shape as `BAD_MAC` |
| U03 | Unknown key | Never returns registered keys |
| U04 | Revoked key | Never reveals key version/state |
| U05 | Malformed Base64 tag | Never echoes supplied bytes |
| U06 | Truncated tag | Rejects; never accepts prefixes |
| U07 | `BAD_MAC` | Never returns expected tag |
| U08 | Canonicalization mismatch | Never echoes canonical request |
| U09 | Stale timestamp | Never writes signed timestamp in response |
| U10 | Nonce replay | Never exposes replay-store entry |
| U11 | Secret-store unavailable | 503, hides Vault path/cause |
| U12 | Catalog DB unavailable | 503/5xx, hides SQL |
| U13 | Replay-store timeout | 503, hides Redis URL |
| U14 | Wrong server-configured HMAC key length | Internal failure; never “valid MAC” |
| U15 | Secret-bearing exception cause | Public response omits sentinel |
| U16 | Log invocation with credential | Linter/test blocks credential serialization |
| U17 | Safe event `toString()` | Omits raw secret/tag/body |
| U18 | `HmacPublicErrorV1` serializer | Emits allowlisted fields only |
| U19 | `requestId` input with CRLF | Rejected by validation |
| U20 | Inbound `X-Debug-Hmac` | Does not enable debug secret output |
| U21 | Base64/hex encoded sentinel | Absent from responses/logs |
| U22 | Spring error handler `include-message` | Does not expose cause |
| U23 | Response committed | Never writes a second error body |
| U24 | Authorization denied | 403, never disguised as `BAD_MAC` |
| U25 | Wrong tenant merchant | Does not leak actual owner |
| U26 | Key cache metadata | Never logs secret locator |
| U27 | `Authentication.credentials` | Null / holds no raw key |
| U28 | Session/cookie reuse | Never replaces per-request signature |
| U29 | Golden fixture original | Full tag matches |
| U30 | Golden fixture tampered amount | New tag differs and old tag rejected |
| U31 | Golden fixture changed tenant | Canonical tag changes |
| U32 | Internal logging enum category | Bounded vocabulary, no raw inputs |

### 30.2. Integration Tests for End-to-End Leak Boundaries

| ID | Scenario | Expectation |
| --- | --- | --- |
| I01 | 401 from invalid HMAC via gateway | No `X-Debug-Signature`/raw auth header |
| I02 | 401 from revoked key | Does not leak key catalog inventory |
| I03 | 503 during Vault outage | Does not leak Vault URL/token |
| I04 | 503 during Redis outage | Does not leak Redis config/stack |
| I05 | 403 missing `payments:create` | Does not leak policy details |
| I06 | 403/404 cross-tenant resource | Does not leak owning tenant |
| I07 | 413 from WAF before app | Gateway error page never echoes raw body |
| I08 | 429 rate limit | Does not leak per-user private quotas |
| I09 | Client sends Authorization with canary | Access logs/header capture redacted |
| I10 | Request body contains canary | APM capture disabled/sanitized |
| I11 | Exception cause contains canary | Absent from HTTP body/logs/traces |
| I12 | Caller debug toggle | Does not expose expected MAC |
| I13 | WebFlux exception event | Reactor tracing exposes no secrets |
| I14 | HMAC filter ahead of ETF | Proper 401 entrypoint, no 500 stack trace |
| I15 | Downstream `AccessDeniedException` | 403, not caught by HMAC filter as 401 |
| I16 | Downstream DB 500 | Generic body, no SQL/secrets |
| I17 | Gateway public URI rewrite | Never echoes raw canonical request on MAC mismatch |
| I18 | HTTP/2 lowercase + duplicate headers | Rejects ambiguous request and logs safely |
| I19 | Secret rotation in grace | Key state stays private, no public inventory |
| I20 | Emergency revoked key | Mathematically valid MAC still returns 401 |
| I21 | Multi-region stale key cache | Meets revocation SLA, logs no key material |
| I22 | Same keyId text across tenants | Scope isolation and generic failures |
| I23 | Two pods same nonce | Only one passes; never echoes nonce |
| I24 | Both gateway and backend reserve nonce | Test catches double-consumption bug |
| I25 | Payment retry across A→B key rotation | Stable `Idempotency-Key`, no double charge |
| I26 | Intermediary caches error body | `Cache-Control: no-store` enforced |
| I27 | Error `Throwable` auto-capture | APM scrubbing verified |
| I28 | Crash report upload | Does not attach env secrets/raw headers |
| I29 | Support export/HAR file | HMAC-bearing headers scrubbed |
| I30 | Logs forwarded to vendor SIEM | Meets ACL/retention/sanitizer policies |

### 30.3. Fault Injections to Test

```text
F1. Vault timeout with secret locator in SDK exception message.
F2. Redis timeout when nonce reservation may already have succeeded.
F3. SQL exception from key catalog containing query parameters.
F4. Duplicate X-Signature headers across HTTP/1.1 -> HTTP/2 gateway.
F5. Unknown key vs. valid key with bad MAC: compare status/body/latency distributions.
F6. Client sends X-Debug-Hmac: true.
F7. Client sends X-Key-Id with CRLF/log-injection payload.
F8. DataBuffer/Servlet body reader throws mid-raw-body.
F9. Security filter set context, then controller throws AccessDeniedException.
F10. Controller streams partial response then throws RuntimeException.
F11. HMAC filter accidentally registered twice, double-consuming nonces.
F12. Emergency revocation of key A while region B cache stays verify-only.
F13. Secret store returns shared cached raw key array that gets zeroized by mistake.
F14. APM agent configured to capture HTTP request headers/body.
F15. Crash dump/heap dump taken while verifier holds key in RAM.
F16. Stale MDC from earlier request lingering on pooled thread.
F17. WebFlux Reactor pipeline switching worker threads across operators.
F18. Support ticket auto-attaches full HAR file.
F19. Gateway returns 502 embedding internal upstream hostname.
F20. Client retries old signed request generating multiple log lines.
```

For each fault, confirm **zero secrets/proofs enter HTTP responses, logs, metrics, tracing, or support artifacts**, zero authentication bypasses occur, contracted error statuses apply, and operations retain safe correlation.

## 31. Pre-Production Review Checklist

### 31.1. Secrets and Authentication Rules

- [ ] Raw shared secrets exist only in protected secret managers and minimal memory; never enter error responses.
- [ ] Base64/hex encodings of secrets are never logged.
- [ ] Expected HMAC tags, full supplied tags, and raw canonical requests are never returned.
- [ ] Signatures enforce full 32 raw bytes and canonical Base64; truncated tags are rejected.
- [ ] Credential lookup scopes strictly to tenant/client/environment/purpose/keyId.
- [ ] Revoked/expired keys never verify even with a matching MAC.
- [ ] Timestamps/nonces are signed; replay reservations are atomic and fail closed when unavailable.
- [ ] No authenticated principal is created prior to HMAC + key policy + freshness + replay checks.
- [ ] Client-supplied `X-Roles` headers are never used as `GrantedAuthority`.
- [ ] `Authentication.credentials` contains no shared secrets or tags.

### 31.2. Public Error Semantics Rules

- [ ] Unknown key, revoked key, and `BAD_MAC` return uniform public responses per contract.
- [ ] `401` responses use appropriate challenges; never arbitrarily pick Basic/Bearer.
- [ ] Authenticated-but-denied requests return 403/404 per resource policy, not fake 401s.
- [ ] Secret manager/catalog/replay outages return infrastructure errors and **never accept**.
- [ ] Response DTOs use **allowlisted fields** and never serialize `Throwable`.
- [ ] Untrusted client/key IDs, nonces, request bodies, and internal secret paths are never reflected.
- [ ] `Cache-Control: no-store` applied to auth errors per policy.
- [ ] Committed HTTP responses never receive appended debug bodies.
- [ ] Spring MVC `@ControllerAdvice` is never treated as the sole handler for filter exceptions.
- [ ] Spring Security filter ordering and entry-point/access-denied behavior are integration-tested.

### 31.3. Telemetry and Operations Rules

- [ ] Structured logs use allowlists; never log request objects or credential `toString()`.
- [ ] MDC holds only server-generated request IDs and approved fields, cleaned up per scope.
- [ ] APM/tracing never captures raw signed headers, bodies, secret locators, or unsanitized exception causes.
- [ ] Metric labels are bounded enums without secrets, nonces, or signatures.
- [ ] Gateway/CDN/WAF/ingress redaction is verified with HTTP end-to-end tests.
- [ ] Heap dumps/crash reports are protected by ACLs, retention, and secret-handling policies.
- [ ] Support workflows never ask partners to paste raw shared secrets into chats/tickets.
- [ ] Canary tests cover HTTP responses, captured logs, and tracing exporters.
- [ ] Key compromise runbooks cover revocation, rotation, containment, and forensic scope.
- [ ] Production toggles cannot enable raw HMAC diagnostics via public headers.
- [ ] Backups/restores never reactivate revoked keys.

## 32. Runbook: If a Secret Appears in an Error or Log

Suppose `X-Signature` or shared key material is discovered in production logs. Distinguish a **raw shared secret compromise** from **authentication proof/canonical metadata exposure**, though both demand action per threat model and retention windows.

### 32.1. Step 1 — Identify the Exposed Data Type

- **Raw shared secret** (including Base64/hex): assume that credential can forge HMACs for any request until revoked.
- **Full signed request + MAC tag**: assess replay window, nonce consumption, URL/body/tenant scope; still hazardous if the nonce store or gateway has gaps.
- **Expected MAC tag**: assess MAC oracle risk and potential signature reuse.
- **Key IDs/secret paths/tenant inventory**: metadata exposure; evaluate privilege escalation and enumeration impact.
- **Body/PII in canonical/request dump**: evaluate data breach and privacy notification duties separately.

Never paste exposed secrets into public support channels to “verify” the incident.

### 32.2. Step 2 — Stop Further Leaks While Preserving Evidence

1. Disable/roll back debug middleware or instrumentation logging sensitive fields.
2. Patch redaction/sanitizers across applications, gateways, collectors, and APMs.
3. Quarantine log buckets/indexes and tighten ACLs and retention policies.
4. Preserve required forensic evidence via access-controlled channels without copying raw secrets loosely.
5. Audit which downstream systems or vendors logs were forwarded, exported, or cached into.

**Turning off logging alone does not make a leaked key safe again.**

### 32.3. Step 3 — Revoke and Rotate by Blast Radius

If the raw shared secret for `tenant-42/client-api/k-A` leaked:

```text
1. Mark k-A REVOKED or trigger deny policies meeting SLO.
2. Prevent verifier nodes from using stale cached k-A.
3. Provision an independent new key B via CSPRNG with a new keyId.
4. Deliver key B over a secure enrollment channel.
5. Verify with a canary request signed by B.
6. Grant zero grace period for compromised key A.
7. Monitor bad MAC/replay/authorization attempts.
8. Audit affected clients and tenants within scope.
```

Do not revoke all tenants if the incident is strictly isolated to one client and IAM isolation holds; conversely, if a tenant master key or secret manager root credential was compromised, evaluate a **broader** scope.

### 32.4. Step 4 — Audit Requests Sent by Attackers

- Audit server-side verified principals, route/resource accesses, time windows, and nonce-store events.
- Search for anomalies occurring after the secret exposure timestamp.
- Check server clock skew and cross-region replay store consistency.
- Inspect business operations, idempotency ledgers, and payment effects.
- Never rely on logs containing full HMAC tags as sole “proof” of an attack; correlate trusted audit events.

### 32.5. Step 5 — Recover Safely and Prevent Recurrence

- Add regression tests using sentinels targeting the exact leak path.
- Review code paths calling `ex.getMessage()`, request dumps, `toString()`, baggage, and APM exporters.
- Verify the error contract end-to-end from gateway to application.
- Confirm key A is revoked in **every region**, including post-restore/failover.
- Audit IAM, log access, retention, and debug documentation.
- If breach disclosure or privacy incident obligations apply, coordinate with legal/compliance teams under active policies.

### 32.6. When It Is Not the Raw Secret, Just One Full Signature

If only a single request's `X-Signature` leaked, **do not immediately conclude the shared secret was recovered**. Strong HMACs cannot feasibly be inverted from a tag. However, the full signed request may be replayable if the timestamp window remains open and nonce checks are weak. Assess impact, containment, and incident policy proportionally—neither treating every MAC tag as a raw secret nor ignoring it.

## 33. Practice Exercise: Securing Errors and Telemetry of an HMAC API

You operate a multi-tenant payment API written in Java 17 and Spring Security. Clients sign `POST /v1/tenants/{tenantId}/payments` with HMAC-SHA-256; a gateway includes a WAF, the backend queries a key catalog/Vault, Redis enforces anti-replay, Spring enforces authorization, and logs flow to an APM.

**Questions:**

1. How does a raw shared secret differ from an HMAC tag in signature-forging capability?
2. Can Base64/hex of a shared secret be treated as public debug output?
3. Why never return the expected HMAC tag inside a 401 response?
4. Why can logging the full canonical request be sensitive?
5. Is a key ID a raw secret? Should it always appear in 401 responses?
6. Why should unknown keys, revoked keys, and bad MACs share the same public error?
7. When should an API return 401 vs. 403?
8. If Vault times out, should the profile return 401, 403, or 503?
9. How do Redis `reserveOnce` returning `false` vs. timing out differ?
10. Can client-sent `X-Role: ADMIN` become a `GrantedAuthority`?
11. Should `Authentication.credentials` retain the HMAC key post-verification?
12. Why is `@ControllerAdvice` not guaranteed to catch exceptions from custom filters?
13. How should a filter ahead of `ExceptionTranslationFilter` handle `HmacAuthRejectedV1`?
14. Why never wrap `chain.doFilter` in `catch(Exception)` returning 401?
15. Once a response is committed, can we swap the body to a 401 JSON?
16. Why can logging a `Throwable` verbatim leak secret paths?
17. Why should a `record` holding a secret never be logged via `toString()`?
18. How can putting `X-Signature` into MDC cause leaks?
19. Why can Logback's `%X` pattern expose every MDC field?
20. How do Reactor Context/WebFlux differ from Servlet ThreadLocal in propagation?
21. What can APM `recordException` capture?
22. What risks come from metric labels using raw nonces or signatures?
23. Why must gateway access logs redact HMAC headers even if the backend is already clean?
24. Can a public `X-Debug-Hmac: true` toggle enable expected signature output?
25. When key A is revoked yet a server cache still serves A, what is the risk?
26. Why does idempotency not replace nonce anti-replay?
27. Why must payment retries after timeouts generate a fresh signature/nonce while preserving the business idempotency key?
28. Why can golden HMAC fixtures use a public raw key?
29. Which outputs must be checked using a sentinel secret?
30. If a raw secret appears in logs, why are deleting logs and disabling debug insufficient?
31. If only one full HMAC tag leaks, can we conclude the raw secret leaked?
32. What can support ask clients to provide for troubleshooting without collecting raw keys?
33. If HMAC is valid yet the merchant belongs to another tenant, what should the resource policy return?
34. Propose three fault injections to test zero secret leakage.

### Suggested Answers

1. A shared secret computes MACs on arbitrary new messages; a tag is the output for one specific message.
2. No; encoding does not reduce key secrecy.
3. Doing so creates a MAC oracle/proof-reuse risk and discloses internal processing.
4. It can hold signed headers, paths, nonces, and business metadata/PII.
5. Not a raw secret, yet can reveal credential inventory/rotation; public errors should stay generic.
6. Prevents enumeration and reduces oracles while keeping detailed reasons in internal audits.
7. 401 = unauthenticated/invalid HMAC; 403 = authenticated yet lacking permissions.
8. 503/fail closed, never bypassing authentication.
9. `false` is a known duplicate; timeout means uniqueness could not be verified.
10. No; authorities come from trusted server policy.
11. No; set `null` / keep only principal and authorities.
12. Filters can run ahead of `DispatcherServlet` and MVC resolvers.
13. Invoke `AuthenticationEntryPoint` per filter order/contract instead of relying on downstream ETF.
14. It can turn downstream 403/500 responses into 401 and leak exception messages.
15. Not reliably; status, headers, and body bytes may already be transmitted.
16. SDK causes can embed URLs, secret locators, headers, or internal hostnames.
17. Auto-generated `toString()` serializes fields, including secrets stored as `String`.
18. MDC gets printed across unrelated logs/threads and exported to third-party vendors.
19. It prints all MDC entries, not just `requestId`.
20. WebFlux uses subscription-scoped Reactor Context; Servlet typically uses ThreadLocal.
21. Exception messages/stack traces, auto-captured request details, and attributes.
22. Cardinality explosion, attempt correlation, and exposure of authentication proofs.
23. The gateway is a separate layer that can log headers/bodies before Java filters execute.
24. No; inbound debug flags are untrusted and raw keys/MACs must never be exposed.
25. Nodes may accept a compromised key post-revocation, violating security SLOs.
26. Nonces guard individual HTTP attempts; idempotency guards business intent.
27. Each attempt requires freshness and a unique nonce, while the payment intent remains identical.
28. It is strictly test-only and never represents a production credential.
29. HTTP headers/bodies, app/gateway logs, traces/APM, metrics, crash/support exports.
30. Keys may have been read/copied; you must revoke/rotate and investigate blast radius.
31. No; MACs do not trivially expose secrets, though replay/oracle risks remain.
32. Server-issued `requestId`, API version, approximate timestamp, and non-secret test vectors/results.
33. 403 or 404 per resource-existence-hiding policy, without revealing owning tenant.
34. Vault exception embedding secret locator, public debug header, APM capturing signed headers.

## 34. Summary

**Never disclosing secret details** goes beyond “don't return passwords”. With HMAC authentication, you must protect **raw shared keys and every encoded representation**, never return expected HMAC tags, never echo signed headers/canonical requests/bodies, and never use public errors to reveal key/tenant inventory or rotation state.

An API should return **generic 401s for invalid authentication**, **403 for authenticated principals lacking permissions**, **400/413/429 for HTTP/rate policies**, and **fail-closed 503s when catalogs/Vault/Redis are unavailable**. Public error bodies should contain only **allowlisted codes and server-generated correlation IDs**, while internal reasons stay in access-controlled audits and metrics.

In Spring Security, custom HMAC filters may create an authenticated `SecurityContext` **only after key policy, full MAC, timestamp, and atomic nonce checks all succeed**; never turn business errors into 401, never serialize throwables into responses, and always clear context along every path. In WebFlux, apply the same principles via `ReactiveSecurityContextHolder` and scoped publisher error handling.

Finally, inspect **gateways, applications, logging MDC, tracing/APM, metrics, crash reports, and support exports** end to end. Use **public golden vectors** to debug canonicalization instead of production credentials; use **sentinel canaries** to verify zero leaks; and maintain a **revocation/rotation incident runbook** if a shared key ever leaks. A cryptographically verified signature is only secure when **associated secrets are never leaked through error handling and observability**.
