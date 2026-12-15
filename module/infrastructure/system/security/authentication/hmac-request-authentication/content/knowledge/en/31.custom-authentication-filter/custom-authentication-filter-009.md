# Exception Handling

## 1. Exception Handling Is Part of HMAC Security, Not Just Returning HTTP Codes

A **custom authentication filter** in Spring Security sits at the boundary between untrusted HTTP requests and the **`SecurityContext`** holding an authenticated principal. If a filter catches exceptions improperly, two opposite incidents can occur: **fail open** (unverified requests still gain access), or **fail closed yet un-operable** (legitimate or misconfigured requests return misleading 500/401 codes with zero diagnostics).

With **HMAC request authentication**, failures can arise at multiple stages:

```text
Client
  |
  | POST /v1/payments
  | X-Client-Id, X-Key-Id, X-Timestamp, X-Nonce, X-Signature
  v
HTTP adapter / request body reader
  |  HTTP structural errors, duplicate headers, oversized body
  v
HMAC verifier
  |  unknown/revoked key, MAC mismatch, stale timestamp,
  |  nonce replay, secret manager or replay store unavailable
  v
Spring Security custom authentication filter
  |  VerifiedCaller -> Authentication -> SecurityContext
  v
AuthorizationFilter / Method security
  |  role, scope, merchant, tenant, resource policy
  v
Business endpoint
```

**Never** treat every exception as `401`, and never skip MAC verification just because the secret manager or Redis failed.

This **"Exception Handling"** lesson belongs to the **Custom authentication filter** chapter of the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module. The module focuses on authenticating HTTP requests via HMAC with shared secrets and canonical requests containing method, URI, headers, or body per a signing contract; signature verification, timestamp/nonce anti-replay, key rotation, proxy/gateway testing, and distinguishing authentication from authorization.

**After this lesson, learners should be able to:**

- Classify **HTTP/protocol**, **authentication**, **authorization**, **availability**, and **application** errors.
- Understand the roles of `AuthenticationException`, `AccessDeniedException`, `AuthenticationEntryPoint`, `AccessDeniedHandler`, and `ExceptionTranslationFilter`.
- Explain why the position of a custom HMAC filter in `SecurityFilterChain` determines who catches exceptions.
- Construct an **authenticated `SecurityContext` only after** key policy, full HMAC, timestamp, and nonce checks pass.
- Return situation-appropriate responses (`400/401/403/413/429/503`) without leaking key existence, secrets, or expected signatures.
- Maintain **fail-closed** behavior when Vault/KMS, databases, or replay stores fail while retaining operational telemetry.
- Clear `SecurityContextHolder` across all paths: success, rejection, runtime exceptions, and downstream failures.
- Safeguard raw-body handling, error dispatches, committed responses, async/`ThreadLocal`, multi-tenancy, and key rotation.
- Write Java 17, Spring Security servlet filters, and JUnit 5/MockMvc tests covering positive, negative, and fault-injection paths.

**First invariant:** if HMAC, key state, freshness, or replay is unverified, **no authenticated principal** is created for that request—regardless of which HTTP status an exception maps to.

## 2. Distinguishing "Authentication Failure" from "Authorization Failure"

Suppose `client-42` sends an HMAC-signed request to the payment API:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: k-demo-01
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <base64-hmac-sha256>

{"orderId":"O-42","amountMinor":250000,"currency":"VND"}
```

Before MAC verification, `X-Client-Id` and `X-Key-Id` are merely **caller-supplied lookup hints**. After a valid MAC, timestamp, and nonce, the server constructs:

```text
Authenticated principal:
  tenantId    = tenant-42
  principalId = svc-payments-42
  clientId    = client-42
  authorities = [payments:create]
```

When that principal calls `merchantId=m-99` outside `tenant-42`:

- **Authentication:** succeeded because MAC and credentials are valid.
- **Authorization:** failed because the principal is not permitted to operate on merchant m-99.
- **Typical response:** **403 Forbidden**, not "invalid HMAC."

If the signature was wrong, no authenticated principal exists—typical response is **401 Unauthorized**.

### 2.1. Decision Table by Trust State

| State | Create `Authentication`? | Typical Outcome |
| --- | --- | --- |
| Missing `X-Signature` on HMAC-required API | No | 401 |
| Base64-formatted signature with MAC mismatch | No | 401 |
| Non-existent `clientId/keyId` or revoked key | No | 401 |
| Timestamp outside replay window / used nonce | No | 401 |
| Valid HMAC and principal has required permissions | Yes | Forward to business logic |
| Valid HMAC but lacking authority | Yes | 403 |
| Valid HMAC targeting another tenant's resource | Yes | 403, or 404 hiding resource per API policy |
| Secret manager/replay store non-operational | No | 503 or defined infrastructure error; never accept |

**Never treat the HTTP status code as sole proof.** A `401` response alone does not prove the application skipped setting `SecurityContext`; tests must assert **the controller did not run, no principal existed, and zero nonce/business side effects occurred**.

## 3. Exception Map Across Layers

Spring Security and the HMAC domain produce errors from distinct sources:

| Layer | Examples | Error Category | Appropriate Handling |
| --- | --- | --- | --- |
| HTTP Ingress | Malformed URL, duplicate signed header | Malformed request | 400 or auth error per contract; no principal set |
| Body reader | Body exceeds hard limit | Payload-too-large | 413; verifier/controller not called |
| Credential resolver | Unknown client/key | Authentication rejected | Uniform public 401 |
| Credential lifecycle | PENDING, REVOKED, EXPIRED | Authentication rejected | Uniform public 401 |
| Canonical/HMAC | MAC mismatch, tag truncation | Authentication rejected | Uniform public 401 |
| Freshness/replay | Stale timestamp, used nonce | Authentication rejected | Uniform public 401 |
| Secret manager/KMS | Timeout, unavailable | Infrastructure unavailable | 503; fail closed |
| Replay store | Timeout / lost atomic reservation | Infrastructure unavailable | 503; fail closed |
| Spring authorization | Authenticated, missing `GrantedAuthority` | `AccessDeniedException` | 403 |
| Resource policy | Authenticated, wrong merchant | Domain authorization denied | 403/404 per policy |
| Controller/service | Validation failure | Domain input error | 400/422 per API contract |
| Controller/service | Business DB error | Server error | 5xx; never relabel as "HMAC invalid" |
| Rate limiter | Exceeded quota pre-HMAC | Throttling | 429, minimal info |
| Network | Client disconnect/response committed | I/O or terminal state | Abort/log safely; never write response twice |

Processing diagram:

```mermaid
flowchart TD
    A[Request] --> B{Ingress format/body valid?}
    B -- Invalid --> C[400/413, no Authentication]
    B -- Valid --> D{Credential & MAC & freshness & nonce?}
    D -- Reject --> E[Generic 401, no Authentication]
    D -- Backend unavailable --> F[503 fail closed, no Authentication]
    D -- Pass --> G[Set authenticated SecurityContext]
    G --> H{Spring/resource authorization?}
    H -- Deny --> I[403/404 policy]
    H -- Allow --> J[Controller/Service]
    J -- Business exception --> K[Business error handler, never attribute to HMAC failure]
    J -- Success --> L[Success response]
```

### 3.1. Do Not Conflate Structural Errors with HMAC Errors

An input with malformed header delimiters, an oversized body, or an unsupported method can be rejected **ahead of cryptography**. Responses may be 400/405/413 depending on ingress and API contract; this **does not mean the request was authenticated**.

To resist key enumeration, **keep public errors uniform** across unknown key, revoked key, bad MAC, and equivalent auth failures, even when internal reason codes differ.

### 3.2. Distinguish Rejection from Unavailability

**Reject:** the system knows the request **violates policy** (wrong HMAC, expired timestamp, duplicate nonce).

**Unavailable:** the system **cannot verify** because a dependency failed (Vault/KMS/Redis timeout).

Never convert unavailability into authenticated success, nor mask every outage as `401`, which tricks partners into rotating keys even when their secrets are valid. For outages, return 503 and `Retry-After` if an explicit backoff policy exists.

## 4. Where Does `ExceptionTranslationFilter` Actually Catch Exceptions?

Spring Security Servlet relies on a **security filter chain**. `ExceptionTranslationFilter` typically translates certain `AuthenticationException` or `AccessDeniedException` instances thrown from **downstream segments of the filter chain** that it wraps.

Illustrative relative ordering:

```text
SecurityContextHolderFilter
          |
          v
CustomHmacAuthenticationFilter    <-- e.g. addFilterBefore(...,
          |                              UsernamePasswordAuthenticationFilter.class)
          v
... other security filters ...
          |
          v
ExceptionTranslationFilter
          |
          v
AuthorizationFilter / controller
```

Key characteristics:

- `ExceptionTranslationFilter` handles exceptions it **observes while invoking the downstream chain**.
- An exception thrown directly **from a custom HMAC filter ahead of it** is not automatically caught by `ExceptionTranslationFilter`.
- An `AccessDeniedException` thrown **after** `ExceptionTranslationFilter` is translated by authentication state: unauthenticated principals may route to `AuthenticationEntryPoint`; authenticated principals lacking permissions route to `AccessDeniedHandler`.
- `ExceptionTranslationFilter` is **not** a `@ControllerAdvice` or global catch-all for every application exception.

### 4.1. Why Is Merely "Throwing BadCredentialsException" Often Insufficient?

```java
// Inside a custom HMAC filter ahead of ExceptionTranslationFilter:
if (!signatureMatches) {
    throw new BadCredentialsException("invalid signature");
}
```

With no upstream component catching it, the servlet container may return 500 or a fallback error page instead of the intended 401. Never rely on guesswork about filter order.

Two main architectures:

1. The filter **calls `AuthenticationEntryPoint.commence(...)` itself** on HMAC rejection and stops the chain.
2. Design `AuthenticationManager/AuthenticationProvider` with a **framework authentication filter having failure handlers** or tested ordering/exception handling so the framework handles it cleanly.

**This lesson uses approach 1** to clarify boundaries and response semantics; it does not claim this is the sole valid design.

### 4.2. Why Never Catch Every `AccessDeniedException` Inside the HMAC Filter?

If a custom filter wraps `chain.doFilter(...)` in a broad `catch (Exception)` and returns 401, a `403` authorization denial gets turned into "MAC invalid," and a business 500 error also turns into 401.

**Catch strictly the errors raised during the HMAC filter's parse/verify phase.** Let downstream exceptions flow to the appropriate chain/application handlers.

## 5. AuthenticationEntryPoint, AccessDeniedHandler, and the HTTP Contract

**`AuthenticationEntryPoint`** initiates the response when a request needs authentication or fails credential checks. **`AccessDeniedHandler`** handles authenticated principals lacking permissions.

```text
HMAC rejected
  -> AuthenticationEntryPoint
  -> 401 + generic auth error

HMAC verified, Spring authorization denied
  -> AccessDeniedHandler
  -> 403 + generic forbidden error
```

`AuthenticationEntryPoint.commence(HttpServletRequest, HttpServletResponse, AuthenticationException)` may throw `IOException`/`ServletException`; invoke it on the reject path and **never** call `chain.doFilter` after sending the response.

### 5.1. `WWW-Authenticate` on 401

Per HTTP authentication semantics, `401` responses include a **`WWW-Authenticate` challenge**. A **custom-defined** HMAC protocol might return, for example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="payments"
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_request_authentication"}
```

**`HMAC` in this example is an internal contract-defined scheme name, not a universal standard HMAC scheme across providers.** If an API uses another contract, select the matching challenge; never randomly return `Basic` prompting clients for passwords.

### 5.2. `403` Is Not a Disguised 401

An HMAC-authenticated principal lacking the `payments:create` permission:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store

{"error":"access_denied"}
```

Do not retry with a different secret trying to "find" a key with broader permissions. A valid credential can still be rejected by authorization.

### 5.3. Server Error Does Not Mean Letting Requests Through

If the secret manager times out, 503 can be the proper status:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store
Retry-After: 5

{"error":"authentication_temporarily_unavailable"}
```

`Retry-After: 5` is only illustrative when the server has an actual backoff estimate/policy. Never publish fabricated recovery windows. Callers must retry with backoff/jitter and a **fresh timestamp/nonce/signature**, keeping the business `Idempotency-Key` unchanged for the same intent.

## 6. Designing a Clear Exception Taxonomy in Java 17

Separate **known HMAC errors**, **malformed/size HTTP errors**, and **backend unavailable errors**. The names/enums below are **illustrative domain contracts**, not built-in Spring Security exceptions.

### 6.1. Authentication Rejection: HmacRejectedException

```java
import java.util.Objects;
import org.springframework.security.core.AuthenticationException;

public final class HmacRejectedException
        extends AuthenticationException {

    public enum Reason {
        MISSING_CREDENTIAL,
        INVALID_HEADER_FORMAT,
        UNKNOWN_OR_INACTIVE_KEY,
        BAD_MAC,
        STALE_TIMESTAMP,
        NONCE_REPLAY
    }

    private final Reason reason;

    public HmacRejectedException(Reason reason) {
        // Identical public message to avoid revealing key existence.
        super("HMAC request authentication rejected");
        this.reason = Objects.requireNonNull(reason);
    }

    public Reason reason() {
        // Use exclusively for internal metrics/audit.
        return reason;
    }
}
```

**Separate** internal `reason()` from the **public error body**. Never render `reason.name()` into responses, and never log raw secrets/signatures to diagnose `BAD_MAC`.

### 6.2. Backend Outage: HmacVerificationUnavailableException

```java
public final class HmacVerificationUnavailableException
        extends RuntimeException {

    public enum Backend {
        KEY_CATALOG, SECRET_STORE, REPLAY_STORE
    }

    private final Backend backend;

    public HmacVerificationUnavailableException(
            Backend backend, Throwable cause) {
        super("Required HMAC verifier backend unavailable", cause);
        this.backend =
                java.util.Objects.requireNonNull(backend);
    }

    public Backend backend() {
        return backend;
    }
}
```

If Redis `SET NX` times out, it is unknown whether the nonce was recorded—meaning there is definitely **insufficient proof to let the request reach the controller**. Client retries must generate a fresh nonce and re-sign per API contract; never bypass anti-replay when a dependency fails.

### 6.3. Malformed/Size Errors

```java
public final class HmacMalformedRequestException
        extends RuntimeException {
    public HmacMalformedRequestException() {
        super("Malformed HMAC HTTP request");
    }
}

public final class HmacBodyTooLargeException
        extends RuntimeException {
    public HmacBodyTooLargeException() {
        super("HMAC request body exceeds configured bound");
    }
}
```

**Policy choice:** non-Base64 `X-Signature` input can map to **400 malformed** or **401 invalid auth**; this lesson uses **generic 401** for credential fields to limit enumeration, while malformed HTTP framing/duplicate headers are rejected early at ingress with `400`. More important than the exact code is **consistency** and never issuing authentication.

### 6.4. Never Use One Broad Catch for Everything

```java
// ANTI-PATTERN: 5xx backend outages masked as auth failures,
// downstream 403 masked as 401, and programming bugs hidden.
try {
    verifyAndCallEverything();
} catch (Exception any) {
    returnAuthenticationFailure401();
}
```

Each exception carries **distinct security and operational meaning**. Classify at the layer owning the knowledge; never leak internal details in public responses.

## 7. Trusted Verification Result: Create Authentication Only with Complete Evidence

The HMAC verification service should return an object trusted from the credential catalog, never returning raw keys. Example:

```java
import java.security.Principal;
import java.util.List;
import java.util.Objects;
import org.springframework.security.core.GrantedAuthority;

public final class HmacVerifierContractsV1 {
    private HmacVerifierContractsV1() {}

    public record HmacPrincipal(
            String tenantId,
            String principalId,
            String clientId) implements Principal {

        public HmacPrincipal {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(principalId);
            Objects.requireNonNull(clientId);
            if (tenantId.isBlank() || principalId.isBlank()
                    || clientId.isBlank()) {
                throw new IllegalArgumentException(
                        "Invalid verified identity");
            }
        }

        @Override
        public String getName() {
            return tenantId + ":" + principalId;
        }
    }

    public record VerifiedCaller(
            HmacPrincipal principal,
            String keyId,
            List<GrantedAuthority> authorities) {

        public VerifiedCaller {
            Objects.requireNonNull(principal);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(authorities);
            if (keyId.isBlank()) {
                throw new IllegalArgumentException(
                        "Missing verified key ID");
            }
            authorities = List.copyOf(authorities);
        }
    }
}
```

Contract `VerifiedCaller` **may only be returned** once every condition passes:

1. Request parses strictly under the canonical signing profile.
2. Credential lookup matches the **exact tenant/client/purpose/environment/keyId**.
3. Key version is verify-eligible (current or verify-only within grace), not revoked.
4. Secret material comes from a trusted catalog/Vault/KMS; **never** take secrets from HTTP headers.
5. Canonical bytes derive from the **actually received** HTTP request per published contract.
6. Full HMAC-SHA-256 tag matches bytes and canonical encoding; compared via `MessageDigest.isEqual` or equivalent primitive.
7. Signed timestamp is within the freshness window.
8. Atomic nonce reservation succeeded for the authenticated principal.

`GrantedAuthority` must come from a **trusted registration/authorization store**, never from self-declared `X-Roles` or `X-Scopes`.

### 7.1. HMAC Authentication Does Not Replace Authorization

`VerifiedCaller.principal()` identifies who is calling. Whether they are **allowed to create a payment** for `merchantId=m-99` is decided by **authorization policy** after context setup.

A request with valid HMAC targeting an unauthorized business resource returns 403 **in `AccessDeniedHandler`**, rather than turning into `HmacRejectedException(BAD_MAC)`.

## 8. HMAC Verification Service: Exception Contract at the Boundary

The filter passes `HttpServletRequest` and raw body bytes, without directly knowing secret-lookup or Redis mechanics:

```java
import jakarta.servlet.http.HttpServletRequest;

public interface HmacVerificationServiceV1 {
    // Returns ONLY when full HMAC, credential policy,
    // timestamp and atomic nonce all PASS.
    HmacVerifierContractsV1.VerifiedCaller verify(
            HttpServletRequest request,
            byte[] rawBody)
            throws HmacRejectedException,
                   HmacMalformedRequestException,
                   HmacVerificationUnavailableException;
}
```

Service dependencies may throw various checked/unchecked exceptions. **At the domain service boundary**, perform **selective mapping**:

```java
// PSEUDO-CODE, not a standalone buildable Java file:
try {
    KeyRecord record = catalog.lookup(
            tenant, client, purpose, keyId);
    // Check ownership, algorithm, key state; HMAC; timestamp.
    replayStore.reserveOnce(record.principal(), nonce);
    return trustedVerifiedCaller(record);
} catch (VaultTimeoutException e) {
    throw new HmacVerificationUnavailableException(
            Backend.SECRET_STORE, e);
} catch (ReplayStorageException e) {
    throw new HmacVerificationUnavailableException(
            Backend.REPLAY_STORE, e);
}
```

**Never** catch `Exception` and convert every failure to `HmacRejectedException`, because programming bugs and DB outages require 5xx and internal alerts. Conversely, never let an exception containing raw credentials in its message be written directly into a response.

### 8.1. Do Not Treat Successful Lookup as Authenticated

```java
// WRONG: merely finding keyId in catalog sets the principal.
var record = catalog.lookup(clientId, keyId);
return new VerifiedCaller(record.principal(), keyId, ...);
```

Catalog lookup uses **untrusted lookup hints**. Proof-of-possession via valid HMAC is required before authenticating a principal.

### 8.2. Never Expose Cause Text as a Client-Facing Message

Messages from `SQLException`, Vault SDKs, or HTTP clients can expose hosts, secret paths, or query parameters. Public responses should use **constant error codes only**. Internal logging also needs sanitization and retention policies.

## 9. Writing Safe and Consistent Error Responses

A centralized writer avoids each branch emitting inconsistent JSON or accidentally leaking details:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import jakarta.servlet.http.HttpServletResponse;

public final class HmacErrorResponsesV1 {
    private HmacErrorResponsesV1() {}

    public static void write(
            HttpServletResponse response,
            int status,
            String publicCode)
            throws IOException {

        if (response.isCommitted()) {
            // Cannot modify already-sent status/headers/body.
            return;
        }

        // Never pass exception.getMessage() into publicCode.
        if (!"invalid_request_authentication".equals(publicCode)
                && !"invalid_request".equals(publicCode)
                && !"payload_too_large".equals(publicCode)
                && !"authentication_temporarily_unavailable".equals(publicCode)
                && !"access_denied".equals(publicCode)) {
            throw new IllegalArgumentException(
                    "Public error code is not allowlisted");
        }

        response.setStatus(status);
        response.setCharacterEncoding(
                StandardCharsets.UTF_8.name());
        response.setContentType("application/json");
        response.setHeader("Cache-Control", "no-store");
        response.setHeader("Pragma", "no-cache");
        response.getWriter().write(
                "{\"error\":\"" + publicCode + "\"}");
    }

    public static void unauthorized(
            HttpServletResponse response)
            throws IOException {
        if (!response.isCommitted()) {
            // HMAC here is an illustrative private scheme.
            response.setHeader(
                    "WWW-Authenticate", "HMAC realm=\"payments\"");
        }
        write(response, 401,
                "invalid_request_authentication");
    }
}
```

**Technical notes:**

- `publicCode` strings are **allowlist constants**; no exception messages, secret/key locators, or stack traces.
- Use `setStatus` + `getWriter` for JSON rather than `sendError` if you want to avoid container error pages/dispatches altering the body. This does not mean `sendError` is invalid in other architectures.
- `response.isCommitted()` signals headers/body were already sent. Never write a second response; log/metric the incident if a failure happens post-commit.
- In async streaming designs, handle **partial responses** carefully and never promise late failures can turn into 401.
- Disallow caching of sensitive auth responses; `Cache-Control: no-store` helps protect error responses.

### 9.1. Dedicated AuthenticationEntryPoint and AccessDeniedHandler

```java
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.access.AccessDeniedHandler;

public final class HmacErrorHandlersV1 {
    private HmacErrorHandlersV1() {}

    public static AuthenticationEntryPoint entryPoint() {
        return (request, response, failure) ->
                HmacErrorResponsesV1.unauthorized(response);
    }

    public static AccessDeniedHandler accessDenied() {
        return (request, response, denied) ->
                HmacErrorResponsesV1.write(
                        response, 403, "access_denied");
    }
}
```

The filter calls `entryPoint.commence` **only when HMAC authentication is rejected**. Spring's authorization layer calls `AccessDeniedHandler` when an authenticated principal lacks permission.

### 9.2. Correlation IDs Are Operational Data, Not Secrets

A server-generated `requestId` can be placed in headers/logs to correlate traces. Never treat an `X-Request-Id` from the Internet as trusted; if client-supplied IDs are accepted, validate syntax/length and guard against log injection.

Never include stack traces or internal key-catalog paths in responses.

## 10. Raw-Body Handling: Exceptions Before Authentication Exists

Many HMAC contracts sign `SHA-256(raw HTTP body bytes)`. If a filter reads `ServletInputStream` and forwards the original request to Spring MVC, `@RequestBody` may see an empty body. **`ContentCachingRequestWrapper` caches read content but does not guarantee downstream receives a fresh stream to re-read after the filter consumes it.**

An illustrative adapter for **blocking/synchronous JSON APIs with small bodies**:

```java
import java.io.ByteArrayInputStream;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;

public final class ReplayableHmacRequestV1
        extends HttpServletRequestWrapper {

    public static final int MAX_BODY_BYTES = 1_048_576;
    private final byte[] capturedBody;

    public ReplayableHmacRequestV1(
            HttpServletRequest source)
            throws IOException {

        super(source);

        // Count actual bytes read; never trust Content-Length alone.
        byte[] bytes = source.getInputStream()
                .readNBytes(MAX_BODY_BYTES + 1);

        if (bytes.length > MAX_BODY_BYTES) {
            throw new HmacBodyTooLargeException();
        }
        this.capturedBody = bytes;
    }

    public byte[] copyRawBody() {
        return capturedBody.clone();
    }

    @Override
    public int getContentLength() {
        return capturedBody.length;
    }

    @Override
    public long getContentLengthLong() {
        return capturedBody.length;
    }

    @Override
    public ServletInputStream getInputStream() {
        var in = new ByteArrayInputStream(capturedBody);
        return new ServletInputStream() {
            @Override public int read() {
                return in.read();
            }

            @Override public boolean isFinished() {
                return in.available() == 0;
            }

            @Override public boolean isReady() {
                return true;
            }

            @Override public void setReadListener(
                    ReadListener listener) {
                throw new IllegalStateException(
                        "V1 does not support async body reads");
            }
        };
    }

    @Override
    public BufferedReader getReader() throws IOException {
        // V1 contract supports UTF-8 JSON text only.
        return new BufferedReader(new InputStreamReader(
                getInputStream(), StandardCharsets.UTF_8));
    }
}
```

### 10.1. Where Should Oversized Bodies Return 413?

If the body exceeds `1 MiB` (per sample profile), the wrapper throws `HmacBodyTooLargeException`, and the filter returns **413** while **never calling the verifier**, **never creating `SecurityContext`**, and **never calling the controller**.

Deploy an **ingress/gateway hard limit** ahead of the filter so attackers cannot spoof `Content-Length` or stream unbounded chunked bodies. The `readNBytes(MAX+1)` pattern provides only a **local bound**; streaming, async, and multipart require separate adapters.

### 10.2. Network IOException Differs from Oversized Body

If the client socket drops while reading the body, `getInputStream` may throw `IOException`. Never catch that to create an authenticated principal or try writing a 401 JSON body on a broken connection. **Let the error propagate to the servlet I/O boundary**, ensure context is cleared, and record safe metrics for the cause.

### 10.3. Never Re-Serialize JSON Before HMAC

Body:

```json
{"orderId":"O-42","amountMinor":250000,"currency":"VND"}
```

and a body with altered spacing/field order have **different raw bytes**. When the contract signs raw-body SHA-256, never use `ObjectMapper` to parse and re-serialize before HMAC; doing so causes mismatches or creates diverging interpretations between verifier and business logic.

## 11. `OncePerRequestFilter`: Catching Exactly the Exceptions from the HMAC Phase

An illustrative implementation:

```java
import java.io.IOException;
import java.util.Arrays;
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

public final class HmacExceptionHandlingFilterV1
        extends OncePerRequestFilter {

    private final HmacVerificationServiceV1 verifier;
    private final AuthenticationEntryPoint entryPoint;

    public HmacExceptionHandlingFilterV1(
            HmacVerificationServiceV1 verifier,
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

        // Dedicated HMAC chain: never reuse auth from a
        // previous request/thread.
        SecurityContextHolder.clearContext();

        byte[] bodyForVerifier = null;
        try {
            final ReplayableHmacRequestV1 wrapped;
            try {
                wrapped = new ReplayableHmacRequestV1(request);
            } catch (HmacBodyTooLargeException tooLarge) {
                HmacErrorResponsesV1.write(
                        response, 413, "payload_too_large");
                return;
            }

            bodyForVerifier = wrapped.copyRawBody();

            // Catch ONLY around verifier, NEVER around chain.doFilter.
            final HmacVerifierContractsV1.VerifiedCaller verified;
            try {
                verified = verifier.verify(wrapped, bodyForVerifier);
            } catch (HmacMalformedRequestException malformed) {
                HmacErrorResponsesV1.write(
                        response, 400, "invalid_request");
                return;
            } catch (HmacRejectedException rejected) {
                entryPoint.commence(wrapped, response, rejected);
                return;
            } catch (HmacVerificationUnavailableException unavailable) {
                HmacErrorResponsesV1.write(
                        response, 503,
                        "authentication_temporarily_unavailable");
                return;
            }

            // null is never success.
            if (verified == null) {
                entryPoint.commence(
                        wrapped, response,
                        new HmacRejectedException(
                            HmacRejectedException.Reason.BAD_MAC));
                return;
            }

            Authentication authentication =
                    UsernamePasswordAuthenticationToken.authenticated(
                            verified.principal(),
                            null,                   // Do not retain HMAC secret.
                            verified.authorities());

            SecurityContext context =
                    SecurityContextHolder.createEmptyContext();
            context.setAuthentication(authentication);
            SecurityContextHolder.setContext(context);

            // Spring authorization and controller run here.
            // Downstream AccessDeniedException/Business exceptions
            // are NOT caught as HMAC auth failures.
            chain.doFilter(wrapped, response);
        } finally {
            if (bodyForVerifier != null) {
                Arrays.fill(bodyForVerifier, (byte) 0);
            }
            SecurityContextHolder.clearContext();
        }
    }
}
```

**Exact boundaries:**

- `HmacRejectedException` → calls `entryPoint` → `401`, **no** `chain.doFilter`.
- `HmacMalformedRequestException` → `400`; `HmacBodyTooLargeException` → `413`.
- `HmacVerificationUnavailableException` → `503`, **no fail open**.
- `verified == null`, despite violating contract, **never** constructs a token.
- `SecurityContextHolder.createEmptyContext()` + `UsernamePasswordAuthenticationToken.authenticated(...)` runs solely in the verification-success branch.
- `chain.doFilter(...)` sits **outside the verifier catch**; downstream exceptions are handled at their proper layers.
- `finally` guarantees context cleanup even if entry point, response writing, or downstream throws.
- `Arrays.fill` is best-effort on the body **copy**; wrapper/MVC/JVM may still retain raw body bytes.
- If `IOException` occurs while reading the stream, it propagates to the servlet boundary; context was **not set**.
- The filter **must not be registered as both a global Servlet Filter and a security chain filter**, preventing double processing and double nonce reservation.

### 11.1. Why Not Catch `AccessDeniedException` in This Filter?

When the controller or `AuthorizationFilter` denies access, `ExceptionTranslationFilter`/`AccessDeniedHandler` can respond with `403`. Wrapping `chain.doFilter` in `catch (Exception)` and turning every exception into 401 breaks semantics, metrics, and debugging.

### 11.2. How Are Unexpected Verifier Exceptions Handled?

A `NullPointerException` or programming bug inside the verifier is **not** in the selective catches, so it propagates to the servlet/error pipeline while `finally` still clears the context. Configure a **generic 500 handler** at the application/server boundary, emit alerts, and never return stack traces or secrets. **Never** convert programming errors into success or 401 to hide bugs.

### 11.3. When Is This Filter Unsuitable As-Is?

This sample targets **synchronous servlet, HMAC-only backend APIs**. Async flows, streaming uploads, WebFlux, mixed cookie/OAuth2 authentication, gateway-verified assertions, or multi-mechanism multi-chains require adjusting body, context, and exception handling. Do not copy verbatim to protect every endpoint.

## 12. Configuring SecurityFilterChain, EntryPoint, and AccessDeniedHandler

Illustrative Java configuration (Spring Security servlet-style with `jakarta.servlet`, Java 17):

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.security.web.context.NullSecurityContextRepository;

@Configuration
public class HmacExceptionSecurityConfigV1 {

    @Bean
    @Order(1)
    SecurityFilterChain hmacApi(
            HttpSecurity http,
            HmacVerificationServiceV1 verifier)
            throws Exception {

        AuthenticationEntryPoint entryPoint =
                HmacErrorHandlersV1.entryPoint();

        var filter = new HmacExceptionHandlingFilterV1(
                verifier, entryPoint);

        http
            .securityMatcher("/v1/**")
            .securityContext(sc ->
                    sc.securityContextRepository(
                            new NullSecurityContextRepository()))
            .sessionManagement(sm ->
                    sm.sessionCreationPolicy(
                            SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .exceptionHandling(ex -> ex
                    .authenticationEntryPoint(entryPoint)
                    .accessDeniedHandler(
                            HmacErrorHandlersV1.accessDenied()))
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers(
                            HttpMethod.POST, "/v1/payments")
                        .hasAuthority("payments:create")
                    .anyRequest().authenticated())
            .addFilterBefore(
                    filter, UsernamePasswordAuthenticationFilter.class);

        return http.build();
    }
}
```

### 12.1. Assumptions to Document Explicitly

- `securityMatcher("/v1/**")` selects only those routes. **Routes outside `/v1/**` must have separate security chains/fallbacks**; they are not protected automatically.
- The configuration illustrates a **backend HMAC API without browser cookie/session authentication**. If sessions/cookies are used, design **CSRF** and separate security chains properly—never disable CSRF application-wide blindly.
- `STATELESS` and `NullSecurityContextRepository` prevent reusing authenticated context via `HttpSession`. The replay store remains **stateful** and must be shared across nodes.
- The filter is created via `new` inside security config. **Do not annotate `@Component`** and let Boot auto-register the filter a second time, unless global filter registration is explicitly disabled.
- `addFilterBefore(..., UsernamePasswordAuthenticationFilter.class)` places the filter using Spring Security's filter ordering; with multiple custom filters, verify actual ordering via integration tests.
- `ExceptionTranslationFilter` still handles downstream authorization failures, while the HMAC filter invokes the entry point directly for errors it owns.

### 12.2. Does `@ControllerAdvice` Handle Exceptions Thrown from Filters?

**Do not assume so.** `@ControllerAdvice` handles exceptions passing through Spring MVC's `HandlerExceptionResolver`; a custom filter executing outside Controller/MVC invocation can throw before the request ever reaches `DispatcherServlet`.

Therefore, expected errors from a custom HMAC filter should be handled **inside the filter or via Spring Security handlers** configured for that chain. Unexpected exceptions can go through the servlet container's error pipeline; do not catch them just to "force" them into controller advice.

### 12.3. Avoid Enabling formLogin/httpBasic Unintentionally

On an HMAC-required endpoint, if `formLogin` or `httpBasic` remains active without an explicit policy, a request might authenticate through another mechanism against contract. Inspect chains/matchers and disable disallowed mechanisms on HMAC routes.

## 13. Response Mapping Template: From Domain Reason to HTTP Status

A "testable decision" table:

| Domain / Spring Outcome | Public HTTP | Public Body | Context? |
| --- | ---: | --- | --- |
| `HmacRejectedException(MISSING_CREDENTIAL)` | 401 | `invalid_request_authentication` | No |
| `HmacRejectedException(UNKNOWN_OR_INACTIVE_KEY)` | 401 | `invalid_request_authentication` | No |
| `HmacRejectedException(BAD_MAC)` | 401 | `invalid_request_authentication` | No |
| `HmacRejectedException(STALE_TIMESTAMP)` | 401 | `invalid_request_authentication` | No |
| `HmacRejectedException(NONCE_REPLAY)` | 401 | `invalid_request_authentication` | No |
| `HmacMalformedRequestException` | 400 | `invalid_request` | No |
| `HmacBodyTooLargeException` | 413 | `payload_too_large` | No |
| `HmacVerificationUnavailableException` | 503 | `authentication_temporarily_unavailable` | No |
| Authenticated yet `AccessDeniedException` | 403 | `access_denied` | Present in downstream chain |
| Business validation (controller/service) | 400/422 | Business-specific | May be present |
| Unexpected programming error | 500 | Generic server error | Must never be used to bypass auth |
| Rate limit exceeded | 429 | Generic throttled code | Grants no auth |

These statuses represent an **illustrative API contract**, not a claim that every HMAC API must select the identical codes. 401 per HTTP auth requires an appropriate challenge. Security rests on **never reaching business logic unauthenticated** and **never granting extra permissions**, not on the status digits alone.

### 13.1. Do Not Return Different Messages for Unknown vs. Revoked vs. Bad MAC

```json
{"error":"invalid_request_authentication"}
```

If the public API returns:

```json
{"error":"client-42 key k-demo-01 exists but is revoked"}
```

attackers can probe for existing clients/keys or rotation states. Keep **public responses uniform**, classifying specifics solely in private metrics/audits.

### 13.2. Constant-Time Compare Does Not Make the Entire Endpoint Constant-Time

Comparing MACs with `MessageDigest.isEqual(expectedBytes, providedBytes)` when **both are full 32-byte tags per contract** reduces timing leaks over secret-derived bytes. Yet credential lookup, parsing, Vault caches, retries, and HTTP processing still vary in duration.

Do not claim all 401 responses have identical latency; combine rate limiting, normalized public errors, anti-enumeration, and timing review per threat model.


## 14. Golden HMAC Vector: Distinguishing Valid Requests from MAC Mismatches

Even an exception-handling lesson needs a **golden cryptographic vector** to prove a `401 BAD_MAC` test stems from an actually invalid signature rather than fabricated example values.

**Contract specific to this example:** `HMAC-FILTER-ERROR-V1`, 10 canonical lines joined by **LF `\n`**, **no trailing LF**; raw 32-byte HMAC-SHA-256 tag, signature is **44-char standard Base64 padded**.

Request body is **56 UTF-8 bytes**, no trailing LF:

```json
{"orderId":"O-42","amountMinor":250000,"currency":"VND"}
```

Body SHA-256 lowercase hex:

```text
eaeb86c57439a64c80d023bc882535c45ebfcabb7617add8d2a628637faab41a
```

Raw **32-byte** secret, shown in **hex for testing only**:

```text
00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff
```

Canonical bytes **240 UTF-8 bytes**:

```text
HMAC-FILTER-ERROR-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
client-id:client-42
key-id:k-demo-01
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
eaeb86c57439a64c80d023bc882535c45ebfcabb7617add8d2a628637faab41a
```

**Valid HMAC:**

```text
Raw tag hex (32 bytes):
a9c09e109feacb67f8e5e04f9a98f9df960f49e6d32601aeca82725eed8d9952

Base64 Basic padded:
qcCeEJ/qy2f45eBPmpj535YPSebTJgGuyoJyXu2NmVI=
```

Changing only `amountMinor` from `250000` to `250001` without re-signing:

```json
{"orderId":"O-42","amountMinor":250001,"currency":"VND"}
```

New body SHA-256:

```text
db14082abf9cce1c093d31baca5cb661e24b54afe5650eb13f5bef67bb217d28
```

The expected tag for the **new** canonical bytes would be:

```text
G+au61CHVxQYKztCfv3l2K8No8nifR5Gc3lO8kS8njs=
```

If an attacker sends the old signature `qcCe...`, MAC mismatches → **generic 401**, no `SecurityContext` created.

### 14.1. Golden Vectors Do Not Replace Timestamp/Replay Verification

Timestamp `1795856400` and nonce `AAAAAAAAAAAAAAAAAAAAAA` are **fixed test fixtures**. Never use them to sign production requests; HMAC tests should compute against a **fixed clock** or test primitives alone, while freshness tests use `Clock.fixed` with matching times.

A valid golden MAC is still rejected if the key is revoked, the timestamp is out of window, or the nonce was already used.

### 14.2. JUnit 5 Computing MAC Independently

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class HmacFilterExceptionGoldenV1Test {

    private static final byte[] KEY =
            HexFormat.of().parseHex(
                "00112233445566778899aabbccddeeff"
              + "00112233445566778899aabbccddeeff");

    static byte[] body(long amountMinor) {
        return ("{\"orderId\":\"O-42\",\"amountMinor\":"
              + amountMinor + ",\"currency\":\"VND\"}")
                .getBytes(StandardCharsets.UTF_8);
    }

    static byte[] canonical(byte[] body)
            throws Exception {

        String sha = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(body));

        return String.join("\n",
                "HMAC-FILTER-ERROR-V1",
                "POST",
                "/v1/payments",
                "merchantId=m-42",
                "content-type:application/json",
                "client-id:client-42",
                "key-id:k-demo-01",
                "x-timestamp:1795856400",
                "x-nonce:AAAAAAAAAAAAAAAAAAAAAA",
                sha)
            .getBytes(StandardCharsets.UTF_8);
    }

    static String hmacB64(byte[] canonical)
            throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(KEY, "HmacSHA256"));
        return Base64.getEncoder()
                .encodeToString(mac.doFinal(canonical));
    }

    @Test
    void originalMatchesKnownGoldenVector()
            throws Exception {

        byte[] content = body(250000L);
        assertEquals(56, content.length);

        byte[] c = canonical(content);
        assertEquals(240, c.length);

        assertEquals(
                "qcCeEJ/qy2f45eBPmpj535YPSebTJgGuyoJyXu2NmVI=",
                hmacB64(c));
    }

    @Test
    void tamperedBodyChangesExpectedMac()
            throws Exception {

        byte[] altered = body(250001L);
        assertEquals(
                "G+au61CHVxQYKztCfv3l2K8No8nifR5Gc3lO8kS8njs=",
                hmacB64(canonical(altered)));

        assertNotEquals(
                hmacB64(canonical(body(250000L))),
                hmacB64(canonical(altered)));
    }
}
```

Both results were **computed independently via SHA-256/HMAC-SHA-256** from raw bytes. Computing `body(250001)` only proves the new MAC differs; an integration test must confirm **a tampered request keeping the old signature** is rejected by the verifier.

## 15. Exceptions in the Key Resolver, Signature Decoding, and Anti-Replay

Inside `HmacVerificationServiceV1`, do not collapse every case into a boolean `false`. Retain internal reason codes and distinguish dependency outages.

### 15.1. Resolver Queries Only the Exact Credential Scope

```text
Untrusted request:
  clientId = client-42
  keyId    = k-demo-01

Server-determined scope:
  tenantRealm = tenant-42
  environment = PRODUCTION
  purpose     = PAYMENT_REQUEST_AUTH

Trusted catalog lookup:
  (realm, environment, purpose, clientId, keyId)
    -> matching key record or no record
```

If the catalog returns no record → `HmacRejectedException(UNKNOWN_OR_INACTIVE_KEY)`. If the catalog/DB is unreachable → `HmacVerificationUnavailableException(KEY_CATALOG, cause)`.

**Never** fall back to trying every key in the tenant or another client's key when key A is not found; revocation becomes ineffective and DoS/side-channel risks emerge.

### 15.2. Parse Fixed 32-Byte Signature Before Comparing

Helper for V1 profile:

```java
import java.security.MessageDigest;
import java.util.Base64;

public final class FullTagComparisonV1 {
    private FullTagComparisonV1() {}

    public static boolean equalsExpected(
            byte[] expectedFullTag, String signatureB64) {

        if (expectedFullTag == null
                || expectedFullTag.length != 32
                || signatureB64 == null
                || !signatureB64.matches(
                        "[A-Za-z0-9+/]{43}=")) {
            return false;
        }

        final byte[] received;
        try {
            received = Base64.getDecoder().decode(signatureB64);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        boolean canonical = received.length == 32
                && Base64.getEncoder()
                    .encodeToString(received)
                    .equals(signatureB64);

        return canonical
                && MessageDigest.isEqual(
                    expectedFullTag, received);
    }
}
```

Never let callers choose `tagLength`; specifically, **never** do:

```java
// WRONG: attacker sends empty/1-byte tag, comparing
// expected prefix against received prefix.
MessageDigest.isEqual(
        java.util.Arrays.copyOf(expected, received.length),
        received);
```

Truncating tags outside the contract opens brute-force or empty-tag bypasses. HMAC-SHA-256 in this profile requires **full 32 raw bytes**.

### 15.3. Timestamp Exceptions

- Unparseable or non-canonical timestamp: reject; never default to `Instant.now()`.
- Signed timestamp outside `serverNow - maxPast <= signedAt <= serverNow + maxFuture`: reject.
- Valid timestamp yet key's `verifyUntil` expired per **server clock**: reject.
- Parse overflow or negative epoch outside contract: reject; never wrap around arithmetic.
- Excessive clock skew: alert/synchronize; never widen the acceptance window indefinitely.

Never use a client-supplied signed timestamp to "resurrect" a `REVOKED` key.

### 15.4. Nonce Store Exceptions: What Counts as Replay?

An atomic `insert-if-absent` replay store must distinguish:

```text
reserveOnce(...) returns true:
    -> fresh nonce, may continue auth

reserveOnce(...) returns false:
    -> nonce already exists, reject 401

reserveOnce(...) throws timeout/unavailable:
    -> reservation outcome unknown
    -> reject processing / 503 fail closed
```

**Never** work around Redis outages with a local `HashSet` across multiple nodes, because the same signed request could be accepted on another node. When retrying after a timeout, generate a **fresh nonce and MAC** while keeping the business operation's `Idempotency-Key`.

### 15.5. Replay Namespace During Key Rotation

If nonce single-use policy is per authenticated principal, the replay key should use `(tenantId, principalId, nonce)` **without including `keyId` by default**. Including key ID allows the same nonce to be reused across rotation A→B while both keys remain verify-eligible.

## 16. Key Rotation: Which Branch Do Active/Verify-Only/Revoked Errors Take?

Planned rotation typically has:

```text
client-42
  k-old-01   -> VERIFY_ONLY  (grace not yet ended)
  k-new-02   -> CURRENT_SIGNER
```

- Request signed with `k-new-02` and valid MAC → can authenticate.
- Request signed with `k-old-01`, valid MAC, `VERIFY_ONLY` and within grace → can authenticate.
- Request signed with `k-old-01` after `verifyUntil` → **401**, no context created.
- Request signed with `k-old-01` marked `REVOKED` due to compromise → **immediate 401**, no grace rescue.
- Request signed with `k-new-02` when Vault lacks the secret → **503/fail closed**, no fallback to `k-old` secret.
- Catalog consistency error / key ID collision across clients → reject or infrastructure failure; never "pick any" secret.

### 16.1. Why Must `keyId` Be Signed in the Canonical Request?

The client sends `X-Key-Id` so the verifier picks a secret. If the key ID is not MAC-bound, credential interpretation ambiguity can arise, especially during key rotation or multi-client scenarios.

In this lesson's profile, `client-id`, `key-id`, method/path/query/Content-Type/body hash, timestamp, and nonce are all signed.

### 16.2. Should a Request Using a Revoked Key Return 403?

No. **A revoked key is a credential no longer eligible for authentication**, so there is no authenticated principal and it typically returns **401**. `403` is for authenticated principals denied permission by policy.

### 16.3. Revocation Propagation and Stale Caches

If a metadata cache still sees `VERIFY_ONLY` after a key is revoked, a node can **wrongly accept** a valid HMAC request. Enforce cache invalidation, TTL/fencing, authoritative revocation checks, and **revocation SLO** tests; Spring Security's `SecurityContext` has no awareness of key revocations.

## 17. Malformed Headers, Proxies, and Gateways Can Lead to Different Exceptions

Ambiguous request example:

```http
X-Client-Id: client-42
x-client-id: client-99
X-Key-Id: k-demo-01
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
```

HTTP field names are **case-insensitive**. If the gateway picks one value and the backend picks the other, canonical requests and identity mappings diverge.

### 17.1. Header Reader Checking Cardinality

```java
import java.util.Collections;
import jakarta.servlet.http.HttpServletRequest;

public final class SingletonHmacHeaderV1 {
    private SingletonHmacHeaderV1() {}

    public static String get(
            HttpServletRequest request,
            String name) {

        var values = request.getHeaders(name);
        var headers = values == null
                ? java.util.List.<String>of()
                : Collections.list(values);

        if (headers.size() != 1) {
            throw new HmacRejectedException(
                    HmacRejectedException.Reason.INVALID_HEADER_FORMAT);
        }

        String value = headers.get(0);
        if (value == null || value.isBlank()
                || value.indexOf('\r') >= 0
                || value.indexOf('\n') >= 0) {
            throw new HmacRejectedException(
                    HmacRejectedException.Reason.INVALID_HEADER_FORMAT);
        }

        return value;
    }
}
```

**Limitation:** if the gateway/container already merged duplicate headers into **one string** before the servlet layer, `getHeaders` cannot prove the wire request had only one field. Ingress must reject ambiguous/duplicate signed fields per contract and be tested end-to-end.

### 17.2. Do Not Trust `X-Original-URI` from the Internet

If the gateway rewrites:

```text
Public:  /v1/payments?merchantId=m-42
Backend: /internal/payments?merchantId=m-42
```

the backend needs metadata about the **gateway-protected public raw request target**, or HMAC verification must happen before the rewrite. Never treat self-declared `X-Original-URI` or `X-Authenticated-Principal` as authoritative.

A gateway-metadata mismatch may surface as `BAD_MAC`/401, yet the root cause is **proxy contract/configuration**, not a wrong client secret. Internal metrics/audits must distinguish these for operations.

### 17.3. 400, 401, or 403 for Tenant Mismatch?

If a request carries `X-Tenant-Id: tenant-42` while the URL path points to `tenant-99`:

- Format/routing mismatch may be rejected with `400`.
- Signed identity mismatch or invalid credential lookup may map to generic `401`.
- Once authenticated as tenant-42 trying to access a tenant-99 resource, authorization can return `403`/`404` per policy.

Never return details revealing whether another tenant exists or which keys it holds.

## 18. Committed Responses: Exception Handlers Cannot "Go Back to 401"

A servlet response becomes **committed** once headers/body begin flushing under container semantics. If a controller has already streamed partial data and then throws an exception, a filter **cannot reliably** change the status to 401.

```text
Auth filter verified MAC -> SecurityContext set
  -> controller streams 200 OK + bytes ...
  -> downstream IOException after response committed
  -> cannot replace prior 200 with a new HTTP 401
```

In `HmacErrorResponsesV1.write`, checking `response.isCommitted()` avoids attempting to write a second response. Yet that **does not turn a late failure into success**.

### 18.1. Never Send a Response Before Verification

The HMAC filter must **authenticate completely before `chain.doFilter`**. If code does:

```java
chain.doFilter(request, response);
// WRONG: too late, business logic may have returned data / written DB.
verifyHmac(request);
```

then a subsequent 401 exception cannot undo information disclosure or business side effects. Authentication is the **gate before business logic**, not a post-check.

### 18.2. Exceptions While the Writer Is Writing

`response.getWriter().write(...)` can throw `IOException` (client disconnect). Let it propagate to container I/O handling—**never** catch it to invoke the writer again or create an authenticated principal. `finally` still clears the context.

### 18.3. Error Dispatches Must Not Blindly Re-Authenticate

When `sendError` is called or the container handles 5xx, the Servlet stack may trigger **`DispatcherType.ERROR`** with an error path. Depending on `OncePerRequestFilter` hooks and security filter registration, a filter may be skipped or re-run across dispatches.

If the HMAC verifier re-runs on an error dispatch with the same nonce, the second run will reject it as a replay. If the error endpoint is unprotected, it must also never leak principals or secrets from the initial request. Define an explicit **ERROR dispatch policy** and test it separately; do not treat `OncePerRequestFilter` as an absolute guarantee of "authenticating once across all dispatches/threads."

## 19. Async, Thread Pools, and Exception Propagation

`SecurityContextHolder` defaults to `ThreadLocal` in Spring Security servlet applications. When offloading work to `CompletableFuture`/`@Async`, context does **not automatically** follow worker threads.

### 19.1. Never Store Authentication in Global Fields for Async Exception Handling

```java
// WRONG: one Filter instance serves many concurrent requests.
private Authentication lastAuthenticatedUser;

void onSuccess(Authentication auth) {
    this.lastAuthenticatedUser = auth;
}
```

If requests A and B share the instance, an async exception on B could report user A or cause wrong authorization. Context must be properly scoped and never rely on global mutable fields.

### 19.2. Spring Security Propagation Helpers

`DelegatingSecurityContextRunnable` / `DelegatingSecurityContextExecutor` can deliberately propagate context to workers and clean up within task scope. Still, holding context from an old request **does not make roles or tenant permissions immutable forever**.

For long-running jobs, pass a **scoped job identity** and perform **server-side reauthorization** when needed, rather than keeping the request's HMAC context alive indefinitely after the caller disconnects.

### 19.3. Async Exceptions Cannot Forge a 401 for an Already-Finished Request

If an HTTP response already returned `202 Accepted` and a background job fails touching the DB, you cannot retroactively change that HTTP response to 401. Use job statuses, audits, and dead-letter queues, and protect error details separately.

### 19.4. WebFlux Is a Different Model

Spring WebFlux uses `WebFilter`, `SecurityWebFilterChain`, and `ReactiveSecurityContextHolder`/Reactor Context. Do not copy sync-only `OncePerRequestFilter`, `ThreadLocal` `SecurityContextHolder`, and `HttpServletRequestWrapper` into WebFlux.

Even with a different adapter, the principles hold: **fail closed, set authenticated identity after HMAC and nonce, separate authorization, and prevent context leaks**.

## 20. Logging and Metrics: Diagnosing Exceptions Without Leaking Secrets

When the HMAC filter catches `HmacRejectedException`, log the **internal reason category** with request ID, latency, and safely encoded/masked key state. Never return that reason directly in public JSON.

Conceptually safe log event:

```text
event=HMAC_AUTH_REJECTED
requestId=req-6f3
route=/v1/payments
reason=BAD_MAC
lookupOutcome=FOUND
region=region-a
canonicalProfile=HMAC-FILTER-ERROR-V1
responseStatus=401
```

Never log:

```text
sharedSecret=...
base64Secret=...
expectedFullHmacTag=...
fullSignedRequestHeaders=...
vaultAccessToken=...
```

### 20.1. Why Never Log Raw Exception Objects Verbatim?

SDK exceptions or custom `toString()` methods may include secret locators, raw HTTP data, credential IDs, or stack traces. Log allowlisted structured fields, truncate lengths, and mask sensitive metadata per policy.

Internally you may need stack traces for **infrastructure failures**, yet route them through secured logging/sanitization and never into client responses.

### 20.2. Categorizing Metrics

```text
hmac_auth_rejected_total{reason="bad_mac"}
hmac_auth_rejected_total{reason="nonce_replay"}
hmac_auth_backend_unavailable_total{backend="secret_store"}
hmac_auth_backend_unavailable_total{backend="replay_store"}
hmac_auth_body_too_large_total
hmac_authorization_denied_total
hmac_auth_response_committed_total
hmac_auth_verifier_latency_seconds
hmac_key_revocation_propagation_seconds
```

Avoid high-cardinality labels on raw `clientId`, `nonce`, signatures, or arbitrary key IDs at large scale. Use aggregated metrics and access-controlled audit logs for drill-down.

### 20.3. Do Not Claim "Every 401 Has Identical Latency"

Public auth errors should keep status/body uniform and hide sensitive details. Still, database lookups, key caches, and cryptographic work take varying times. Rate limiting, normalized error handling, and threat-model timing reviews help reduce enumeration; **never** claim an entire endpoint is constant-time solely because it uses `MessageDigest.isEqual`.

## 21. DoS, Rate Limiting, and Exception Storms

HMAC verification consumes CPU, secret-store I/O, and replay-store writes. An attacker flooding invalid requests can exhaust resources.

Defense layers:

1. **Ingress hard limits**: header/body sizes, request timeouts, connection limits.
2. **Rate limiting**: by IP/route/partner once authenticated; pre-auth limits rely on dimensions harder to spoof.
3. **Bounded secret lookups**: never scan all keys/tenants, never use untrusted secret locators.
4. **Short timeouts/bulkheads** for Vault/KMS/replay stores.
5. **Circuit breakers**: when a dependency fails, return 503/fail closed rather than auto-accepting.
6. **Controlled audit volume**: never log full stack traces on every `BAD_MAC` request.
7. **Alert thresholds**: spikes in `bad_mac`/`nonce_replay`/`unknown_key` and backend outages.
8. **Recovery/backoff**: curb retry storms when a dependency is down.

`429 Too Many Requests` is **throttling**, not successful authentication. If a rate limiter blocks a request **before HMAC**, no `Authentication` exists from that request.

### 21.1. Retry-After and Client Behavior

If the server returns 429/503 with `Retry-After` per policy, clients should back off and **re-sign the request with a fresh timestamp/nonce** on each retry attempt. Never replay the exact old signed HTTP message just because it is a retry. At the same time, preserve `Idempotency-Key` for the same business intent if required by the API.

### 21.2. Key-Lookup Caching Needs Revocation Semantics

Caching secret material reduces I/O, yet must never allow revoked keys to verify indefinitely. Require TTLs, invalidation, or authoritative revocation checks—especially under key compromise. An outage never justifies bypassing key validity.

## 22. Authentication Exceptions, Idempotency, and Business Effects

Where can an HMAC request fail relative to payment commit?

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as HMAC Filter
    participant R as Replay Store
    participant B as Business Service
    C->>F: POST signed(T1,N1), Idempotency-Key=P42
    F->>F: Full MAC + key state + timestamp PASS
    F->>R: reserveOnce(principal,N1)
    R-->>F: true
    F->>B: authenticated, authorized request
    B->>B: Commit payment, store idempotent result
    Note over C,B: Response lost due network timeout
    C->>C: New T2/N2/HMAC, same Idempotency-Key=P42
    C->>F: Retry signed(T2,N2), idem=P42
    F->>R: reserveOnce(principal,N2)
    R-->>F: true
    F->>B: Authenticated retry
    B->>B: Return stored result, no duplicate payment
```

**Distinguish three responsibilities:**

- HMAC authentication verifies identity and integrity of **one HTTP attempt**.
- Timestamp/nonce replay protection blocks **the same attempt** from being re-sent.
- Business idempotency prevents **one business intent** from executing multiple times.

When retrying across key rotation A→B:

```text
Changed: keyId, secret, timestamp, nonce, signature.
Stable:  authenticated principal (if policy unchanged),
         Idempotency-Key for the same business intent.
```

### 22.1. Avoid Side Effects Inside the Verifier

If an HMAC filter creates a payment or writes to the business database **before checking the nonce**, a replayed request could produce side effects before returning 401. The domain verifier should perform only authentication operations (key lookup, MAC verification, replay reservation, audit), while business side effects occur after authentication and authorization.

### 22.2. When the Backend Fails After Nonce Reservation

If the nonce was reserved yet the business DB failed, the client must not resend the **exact old signature/nonce**, as it will be rejected as a replay. Retry with a **fresh nonce**, fresh MAC, and the same business idempotency key. The replay store does not provide "exactly-once payment" semantics; idempotency ledgers and transaction management handle that layer.

## 23. JUnit 5: Testing Filter Responses, SecurityContext Cleanup, and Isolation

Filter tests can use a **fake verification service** to focus on exception mapping. That fake **does not prove HMAC cryptography works**; Section 14 tests primitives separately.

### 23.1. Testing Authentication Success and Rejection

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;
import jakarta.servlet.FilterChain;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;

class HmacExceptionHandlingFilterV1Test {

    static HmacVerifierContractsV1.VerifiedCaller verified() {
        return new HmacVerifierContractsV1.VerifiedCaller(
                new HmacVerifierContractsV1.HmacPrincipal(
                        "tenant-42", "svc-payments-42", "client-42"),
                "k-demo-01",
                List.of(new SimpleGrantedAuthority(
                        "payments:create")));
    }

    static MockHttpServletRequest request() {
        var r = new MockHttpServletRequest(
                "POST", "/v1/payments");
        r.setContentType("application/json");
        r.setContent("{}".getBytes(StandardCharsets.UTF_8));
        return r;
    }

    static HmacExceptionHandlingFilterV1 filter(
            HmacVerificationServiceV1 service) {
        return new HmacExceptionHandlingFilterV1(
                service, HmacErrorHandlersV1.entryPoint());
    }

    @Test
    void verifiedCallerVisibleOnlyInsideChain()
            throws Exception {

        var f = filter((r, body) -> verified());
        var response = new MockHttpServletResponse();
        AtomicBoolean reached = new AtomicBoolean(false);

        FilterChain downstream = (r, res) -> {
            reached.set(true);
            var auth = SecurityContextHolder
                    .getContext().getAuthentication();
            assertNotNull(auth);
            assertTrue(auth.isAuthenticated());
            assertEquals(
                    "tenant-42:svc-payments-42", auth.getName());
            assertNull(auth.getCredentials());
        };

        f.doFilter(request(), response, downstream);

        assertTrue(reached.get());
        assertNull(SecurityContextHolder.getContext()
                .getAuthentication());
    }

    @Test
    void rejectedRequestReturns401AndStopsChain()
            throws Exception {

        var f = filter((r, body) -> {
            throw new HmacRejectedException(
                    HmacRejectedException.Reason.BAD_MAC);
        });

        var response = new MockHttpServletResponse();

        f.doFilter(request(), response,
                (r, res) -> fail("Must not call downstream"));

        assertEquals(401, response.getStatus());
        assertEquals(
                "{\"error\":\"invalid_request_authentication\"}",
                response.getContentAsString());
        assertEquals(
                "HMAC realm=\"payments\"",
                response.getHeader("WWW-Authenticate"));
        assertNull(SecurityContextHolder.getContext()
                .getAuthentication());
    }

    @Test
    void backendOutageReturns503AndNeverAuthenticates()
            throws Exception {

        var f = filter((r, body) -> {
            throw new HmacVerificationUnavailableException(
                    HmacVerificationUnavailableException.Backend.REPLAY_STORE,
                    new IllegalStateException("test outage"));
        });

        var response = new MockHttpServletResponse();

        f.doFilter(request(), response,
                (r, res) -> fail("Must not call downstream"));

        assertEquals(503, response.getStatus());
        assertNull(SecurityContextHolder.getContext()
                .getAuthentication());
    }

    @Test
    void malformedRequestReturns400AndNeverAuthenticates()
            throws Exception {

        var f = filter((r, body) -> {
            throw new HmacMalformedRequestException();
        });

        var response = new MockHttpServletResponse();
        f.doFilter(request(), response,
                (r, res) -> fail("Must not call downstream"));

        assertEquals(400, response.getStatus());
        assertNull(SecurityContextHolder.getContext()
                .getAuthentication());
    }

    @Test
    void downstreamDeniedIsNotConvertedInto401()
            throws Exception {

        var f = filter((r, body) -> verified());
        var response = new MockHttpServletResponse();

        // Unit test does not include real ExceptionTranslationFilter.
        // AccessDeniedException must propagate so the downstream handler
        // in the real security chain translates it to 403.
        assertThrows(AccessDeniedException.class,
                () -> f.doFilter(
                        request(), response,
                        (r, res) -> {
                            throw new AccessDeniedException(
                                    "test downstream denied");
                        }));

        assertNull(SecurityContextHolder.getContext()
                .getAuthentication());
    }

    @Test
    void tooLargeBodyIs413BeforeVerification()
            throws Exception {

        var f = filter((r, body) -> {
            fail("Verifier must not run");
            return verified();
        });

        var r = request();
        r.setContent(new byte[
                ReplayableHmacRequestV1.MAX_BODY_BYTES + 1]);

        var response = new MockHttpServletResponse();
        f.doFilter(r, response,
                (req, res) -> fail("Must not run downstream"));

        assertEquals(413, response.getStatus());
        assertNull(SecurityContextHolder.getContext()
                .getAuthentication());
    }
}
```

**Verification note:** `downstreamDeniedIsNotConvertedInto401` intentionally omits `ExceptionTranslationFilter`, so `AccessDeniedException` **must propagate** rather than being caught by this filter and converted to HMAC 401. Integration tests with the full Spring security chain verify the 403 response.

### 23.2. Consecutive Requests on the Same Thread

Test a successful request followed by a rejected request on the same thread/test process, asserting `SecurityContextHolder.getContext().getAuthentication()` is `null` after each run.

Also test downstream throwing `ServletException` and the verifier throwing an unexpected runtime exception; in both cases **the context must be cleared**.

### 23.3. Why Not Use @WithMockUser as an HMAC Test?

`@WithMockUser` or `user(...)` from `spring-security-test` injects a mock authenticated principal to test authorization. They **do not send a real MAC through the verifier**. To test HMAC, use key fixtures, canonical requests, deterministic timestamps/nonces, and an appropriate test replay store.

## 24. MockMvc and Integration Tests: Filter Order, 401/403, and Tenant Boundaries

A filter unit test alone cannot prove `SecurityFilterChain` is wired properly or that `ExceptionTranslationFilter` handles downstream errors.

Illustrative skeleton for an application configured with `HmacExceptionSecurityConfigV1` and mock dependencies:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class HmacExceptionChainIT {
    @Autowired MockMvc mvc;

    @Test
    void missingRequiredHmacIs401() throws Exception {
        mvc.perform(post("/v1/payments")
                .contentType("application/json")
                .content("{}"))
            .andExpect(status().isUnauthorized());
    }

    // Add setup tests:
    // - Stub verifier in chain-only tests returning principal
    //   with/without payments:create -> assert 2xx/403.
    // - Test real domain verifier using signed golden fixtures.
    // - Redis/Vault test doubles simulating timeout -> assert 503.
    // - Replay/invalid MAC -> assert controller does not execute.
}
```

This is a **skeleton**, not guaranteed to run out of the box across every project without Spring Boot test configuration, controller beans, or verification service implementations. **STEP 4 does not run Gradle/JUnit**; STEP 6 evaluates academic details and the test harness.

### 24.1. Testing Route Coverage

If the security matcher only covers `/v1/**` and a developer adds `/v2/payments` without updating the chain, that route may bypass HMAC.

Maintain a **route inventory + tests**:

```text
POST /v1/payments -> HMAC required
POST /v2/payments -> HMAC required (if newly added)
GET  /actuator/health -> dedicated policy
POST /admin/rotate-key -> separate admin auth + authorization
```

### 24.2. Authenticated-But-Denied Must Be Exactly 403

When a stub verifier returns `VerifiedCaller` without `payments:create`, Spring authorization must deny under:

```java
.requestMatchers(HttpMethod.POST, "/v1/payments")
.hasAuthority("payments:create")
```

A 403 response after verification is an **authorization denial**. If the custom filter catches it and returns 401, the integration test exposes the bug.

### 24.3. Testing SecurityContext Is Not Persisted Across Sessions

Send request A with valid HMAC, then request B missing HMAC while reusing any session/cookie. B must return **401** under the HMAC-per-request contract. If B succeeds because `SecurityContextRepository` restored the principal, `STATELESS`/`NullSecurityContextRepository` or chain matchers are misconfigured.

### 24.4. Testing Tenant Isolation and Key Versions

Two tenants might share identical `clientId`/`keyId` strings yet hold **different secrets**. The verifier must look up solely by the exact tuple tenant/client/environment/purpose/keyId; a tenant-42 request must never authenticate using a tenant-99 key. Revoked/expired keys must never authenticate even when the MAC matches.

## 25. Comprehensive Exception-Handling Test Matrix

### 25.1. Filter Unit Tests

| ID | Input/Condition | Expected |
| --- | --- | --- |
| U01 | Complete VerifiedCaller | `Authentication` set inside chain, cleared afterwards |
| U02 | Missing signature | 401, no downstream |
| U03 | Wrong HMAC | 401, generic public error |
| U04 | Unknown key | 401, identical body to BAD_MAC |
| U05 | Revoked key | 401 even with valid MAC |
| U06 | Stale timestamp | 401, no context set |
| U07 | Timestamp overflow/noncanonical | 401 or 400 per explicit contract |
| U08 | Nonce replay | 401, zero business side effects |
| U09 | Malformed Base64 tag | 401, no parser details leaked |
| U10 | 16-byte truncated tag | Rejected, no prefix acceptance |
| U11 | Body >1MiB | 413 before verifier |
| U12 | Malformed HTTP metadata | 400 per contract |
| U13 | Secret catalog unavailable | 503, fail closed |
| U14 | Secret manager timeout | 503, fail closed |
| U15 | Replay store timeout | 503, fail closed |
| U16 | Verifier returns null | 401, fail closed |
| U17 | Unexpected verifier exception | No auth created, context cleared, generic 500 boundary |
| U18 | Downstream AccessDeniedException | Not converted to 401 by HMAC filter |
| U19 | Downstream RuntimeException | Not converted to BAD_MAC by HMAC filter |
| U20 | Downstream exception after context set | `finally` clears holder |
| U21 | Two requests on same thread | No principal leak |
| U22 | Fake verifier returns low privilege | Never auto-adds ADMIN |
| U23 | Response already committed | Does not write public error JSON a second time |
| U24 | Public body contains stacktrace/secret | Test fails; only allowlisted error codes |
| U25 | Duplicate signed headers | Rejected by adapter/gateway |
| U26 | Body wrapper replay | Controller receives exact raw bytes |
| U27 | `getReader` after sync-only filter | Matches UTF-8 contract |
| U28 | No Cookie/Session | Request still requires its own HMAC |

### 25.2. Spring Security/MockMvc Integration Tests

| ID | Input/Condition | Expected |
| --- | --- | --- |
| I01 | HMAC pass + `payments:create` | Passes chain to controller |
| I02 | HMAC pass lacking authority | 403 |
| I03 | HMAC pass with wrong merchant owner | 403/404 per authz policy |
| I04 | Missing MAC carrying prior request's cookie | 401 |
| I05 | POST route outside HMAC matcher | Coverage test detects bypass |
| I06 | ExceptionTranslationFilter downstream AccessDenied | Translated to 403 |
| I07 | Custom HMAC reject thrown in filter ahead of ETF | EntryPoint returns 401 directly |
| I08 | Boot filter bean registered twice | Detects double execution/replay reserve |
| I09 | Duplicate client/key/signature headers | Rejected at ingress |
| I10 | Gateway rewrites signed public URI | MAC mismatch / trusted metadata path |
| I11 | ACTIVE key and valid HMAC | 2xx or business-specific |
| I12 | `VERIFY_ONLY` key within grace | Authenticates if still valid |
| I13 | `REVOKED` / past `verifyUntil` key | 401 |
| I14 | Secret store down in one region | 503, no bypass |
| I15 | Shared replay store down | 503, no bypass |
| I16 | Same nonce hits 2 pods | Only one reservation succeeds |
| I17 | Reused nonce after key rotation A→B | Rejected as replay per principal policy |
| I18 | Idempotent retry with fresh nonce | No double payment |
| I19 | Tenant-42 valid MAC accessing tenant-99 merchant | 403 |
| I20 | Client self-declares `X-Roles: ROLE_ADMIN` | No privilege escalation |
| I21 | Error dispatch after `sendError` | No duplicate nonce/auth |
| I22 | Async worker after HTTP response | Does not use stale `SecurityContext` |
| I23 | Stale revoked key cache | Tests propagation/revocation SLO |
| I24 | HSM/KMS quota exhausted | Fail closed, backpressure |
| I25 | 401 challenge header per private HMAC scheme | Matches API contract |
| I26 | HTTP 429 throttled pre-auth | Grants no authenticated principal |
| I27 | Repeated BAD_MAC flood | Rate limit + bounded logs + resource stability |
| I28 | Response committed then downstream fails | Never sends fake 401 |
| I29 | Body tampered with old signature | MAC mismatch, no controller |
| I30 | Duplicate requests after 200 | Replay rejected; idempotency handles business retries separately |

### 25.3. Fault Injection Along the Processing Order

```text
F1. Crash/timeout during key catalog lookup.
F2. Vault returns 404 for exact key ID while key catalog reports active.
F3. Secret manager times out after catalog lookup.
F4. Valid HMAC, Redis SET NX times out / unknown whether reserved.
F5. Nonce reservation succeeds, backend business returns 500.
F6. AuthenticationEntryPoint.getWriter() throws IOException.
F7. Body exceeds limit by one byte.
F8. Malformed/duplicate headers already merged by gateway.
F9. Downstream exception after SecurityContext is set.
F10. HTTP response committed then controller throws error.
F11. Error dispatch re-triggers HMAC filter and reuses nonce.
F12. One servlet thread handles A successfully, then rejects B.
F13. Key A is revoked yet region B cache is not invalidated.
F14. Gateway rewrites path/query after client signed.
F15. Newly provisioned secret B is not yet on KMS replica.
F16. Async job retains old principal after role revocation.
```

Across every fault injection, verify **whether the auth context is set at the right moment, whether HTTP status matches contract, whether unauthorized business side effects occur, whether secrets leak, and whether metrics diagnose root cause without exposing key material**.

## 26. Runbook When the HMAC Filter Suddenly Returns Spikes of 401 or 503

### 26.1. If 401s Spike Suddenly

1. Check **requestId, route, canonical contract version, environment, and region** via metrics/audits.
2. Break down internal reasons: `BAD_MAC`, `STALE_TIMESTAMP`, `NONCE_REPLAY`, `UNKNOWN_OR_INACTIVE_KEY`.
3. Verify client/server agree on **method, raw URI, signed headers, and raw body bytes**, especially across gateways.
4. Check clock skew, timestamp parsing, and nonce collisions/incorrect retry semantics.
5. Check current signer/`VERIFY_ONLY` grace, key expiry, and revocation states.
6. Compare against golden test vectors in a **test environment** to pinpoint encoding/algorithm mismatches.
7. Never ask partners to paste raw secrets into tickets or dump full HMAC keys into logs.

### 26.2. If 503s Spike Suddenly

1. Check health of **key catalog, secret manager/KMS/HSM, and replay store**.
2. Identify timeouts, connection pools, quotas, and circuit breakers by region.
3. Stay **fail-closed**: never bypass HMAC, never build authenticated principals.
4. Enable backpressure/rate limits and follow recovery policy; if keys are cached, enforce revocation/freshness SLAs.
5. Advertise `Retry-After`/backoff only per a trusted policy without exposing internal topology.
6. After recovery, test that nonce state/replication was not lost so replays remain blocked.

### 26.3. If 403s Spike Suddenly

1. Confirm **HMAC authentication succeeded** on those requests.
2. Check authorities granted by trusted policy, principal/tenant mapping, and business resource ownership.
3. Inspect `hasAuthority` strings and `@PreAuthorize` proxy interception.
4. Never "fix" by assigning `ROLE_ADMIN` in the HMAC filter or changing 403 to 401.
5. Separate role revocations/authorization changes from credential rotation.

### 26.4. Code Review Checklist

- [ ] HMAC filter knows whether it sits **before or after ExceptionTranslationFilter** in the actual chain.
- [ ] HMAC rejections map through **AuthenticationEntryPoint** or an appropriate failure handler.
- [ ] Authenticated-but-unauthorized requests are handled via **AccessDeniedHandler**/resource policy.
- [ ] Only exceptions from the **parse/verify phase** are caught, without swallowing downstream errors.
- [ ] Public responses for unknown/revoked/bad MAC credentials are uniform and hide key existence.
- [ ] Infrastructure unavailability never maps to success or fallback secrets.
- [ ] `SecurityContextHolder` is set after HMAC + freshness + nonce and cleared in `finally`.
- [ ] Raw HMAC secrets/expected tags are never retained in `Authentication`, logs, or HTTP errors.
- [ ] `401` includes a `WWW-Authenticate` challenge matching the private scheme contract.
- [ ] `400/413/429/503` are used in context; business errors are never disguised as 401.
- [ ] Raw bodies are bounded and properly replayed to MVC; streaming/async have dedicated adapters.
- [ ] Duplicate signed headers and proxy trust boundaries are tested end-to-end.
- [ ] Catalog lookup scopes properly by client/tenant/keyId without trying all secrets.
- [ ] `REVOKED` keys never verify even if the MAC is mathematically valid.
- [ ] Nonce store is atomic/shared and fails closed during outages.
- [ ] `STATELESS`/`NullSecurityContextRepository` configured if per-request HMAC is the sole API mechanism.
- [ ] Filter is not simultaneously auto-registered by Boot as a servlet filter and added to `SecurityFilterChain`.
- [ ] Tests cover committed responses, error dispatches, and async propagation.
- [ ] MockMvc 401/403 tests do not rely on `@WithMockUser` in place of real MAC checks.
- [ ] Metrics/audits are safe, avoiding high-cardinality labels or secret logging.
- [ ] Retries create fresh timestamps/nonces/signatures while keeping business `Idempotency-Key` for the same intent.

## 27. Hands-on Exercise: Error Handling in a Spring Security HMAC API

You are building a backend-to-backend payment API on Java 17, Spring MVC, and Spring Security. A `OncePerRequestFilter` reads HMAC request headers and body, invokes a verification service (Vault/KMS + Redis nonce store), and only then sets `SecurityContext` and passes the request to the controller.

**Questions:**

1. Why must `Authentication` never be set before verifying the MAC?
2. How do `AuthenticationEntryPoint` and `AccessDeniedHandler` differ?
3. Does `ExceptionTranslationFilter` catch exceptions thrown from a filter ahead of it by default?
4. Why is catching `Exception` around `chain.doFilter` inside a filter dangerous?
5. What status should the profile return when the signature is wrong while the secret manager is healthy?
6. What should be returned when the secret manager is unavailable, and may the request pass?
7. What should be returned when HMAC is valid yet the principal lacks `payments:create`?
8. At which layer is a valid HMAC targeting a merchant in another tenant handled?
9. Should unknown keys, revoked keys, and bad MACs return distinct public messages?
10. Why should `exception.getMessage()` never go directly into HTTP responses?
11. When `WWW-Authenticate: HMAC realm="payments"` is used, is `HMAC` a universal standard scheme across all APIs?
12. Where should bodies >1MiB be rejected? May the filter create a context?
13. Why not rely solely on `Content-Length` to bound body bytes?
14. Does `ContentCachingRequestWrapper` automatically provide a replayable body stream after filter consumption?
15. If a client changes amount from 250000 to 250001 while keeping the old MAC, what happens?
16. How many raw bytes are in a full HMAC-SHA-256 tag? How many ASCII chars in padded standard Base64?
17. If an attacker sends an empty tag, what risk does prefix comparison carry?
18. Can key A in `VERIFY_ONLY` within grace still verify?
19. If key A is `REVOKED` yet the MAC is valid, may a `SecurityContext` be created?
20. How does Redis `reserveOnce` returning `false` differ from a timeout?
21. Why must nonce reservation happen before creating an authenticated context?
22. When retrying after a 503, must timestamp and nonce change?
23. When retrying a payment for the same business intent, which field should remain unchanged to prevent double charging?
24. Once a response is committed, can its status still be changed to 401?
25. When a servlet error dispatch runs, why not re-verify or re-reserve the nonce a second time?
26. If a gateway rewrites the public path, what does the backend need to verify accurately?
27. Can you trust `X-Authenticated-Principal` sent by an Internet client?
28. Why does `@ControllerAdvice` not guarantee catching all exceptions from servlet security filters?
29. Why is `@WithMockUser` insufficient to verify HMAC authentication?
30. Propose tests covering 401/403/413/503, downstream exceptions, and context leakage.

### Answer Key

1. Because `clientId/keyId` are unverified; doing so creates an authentication bypass.
2. Entry point handles unauthenticated/invalid auth; access denied handles authenticated principals lacking permission.
3. No; ETF mainly catches exceptions originating from the downstream chain it wraps.
4. It can turn downstream 403/500 responses into 401, masking bugs and breaking policy.
5. Generic public 401.
6. 503/fail closed per contract; never bypass authentication.
7. 403.
8. Business/resource authorization, not modifying the signature or trying another secret.
9. No; uniform public errors prevent enumeration.
10. Messages can leak Vault paths, credentials, SQL, or stack traces.
11. No; it is an illustrative private scheme requiring a contract.
12. Before verifier/controller, returning 413; no context created.
13. `Content-Length` can be missing or spoofed; bound actual bytes read.
14. It does not guarantee replay after consumption; use an appropriate wrapper/adapter.
15. HMAC mismatch → 401, zero business side effects.
16. 32 bytes; 44 padded standard Base64 chars.
17. Improper prefix comparisons could accept truncated or empty MACs.
18. Yes, if the key remains verify-eligible by time/policy and MAC/freshness/nonce pass.
19. No; revocation wins.
20. `false` means the nonce already exists; timeout means uniqueness could not be verified, returning 503.
21. A replayed request must never gain a principal to run business logic.
22. Yes; each attempt signs a fresh timestamp/nonce, with backoff if needed.
23. Keep the `Idempotency-Key` of the same intent with a stable business fingerprint and authorization scope.
24. Not reliably; status/headers/body have already been sent.
25. It would look like a replay or double consumption; an explicit dispatch policy is required.
26. The **gateway-protected** public raw URI/path/query, or verify before the rewrite.
27. No; trust only protected internal assertions from a trusted gateway.
28. Filters can run before MVC/`DispatcherServlet`.
29. It fakes an `Authentication` without sending real signatures.
30. Test status codes, no downstream execution on reject, context cleared in `finally`, 403 not turned into 401, secret-store outages, and concurrent replays.

## 28. Summary

**Exception handling** in a custom Spring Security HMAC authentication filter protects a critical boundary: **a request becomes authenticated only after credential/key state, canonical HMAC, timestamp, and nonce all check out**. When evidence fails, no `SecurityContext` is created; when dependencies fail, the filter **fails closed** instead of skipping authentication.

A clean separation of responsibilities distinguishes **401 authentication rejected**, **403 authenticated-but-forbidden**, **400 malformed request**, **413 payload too large**, **429 throttling**, and **503 authentication infrastructure unavailable**. `AuthenticationEntryPoint` and `AccessDeniedHandler` serve distinct roles; `ExceptionTranslationFilter` catches only errors within the chain segment it wraps. The filter must catch **only errors from the verify phase**, never swallowing controller or authorization errors.

Remaining technical safeguards include **generic public errors alongside rich internal telemetry**, never leaking secrets/expected MACs, body-size bounds, replayable raw-body semantics, duplicate signed header rejection, gateway trust, key rotation/revocation caches, atomic nonce stores, committed-response and error-dispatch handling, and clearing `SecurityContextHolder` in `finally`.

Finally, verify everything with **golden HMAC vectors, unit tests for exception mapping, MockMvc integration tests for filter order and 401/403, concurrency replay tests, multi-tenant authorization tests, fault injection for Vault/Redis outages, and cross-thread/request context-leakage tests**. Returning the right HTTP status is only half the story; what matters is that **no unauthenticated request ever reaches a business operation**.
